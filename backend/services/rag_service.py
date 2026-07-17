"""
services/rag_service.py — RAG service using Qdrant + Hybrid Search (BM25 + dense vectors).

Phase 1 migration: ChromaDB → Qdrant with Reciprocal Rank Fusion (RRF)
for improved retrieval accuracy on technical automation documentation.
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

# Supported topic keys
SUPPORTED_TOPICS = ["dsa", "oop", "database", "llm_ai", "web", "automation"]

COLLECTION_NAME = "triple_a_kb"

# Namespace for deterministic UUID5 conversion of string IDs
_UUID_NS = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")  # UUID_NS_URL

_DEFAULT_EMBED_DIM = 768          # nomic-embed-text default


def _str_to_uuid(s: str) -> str:
    """Convert any string to a deterministic UUID5 string (Qdrant-compatible)."""
    return str(uuid.uuid5(_UUID_NS, s))


# ── Embedding Helper ───────────────────────────────────────────────────────────


class OllamaEmbedder:
    """
    Calls Ollama's /api/embed endpoint to obtain dense vectors.

    Args:
        base_url: Ollama server base URL.
        model: Embedding model name (e.g. nomic-embed-text).
    """

    def __init__(self, base_url: str, model: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        # nomic-embed-text → 768-dim; qwen/gemma-based → 4096-dim
        self.dim = (
            4096
            if any(k in model.lower() for k in ("qwen", "gemma"))
            else 768
        )

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of texts and return their float vectors."""
        embeddings: List[List[float]] = []
        batch_size = 32

        with httpx.Client(timeout=120.0) as client:
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                try:
                    resp = client.post(
                        f"{self._base_url}/api/embed",
                        json={"model": self._model, "input": batch},
                    )
                    resp.raise_for_status()
                    vecs = resp.json().get("embeddings", [])
                    if len(vecs) == len(batch):
                        embeddings.extend(vecs)
                        continue
                    raise ValueError(f"Expected {len(batch)} embeddings, got {len(vecs)}")
                except Exception as exc:
                    logger.warning("Batch embed failed (%s) — falling back sequential", exc)
                    for text in batch:
                        try:
                            r = client.post(
                                f"{self._base_url}/api/embed",
                                json={"model": self._model, "input": text},
                            )
                            r.raise_for_status()
                            embeddings.append(r.json().get("embeddings", [[]])[0])
                        except Exception as seq_exc:
                            logger.error("Sequential embed failed: %s", seq_exc)
                            embeddings.append([0.0] * self.dim)
        return embeddings

    def embed_one(self, text: str) -> List[float]:
        """Embed a single text string."""
        result = self.embed_batch([text])
        return result[0] if result else [0.0] * self.dim


# ── BM25 Index ────────────────────────────────────────────────────────────────


def _tokenize(text: str) -> List[str]:
    """Simple whitespace + punctuation tokenizer for BM25."""
    return re.findall(r"[a-zA-Z0-9_\-\.]+", text.lower())


class BM25Index:
    """
    In-memory BM25 index that mirrors the Qdrant collection for keyword search.

    Rebuilt whenever new documents are added (fast for ≤100K docs).
    """

    def __init__(self) -> None:
        self._corpus_ids: List[str] = []
        self._corpus_texts: List[str] = []
        self._bm25: Optional[BM25Okapi] = None

    def rebuild(self, ids: List[str], texts: List[str]) -> None:
        """Rebuild the full index from id+text lists."""
        self._corpus_ids = list(ids)
        self._corpus_texts = list(texts)
        tokenized = [_tokenize(t) for t in texts]
        self._bm25 = BM25Okapi(tokenized) if tokenized else None
        logger.debug("BM25 index rebuilt: %d documents", len(ids))

    def search(self, query: str, top_k: int) -> List[Tuple[str, float]]:
        """
        Return (doc_id, bm25_score) pairs for the top-k matches.

        Returns empty list if the index is empty.
        """
        if self._bm25 is None or not self._corpus_ids:
            return []
        tokens = _tokenize(query)
        scores: List[float] = self._bm25.get_scores(tokens).tolist()
        ranked = sorted(
            zip(self._corpus_ids, scores), key=lambda x: x[1], reverse=True
        )
        return [(doc_id, score) for doc_id, score in ranked[:top_k] if score > 0]


# ── RRF Fusion ────────────────────────────────────────────────────────────────


def _rrf_fuse(
    dense_hits: List[Tuple[str, float]],
    bm25_hits: List[Tuple[str, float]],
    k: int = 60,
    dense_weight: float = 0.7,
    bm25_weight: float = 0.3,
) -> List[Tuple[str, float]]:
    """
    Reciprocal Rank Fusion of dense and BM25 result lists.

    Args:
        dense_hits: [(doc_id, score)] ordered by dense rank.
        bm25_hits:  [(doc_id, score)] ordered by BM25 rank.
        k:           RRF smoothing constant (default 60).
        dense_weight: Weight multiplier for dense ranks.
        bm25_weight:  Weight multiplier for BM25 ranks.

    Returns:
        Fused list of (doc_id, rrf_score) sorted descending.
    """
    scores: Dict[str, float] = {}

    for rank, (doc_id, _) in enumerate(dense_hits, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + dense_weight / (k + rank)

    for rank, (doc_id, _) in enumerate(bm25_hits, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + bm25_weight / (k + rank)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


# ── RAG Service ────────────────────────────────────────────────────────────────


class RAGService:
    """
    Manages document storage and hybrid search (BM25 + dense) using Qdrant.

    Drop-in replacement for the ChromaDB-based RAGService.
    Public API is identical: add_document(), add_documents_batch(),
    search(), search_formatted(), get_stats(), document_exists().
    """

    _instance: RAGService | None = None

    def __new__(cls) -> "RAGService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client: Optional[QdrantClient] = None
            cls._instance._embedder: Optional[OllamaEmbedder] = None
            cls._instance._bm25: BM25Index = BM25Index()
            cls._instance._configured: bool = False
            # Cache: id → text (to rebuild BM25 without hitting Qdrant every time)
            cls._instance._text_cache: Dict[str, str] = {}
            cls._instance._meta_cache: Dict[str, Dict[str, Any]] = {}
        return cls._instance

    # ── Configuration ──────────────────────────────────────────────────────────

    def configure(
        self,
        persist_dir: str,
        ollama_base_url: str,
        embedding_model: str,
    ) -> None:
        """
        Initialise Qdrant client, embedder, and collection.

        Qdrant runs fully embedded (no external server required).
        Data is persisted to `persist_dir`.

        Args:
            persist_dir: Directory for Qdrant to persist data.
            ollama_base_url: Base URL of the Ollama server.
            embedding_model: Name of the Ollama embedding model.
        """
        self._embedder = OllamaEmbedder(
            base_url=ollama_base_url, model=embedding_model
        )
        # QdrantClient with path= uses on-disk persistence (no server needed)
        self._client = QdrantClient(path=persist_dir)

        # Create collection if it doesn't exist
        existing = [c.name for c in self._client.get_collections().collections]
        if COLLECTION_NAME not in existing:
            self._client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=self._embedder.dim,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(
                "Created Qdrant collection '%s' (dim=%d)",
                COLLECTION_NAME,
                self._embedder.dim,
            )
        else:
            logger.info("Using existing Qdrant collection '%s'", COLLECTION_NAME)
            # Load existing docs into caches for BM25
            self._reload_caches()

        self._configured = True
        logger.info(
            "RAG service configured: persist_dir=%s collection=%s embed_dim=%d",
            persist_dir,
            COLLECTION_NAME,
            self._embedder.dim,
        )

    def _reload_caches(self) -> None:
        """Reload text + metadata caches from Qdrant (called on startup)."""
        if self._client is None:
            return
        try:
            all_texts: List[str] = []
            all_ids: List[str] = []
            offset = None
            while True:
                records, offset = self._client.scroll(
                    collection_name=COLLECTION_NAME,
                    limit=500,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )
                for rec in records:
                    payload = rec.payload or {}
                    # Use _original_id (string) as cache key, fall back to UUID
                    doc_id = payload.get("_original_id") or str(rec.id)
                    text = payload.get("text", "")
                    meta = {k: v for k, v in payload.items() if k not in ("text", "_original_id")}
                    self._text_cache[doc_id] = text
                    self._meta_cache[doc_id] = meta
                    all_ids.append(doc_id)
                    all_texts.append(text)
                if offset is None:
                    break
            self._bm25.rebuild(all_ids, all_texts)
            logger.info("Reloaded %d documents into BM25 index", len(all_ids))
        except Exception as exc:
            logger.warning("Cache reload failed: %s", exc)

    def _ensure_configured(self) -> None:
        if not self._configured or self._client is None:
            raise RuntimeError("RAGService not configured. Call configure() first.")

    # ── Write ──────────────────────────────────────────────────────────────────

    def add_document(
        self,
        text: str,
        metadata: Dict[str, Any],
        doc_id: Optional[str] = None,
    ) -> str:
        """
        Add a single text document to the collection.

        Args:
            text: Document text to embed and store.
            metadata: Metadata dict (must include 'topic').
            doc_id: Optional explicit ID; auto-generated if None.

        Returns:
            The original (string) document ID used by the caller.
        """
        self._ensure_configured()
        if doc_id is None:
            doc_id = str(uuid.uuid4())

        qdrant_id = _str_to_uuid(doc_id)   # UUID5 for Qdrant
        vector = self._embedder.embed_one(text)  # type: ignore[union-attr]

        payload = {"text": text, "_original_id": doc_id, **{k: v for k, v in metadata.items()}}

        self._client.upsert(  # type: ignore[union-attr]
            collection_name=COLLECTION_NAME,
            points=[PointStruct(id=qdrant_id, vector=vector, payload=payload)],
        )

        self._text_cache[doc_id] = text
        self._meta_cache[doc_id] = metadata
        self._bm25.rebuild(
            list(self._text_cache.keys()),
            list(self._text_cache.values()),
        )

        logger.debug("Added document id=%s topic=%s", doc_id, metadata.get("topic"))
        return doc_id

    def add_documents_batch(
        self,
        texts: List[str],
        metadatas: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Add multiple documents in a single batch call.

        Embeddings are computed in one batched Ollama call for efficiency.

        Args:
            texts: List of document texts.
            metadatas: Parallel list of metadata dicts.
            ids: Optional list of document IDs; auto-generated if None.

        Returns:
            List of document IDs used.
        """
        self._ensure_configured()
        if not texts:
            return []
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in texts]

        # Convert string IDs to UUID5 for Qdrant
        qdrant_ids = [_str_to_uuid(i) for i in ids]

        # Batch embed
        vectors = self._embedder.embed_batch(texts)  # type: ignore[union-attr]

        points = [
            PointStruct(
                id=qdrant_id,
                vector=vec,
                payload={"text": text, "_original_id": orig_id, **meta},
            )
            for qdrant_id, orig_id, text, meta, vec in zip(qdrant_ids, ids, texts, metadatas, vectors)
        ]
        self._client.upsert(  # type: ignore[union-attr]
            collection_name=COLLECTION_NAME,
            points=points,
        )

        # Update caches
        for doc_id, text, meta in zip(ids, texts, metadatas):
            self._text_cache[doc_id] = text
            self._meta_cache[doc_id] = meta

        # Rebuild BM25 once after the full batch
        self._bm25.rebuild(
            list(self._text_cache.keys()),
            list(self._text_cache.values()),
        )

        logger.info("Batch upserted %d documents into Qdrant", len(texts))
        return ids

    # ── Read / Search ──────────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        top_k: int = 6,
        topic_filter: Optional[str] = None,
        oem: Optional[str] = None,
        project_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Perform hybrid search (BM25 + dense vectors) over the collection.

        Uses Reciprocal Rank Fusion (RRF) to combine both result lists.
        Filters by topic, OEM, and Project Type if provided.
        """
        self._ensure_configured()

        fetch_k = max(top_k * 3, 20)  # over-fetch for reranking

        # ── 1. Dense (vector) search ──
        must_conditions = []
        if topic_filter and topic_filter in SUPPORTED_TOPICS:
            must_conditions.append(FieldCondition(key="topic", match=MatchValue(value=topic_filter)))

        # OEM filtering (allows specific OEM or common/global)
        if oem and oem.lower() != "all":
            must_conditions.append(Filter(
                should=[
                    FieldCondition(key="oem", match=MatchValue(value=oem.lower())),
                    FieldCondition(key="oem", match=MatchValue(value="common")),
                    FieldCondition(key="scope", match=MatchValue(value="global"))
                ]
            ))

        # Project type filtering (allows specific project or general)
        if project_type and project_type.lower() != "all":
            must_conditions.append(Filter(
                should=[
                    FieldCondition(key="project_type", match=MatchValue(value=project_type.lower())),
                    FieldCondition(key="project_type", match=MatchValue(value="general"))
                ]
            ))

        qdrant_filter = Filter(must=must_conditions) if must_conditions else None

        try:
            query_vector = self._embedder.embed_one(query)  # type: ignore[union-attr]
            if hasattr(self._client, "search"):
                dense_results = self._client.search(  # type: ignore[union-attr]
                    collection_name=COLLECTION_NAME,
                    query_vector=query_vector,
                    limit=fetch_k,
                    query_filter=qdrant_filter,
                    with_payload=True,
                )
            else:
                dense_response = self._client.query_points(  # type: ignore[union-attr]
                    collection_name=COLLECTION_NAME,
                    query=query_vector,
                    limit=fetch_k,
                    query_filter=qdrant_filter,
                    with_payload=True,
                )
                dense_results = dense_response.points
            dense_hits: List[Tuple[str, float]] = []
            for result in dense_results:
                payload = result.payload or {}
                doc_id = payload.get("_original_id") or str(result.id)
                dense_hits.append((doc_id, result.score))
        except Exception as exc:
            logger.warning("Dense search failed: %s", exc)
            dense_hits = []

        # ── 2. BM25 keyword search ──
        bm25_hits = self._bm25.search(query, top_k=fetch_k)

        # Apply same filters to BM25 results from local cache
        filtered_bm25 = []
        for doc_id, score in bm25_hits:
            meta = self._meta_cache.get(doc_id, {})
            # Check topic
            if topic_filter and topic_filter in SUPPORTED_TOPICS:
                if meta.get("topic") != topic_filter:
                    continue
            # Check oem
            if oem and oem.lower() != "all":
                doc_oem = str(meta.get("oem", "")).lower()
                doc_scope = str(meta.get("scope", "")).lower()
                if doc_oem != oem.lower() and doc_oem != "common" and doc_scope != "global":
                    continue
            # Check project_type
            if project_type and project_type.lower() != "all":
                doc_pt = str(meta.get("project_type", "")).lower()
                if doc_pt != project_type.lower() and doc_pt != "general":
                    continue
            filtered_bm25.append((doc_id, score))
        bm25_hits = filtered_bm25

        # ── 3. RRF Fusion — fetch more candidates for reranker ──
        from config import get_settings
        settings = get_settings()
        fused = _rrf_fuse(
            dense_hits,
            bm25_hits,
            dense_weight=settings.rag_dense_weight,
            bm25_weight=settings.rag_bm25_weight,
        )[:fetch_k]  # top-20 for reranker input

        # ── 4. Build result dicts ──
        hits: List[Dict[str, Any]] = []
        dense_ids = {doc_id for doc_id, _ in dense_hits}
        bm25_ids  = {doc_id for doc_id, _ in bm25_hits}

        for doc_id, rrf_score in fused:
            text = self._text_cache.get(doc_id, "")
            meta = self._meta_cache.get(doc_id, {})

            # Determine which retrieval method(s) found this document
            if doc_id in dense_ids and doc_id in bm25_ids:
                search_type = "hybrid"
            elif doc_id in dense_ids:
                search_type = "dense"
            else:
                search_type = "bm25"

            hits.append(
                {
                    "id": doc_id,
                    "document": text,
                    "metadata": meta,
                    "distance": round(1 - rrf_score, 4),
                    "search_type": search_type,
                    "rerank_score": None,
                }
            )

        # ── 5. Re-rank with BGE Cross-encoder (Phase 2) ──
        try:
            if settings.reranker_enabled:
                from services.reranker_service import get_reranker
                reranker = get_reranker()
                hits = reranker.rerank(query=query, hits=hits, top_n=top_k)
            else:
                hits = hits[:top_k]
        except Exception as rr_exc:
            logger.warning("Reranker step skipped: %s", rr_exc)
            hits = hits[:top_k]

        return hits

    def keyword_catalog(
        self,
        *,
        oem: Optional[str] = None,
        project_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Return structured keyword records currently indexed in RAG."""
        if not self.is_configured():
            return []

        records: List[Dict[str, Any]] = []
        for doc_id, meta in self._meta_cache.items():
            if meta.get("doc_type") != "keyword":
                continue
            if not self._metadata_matches(meta, oem=oem, project_type=project_type):
                continue
            text = self._text_cache.get(doc_id, "")
            records.append({
                "id": doc_id,
                "document": text,
                "metadata": meta,
                "distance": 0,
                "search_type": "catalog",
            })
        return records

    def search_keywords_exact(
        self,
        query: str,
        top_k: int = 20,
        *,
        oem: Optional[str] = None,
        project_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search keyword records by normalized keyword/token overlap before semantic search.

        This gives generator prompts real project keywords first, reducing LLM
        keyword hallucination when exact names are available.
        """
        query_tokens = set(_tokenize(query))
        if not query_tokens:
            return []

        scored: List[Tuple[float, str, Dict[str, Any]]] = []
        for hit in self.keyword_catalog(oem=oem, project_type=project_type):
            meta = hit.get("metadata", {})
            keyword = str(meta.get("keyword_name", ""))
            text = hit.get("document", "")
            keyword_tokens = set(_tokenize(keyword))
            doc_tokens = set(_tokenize(text))
            if not keyword_tokens and not doc_tokens:
                continue
            exact_bonus = 8.0 if keyword and keyword.lower() in query.lower() else 0.0
            keyword_overlap = len(query_tokens & keyword_tokens) * 3.0
            doc_overlap = len(query_tokens & doc_tokens) * 0.5
            score = exact_bonus + keyword_overlap + doc_overlap
            if score <= 0:
                continue
            scored.append((score, keyword.lower(), hit))

        scored.sort(key=lambda item: (-item[0], item[1]))
        results = []
        for score, _, hit in scored[:top_k]:
            enriched = dict(hit)
            enriched["distance"] = round(max(0.0, 1.0 - min(score / 20.0, 1.0)), 4)
            enriched["search_type"] = "exact_keyword"
            results.append(enriched)
        return results

    @staticmethod
    def _metadata_matches(
        meta: Dict[str, Any],
        *,
        oem: Optional[str] = None,
        project_type: Optional[str] = None,
    ) -> bool:
        if oem and oem.lower() != "all":
            doc_oem = str(meta.get("oem", "")).lower()
            doc_scope = str(meta.get("scope", "")).lower()
            if doc_oem not in {oem.lower(), "common"} and doc_scope != "global":
                return False
        if project_type and project_type.lower() != "all":
            doc_project_type = str(meta.get("project_type", "")).lower()
            if doc_project_type not in {project_type.lower(), "general"}:
                return False
        return True

    def search_formatted(
        self,
        query: str,
        top_k: int = 6,
        topic_filter: Optional[str] = None,
    ) -> str:
        """
        Perform a hybrid search and return results as a formatted prompt-injection string.

        Args:
            query: The search query.
            top_k: Number of results.
            topic_filter: Optional topic filter.

        Returns:
            Formatted context string, or empty string if no results.
        """
        hits = self.search(query=query, top_k=top_k, topic_filter=topic_filter)
        if not hits:
            return ""

        parts: List[str] = []
        for i, hit in enumerate(hits, start=1):
            meta = hit.get("metadata", {})
            topic = meta.get("topic", "general")
            source = meta.get("source", "unknown")
            stype = hit.get("search_type", "hybrid")
            rscore = hit.get("rerank_score")
            score_tag = f" | rerank={rscore:.3f}" if rscore is not None else ""
            parts.append(
                f"[Context {i} | topic={topic} | source={source} | retrieval={stype}{score_tag}]\n"
                f"{hit['document']}"
            )
        return "\n\n---\n\n".join(parts)

    # ── Stats ──────────────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        """
        Return collection-level statistics.

        Returns:
            Dict with total_chunks, total_documents, per_topic breakdowns.
        """
        self._ensure_configured()

        try:
            info = self._client.get_collection(COLLECTION_NAME)  # type: ignore[union-attr]
            total_chunks = info.points_count or 0
        except Exception:
            total_chunks = len(self._text_cache)

        per_topic_chunks: Dict[str, int] = {t: 0 for t in SUPPORTED_TOPICS}
        per_topic_documents: Dict[str, int] = {t: 0 for t in SUPPORTED_TOPICS}
        unique_files: set = set()
        topic_files: Dict[str, set] = {t: set() for t in SUPPORTED_TOPICS}

        for meta in self._meta_cache.values():
            topic = meta.get("topic", "general")
            file_path = meta.get("file_path") or meta.get("source") or "unknown"
            if topic in per_topic_chunks:
                per_topic_chunks[topic] += 1
                topic_files[topic].add(file_path)
            unique_files.add(file_path)

        for t in SUPPORTED_TOPICS:
            per_topic_documents[t] = len(topic_files[t])

        return {
            "collection": COLLECTION_NAME,
            "backend": "qdrant+hybrid",
            "total_chunks": total_chunks,
            "total_documents": len(unique_files),
            "per_topic_chunks": per_topic_chunks,
            "per_topic_documents": per_topic_documents,
            # Legacy compatibility
            "per_topic": per_topic_chunks,
        }

    def document_exists(self, doc_id: str) -> bool:
        """Check if a document with the given ID exists."""
        return doc_id in self._text_cache

    def is_configured(self) -> bool:
        """Return True if the service has been configured."""
        return self._configured

    def count(self) -> int:
        """Return the total number of documents stored."""
        return len(self._text_cache)

    def clear_database(self) -> None:
        """Clear all documents from Qdrant collection and local caches."""
        self._ensure_configured()
        try:
            # Recreate collection to wipe it clean
            self._client.recreate_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=self._embedder.dim,
                    distance=Distance.COSINE,
                ),
            )
            logger.info("Cleared Qdrant collection '%s'", COLLECTION_NAME)
        except Exception as exc:
            logger.error("Failed to recreate Qdrant collection: %s", exc)
            # Fallback: delete points
            try:
                self._client.delete(
                    collection_name=COLLECTION_NAME,
                    points_selector=Filter(),
                )
            except Exception as e2:
                logger.error("Failed to delete points from Qdrant: %s", e2)

        # Clear in-memory caches
        self._text_cache.clear()
        self._meta_cache.clear()
        # Reset BM25
        self._bm25.rebuild([], [])
        logger.info("Cleared local text, metadata, and BM25 caches.")


# ── Module-level helpers ───────────────────────────────────────────────────────

_rag_service: RAGService | None = None


def configure_rag(
    persist_dir: str,
    ollama_base_url: str,
    embedding_model: str,
) -> RAGService:
    """Configure and return the global RAGService singleton."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    _rag_service.configure(
        persist_dir=persist_dir,
        ollama_base_url=ollama_base_url,
        embedding_model=embedding_model,
    )
    return _rag_service


def get_rag_service() -> RAGService:
    """Return the global RAGService singleton."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
