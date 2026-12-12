# app/utils/rate_limit.py

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy import case, or_, update
from sqlalchemy.orm import Session
from app.models.user import User

# ─────────────────────────────────────────────────────
# TIER DEFINITIONS
# ─────────────────────────────────────────────────────

TIER_CONFIG = {
    "free": {
        "max_calls": 3,           # 3 per month
        "reset_window_seconds": 30 * 24 * 3600,  # 30 days
        "label": "3 analyses/month",
    },
    "pro": {
        "max_calls": 30,          # 30 per day
        "reset_window_seconds": 24 * 3600,        # 24 hours
        "label": "30 analyses/day",
    },
}


def check_and_increment_rate_limit(user: User, db: Session) -> int:
    """Check the window and reserve one call in a single database update."""
    while True:
        plan = user.plan
        config = TIER_CONFIG[plan]
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(seconds=config["reset_window_seconds"])
        expired = or_(User.ai_calls_reset_at.is_(None), User.ai_calls_reset_at <= cutoff)
        reservation = (
            update(User)
            .where(User.id == user.id, User.plan == plan,
                   or_(expired, User.ai_calls_count < config["max_calls"]))
            .values(ai_calls_count=case((expired, 1), else_=User.ai_calls_count + 1),
                    ai_calls_reset_at=case((expired, now), else_=User.ai_calls_reset_at))
            .returning(User.ai_calls_count)
            .execution_options(synchronize_session=False)
        )
        count = db.execute(reservation).scalar_one_or_none()
        if count is not None:
            db.commit()
            return config["max_calls"] - count
        db.rollback()
        db.refresh(user)
        if user.plan == plan:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                                f"Plan limit reached ({config['label']}).")


def window_expired(start: datetime | None, plan: str, now: datetime) -> bool:
    if start is None:
        return True
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    return (now - start).total_seconds() >= TIER_CONFIG[plan]["reset_window_seconds"]


def get_usage_info(user: User) -> dict:
    """Get current usage info for a user."""
    plan = user.plan or "free"
    config = TIER_CONFIG[plan]
    max_calls = config["max_calls"]
    used = 0 if window_expired(user.ai_calls_reset_at, plan, datetime.now(timezone.utc)) else user.ai_calls_count
    return {
        "used": used,
        "limit": max_calls,
        "remaining": max(0, max_calls - used),
        "plan": plan,
        "plan_label": config["label"],
    }
