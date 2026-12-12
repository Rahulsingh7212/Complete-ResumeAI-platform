# app/utils/cloudinary_upload.py

import io
from uuid import uuid4
from cloudinary.utils import cloudinary_url
import cloudinary
import cloudinary.uploader
import cloudinary.api
from app.config.settings import settings

# Configure Cloudinary
cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET,
    secure=True,
)

def upload_pdf(file_bytes: bytes, user_id: str) -> dict:
    """
    Upload a PDF file to Cloudinary.
    Returns upload result with URL and public_id.
    """
    result = cloudinary.uploader.upload(
        io.BytesIO(file_bytes),
        resource_type="raw",             # Use "raw" for PDFs
        folder=f"{settings.CLOUDINARY_FOLDER}/{user_id}",
        public_id=f"{uuid4().hex}.pdf",
        type="authenticated",
        overwrite=False,
        tags=["resume", user_id],
    )

    return {
        "url": cloudinary_url(result["public_id"], resource_type="raw", type="authenticated",
                              secure=True, sign_url=True)[0],
        "public_id": result.get("public_id"),
        "bytes": result.get("bytes"),
        "format": result.get("format"),
        "created_at": result.get("created_at"),
    }


def delete_pdf(public_id: str, delivery_type: str = "upload") -> bool:
    """Delete a PDF from Cloudinary."""
    try:
        response = cloudinary.uploader.destroy(public_id, resource_type="raw", type=delivery_type, invalidate=True)
        return response.get("result") in {"ok", "not found"}
    except Exception:
        return False
