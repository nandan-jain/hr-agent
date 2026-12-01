"""LangChain + Qdrant helpers: loading files, chunking, embeddings, vector store and LLM."""

import json
from functools import lru_cache
from pathlib import Path

import docx2txt
from fastapi import HTTPException, status
from fastembed import TextEmbedding
from langchain_core.documents import Document as LCDocument
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_qdrant import QdrantVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from qdrant_client import QdrantClient, models

from app.config import settings

ROLES_KEY = "metadata.roles"

SYSTEM_PROMPT = """You are a friendly HR person replying to an employee's message in a chat.
Write like you're texting a colleague: warm, natural, short (usually 2-4 sentences), in plain text.
No markdown at all: no headings, bold, bullet lists, tables or file/policy names in brackets.
Answer only from the policy excerpts below. If they don't contain the answer, say so casually and \
suggest they reach out to HR directly.

Policy excerpts:
{context}"""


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


# --- Loading ---
def load_text(path: str) -> str:
    """Plain text of a stored document (.md, .txt, .pdf, .docx)."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        return "\n\n".join(page.extract_text() or "" for page in PdfReader(p).pages)
    if ext == ".docx":
        return docx2txt.process(str(p))
    return p.read_text(encoding="utf-8", errors="replace")


# --- Vector store ---
@lru_cache
def _client() -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url, check_compatibility=False)


def _vector_store() -> QdrantVectorStore:
    return QdrantVectorStore(
        client=_client(), collection_name=settings.qdrant_collection, embedding=embeddings()
    )


def rebuild_index(docs: list[tuple[str, list[str], str]]) -> int:
    """Replace the collection with chunks of the given (title, roles, text) docs.

    Each chunk stores the document's role names in `metadata.roles`. Returns chunk count.
    """
    client, name = _client(), settings.qdrant_collection
    if client.collection_exists(name):
        client.delete_collection(name)
    size = len(embeddings().embed_query("dimension probe"))
    client.create_collection(
        name, vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE)
    )
    client.create_payload_index(name, ROLES_KEY, models.PayloadSchemaType.KEYWORD)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
    )
    chunks = [
        LCDocument(page_content=c, metadata={"title": title, "roles": roles})
        for title, roles, text in docs
        for c in splitter.split_text(text)
    ]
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


def build_messages(
    question: str, history: list[tuple[str, str]], chunks: list[LCDocument]
) -> list[BaseMessage]:
    context = "\n\n---\n\n".join(
        f"[{c.metadata.get('title')}]\n{c.page_content}" for c in chunks
    )
    messages: list[BaseMessage] = [SystemMessage(SYSTEM_PROMPT.format(context=context))]
    for role, content in history:
        messages.append(HumanMessage(content) if role == "user" else AIMessage(content))
    messages.append(HumanMessage(question))
    return messages


def sse(event: str, data: object) -> str:
    """One Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
