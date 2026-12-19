from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.exceptions import AppException
from app.schemas.uploads import UploadedFileData

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
UPLOAD_DIR = Path(
    os.getenv("UPLOAD_DIR")
    or ("/tmp/uploads" if os.getenv("AWS_LAMBDA_FUNCTION_NAME") else Path(__file__).resolve().parents[2] / "uploads")
)

_EXTENSION_MEDIA_TYPES: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

_ALLOWED_CONTENT_TYPES: set[str] = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}

_SAFE_FILENAME_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(jpg|jpeg|png|webp)$",
    re.IGNORECASE,
)


# Detect canonical image MIME type from file header magic bytes
def _detect_magic_media_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class StorageService:
    """Validated local file upload and retrieval service."""

    @staticmethod
    # Validate image extension, MIME type, magic bytes, and size, then save with UUID filename
    async def save_image_upload(file: UploadFile) -> UploadedFileData:
        raw_name = (file.filename or "").strip()
        ext = Path(raw_name).suffix.lower()
        expected_media_type = _EXTENSION_MEDIA_TYPES.get(ext)
        if expected_media_type is None:
            raise AppException(
                code="UNSUPPORTED_MEDIA_TYPE",
                message="Only .jpg, .jpeg, .png, and .webp image files are allowed.",
                status_code=415,
            )

        declared_ct = (file.content_type or "").split(";")[0].strip().lower()
        if declared_ct and declared_ct != "application/octet-stream":
            if declared_ct not in _ALLOWED_CONTENT_TYPES:
                raise AppException(
                    code="UNSUPPORTED_MEDIA_TYPE",
                    message=f"Unsupported content type '{declared_ct}'.",
                    status_code=415,
                )

        chunks: list[bytes] = []
        total_size = 0
        chunk_size = 64 * 1024
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            total_size += len(chunk)
            if total_size > MAX_UPLOAD_BYTES:
                raise AppException(
                    code="PAYLOAD_TOO_LARGE",
                    message="Uploaded file exceeds the maximum allowed size of 5 MB.",
                    status_code=413,
                )
            chunks.append(chunk)

        if total_size == 0:
            raise AppException(
                code="EMPTY_FILE",
                message="Uploaded file is empty.",
                status_code=400,
            )

        payload = b"".join(chunks)
        detected_media_type = _detect_magic_media_type(payload)
        if detected_media_type is None or detected_media_type != expected_media_type:
            raise AppException(
                code="UNSUPPORTED_MEDIA_TYPE",
                message="File contents do not match a valid JPEG, PNG, or WEBP image signature.",
                status_code=415,
            )

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        normalized_ext = ".jpg" if ext == ".jpeg" else ext
        filename = f"{uuid.uuid4().hex}{normalized_ext}"
        destination = (UPLOAD_DIR / filename).resolve()
        if destination.parent != UPLOAD_DIR.resolve():
            raise AppException(
                code="INVALID_FILENAME",
                message="Resolved upload path is outside the upload directory.",
                status_code=400,
            )

        destination.write_bytes(payload)
        return UploadedFileData(
            filename=filename,
            storageKey=f"uploads/{filename}",
            url=f"/api/v1/uploads/{filename}",
            contentType=detected_media_type,
            sizeBytes=total_size,
        )

    @staticmethod
    # Validate safe filename without path traversal and resolve existing file path
    def resolve_upload_file(filename: str) -> tuple[Path, str]:
        if (
            not filename
            or "/" in filename
            or "\\" in filename
            or ".." in filename
            or "\x00" in filename
            or not _SAFE_FILENAME_RE.match(filename)
        ):
            raise AppException(
                code="FILE_NOT_FOUND",
                message="Requested file was not found.",
                status_code=404,
            )

        base_dir = UPLOAD_DIR.resolve()
        target = (base_dir / filename).resolve()
        if target.parent != base_dir or not target.is_file():
            raise AppException(
                code="FILE_NOT_FOUND",
                message="Requested file was not found.",
                status_code=404,
            )

        ext = target.suffix.lower()
        media_type = _EXTENSION_MEDIA_TYPES.get(ext, "application/octet-stream")
        return target, media_type
