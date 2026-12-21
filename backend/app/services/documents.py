from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, UploadFile, status

from app.constants import DOCUMENTS_WRITE
from app.models import Document, Role, User
from app.orm import Q, QuerySet
from app.schemas import (
    DocumentListParams,
    DocumentRead,
    DocumentText,
    DocumentUpdate,
    DocumentUploadForm,
    DownloadFile,
    Page,
    SyncResult,
)
from app.utils import rag
from app.utils.files import (
    delete_file,
    file_exists,
    read_text,
    save_upload,
    upload_filename,
)


def _visible(user: User) -> QuerySet[Document]:
    """Active documents the user may see. Managers see all; others only their role's."""
    qs = Document.objects.filter(deleted_at__isnull=True)
    if DOCUMENTS_WRITE in user.permissions:
        return qs
    return qs.filter(roles__id=user.role_id)


def _get_doc_or_404(doc_id: UUID, user: User) -> Document:
    doc = _visible(user).filter(id=doc_id).first()
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return doc


def _resolve_roles(names: list[str]) -> list[Role]:
    roles = Role.objects.filter(name__in=names).all()
    unknown = set(names) - {r.name for r in roles}
    if unknown:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Unknown roles: {', '.join(sorted(unknown))}"
        )
    return roles


def list_documents(user: User, params: DocumentListParams) -> Page[DocumentRead]:
    qs = _visible(user).order_by("-updated_at")
    if params.q:
        qs = qs.filter(Q(title__icontains=params.q) | Q(filename__icontains=params.q))
    if params.role:
        qs = qs.filter(roles__name=params.role)
    start = (params.page - 1) * params.size
    return Page(
        items=[DocumentRead.model_validate(d) for d in qs[start : start + params.size]],
        total=qs.count(),
        page=params.page,
        size=params.size,
    )


def get_document(doc_id: UUID, user: User) -> DocumentRead:
    return DocumentRead.model_validate(_get_doc_or_404(doc_id, user))


def get_download(doc_id: UUID, user: User) -> DownloadFile:
    doc = _get_doc_or_404(doc_id, user)
    if not file_exists(doc.file_path):
        raise HTTPException(status.HTTP_410_GONE, "File is missing from storage")
    return DownloadFile(path=doc.file_path, filename=doc.filename, media_type=doc.mime_type)


def get_document_text(doc_id: UUID, user: User) -> DocumentText:
    doc = _get_doc_or_404(doc_id, user)
    if not file_exists(doc.file_path):
        raise HTTPException(status.HTTP_410_GONE, "File is missing from storage")
    return DocumentText(id=doc.id, title=doc.title, text=read_text(doc.file_path))


def create_document(user: User, file: UploadFile, form: DocumentUploadForm) -> DocumentRead:
    roles = _resolve_roles(form.roles)  # validate before writing the file
    path, mime, size = save_upload(file)
    filename = upload_filename(file)
    doc = Document.objects.create(
        title=form.title or Path(filename).stem,
        filename=filename,
        file_path=path,
        mime_type=mime,
        size_bytes=size,
        uploaded_by=user.id,
        roles=roles,
    )
    return DocumentRead.model_validate(doc)


def update_document(doc_id: UUID, user: User, body: DocumentUpdate) -> DocumentRead:
    doc = _get_doc_or_404(doc_id, user)
    if body.title is not None:
        doc.title = body.title
    if body.roles is not None:
        doc.roles = _resolve_roles(body.roles)
    return DocumentRead.model_validate(doc.save())


def replace_document_file(doc_id: UUID, user: User, file: UploadFile) -> DocumentRead:
    doc = _get_doc_or_404(doc_id, user)
    old_path = doc.file_path
    doc.file_path, doc.mime_type, doc.size_bytes = save_upload(file)
    doc.filename = upload_filename(file, doc.filename)
    doc.uploaded_by = user.id
    doc.save()
    delete_file(old_path)
    return DocumentRead.model_validate(doc)


def delete_document(doc_id: UUID, user: User) -> None:
    doc = _get_doc_or_404(doc_id, user)
    doc.deleted_at = datetime.now(UTC)
    doc.save()


def sync_documents() -> SyncResult:
    """Rebuild the vector store from all active documents."""
    docs = Document.objects.filter(deleted_at__isnull=True).all()
    chunks = rag.rebuild_index(
        [(d.id, d.title, [r.name for r in d.roles], read_text(d.file_path)) for d in docs]
    )
    return SyncResult(documents=len(docs), chunks=chunks)
