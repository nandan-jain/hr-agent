import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status

from app.constants import CHAT_TITLE_LENGTH, HISTORY_LIMIT, NEW_CHAT_TITLE
from app.models import Chat, ChatMessage, User
from app.orm import session_scope
from app.schemas import ChatDetail, ChatMessageRead, ChatRead, ChatRequest
from app.tools import ToolContext
from app.utils import agent, rag

log = logging.getLogger(__name__)



def _get_chat_or_404(chat_id: UUID, user: User) -> Chat:
    chat = Chat.objects.filter(id=chat_id, user_id=user.id).first()
    if chat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat not found")
    return chat


def list_chats(user: User) -> list[ChatRead]:
    chats = Chat.objects.filter(user_id=user.id).order_by("-updated_at")
    return [ChatRead.model_validate(c) for c in chats]


def create_chat(user: User) -> ChatRead:
    return ChatRead.model_validate(Chat.objects.create(user_id=user.id, title=NEW_CHAT_TITLE))


def get_chat(chat_id: UUID, user: User) -> ChatDetail:
    chat = _get_chat_or_404(chat_id, user)
    messages = ChatMessage.objects.filter(chat_id=chat.id).order_by("created_at", "id")
    return ChatDetail(
        **ChatRead.model_validate(chat).model_dump(),
        messages=[ChatMessageRead.model_validate(m) for m in messages],
    )


def delete_chat(chat_id: UUID, user: User) -> None:
    _get_chat_or_404(chat_id, user).delete()  # messages go with it (ON DELETE CASCADE)


def stream_reply(chat_id: UUID, user: User, body: ChatRequest) -> AsyncIterator[str]:
    """Save the user's message, then return the streamed answer (saved when it finishes).

    The checks and the save happen here, before streaming starts, so a wrong chat id
    returns a normal 404 instead of an error inside the stream.
    """
    chat = _get_chat_or_404(chat_id, user)
    recent = ChatMessage.objects.filter(chat_id=chat.id).order_by("-created_at", "-id")
    history = [(m.role, m.content, m.tool_calls) for m in reversed(recent[0:HISTORY_LIMIT].all())]

    ChatMessage.objects.create(chat_id=chat.id, role="user", content=body.message)
    if chat.title == NEW_CHAT_TITLE:
        chat.title = body.message[:CHAT_TITLE_LENGTH]
    chat.updated_at = datetime.now(UTC)
    chat.save()
    return _answer(chat.id, user, history, body.message)


async def _answer(
    chat_id: UUID, user: User, history: list[tuple[str, str, list | None]], question: str
) -> AsyncIterator[str]:
    """Server-Sent Events: `token` events, then one `sources` event; or an `error` event.

    The agent may call tools (e.g. search the policies) before it answers. It cites excerpt
    lines with [c0.s1] tags; they are stripped from the streamed text and turned into the
    `sources` (the cited passages) once the answer is complete.
    """
    reply, raw, sources, tool_calls = "", "", None, []
    try:
        ctx = ToolContext(user=user)
        stripper = rag.CitationStripper()
        stream = agent.chat_agent().astream(
            {"messages": rag.build_messages(question, history)},
            # LangChain hands this same object to every tool as `runtime.context`
            context=ctx,
            config={"metadata": {"chat_id": str(chat_id)}},  # shown in the LLM log
            stream_mode=["messages", "updates"],  # "updates" carry the tool calls and outputs
        )
        async for mode, data in stream:
            if mode == "updates":
                agent.collect_tool_calls(data, tool_calls)
                continue
            chunk, meta = data
            if meta["langgraph_node"] != "model" or not chunk.text:
                continue  # only the model's own text goes to the user
            raw += chunk.text
            if text := stripper.feed(chunk.text):
                reply += text
                yield rag.sse("token", {"text": text})
        if text := stripper.flush():
            reply += text
            yield rag.sse("token", {"text": text})
        sources = rag.sources(raw, ctx.id_map, ctx.chunks)
        yield rag.sse("sources", sources)
    except Exception:
        log.exception("Chat stream failed")
        yield rag.sse("error", {"detail": "Something went wrong while answering"})
    finally:
        if reply:  # also keeps a partial answer if the client disconnects
            with session_scope():  # the request's DB session is closed by now
                ChatMessage.objects.create(
                    chat_id=chat_id,
                    role="assistant",
                    content=reply,
                    sources=sources,
                    tool_calls=tool_calls or None,
                )
