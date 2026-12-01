from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.models import User
from app.schemas import (
    DocumentListParams,
    DocumentRead,
    DocumentText,
    DocumentUpdate,
    DocumentUploadForm,
    Page,
    SyncResult,
)
from app.security import can_read_documents, can_write_documents
from app.services import documents as document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=Page[DocumentRead])
def list_documents(
    params: Annotated[DocumentListParams, Query()], user: User = can_read_documents
):
    return document_service.list_documents(user, params)


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
def upload_document(
    form: Annotated[DocumentUploadForm, Form()],
    file: UploadFile = File(...),
    user: User = can_write_documents,
):
    return document_service.create_document(user, file, form)


@router.post("/sync", response_model=SyncResult)
def sync_documents(_: User = can_write_documents):
    """Index all active documents into the vector store used by chat."""
    return document_service.sync_documents()


@router.get("/{doc_id}", response_model=DocumentRead)
def get_document(doc_id: UUID, user: User = can_read_documents):
    return document_service.get_document(doc_id, user)


@router.get("/{doc_id}/text", response_model=DocumentText)
def get_document_text(doc_id: UUID, user: User = can_read_documents):
    return document_service.get_document_text(doc_id, user)


@router.get("/{doc_id}/download")
def download_document(doc_id: UUID, user: User = can_read_documents):
    f = document_service.get_download(doc_id, user)
    return FileResponse(f.path, media_type=f.media_type, filename=f.filename)


@router.patch("/{doc_id}", response_model=DocumentRead)
def update_document(doc_id: UUID, body: DocumentUpdate, user: User = can_write_documents):
    return document_service.update_document(doc_id, user, body)


@router.put("/{doc_id}", response_model=DocumentRead)
def replace_document(
    doc_id: UUID, file: UploadFile = File(...), user: User = can_write_documents
):
    return document_service.replace_document_file(doc_id, user, file)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: UUID, user: User = can_write_documents):
    document_service.delete_document(doc_id, user)
