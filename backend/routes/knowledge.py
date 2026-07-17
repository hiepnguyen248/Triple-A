"""
routes/knowledge.py — Knowledge base management endpoints.

Provides endpoints to seed, inspect, and search the RAG knowledge base.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from config import get_settings
from services.auth_service import get_current_user
from services.knowledge_service import get_knowledge_service
from services.rag_service import get_rag_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/knowledge",
    tags=["Knowledge Base"],
    dependencies=[Depends(get_current_user)],
)


# ── Request Models ─────────────────────────────────────────────────────────────


class SeedRequest(BaseModel):
    """Request body for triggering knowledge base seeding."""

    directory: Optional[str] = Field(
        default=None,
        description="Override path to knowledge base directory. Defaults to settings value.",
    )
    force: bool = Field(
        default=False,
        description="Re-seed even if knowledge base already contains documents.",
    )


class SearchRequest(BaseModel):
    """Request body for manually searching the knowledge base."""

    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    topic_filter: Optional[str] = Field(
        default=None,
        description="Filter results by topic: dsa, oop, database, llm_ai, web, automation",
    )


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/seed", summary="Seed the knowledge base (SSE stream)")
async def seed_knowledge_base(request: SeedRequest):
    """
    Scan the knowledge base directory and load all Markdown documents
    into ChromaDB. Streams progress as SSE.
    """
    settings = get_settings()
    kb_dir = request.directory or settings.knowledge_base_dir
    ks = get_knowledge_service()

    async def event_generator():
        try:
            if not request.force and ks.is_seeded():
                stats = ks.get_stats()
                yield f"data: {json.dumps({'type': 'complete', 'total_files': 0, 'total_chunks': stats.get('total_documents', 0), 'already_seeded': True})}\n\n"
                return

            for event in ks.seed_from_directory_generator(
                directory=kb_dir,
                chunk_size=settings.rag_chunk_size,
                chunk_overlap=settings.rag_chunk_overlap,
            ):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as exc:
            logger.error("Seeding stream failed: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/stats", summary="Get knowledge base document statistics")
async def get_stats() -> Dict[str, Any]:
    """
    Return document count statistics for the knowledge base.

    Shows total documents and per-topic breakdown.
    """
    ks = get_knowledge_service()
    try:
        stats = ks.get_stats()
        stats["is_seeded"] = ks.is_seeded()
        return stats
    except Exception as exc:
        logger.error("Stats failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/search", summary="Search the knowledge base")
async def search_knowledge_base(request: SearchRequest) -> Dict[str, Any]:
    """
    Perform a semantic search over the knowledge base.

    Useful for testing RAG retrieval quality.

    Args:
        request.query: The search query string.
        request.top_k: Number of results to return.
        request.topic_filter: Optional topic to filter by.
    """
    rag = get_rag_service()
    if not rag.is_configured():
        raise HTTPException(status_code=503, detail="RAG service not configured")

    try:
        results = rag.search(
            query=request.query,
            top_k=request.top_k,
            topic_filter=request.topic_filter,
        )
        result_count = len(results)
        return {
            "query": request.query,
            "topic_filter": request.topic_filter,
            "result_count": result_count,
            "reranker_active": any(r.get("rerank_score") is not None for r in results),
            "results": [
                {
                    "id": r["id"],
                    "document": r["document"][:500] + "..." if len(r["document"]) > 500 else r["document"],
                    "metadata": r["metadata"],
                    "similarity": round(1 - r["distance"], 4),
                    "rerank_score": r.get("rerank_score"),
                    "search_type": r.get("search_type", "dense"),
                }
                for r in results
            ],
        }
    except Exception as exc:
        logger.error("Knowledge search failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


import os
import uuid
import json
from pathlib import Path
from typing import List
from fastapi import File, UploadFile
from fastapi.responses import StreamingResponse, FileResponse

class ProcessRequest(BaseModel):
    """Request body for processing uploaded files into vector database."""
    file_ids: List[str] = Field(..., description="List of unique upload file IDs")
    topic: str = Field(..., description="Topic key to index files under")
    chunk_size: int = Field(default=800, ge=100, le=5000)
    chunk_overlap: int = Field(default=150, ge=0, le=1000)


def extract_text_to_markdown(temp_path: Path, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in [".txt", ".md", ".robot", ".resource", ".py"]:
        return temp_path.read_text(encoding="utf-8")
    elif suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(temp_path))
        text_parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
        return "\n\n".join(text_parts)
    elif suffix == ".docx":
        import zipfile
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(temp_path) as docx:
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


@router.post("/upload", summary="Upload documents to knowledge base")
async def upload_files(files: List[UploadFile] = File(...)):
    """
    Upload one or more files, extract their text content,
    and save source-like text files with their original extension.
    """
    upload_dir = Path("./data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []
    for file in files:
        temp_id = f"temp_{uuid.uuid4()}_{file.filename}"
        temp_path = upload_dir / temp_id
        
        # Save uploaded file to temp path
        content = await file.read()
        temp_path.write_bytes(content)
        
        try:
            # Extract and convert content to markdown text
            text_content = extract_text_to_markdown(temp_path, file.filename)
            
            # Preserve Robot/Python source extensions so keyword extraction can parse them.
            base_name = os.path.splitext(file.filename)[0]
            original_suffix = Path(file.filename).suffix.lower()
            output_suffix = original_suffix if original_suffix in [".robot", ".resource", ".py", ".txt", ".md"] else ".md"
            new_filename = f"{base_name}{output_suffix}"
            file_id = f"{uuid.uuid4()}_{new_filename}"
            dest_path = upload_dir / file_id
            
            dest_path.write_text(text_content, encoding="utf-8")
            
            saved_files.append({
                "id": file_id,
                "name": new_filename,
                "original_name": file.filename,
                "size": len(text_content.encode("utf-8")),
                "type": "text/plain"
            })
        except Exception as e:
            logger.error("Failed to convert file %s to markdown: %s", file.filename, e)
            if temp_path.exists():
                temp_path.unlink()
            raise HTTPException(status_code=400, detail=f"Failed to parse file {file.filename}: {str(e)}")
        finally:
            if temp_path.exists():
                temp_path.unlink()
        
    return {"files": saved_files}


@router.post("/process", summary="Process uploaded files (SSE stream)")
async def process_files(request: ProcessRequest):
    """
    Process previously uploaded files: chunk them, generate embeddings,
    and save them to the vector database.
    Streams progress per chunk and file.
    """
    ks = get_knowledge_service()

    async def event_generator():
        try:
            file_paths = []
            for fid in request.file_ids:
                # Basic directory traversal prevention
                safe_fid = os.path.basename(fid)
                fpath = Path("./data/uploads") / safe_fid
                if not fpath.exists():
                    yield f"data: {json.dumps({'type': 'error', 'message': f'File not found: {fid}'})}\n\n"
                    return
                file_paths.append(fpath)

            for event in ks.process_uploaded_files(
                file_paths=file_paths,
                topic=request.topic,
                chunk_size=request.chunk_size,
                chunk_overlap=request.chunk_overlap,
            ):
                yield f"data: {json.dumps(event)}\n\n"

        except Exception as exc:
            logger.error("Error in process_files stream: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/documents", summary="Get list of unique indexed documents")
async def get_indexed_documents():
    """
    Get all unique documents currently stored/indexed in ChromaDB.
    """
    rag = get_rag_service()
    if not rag.is_configured():
        raise HTTPException(status_code=503, detail="RAG service not configured")
        
    try:
        # Get metadatas from rag cache
        metadatas = list(rag._meta_cache.values())
        if not metadatas:
            return []
            
        docs_map = {}
        for meta in metadatas:
            if not meta:
                continue
            file_path = meta.get("file_path")
            source = meta.get("source")
            topic = meta.get("topic", "general")
            
            if not file_path:
                file_path = source or "unknown"
            if not source:
                source = os.path.basename(file_path)
                
            key = file_path
            if key not in docs_map:
                # Resolve is_upload using explicit metadata flag or check paths for backward compatibility
                is_upload_val = meta.get("is_upload")
                if is_upload_val is None:
                    is_upload_val = "uploads" in file_path or "uploads" in str(Path(file_path).parent)
                
                docs_map[key] = {
                    "file_path": file_path,
                    "source": source,
                    "topic": topic,
                    "chunk_count": 0,
                    "total_chunks": meta.get("total_chunks", 1),
                    "is_upload": bool(is_upload_val)
                }
            docs_map[key]["chunk_count"] += 1
            
        return list(docs_map.values())
    except Exception as e:
        logger.error("Failed to get indexed documents: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/clear", summary="Clear all documents from the vector database")
async def clear_knowledge_base() -> Dict[str, str]:
    """
    Remove all indexed documents and chunks from Qdrant and the BM25 index.
    """
    rag = get_rag_service()
    if not rag.is_configured():
        raise HTTPException(status_code=503, detail="RAG service not configured")
    try:
        rag.clear_database()
        return {"status": "success", "message": "Vector database cleared successfully"}
    except Exception as exc:
        logger.error("Failed to clear database: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/documents/view", summary="View document content as text")
async def view_document(file_path: str):
    """
    Return the text content of an indexed document.
    """
    settings = get_settings()
    allowed_roots = [
        Path(settings.knowledge_base_dir).resolve(),
        Path("./data/uploads").resolve(),
    ]
    
    try:
        target_path = Path(file_path).resolve()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid file path format")
        
    is_allowed = False
    for root in allowed_roots:
        try:
            target_path.relative_to(root)
            is_allowed = True
            break
        except ValueError:
            continue
            
    if not is_allowed or not target_path.exists() or not target_path.is_file():
        raise HTTPException(status_code=404, detail="Document not found or access denied")
        
    try:
        content = target_path.read_text(encoding="utf-8")
        return {"content": content, "filename": target_path.name}
    except Exception as e:
        logger.error("Failed to read document %s: %s", file_path, e)
        raise HTTPException(status_code=500, detail=f"Failed to read document: {str(e)}")


@router.get("/documents/download", summary="Download an indexed document")
async def download_document(file_path: str):
    """
    Download a document by its file path, ensuring it is within the allowed directories.
    """
    settings = get_settings()
    allowed_roots = [
        Path(settings.knowledge_base_dir).resolve(),
        Path("./data/uploads").resolve(),
    ]
    
    try:
        target_path = Path(file_path).resolve()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid file path format")
        
    is_allowed = False
    for root in allowed_roots:
        try:
            target_path.relative_to(root)
            is_allowed = True
            break
        except ValueError:
            continue
            
    if not is_allowed or not target_path.exists() or not target_path.is_file():
        raise HTTPException(status_code=404, detail="Document not found or access denied")
        
    return FileResponse(
        path=str(target_path),
        filename=target_path.name,
        media_type="application/octet-stream"
    )
