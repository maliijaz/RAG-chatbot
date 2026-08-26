from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "mistral:7b-instruct"

    chroma_persist_dir: str = "data/vectorstore"
    chroma_collection_name: str = "sift_documents"

    chunk_size: int = 512
    chunk_overlap: int = 100

    vector_top_k: int = 20
    bm25_top_k: int = 20
    rrf_k: int = 60
    rerank_top_n: int = 5

    query_cache_ttl: int = 300
    query_cache_max_size: int = 256

    min_rerank_score: float = -5.0

    max_history_messages: int = 10
    conversations_db_path: str = "data/conversations.db"

    host: str = "0.0.0.0"
    port: int = 8000

    @property
    def chroma_persist_path(self) -> Path:
        return Path(self.chroma_persist_dir)


settings = Settings()
