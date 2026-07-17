"""
services/knowledge_service.py — Knowledge base seeder and stats.

Reads Markdown files from the knowledge base directory, chunks them,
and loads them into ChromaDB via the RAGService.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List

from services.keyword_extractor import (
    extract_keyword_records,
    format_keyword_record,
    make_keyword_doc_id,
)
from services.rag_service import SUPPORTED_TOPICS, _str_to_uuid, get_rag_service

logger = logging.getLogger(__name__)

# Folder name → canonical topic key mapping
FOLDER_TO_TOPIC: Dict[str, str] = {
    "dsa": "dsa",
    "oop": "oop",
    "database": "database",
    "db": "database",
    "llm_ai": "llm_ai",
    "llm": "llm_ai",
    "ai": "llm_ai",
    "web": "web",
    "fastapi": "web",
    "automation": "automation",
    "testing": "automation",
    "test": "automation",
}

DEFAULT_CHUNK_SIZE = 800
DEFAULT_CHUNK_OVERLAP = 150


class KnowledgeService:
    """
    Manages seeding of the RAG knowledge base from Markdown files.
    """

    _instance: KnowledgeService | None = None

    def __new__(cls) -> "KnowledgeService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    # ── Seeding ────────────────────────────────────────────────────────────────

    def seed_from_directory(
        self,
        directory: str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> Dict[str, Any]:
        """
        Recursively read all .md files from a directory and load them into RAG.

        Topic is inferred from the immediate parent folder name.
        Already-seeded documents are skipped based on deterministic IDs.

        Args:
            directory: Path to the knowledge base root directory.
            chunk_size: Target character count per chunk.
            chunk_overlap: Character overlap between consecutive chunks.

        Returns:
            Dict with: files_processed, chunks_added, skipped, errors, per_topic.
        """
        kb_path = Path(directory)
        if not kb_path.exists():
            logger.warning("Knowledge base directory not found: %s", directory)
            return {
                "files_processed": 0,
                "chunks_added": 0,
                "skipped": 0,
                "errors": 0,
                "per_topic": {},
            }

        rag = get_rag_service()
        if not rag.is_configured():
            logger.error("RAG service not configured — cannot seed knowledge base")
            return {
                "files_processed": 0,
                "chunks_added": 0,
                "skipped": 0,
                "errors": 0,
                "per_topic": {},
            }

        md_files = list(kb_path.rglob("*.md"))
        logger.info("Found %d Markdown files in %s", len(md_files), directory)

        stats: Dict[str, Any] = {
            "files_processed": 0,
            "chunks_added": 0,
            "skipped": 0,
            "errors": 0,
            "per_topic": {},
        }

        for md_file in md_files:
            try:
                topic = self._infer_topic(md_file)
                text = md_file.read_text(encoding="utf-8")
                chunks = self._chunk_text(text, chunk_size, chunk_overlap)
                keyword_records = extract_keyword_records(md_file, text, topic)

                topic_stats = stats["per_topic"].setdefault(
                    topic, {"files": 0, "chunks": 0}
                )

                added = 0
                batch_chunks = []
                batch_metadatas = []
                batch_ids = []
                batch_size = 32

                for idx, chunk in enumerate(chunks):
                    doc_id = self._make_doc_id(md_file, idx)
                    if rag.document_exists(doc_id):
                        stats["skipped"] += 1
                        continue
                    scope_meta = self._infer_scope_metadata(md_file)
                    metadata = {
                        "topic": topic,
                        "source": md_file.name,
                        "file_path": str(md_file),
                        "chunk_index": idx,
                        "total_chunks": len(chunks),
                        **scope_meta,
                    }
                    batch_chunks.append(chunk)
                    batch_metadatas.append(metadata)
                    batch_ids.append(doc_id)

                    if len(batch_chunks) >= batch_size or idx == len(chunks) - 1:
                        rag.add_documents_batch(
                            texts=batch_chunks,
                            metadatas=batch_metadatas,
                            ids=batch_ids,
                        )
                        added += len(batch_chunks)
                        stats["chunks_added"] += len(batch_chunks)
                        batch_chunks = []
                        batch_metadatas = []
                        batch_ids = []

                keyword_added = self._index_keyword_records(
                    file_path=md_file,
                    records=keyword_records,
                    topic=topic,
                    is_upload=False,
                )
                stats["chunks_added"] += keyword_added

                stats["files_processed"] += 1
                topic_stats["files"] += 1
                topic_stats["chunks"] += added + keyword_added
                logger.debug(
                    "Seeded %s → topic=%s chunks=%d", md_file.name, topic, added
                )

            except Exception as exc:
                logger.error("Error seeding %s: %s", md_file, exc)
                stats["errors"] += 1

        logger.info(
            "Knowledge base seeding complete: files=%d chunks=%d skipped=%d errors=%d",
            stats["files_processed"],
            stats["chunks_added"],
            stats["skipped"],
            stats["errors"],
        )
        return stats

    # ── Stats & Checks ─────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        """
        Return document counts per topic from the RAG service.

        Returns:
            Stats dict from RAGService.get_stats().
        """
        rag = get_rag_service()
        if not rag.is_configured():
            return {"error": "RAG service not configured"}
        return rag.get_stats()

    def is_seeded(self) -> bool:
        """
        Check whether the knowledge base already contains documents.

        Returns:
            True if at least one document is stored in ChromaDB.
        """
        rag = get_rag_service()
        if not rag.is_configured():
            return False
        try:
            stats = rag.get_stats()
            return stats.get("total_documents", 0) > 0
        except Exception:
            return False

    # ── Helpers ────────────────────────────────────────────────────────────────

    @staticmethod
    def _infer_topic(file_path: Path) -> str:
        """
        Infer the topic key from the file's parent directory name.

        Args:
            file_path: Path to the Markdown file.

        Returns:
            A valid topic key from SUPPORTED_TOPICS, defaulting to 'general'.
        """
        parent_name = file_path.parent.name.lower()
        return FOLDER_TO_TOPIC.get(parent_name, "general")

    @staticmethod
    def _make_doc_id(file_path: Path, chunk_index: int) -> str:
        """
        Create a deterministic document ID from file path and chunk index.

        Args:
            file_path: Path to the source file.
            chunk_index: Zero-based chunk number.

        Returns:
            A stable string ID.
        """
        # Use relative components + chunk index for stable ID
        safe_name = re.sub(r"[^a-zA-Z0-9_\-]", "_", file_path.name)
        parent = re.sub(r"[^a-zA-Z0-9_\-]", "_", file_path.parent.name)
        return f"{parent}__{safe_name}__chunk{chunk_index}"

    @staticmethod
    def _chunk_text(
        text: str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> List[str]:
        """
        Split text into overlapping chunks on paragraph boundaries.

        Tries to split on double newlines (paragraph breaks) to keep
        semantically related content together.

        Args:
            text: Full document text.
            chunk_size: Target characters per chunk.
            overlap: Characters to overlap between chunks.

        Returns:
            List of text chunk strings.
        """
        # Split on paragraph boundaries
        paragraphs = re.split(r"\n\n+", text.strip())
        chunks: List[str] = []
        current = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current) + len(para) + 2 <= chunk_size:
                current = f"{current}\n\n{para}".strip()
            else:
                if current:
                    chunks.append(current)
                    # Overlap: keep last `overlap` chars from previous chunk
                    if overlap > 0 and len(current) > overlap:
                        current = current[-overlap:] + "\n\n" + para
                    else:
                        current = para
                else:
                    # Single paragraph larger than chunk_size — split by sentences
                    sentences = re.split(r"(?<=[.!?])\s+", para)
                    sentence_buf = ""
                    for sent in sentences:
                        if len(sentence_buf) + len(sent) + 1 <= chunk_size:
                            sentence_buf = f"{sentence_buf} {sent}".strip()
                        else:
                            if sentence_buf:
                                chunks.append(sentence_buf)
                            sentence_buf = sent
                    current = sentence_buf

        if current:
            chunks.append(current)

        return chunks if chunks else [text[:chunk_size]]

    def _read_file_content(self, file_path: Path) -> str:
        """
        Read the content of a file based on its extension.
        Supports .txt, .md, .pdf, and .docx.
        """
        suffix = file_path.suffix.lower()
        if suffix in [".txt", ".md", ".robot", ".resource", ".py"]:
            return file_path.read_text(encoding="utf-8")
        elif suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n\n".join(text_parts)
        elif suffix == ".docx":
            import zipfile
            import xml.etree.ElementTree as ET
            with zipfile.ZipFile(file_path) as docx:
                xml_content = docx.read('word/document.xml')
                root = ET.fromstring(xml_content)
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                paragraphs = []
                for p in root.findall('.//w:p', ns):
                    text_runs = [t.text for t in p.findall('.//w:t', ns) if t.text]
                    if text_runs:
                        paragraphs.append("".join(text_runs))
                return "\n\n".join(paragraphs)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def process_uploaded_files(
        self,
        file_paths: List[Path],
        topic: str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ):
        """
        Process multiple uploaded files: read text, chunk, embed, and store in ChromaDB.
        Yields progress dictionary events.
        """
        rag = get_rag_service()
        if not rag.is_configured():
            yield {"type": "error", "message": "RAG service not configured"}
            return

        total_files = len(file_paths)
        total_chunks_overall = 0

        for file_path in file_paths:
            file_name = file_path.name
            try:
                from config import get_settings
                import shutil
                settings = get_settings()
                dest_dir = Path(settings.knowledge_base_dir) / topic
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest_path = dest_dir / file_name
                shutil.move(str(file_path), str(dest_path))
                file_path = dest_path

                text = self._read_file_content(file_path)
                chunks = self._chunk_text(text, chunk_size, chunk_overlap)
                keyword_records = extract_keyword_records(file_path, text, topic, is_upload=True)
                total_chunks = len(chunks)
                
                yield {"type": "start", "file": file_name, "total_chunks": total_chunks}

                chunks_added = 0
                batch_chunks = []
                batch_metadatas = []
                batch_ids = []
                batch_size = 32

                for idx, chunk in enumerate(chunks):
                    # For uploaded files, use a unique doc ID that includes the file_path name and chunk index
                    # E.g., make a deterministic ID from file name
                    doc_id = f"uploaded__{topic}__{file_name}__chunk{idx}"

                    scope_meta = self._infer_scope_metadata(file_path)
                    metadata = {
                        "topic": topic,
                        "source": file_name,
                        "file_path": str(file_path),
                        "chunk_index": idx,
                        "total_chunks": total_chunks,
                        "is_upload": True,
                        **scope_meta,
                    }
                    batch_chunks.append(chunk)
                    batch_metadatas.append(metadata)
                    batch_ids.append(doc_id)

                    if len(batch_chunks) >= batch_size or idx == total_chunks - 1:
                        rag.add_documents_batch(
                            texts=batch_chunks,
                            metadatas=batch_metadatas,
                            ids=batch_ids,
                        )
                        for offset in range(len(batch_chunks)):
                            chunk_idx = idx - len(batch_chunks) + 1 + offset
                            yield {"type": "chunk_done", "file": file_name, "chunk": chunk_idx + 1, "total": total_chunks}
                        chunks_added += len(batch_chunks)
                        batch_chunks = []
                        batch_metadatas = []
                        batch_ids = []

                keyword_added = self._index_keyword_records(
                    file_path=file_path,
                    records=keyword_records,
                    topic=topic,
                    is_upload=True,
                )
                
                total_chunks_overall += chunks_added + keyword_added
                yield {
                    "type": "file_done",
                    "file": file_name,
                    "chunks_added": chunks_added,
                    "keywords_added": keyword_added,
                }
                
            except Exception as exc:
                logger.error("Error processing uploaded file %s: %s", file_path, exc)
                yield {"type": "error", "file": file_name, "message": str(exc)}

        yield {"type": "complete", "total_files": total_files, "total_chunks": total_chunks_overall}

    def seed_from_directory_generator(
        self,
        directory: str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ):
        """
        Scan directory for Markdown files and seed them, yielding SSE events.
        """
        kb_path = Path(directory)
        if not kb_path.exists():
            yield {"type": "error", "message": f"Knowledge base directory not found: {directory}"}
            return

        rag = get_rag_service()
        if not rag.is_configured():
            yield {"type": "error", "message": "RAG service not configured"}
            return

        md_files = list(kb_path.rglob("*.md"))
        total_files = len(md_files)
        total_chunks_overall = 0

        for file_path in md_files:
            file_name = file_path.name
            try:
                text = file_path.read_text(encoding="utf-8")
                chunks = self._chunk_text(text, chunk_size, chunk_overlap)
                topic = self._infer_topic(file_path)
                keyword_records = extract_keyword_records(file_path, text, topic)
                total_chunks = len(chunks)

                yield {"type": "start", "file": file_name, "total_chunks": total_chunks}

                chunks_added = 0
                batch_chunks = []
                batch_metadatas = []
                batch_ids = []
                batch_size = 32

                for idx, chunk in enumerate(chunks):
                    doc_id = self._make_doc_id(file_path, idx)
                    
                    if rag.document_exists(doc_id):
                        yield {"type": "chunk_done", "file": file_name, "chunk": idx + 1, "total": total_chunks}
                        chunks_added += 1
                        continue

                    scope_meta = self._infer_scope_metadata(file_path)
                    metadata = {
                        "topic": self._infer_topic(file_path),
                        "source": file_name,
                        "file_path": str(file_path),
                        "chunk_index": idx,
                        "total_chunks": total_chunks,
                        "is_upload": False,
                        **scope_meta,
                    }
                    batch_chunks.append(chunk)
                    batch_metadatas.append(metadata)
                    batch_ids.append(doc_id)

                    if len(batch_chunks) >= batch_size or idx == total_chunks - 1:
                        rag.add_documents_batch(
                            texts=batch_chunks,
                            metadatas=batch_metadatas,
                            ids=batch_ids,
                        )
                        for offset in range(len(batch_chunks)):
                            chunk_idx = idx - len(batch_chunks) + 1 + offset
                            yield {"type": "chunk_done", "file": file_name, "chunk": chunk_idx + 1, "total": total_chunks}
                        chunks_added += len(batch_chunks)
                        batch_chunks = []
                        batch_metadatas = []
                        batch_ids = []

                keyword_added = self._index_keyword_records(
                    file_path=file_path,
                    records=keyword_records,
                    topic=topic,
                    is_upload=False,
                )

                total_chunks_overall += chunks_added + keyword_added
                yield {
                    "type": "file_done",
                    "file": file_name,
                    "chunks_added": chunks_added,
                    "keywords_added": keyword_added,
                }

            except Exception as exc:
                logger.error("Error seeding %s: %s", file_path, exc)
                yield {"type": "error", "file": file_name, "message": str(exc)}

        yield {"type": "complete", "total_files": total_files, "total_chunks": total_chunks_overall}

    def _index_keyword_records(
        self,
        file_path: Path,
        records: List[Dict[str, Any]],
        topic: str,
        is_upload: bool,
    ) -> int:
        """Index extracted keyword records as structured RAG documents."""
        if not records:
            return 0

        rag = get_rag_service()
        texts: List[str] = []
        metadatas: List[Dict[str, Any]] = []
        ids: List[str] = []

        for idx, record in enumerate(records):
            doc_id = make_keyword_doc_id(file_path, record["keyword_name"], idx)
            if rag.document_exists(doc_id):
                continue
            scope_meta = self._infer_scope_metadata(file_path)
            metadata = {
                "doc_type": "keyword",
                "topic": topic,
                "source": record.get("source", file_path.name),
                "file_path": record.get("file_path", str(file_path)),
                "keyword_name": record.get("keyword_name", ""),
                "normalized_keyword": re.sub(r"\s+", " ", str(record.get("keyword_name", "")).strip()).lower(),
                "arguments": ", ".join(record.get("arguments") or []),
                "argument_count": int(record.get("argument_count") or 0),
                "is_upload": is_upload,
                **scope_meta,
            }
            texts.append(format_keyword_record(record))
            metadatas.append(metadata)
            ids.append(doc_id)

        if not texts:
            return 0

        rag.add_documents_batch(texts=texts, metadatas=metadatas, ids=ids)
        return len(texts)

    @staticmethod
    def _infer_scope_metadata(file_path: Path) -> Dict[str, str]:
        """Infer coarse OEM/project metadata from folder or file names."""
        parts = [part.lower() for part in file_path.parts]
        name = file_path.name.lower()
        joined = " ".join(parts + [name])

        oem = "common"
        for candidate in ("vinfast", "toyota", "hyundai"):
            if candidate in joined:
                oem = candidate
                break

        project_type = "general"
        project_aliases = {
            "avn": ("avn", "infotainment"),
            "telematics": ("telematics", "tcu"),
            "cluster": ("cluster", "cockpit"),
        }
        for value, aliases in project_aliases.items():
            if any(alias in joined for alias in aliases):
                project_type = value
                break

        scope = "global" if oem == "common" and project_type == "general" else "project"
        return {"oem": oem, "project_type": project_type, "scope": scope}


# ── Module-level helpers ───────────────────────────────────────────────────────

_knowledge_service: KnowledgeService | None = None


def get_knowledge_service() -> KnowledgeService:
    """Return the global KnowledgeService singleton."""
    global _knowledge_service
    if _knowledge_service is None:
        _knowledge_service = KnowledgeService()
    return _knowledge_service


def migrate_uploads_to_kb_folders():
    """
    Migrate existing uploaded documents from data/uploads/ to
    data/knowledge_base/{topic}/ and update their Qdrant metadata.
    No-op if RAG service is not configured.
    """
    import shutil
    from pathlib import Path
    from services.rag_service import get_rag_service
    from config import get_settings

    rag = get_rag_service()
    if not rag.is_configured():
        logger.warning("RAG service not configured, skipping uploads migration")
        return

    settings = get_settings()
    kb_root = Path(settings.knowledge_base_dir)
    uploads_dir = Path("./data/uploads")

    try:
        migrated_count = 0
        for doc_id, meta in list(rag._meta_cache.items()):
            if not meta:
                continue

            file_path_str = meta.get("file_path", "")
            if not file_path_str:
                continue

            normalized_path = file_path_str.replace("\\", "/")
            if "data/uploads/" in normalized_path or normalized_path.startswith("data/uploads"):
                topic = meta.get("topic", "general")
                file_name = Path(normalized_path).name

                old_path = uploads_dir / file_name
                new_dir = kb_root / topic
                new_path = new_dir / file_name

                if old_path.exists():
                    new_dir.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(old_path), str(new_path))
                    logger.info("Migrated file on disk: %s -> %s", old_path, new_path)

                new_meta = dict(meta)
                new_meta["file_path"] = str(new_path)
                new_meta["is_upload"] = True
                rag._meta_cache[doc_id] = new_meta

                try:
                    rag._client.set_payload(
                        collection_name="triple_a_kb",
                        payload={"file_path": str(new_path), "is_upload": True},
                        points=[_str_to_uuid(doc_id)],
                    )
                except Exception as qe:
                    logger.warning("Qdrant payload update failed for %s: %s", doc_id, qe)

                migrated_count += 1

        if migrated_count > 0:
            logger.info("Successfully migrated %d upload chunks in Qdrant", migrated_count)
    except Exception as e:
        logger.error("Failed to migrate uploads: %s", e)
