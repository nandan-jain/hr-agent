from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.schemas import ChatRequest
from app.security import require
from app.services import chat as chat_service
from app.utils.rag import require_llm

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post(
    "/stream",
    response_class=StreamingResponse,
    dependencies=[Depends(require_llm), require("documents:read")],
)
def stream_chat(body: ChatRequest):
    """Ask a policy question; the answer streams back as Server-Sent Events (`token`, `error`)."""
    return StreamingResponse(chat_service.stream_answer(body), media_type="text/event-stream")
