import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.core.auth import get_current_active_user
from backend.db.api.models import UploadedFileModel, UserModel
from backend.db.api.sqlite import get_db

router = APIRouter(tags=["Files"])


@router.get("/{file_id}")
async def download_file(
    file_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_active_user),
):
    """Download the original uploaded file by its ID (JWT required)."""
    record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    file_path = record.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=file_path,
        filename=record.original_filename,
        media_type=record.content_type or "application/octet-stream",
    )
