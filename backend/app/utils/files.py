import mimetypes
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.config import settings
from app.constants import UPLOAD_READ_SIZE

UPLOAD_DIR = Path(settings.upload_dir)


def save_upload(file: UploadFile) -> tuple[str, str, int]:
    """Stream an upload to disk. Returns (stored path, mime type, size in bytes)."""
    filename = Path(file.filename or "").name
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Allowed file types: {', '.join(settings.allowed_extensions)}",
        )
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    limit = settings.max_upload_mb * 1024 * 1024
    size = 0
    with dest.open("wb") as out:
        while chunk := file.file.read(UPLOAD_READ_SIZE):
            size += len(chunk)
            if size > limit:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    f"File is larger than {settings.max_upload_mb} MB",
                )
            out.write(chunk)
    if size == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty")
    mime = mimetypes.guess_type(filename)[0] or file.content_type or "application/octet-stream"
    return str(dest), mime, size


def delete_file(path: str) -> None:
    Path(path).unlink(missing_ok=True)


def file_exists(path: str) -> bool:
    return Path(path).is_file()


def upload_filename(file: UploadFile, fallback: str = "file") -> str:
    return Path(file.filename or fallback).name


def read_text(path: str) -> str:
    """Contents of a stored text document (.md, .txt)."""
    return Path(path).read_text(encoding="utf-8", errors="replace")
