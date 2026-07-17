"""
services/reranker_service.py — BGE Cross-encoder Re-ranking (Phase 2).

Uses BAAI/bge-reranker-v2-m3 (multilingual, local, free) to rerank
RAG retrieval results for significantly improved answer quality.

Architecture:
    Hybrid Search (top-20) → Cross-encoder Reranker → top-5 final results

The model is lazy-loaded on first use and cached for subsequent calls.
Model size: ~1.1 GB — downloaded from HuggingFace on first use.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class RerankerService:
    """
    Singleton cross-encoder reranker using BGE-Reranker-v2-m3.

    Lazy-loads the model on first use so server startup is not blocked.
    Falls back gracefully if sentence-transformers is unavailable.
    """

    _instance: "RerankerService | None" = None

    def __new__(cls) -> "RerankerService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._model = None
            cls._instance._model_name: str = "BAAI/bge-reranker-v2-m3"
            cls._instance._available: Optional[bool] = None  # None = not yet checked
        return cls._instance

    # ── Configuration ──────────────────────────────────────────────────────────

    def configure(self, model_name: str) -> None:
        """Set model name (must be called before first rerank if changing default)."""
        self._model_name = model_name
        self._model = None          # Reset so next use reloads
        self._available = None

    # ── Core ───────────────────────────────────────────────────────────────────

    def _load_model(self) -> bool:
        """
        Lazy-load the CrossEncoder model.

        Returns True if model loaded successfully, False otherwise.
        """
        if self._available is True:
            return True
        if self._available is False:
            return False

        try:
            from sentence_transformers import CrossEncoder  # type: ignore
            logger.info("Loading reranker model: %s (first use — may take a moment)", self._model_name)
            self._model = CrossEncoder(
                self._model_name,
                max_length=512,
                # Run on CPU explicitly — no GPU required
            )
            self._available = True
            logger.info("✅ Reranker model loaded: %s", self._model_name)
            return True
        except ImportError:
            logger.warning(
                "sentence-transformers not installed — reranking disabled. "
                "Run: pip install sentence-transformers"
            )
            self._available = False
            return False
        except Exception as exc:
            logger.warning("Reranker model load failed (%s) — falling back to RRF order", exc)
            self._available = False
            return False

    def rerank(
        self,
        query: str,
        hits: List[Dict[str, Any]],
        top_n: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Rerank a list of RAG hit dicts using cross-encoder scores.

        Each hit must have a 'document' key with the text to score.
        Adds a 'rerank_score' key to each returned hit.

        Args:
            query:  The original user query.
            hits:   List of RAG hits from hybrid search (top-20 candidates).
            top_n:  Number of results to return after reranking.

        Returns:
            Top-N hits sorted by cross-encoder score (best first).
            Falls back to original order if reranker unavailable.
        """
        if not hits:
            return hits

        if not self._load_model():
            # Graceful fallback: return original order truncated to top_n
            logger.debug("Reranker unavailable — returning RRF order (top %d)", top_n)
            for hit in hits:
                hit["rerank_score"] = None
            return hits[:top_n]

        try:
            texts = [hit.get("document", "") for hit in hits]
            pairs: List[Tuple[str, str]] = [(query, t) for t in texts]

            scores: List[float] = self._model.predict(pairs, show_progress_bar=False).tolist()  # type: ignore

            # Attach scores and sort
            for hit, score in zip(hits, scores):
                hit["rerank_score"] = round(float(score), 4)

            reranked = sorted(hits, key=lambda h: h["rerank_score"], reverse=True)
            logger.debug(
                "Reranked %d→%d results for query: %.60s…",
                len(hits),
                top_n,
                query,
            )
            return reranked[:top_n]

        except Exception as exc:
            logger.warning("Reranking failed (%s) — returning RRF order", exc)
            for hit in hits:
                hit.setdefault("rerank_score", None)
            return hits[:top_n]

    def is_available(self) -> bool:
        """Return True if reranker is loaded and ready."""
        return self._available is True

    def is_loaded(self) -> bool:
        """Return True if model has been loaded (True/False determined)."""
        return self._available is not None


# ── Module-level singleton ─────────────────────────────────────────────────────

_reranker: RerankerService | None = None


def get_reranker() -> RerankerService:
    """Return the global RerankerService singleton."""
    global _reranker
    if _reranker is None:
        _reranker = RerankerService()
    return _reranker
