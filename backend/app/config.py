from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/rag"
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    cors_origins: list[str] = ["http://localhost:3000"]

    # Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 8

    # First admin, created by the initial migration
    admin_email: str = "admin@example.com"
    admin_password: str = "admin123"

    # Document uploads
    upload_dir: str = "uploads"
    max_upload_mb: int = 20
    allowed_extensions: list[str] = [".md", ".txt"]

    # RAG - chat LLM: any OpenAI-compatible API (OpenRouter, Ollama, ...), set in .env
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    chat_max_tokens: int = 4096
    # Log every LLM request and response to this file (holds chat contents); empty = off
    llm_log_file: str = ""
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: str | None = None
    qdrant_collection: str = "hr_docs"
    chunk_max_tokens: int = 500
    chunk_min_tokens: int = 100
    retrieval_k: int = 5


settings = Settings()
