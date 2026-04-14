import os
import shutil

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.auth import get_current_admin_user
from backend.db.api.models import UserModel, UploadedFileModel
from backend.db.api.sqlite import get_db

router = APIRouter(prefix="/admin", tags=["admin"])

# Create uploads directory if it doesn't exist
UPLOAD_DIR = os.path.abspath("uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
        file: UploadFile = File(...),
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db)
):
    """
    Upload a file (admin only).
    Saves files to the local 'uploads' directory and stores metadata in database.
    """
    # Validate file size (max 100MB)
    max_size = 100 * 1024 * 1024  # 100MB
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning

    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum size is 100MB."
        )

    # Create safe filename (cross-platform)
    safe_filename = os.path.basename(file.filename.replace(" ", "_"))
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    # Check if file already exists
    counter = 1
    filename, file_ext = os.path.splitext(safe_filename)
    while os.path.exists(file_path):
        safe_filename = f"{filename}_{counter}{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)
        counter += 1

    # Save the file
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
    finally:
        file.file.close()

    # Save metadata to database
    file_record = UploadedFileModel(
        filename=safe_filename,
        original_filename=file.filename,
        file_path=str(file_path),
        size_bytes=file_size,
        content_type=file.content_type,
        uploaded_by=current_user.id
    )
    db.add(file_record)
    db.commit()
    db.refresh(file_record)

    return {
        "message": "File uploaded successfully",
        "file_id": file_record.id,
        "filename": safe_filename,
        "original_filename": file.filename,
        "size_bytes": file_size,
        "path": str(file_path),
        "uploaded_by": current_user.email,
        "uploaded_at": file_record.uploaded_at.isoformat()
    }
