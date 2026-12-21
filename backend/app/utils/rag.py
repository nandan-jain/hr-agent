"""LangChain + Qdrant helpers: chunking, embeddings, vector store and LLM."""

import json
import re
from datetime import date
from functools import lru_cache
from uuid import UUID

from fastapi import HTTPException, status
from fastembed import TextEmbedding
from langchain_core.documents import Document as LCDocument
from langchain_core.embeddings import Embeddings
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_openai import ChatOpenAI
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

from app.config import settings
from app.constants import ROLES_KEY, SYSTEM_PROMPT
from app.utils.chunker import build_context, chunk_parsed, get_highlights, parse_document
from app.utils.llm_log import LLMLogger


# --- Embeddings ---
class FastEmbedEmbeddings(Embeddings):
    """Local ONNX embeddings (no API key needed); the model downloads on first use."""

    def __init__(self, model_name: str, cache_dir: str | None = None):
        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._model.query_embed(text))).tolist()


@lru_cache
def embeddings() -> FastEmbedEmbeddings:
    return FastEmbedEmbeddings(settings.embedding_model, settings.embedding_cache_dir)


# --- Vector store ---
@lru_cache
def _client() -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url, check_compatibility=False)


def _vector_store() -> QdrantVectorStore:
    return QdrantVectorStore(
        client=_client(), collection_name=settings.qdrant_collection, embedding=embeddings()
    )


def rebuild_index(docs: list[tuple[UUID, str, list[str], str]]) -> int:
    """Replace the collection with chunks of the given (id, title, roles, text) docs.

    Chunks come from the structure-aware chunker; the embedded text starts with the section
    breadcrumb, and the metadata keeps the citation units with their offsets in the document
    text, plus the document id, title and role names. Returns the chunk count.
    """
    client, name = _client(), settings.qdrant_collection
    if client.collection_exists(name):
        client.delete_collection(name)
    size = len(embeddings().embed_query("dimension probe"))
    client.create_collection(
        name, vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE)
    )
    client.create_payload_index(name, ROLES_KEY, models.PayloadSchemaType.KEYWORD)
    chunks = []
    for doc_id, title, roles, text in docs:
        parsed = parse_document(text)
        for c in chunk_parsed(
            parsed,
            str(doc_id),
            title=parsed.title or title,
            max_tokens=settings.chunk_max_tokens,
            min_tokens=settings.chunk_min_tokens,
        ):
            meta = {
                "doc_id": c["doc_id"],
                "chunk_id": c["chunk_id"],
                "title": title,
                "roles": roles,
                "breadcrumb": c["breadcrumb"],
                "units": c["units"],
            }
            chunks.append(LCDocument(page_content=c["embed_text"], metadata=meta))
    if chunks:
        _vector_store().add_documents(chunks)
    return len(chunks)


async def retrieve(question: str, role: str) -> list[LCDocument]:
    """Top chunks for a question, only from documents shared with `role`."""
    if not _client().collection_exists(settings.qdrant_collection):
        return []
    role_filter = models.Filter(
        must=[models.FieldCondition(key=ROLES_KEY, match=models.MatchValue(value=role))]
    )
    return await _vector_store().asimilarity_search(
        question, k=settings.retrieval_k, filter=role_filter
    )


# --- LLM ---
def llm_configured() -> bool:
    return bool(settings.llm_base_url and settings.llm_model and settings.llm_api_key)


def require_llm() -> None:
    """Dependency: reject chat requests before they reach the service when no LLM is set."""
    if not llm_configured():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Chat is not configured (LLM_BASE_URL, LLM_MODEL, LLM_API_KEY)",
        )


@lru_cache
def chat_model() -> ChatOpenAI:
    # OpenRouter and Ollama both speak the OpenAI API, so one client works with either
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        max_tokens=settings.chat_max_tokens,
        streaming=True,
        callbacks=[LLMLogger()] if settings.llm_log_file else None,
    )


def build_context_for(chunks: list[LCDocument], start: int = 0) -> tuple[str, dict[str, dict]]:
    """Excerpts for the model, every line tagged [c{chunk}.s{unit}], and the tag map."""
    return build_context([c.metadata for c in chunks], start)


def build_messages(
    question: str, history: list[tuple[str, str, list | None]]
) -> list[BaseMessage]:
    """System prompt, earlier turns, then the question.

    An earlier answer that used tools is replayed as the model first saw it: the tool calls,
    their outputs, then the answer, so later turns know what was looked up and with what.
    """
    today = date.today().strftime("%A, %d %B %Y")
    messages: list[BaseMessage] = [SystemMessage(SYSTEM_PROMPT.format(today=today))]
    for role, content, tool_calls in history:
        if role == "user":
            messages.append(HumanMessage(content))
            continue
        if tool_calls:
            messages.append(
                AIMessage(
                    "",
                    tool_calls=[
                        {"id": c["id"], "name": c["name"], "args": c["args"]} for c in tool_calls
                    ],
                )
            )
            messages += [
                ToolMessage(c["output"], tool_call_id=c["id"], name=c["name"]) for c in tool_calls
            ]
        messages.append(AIMessage(content))
    messages.append(HumanMessage(question))
    return messages


def sources(answer: str, id_map: dict[str, dict], chunks: list[LCDocument]) -> list[dict]:
    """Documents cited in the answer, each with the cited passages, in citation order."""
    titles = {c.metadata["doc_id"]: c.metadata["title"] for c in chunks}
    by_doc: dict[str, dict] = {}
    for h in get_highlights(answer, id_map):
        doc = by_doc.setdefault(
            h["doc_id"], {"document_id": h["doc_id"], "title": titles[h["doc_id"]], "passages": []}
        )
        doc["passages"].append({"start": h["char_start"], "text": h["text"]})
    return list(by_doc.values())


_TAG = re.compile(r"[ \t]*\[c\d+\.s\d+(?:\s*[,;]\s*c\d+\.s\d+)*\]")
_PARTIAL_TAG = re.compile(r"\[[cs\d.,; ]{0,40}$")


class CitationStripper:
    """Removes [c0.s1] tags from streamed text, holding back a tag that may still be arriving."""

    def __init__(self) -> None:
        self.buffer = ""

    def feed(self, text: str) -> str:
        self.buffer = _TAG.sub("", self.buffer + text)
        m = _PARTIAL_TAG.search(self.buffer)
        cut = len(self.buffer) if m is None else len(self.buffer[: m.start()].rstrip(" \t"))
        out, self.buffer = self.buffer[:cut], self.buffer[cut:]
        return out

    def flush(self) -> str:
        out, self.buffer = _TAG.sub("", self.buffer), ""
        return out


def sse(event: str, data: object) -> str:
    """One Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
