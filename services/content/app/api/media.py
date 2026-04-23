"""Media presigned URL generation."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../shared"))

import uuid
import boto3
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from auth import make_auth_dependency, CurrentUser
from ..config import Settings

settings = Settings()
router = APIRouter(prefix="/media", tags=["media"])
get_current_user = make_auth_dependency(
    settings.cognito_user_pool_id, settings.aws_region, settings.cognito_client_id
)

ALLOWED_CONTENT_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "video/mp4", "video/quicktime", "video/webm",
}


class PresignRequest(BaseModel):
    content_type: str
    filename: str


class PresignResponse(BaseModel):
    upload_url: str
    object_key: str
    cdn_url: str


def _s3_client():
    kwargs = dict(region_name=settings.aws_region)
    if settings.use_localstack:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
        kwargs["aws_access_key_id"] = "test"
        kwargs["aws_secret_access_key"] = "test"
    return boto3.client("s3", **kwargs)


@router.post("/presign", response_model=PresignResponse)
async def presign_upload(
    body: PresignRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    if body.content_type not in ALLOWED_CONTENT_TYPES:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=f"Content type not allowed: {body.content_type}")

    ext = body.filename.rsplit(".", 1)[-1] if "." in body.filename else "bin"
    object_key = f"uploads/{current_user.sub}/{uuid.uuid4()}.{ext}"

    s3 = _s3_client()
    upload_url = s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.s3_bucket_media,
            "Key": object_key,
            "ContentType": body.content_type,
        },
        ExpiresIn=300,  # 5 minutes
    )

    cdn_url = f"https://{settings.cdn_domain}/{object_key}"
    return PresignResponse(upload_url=upload_url, object_key=object_key, cdn_url=cdn_url)
