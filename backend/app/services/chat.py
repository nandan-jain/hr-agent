import logging
from collections.abc import AsyncIterator

from app.schemas import ChatRequest
from app.utils import rag

log = logging.getLogger(__name__)


async def stream_answer(body: ChatRequest) -> AsyncIterator[str]:
    """Answer as Server-Sent Events: `token` events, or an `error` event on failure."""
    try:
        chunks = await rag.retrieve(body.message)
        async for chunk in rag.chat_model().astream(rag.build_messages(body.message, chunks)):
            if chunk.text:
                yield rag.sse("token", {"text": chunk.text})
    except Exception:
        log.exception("Chat stream failed")
        yield rag.sse("error", {"detail": "Something went wrong while answering"})
