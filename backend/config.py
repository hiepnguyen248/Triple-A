"""
config.py — Application settings using Pydantic BaseSettings.

Loads values from .env file and environment variables.
Use get_settings() to get the singleton instance.
"""

import os
import secrets
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central configuration for Triple-A RF Test Script Generator backend.
    All values can be overridden via environment variables or .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── LLM Configuration ─────────────────────────────────────────────────────
    llm_provider: str = "ollama"  # "ollama" or "exacode"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:4b"
    ollama_embedding_model: str = "nomic-embed-text"

    # LGE EXACODE Settings
    exacode_api_key: str = ""
    exacode_base_url: str = "http://exacode-chat.lge.com/v1"
    exacode_model: str = "Chat-EXACODE-A"

    # Exa Code (Context API)
    exa_code_base_url: str = "https://api.exa.ai"
    exa_api_key: str = ""


    # ── MongoDB ───────────────────────────────────────────────────────────────
    mongo_uri: str = "mongodb://localhost:27017/"
    mongo_db: str = "rf_test_generator"

    # ── RAG / Qdrant (Hybrid Search) ──────────────────────────────────────────
    rag_persist_dir: str = "../rag_data"    # Outside backend/ so watchfiles won't trigger reloads
    qdrant_collection: str = "triple_a_kb"
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 150
    rag_top_k: int = 6
    # Hybrid search weights (dense + BM25 via RRF)
    rag_dense_weight: float = 0.7           # dense vector weight in RRF
    rag_bm25_weight: float = 0.3            # BM25 keyword weight in RRF
    # Phase 2 — Re-ranking (BGE Cross-encoder)
    reranker_enabled: bool = True
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    reranker_top_n: int = 5                 # final results after reranking

    # ── Application ───────────────────────────────────────────────────────────
    debug: bool = False
    auto_seed_kb: bool = False
    cors_origins: str = "http://localhost:3001,http://127.0.0.1:3001,http://localhost:5173,http://127.0.0.1:5173"

    # Knowledge base directory (relative to project root)
    knowledge_base_dir: str = "./data/knowledge_base"

    # ── JWT Auth ──────────────────────────────────────────────────────────────
    jwt_secret_key: str = Field(default_factory=lambda: os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32))
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 1440
    super_admin_username: str = "hiep2.nguyen"

    # ── Robot Framework / Scripts ─────────────────────────────────────────────
    robot_scripts_dir: str = "./data/robot_scripts"

    # ── Jenkins ───────────────────────────────────────────────────────────────
    jenkins_base_url: str = ""
    jenkins_username: str = ""
    jenkins_api_token: str = ""

    # ── Codebeamer ────────────────────────────────────────────────────────────
    codebeamer_base_url: str = ""
    codebeamer_username: str = ""
    codebeamer_password: str = ""



@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return the cached singleton Settings instance.

    Usage:
        from config import get_settings
        settings = get_settings()
    """
    return Settings()
