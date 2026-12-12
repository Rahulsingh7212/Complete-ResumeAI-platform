import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.jwt import create_access_token, create_refresh_token, decode_token
from app.auth.security import hash_password, verify_password
from app.config.database import get_db
from app.config.settings import settings
from app.models.user import GoogleIdentity, User
from app.schemas.auth import (
    AuthResponse, LoginRequest, MessageResponse, RefreshRequest, RegisterRequest, UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_session(user: User, db: Session, previous: str | None = None) -> AuthResponse:
    access = create_access_token({"sub": str(user.id), "email": user.email})
    refresh = create_refresh_token({"sub": str(user.id)})
    if previous is None:
        user.refresh_token = token_digest(refresh)
    else:
        # Accept pre-upgrade sessions once. The conditional update makes rotation atomic.
        changed = db.query(User).filter(
            User.id == user.id,
            User.refresh_token.in_([previous, token_digest(previous)]),
        ).update({User.refresh_token: token_digest(refresh)}, synchronize_session=False)
        if changed != 1:
            db.rollback()
            raise HTTPException(401, "Refresh token revoked or invalid")
    db.commit()
    return AuthResponse(access_token=access, refresh_token=refresh, user=UserResponse.model_validate(user))


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = User(email=payload.email, full_name=payload.full_name, hashed_password=hash_password(payload.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Email already registered")
    return issue_session(user, db)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(401, "Invalid email or password")
    return issue_session(user, db)


@router.post("/refresh", response_model=AuthResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    decoded = decode_token(payload.refresh_token)
    if not decoded or decoded["type"] != "refresh":
        raise HTTPException(401, "Invalid refresh token")
    user = db.get(User, decoded["sub"])
    if not user:
        raise HTTPException(401, "Invalid refresh token")
    return issue_session(user, db, previous=payload.refresh_token)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    current_user.refresh_token = None
    db.commit()
    return MessageResponse(message="Logged out successfully")


class OAuthRequest(BaseModel):
    id_token: str


@router.post("/oauth", response_model=AuthResponse)
def oauth_login(payload: OAuthRequest, db: Session = Depends(get_db)):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(503, "Google sign-in is not configured")
    try:
        claims = id_token.verify_oauth2_token(payload.id_token, Request(), settings.GOOGLE_CLIENT_ID)
    except TransportError:
        raise HTTPException(503, "Google sign-in is temporarily unavailable")
    except (ValueError, GoogleAuthError):
        raise HTTPException(401, "Invalid Google ID token")

    email = claims.get("email")
    subject = claims.get("sub")
    if not subject or not email or claims.get("email_verified") is not True:
        raise HTTPException(401, "A verified Google email is required")

    identity = db.get(GoogleIdentity, subject)
    if identity:
        user = db.get(User, identity.user_id)
    else:
        user = db.query(User).filter_by(email=email).first()
        if user:
            if not (email.lower().endswith("@gmail.com") or claims.get("hd")):
                raise HTTPException(409, "Use your existing sign-in method for this email")
        else:
            user = User(email=email, full_name=claims.get("name") or email,
                        hashed_password=hash_password(secrets.token_urlsafe(32)))
            db.add(user)
        try:
            db.flush()
            db.add(GoogleIdentity(subject=subject, user_id=user.id))
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Account already linked or updated. Please sign in again.")
    return issue_session(user, db)
