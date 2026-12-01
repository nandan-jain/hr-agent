import mimetypes
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.config import settings
from app.models import Document, User
from app.schemas import DocumentRead, DocumentUpdate, Page
from app.security import DbSession, require

router = APIRouter(prefix="/documents", tags=["documents"])
can_read = require("documents:read")
can_write = require("documents:write")

UPLOAD_DIR = Path(settings.upload_dir)
CHUNK = 1024 * 1024


def get_doc_or_404(db: DbSession, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None or doc.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return doc


def save_upload(file: UploadFile) -> tuple[str, str, int]:
    """Stream the upload to disk. Returns (stored path, mime type, size)."""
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
        while chunk := file.file.read(CHUNK):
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


@router.get("", response_model=Page[DocumentRead])
def list_documents(
    db: DbSession,
    _=can_read,
    q: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    stmt = select(Document).where(Document.deleted_at.is_(None))
    if q:
        stmt = stmt.where(Document.title.ilike(f"%{q}%") | Document.filename.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    docs = db.scalars(
        stmt.order_by(Document.updated_at.desc()).offset((page - 1) * size).limit(size)
    ).all()
    return Page(items=docs, total=total, page=page, size=size)


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
def upload_document(
    db: DbSession,
    file: UploadFile = File(...),
    title: str | None = Form(None, max_length=255),
    user: User = can_write,
):
    path, mime, size = save_upload(file)
    filename = Path(file.filename or "file").name
    doc = Document(
        title=(title or "").strip() or Path(filename).stem,
        filename=filename,
        file_path=path,
        mime_type=mime,
        size_bytes=size,
        uploaded_by=user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/{doc_id}", response_model=DocumentRead)
def get_document(doc_id: int, db: DbSession, _=can_read):
    return get_doc_or_404(db, doc_id)


@router.get("/{doc_id}/download")
def download_document(doc_id: int, db: DbSession, _=can_read):
    doc = get_doc_or_404(db, doc_id)
    if not Path(doc.file_path).is_file():
        raise HTTPException(status.HTTP_410_GONE, "File is missing from storage")
    return FileResponse(doc.file_path, media_type=doc.mime_type, filename=doc.filename)


@router.patch("/{doc_id}", response_model=DocumentRead)
def update_document(doc_id: int, body: DocumentUpdate, db: DbSession, _=can_write):
    doc = get_doc_or_404(db, doc_id)
    doc.title = body.title.strip()
    db.commit()
    db.refresh(doc)
    return doc


@router.put("/{doc_id}", response_model=DocumentRead)
def replace_document(
    doc_id: int,
    db: DbSession,
    file: UploadFile = File(...),
    user: User = can_write,
):
    doc = get_doc_or_404(db, doc_id)
    old_path = Path(doc.file_path)
    doc.file_path, doc.mime_type, doc.size_bytes = save_upload(file)
    doc.filename = Path(file.filename or doc.filename).name
    doc.uploaded_by = user.id
    db.commit()
    old_path.unlink(missing_ok=True)
    db.refresh(doc)
    return doc


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int, db: DbSession, _=can_write):
    doc = get_doc_or_404(db, doc_id)
    doc.deleted_at = datetime.now(UTC)
    db.commit()
