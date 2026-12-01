from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse

from app.models import User
from app.schemas import ChatDetail, ChatRead, ChatRequest
from app.security import can_read_documents
from app.services import chat as chat_service
from app.utils.rag import require_llm

router = APIRouter(prefix="/chats", tags=["chats"])


@router.get("", response_model=list[ChatRead])
def list_chats(user: User = can_read_documents):
    return chat_service.list_chats(user)


@router.post("", response_model=ChatRead, status_code=status.HTTP_201_CREATED)
def create_chat(user: User = can_read_documents):
    return chat_service.create_chat(user)


@router.get("/{chat_id}", response_model=ChatDetail)
def get_chat(chat_id: UUID, user: User = can_read_documents):
    return chat_service.get_chat(chat_id, user)


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(chat_id: UUID, user: User = can_read_documents):
    chat_service.delete_chat(chat_id, user)


@router.post(
    "/{chat_id}/stream",
    response_class=StreamingResponse,
    dependencies=[Depends(require_llm)],
)
def stream_reply(chat_id: UUID, body: ChatRequest, user: User = can_read_documents):
    """Send a message; the answer streams back as Server-Sent Events (`token`, `error`)."""
    return StreamingResponse(
        chat_service.stream_reply(chat_id, user, body), media_type="text/event-stream"
    )
