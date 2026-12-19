from __future__ import annotations

from pydantic import BaseModel


class UploadedFileData(BaseModel):
    """Metadata returned after validating and saving an uploaded file."""

    filename: str
    storageKey: str
    url: str
    contentType: str
    sizeBytes: int
