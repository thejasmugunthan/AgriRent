from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.dependencies.auth import get_current_user
from app.models.auth import User
from app.services.storage_service import StorageService

router = APIRouter(prefix="/uploads", tags=["Uploads"])


@router.post(
    "/files",
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate a local image file",
)
# Validate and store an uploaded image file under Backend/uploads/
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _ = current_user
    data = await StorageService.save_image_upload(file)
    return {
        "success": True,
        "data": data.model_dump(),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/{filename}", summary="Serve a previously uploaded image file")
# Validate safe filename and return the uploaded file response
def get_uploaded_file(filename: str) -> FileResponse:
    target_path, media_type = StorageService.resolve_upload_file(filename)
    return FileResponse(
        path=target_path,
        media_type=media_type,
        filename=target_path.name,
        headers={"X-Content-Type-Options": "nosniff"},
    )
