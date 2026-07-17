"""
main.py — FastAPI application entry point for Triple-A RF Test Script Generator.

Configures all services on startup (LLM, RAG, MongoDB) and includes
all API routers.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from routes import (
    admin_router, auth_router, chat_router, knowledge_router,
    codebeamer_router, generator_router, jenkins_router,
)
from services.db_service import get_db_service
from services.knowledge_service import get_knowledge_service
from services.llm_service import get_llm_service
from services.rag_service import configure_rag

# ── Logging Setup ──────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown) ──────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.

    On startup:
    1. Load settings
    2. Configure LLM (ChatOllama)
    3. Configure RAG (ChromaDB + Ollama embeddings)
    4. Connect to MongoDB
    5. Auto-seed knowledge base (if AUTO_SEED_KB=true and not already seeded)

    On shutdown:
    - Log graceful shutdown.
    """
    settings = get_settings()
    from services.runtime_config_service import get_runtime_config_service
    get_runtime_config_service().apply_saved()
    logger.info("=" * 60)
    logger.info("  Triple-A RF Generator — Starting Up")
    logger.info("=" * 60)

    # ── Step 1: Configure LLM ──────────────────────────────────────────────────
    try:
        llm_service = get_llm_service()
        if settings.llm_provider == "exacode":
            llm_service.configure(
                provider=settings.llm_provider,
                base_url=settings.exacode_base_url,
                model=settings.exacode_model,
                api_key=settings.exacode_api_key,
            )
            logger.info("✅ LLM configured: %s @ %s (Exacode)", settings.exacode_model, settings.exacode_base_url)
        else:
            llm_service.configure(
                provider=settings.llm_provider,
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
            )
            logger.info("✅ LLM configured: %s @ %s (Ollama)", settings.ollama_model, settings.ollama_base_url)
    except Exception as exc:
        logger.error("❌ LLM configuration failed: %s", exc)


    # ── Step 2: Configure RAG ──────────────────────────────────────────────────
    try:
        configure_rag(
            persist_dir=settings.rag_persist_dir,
            ollama_base_url=settings.ollama_base_url,
            embedding_model=settings.ollama_embedding_model,
        )
        logger.info(
            "✅ RAG configured: persist_dir=%s model=%s",
            settings.rag_persist_dir,
            settings.ollama_embedding_model,
        )
    except Exception as exc:
        logger.error("❌ RAG configuration failed: %s", exc)

    # ── Step 3: Configure MongoDB ──────────────────────────────────────────────
    try:
        db_service = get_db_service()
        connected = db_service.configure(
            mongo_uri=settings.mongo_uri,
            db_name=settings.mongo_db,
        )
        if connected:
            logger.info("✅ MongoDB connected: %s / %s", settings.mongo_uri, settings.mongo_db)
        else:
            logger.warning("⚠️  MongoDB unavailable — running without persistence")
    except Exception as exc:
        logger.error("❌ MongoDB configuration error: %s", exc)

    # ── Step 4: Auto-seed knowledge base (background) ──────────────────────────
    if settings.auto_seed_kb:
        try:
            ks = get_knowledge_service()
            if not ks.is_seeded():
                import asyncio
                import concurrent.futures

                def _seed_bg():
                    try:
                        logger.info(
                            "📚 [BG] Seeding knowledge base from %s …",
                            settings.knowledge_base_dir,
                        )
                        stats = ks.seed_from_directory(
                            directory=settings.knowledge_base_dir,
                            chunk_size=settings.rag_chunk_size,
                            chunk_overlap=settings.rag_chunk_overlap,
                        )
                        logger.info(
                            "✅ [BG] KB seeded: files=%d chunks=%d errors=%d",
                            stats.get("files_processed", 0),
                            stats.get("chunks_added", 0),
                            stats.get("errors", 0),
                        )
                    except Exception as bg_exc:
                        logger.error("❌ [BG] Knowledge base seeding failed: %s", bg_exc)

                loop = asyncio.get_event_loop()
                loop.run_in_executor(concurrent.futures.ThreadPoolExecutor(max_workers=1), _seed_bg)
                logger.info("📚 KB seeding started in background — server ready immediately")
            else:
                rag_stats = ks.get_stats()
                logger.info(
                    "✅ Knowledge base already seeded (%d documents)",
                    rag_stats.get("total_documents", 0),
                )
        except Exception as exc:
            logger.error("❌ Knowledge base seeding failed: %s", exc)

    # ── Step 5: Migrate legacy uploads to kb topic folders ──────────────────
    try:
        from services.knowledge_service import migrate_uploads_to_kb_folders
        migrate_uploads_to_kb_folders()
    except Exception as exc:
        logger.error("❌ Legacy uploads migration failed: %s", exc)

    # ── Step 6: Warm-up Reranker model in background (Phase 2) ──────────────
    try:
        import asyncio
        import concurrent.futures

        if not settings.reranker_enabled:
            logger.info("Reranker disabled by configuration")
            raise RuntimeError("__reranker_disabled__")

        def _warmup_reranker():
            try:
                from services.reranker_service import get_reranker
                from config import get_settings as _gs
                s = _gs()
                reranker = get_reranker()
                reranker.configure(model_name=s.reranker_model)
                reranker._load_model()   # trigger download + load
            except Exception as wu_exc:
                logger.warning("⚠️  Reranker warm-up failed (non-fatal): %s", wu_exc)

        loop2 = asyncio.get_event_loop()
        loop2.run_in_executor(concurrent.futures.ThreadPoolExecutor(max_workers=1), _warmup_reranker)
        logger.info("🔁 Reranker warm-up started in background")
    except Exception as exc:
        if str(exc) != "__reranker_disabled__":
            logger.warning("⚠️  Reranker init skipped: %s", exc)

    logger.info("=" * 60)
    logger.info("  Triple-A RF Generator — Ready")
    logger.info("=" * 60)

    yield

    # ── Shutdown ───────────────────────────────────────────────────────────────
    logger.info("Triple-A RF Generator — Shutting down gracefully")


# ── FastAPI Application ────────────────────────────────────────────────────────

app = FastAPI(
    title="Triple-A RF Test Script Generator",
    description=(
        "AI-powered Robot Framework test script generator with Codebeamer integration, "
        "Jenkins CI triggering, RAG-enhanced keyword discovery (Hybrid Search + Re-ranking), "
        "and 2-phase LLM generation. Powered by Ollama + Qdrant + MongoDB."
    ),
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ── CORS ───────────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    started_at = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - started_at) * 1000
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


# ── Routers ────────────────────────────────────────────────────────────────────

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(knowledge_router)
app.include_router(codebeamer_router)
app.include_router(generator_router)
app.include_router(jenkins_router)


# ── Health Check ───────────────────────────────────────────────────────────────


@app.get("/health", tags=["System"], summary="Health check")
async def health_check() -> Dict[str, Any]:
    """
    Return the current health status of all services.

    Checks:
    - LLM service configuration
    - RAG service configuration
    - MongoDB connectivity
    - Knowledge base document count
    """
    settings = get_settings()

    llm_service = get_llm_service()
    from services.rag_service import get_rag_service
    rag_service = get_rag_service()
    db_service = get_db_service()
    ks = get_knowledge_service()

    rag_stats: Dict[str, Any] = {}
    try:
        rag_stats = ks.get_stats()
    except Exception:
        pass

    return {
        "status": "ok",
        "services": {
            "llm": {
                "configured": llm_service.is_configured(),
                "model": settings.ollama_model,
                "base_url": settings.ollama_base_url,
            },
            "rag": {
                "configured": rag_service.is_configured(),
                "persist_dir": settings.rag_persist_dir,
                "embedding_model": settings.ollama_embedding_model,
                "total_documents": rag_stats.get("total_documents", 0),
                "per_topic": rag_stats.get("per_topic", {}),
            },
            "mongodb": {
                "connected": db_service.is_configured(),
                "uri": settings.mongo_uri,
                "database": settings.mongo_db,
            },
        },
        "settings": {
            "auto_seed_kb": settings.auto_seed_kb,
            "rag_top_k": settings.rag_top_k,
            "chunk_size": settings.rag_chunk_size,
        },
    }


@app.get("/", tags=["System"], summary="Root endpoint")
async def root() -> Dict[str, str]:
    """Return a welcome message with API documentation links."""
    return {
        "message": "Triple-A RF Test Script Generator API 🤖",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
    }


# ── Entry Point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info",
    )
