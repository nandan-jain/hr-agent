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
    allowed_extensions: list[str] = [".md", ".txt", ".pdf", ".docx"]

    # RAG - chat LLM via OpenRouter
    openrouter_api_key: str = ""
    openrouter_model: str = "openrouter/free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    chat_max_tokens: int = 4096
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: str | None = None
    qdrant_collection: str = "hr_docs"
    chunk_size: int = 1000
    chunk_overlap: int = 150
    retrieval_k: int = 5


settings = Settings()
