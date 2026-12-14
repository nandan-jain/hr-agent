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
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

from app.config import settings
from app.utils.chunker import build_context, chunk_parsed, get_highlights, parse_document

ROLES_KEY = "metadata.roles"

SYSTEM_PROMPT = """You are a friendly HR person replying to an employee's message in a chat.
Write like you're texting a colleague: warm, natural, short (usually 2-4 sentences), in plain text.
No markdown at all: no headings, bold, bullet lists or tables.

For any question about policies, benefits, leave, conduct, IT or other workplace topics, first \
call search_policies, then answer only from the excerpts it returns; never from your own \
knowledge. You may search again with a different query if the first results don't cover it. If \
the excerpts don't contain the answer, say so casually and suggest they reach out to HR directly. \
Greetings and small talk need no search.

Every excerpt line starts with a tag like [c0.s1]. Right after each fact you use, add the tag of \
the line it comes from, e.g. "You get 18 days of earned leave a year [c1.s0]." Cite only lines \
that support what you say. The tags are removed before the employee sees your message.

Today is {today}."""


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
    return bool(settings.openrouter_api_key)


def require_llm() -> None:
    """Dependency: reject chat requests before they reach the service when no API key is set."""
    if not llm_configured():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Chat is not configured (OPENROUTER_API_KEY)"
        )


@lru_cache
def chat_model() -> ChatOpenAI:
    # OpenRouter speaks the OpenAI API, so LangChain's OpenAI client works with its base URL
    return ChatOpenAI(
        model=settings.openrouter_model,
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        max_tokens=settings.chat_max_tokens,
        streaming=True,
    )


def build_context_for(chunks: list[LCDocument], start: int = 0) -> tuple[str, dict[str, dict]]:
    """Excerpts for the model, every line tagged [c{chunk}.s{unit}], and the tag map."""
    return build_context([c.metadata for c in chunks], start)


def build_messages(question: str, history: list[tuple[str, str]]) -> list[BaseMessage]:
    today = date.today().strftime("%A, %d %B %Y")
    messages: list[BaseMessage] = [SystemMessage(SYSTEM_PROMPT.format(today=today))]
    for role, content in history:
        messages.append(HumanMessage(content) if role == "user" else AIMessage(content))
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
