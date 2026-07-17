# RAG Pipeline — Retrieval-Augmented Generation
# Pipeline RAG — Tạo sinh được tăng cường bởi truy xuất

## What is RAG? / RAG là gì?

**Retrieval-Augmented Generation (RAG)** is an AI architecture that enhances LLM responses by retrieving relevant information from a knowledge base at query time.

Instead of relying solely on what the LLM "memorised" during training, RAG provides the model with **real, up-to-date context** from your own documents.

```
                    ┌─────────────────────────────────────────────┐
                    │              RAG PIPELINE                   │
                    └─────────────────────────────────────────────┘

User Query ──→ [Embed Query] ──→ [Vector Search] ──→ [Top-K Docs]
                    ↓                                      ↓
              [Query Vector]                    [Retrieved Context]
                                                           ↓
                                              [Prompt = Query + Context]
                                                           ↓
                                                    [LLM Generate]
                                                           ↓
                                                    [Final Answer]
```

---

## Step 1: Document Loading / Tải tài liệu

```python
from pathlib import Path
import re

def load_markdown_files(directory: str) -> list[dict]:
    """Load all Markdown files from a directory."""
    documents = []
    for path in Path(directory).rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        documents.append({
            "text": text,
            "metadata": {
                "source": path.name,
                "path": str(path),
                "topic": path.parent.name,
            }
        })
    return documents


# Load PDFs using pypdf
from pypdf import PdfReader

def load_pdf(path: str) -> str:
    reader = PdfReader(path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text


# Load web pages
import httpx
from bs4 import BeautifulSoup

def load_webpage(url: str) -> str:
    response = httpx.get(url, timeout=10.0)
    soup = BeautifulSoup(response.text, "html.parser")
    # Remove scripts and styles
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)
```

---

## Step 2: Text Chunking / Chia nhỏ văn bản

Chunking is critical — too large loses precision, too small loses context.

```python
def chunk_by_tokens(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """
    Split text into overlapping chunks.
    
    Overlap ensures context isn't lost at chunk boundaries.
    
    Args:
        text: Input text to chunk.
        chunk_size: Target characters per chunk.
        overlap: Characters to repeat between adjacent chunks.
    
    Returns:
        List of text chunks.
    """
    chunks = []
    start = 0
    text = text.strip()
    
    while start < len(text):
        end = start + chunk_size
        
        # Try to break at a natural boundary (paragraph, sentence)
        if end < len(text):
            # Look for paragraph break
            para_break = text.rfind("\n\n", start, end)
            if para_break > start + chunk_size // 2:
                end = para_break
            else:
                # Look for sentence boundary
                sent_break = text.rfind(". ", start, end)
                if sent_break > start + chunk_size // 2:
                    end = sent_break + 1
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        start = end - overlap
        if start >= len(text):
            break
    
    return chunks


def chunk_by_markdown_sections(text: str, max_size: int = 1200) -> list[str]:
    """
    Split Markdown documents at heading boundaries.
    Preserves section context in each chunk.
    """
    # Split at markdown headings
    sections = re.split(r"(?=^#{1,3} )", text, flags=re.MULTILINE)
    chunks = []
    
    for section in sections:
        section = section.strip()
        if not section:
            continue
        
        if len(section) <= max_size:
            chunks.append(section)
        else:
            # Section too large — sub-chunk it
            sub_chunks = chunk_by_tokens(section, max_size, overlap=100)
            chunks.extend(sub_chunks)
    
    return chunks


# Test chunking
sample_text = """
# Introduction to Python

Python is a high-level, interpreted programming language known for its simplicity.

## Variables and Types

Variables in Python are dynamically typed...
""" * 5

chunks = chunk_by_markdown_sections(sample_text)
print(f"Created {len(chunks)} chunks")
for i, chunk in enumerate(chunks):
    print(f"Chunk {i+1}: {len(chunk)} chars — {chunk[:50]}...")
```

---

## Step 3: Embeddings / Vector hoá

```python
import numpy as np
import httpx

def embed_text(text: str, model: str = "nomic-embed-text") -> list[float]:
    """Embed text using Ollama's local embedding model."""
    response = httpx.post(
        "http://localhost:11434/api/embed",
        json={"model": model, "input": text},
        timeout=30.0
    )
    return response.json()["embeddings"][0]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    a = np.array(vec_a)
    b = np.array(vec_b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


# Semantic similarity example
query = "How do I sort a list in Python?"
doc1 = "Python provides built-in sorted() function and list.sort() method."
doc2 = "The weather in Hanoi is hot today."

q_vec = embed_text(query)
d1_vec = embed_text(doc1)
d2_vec = embed_text(doc2)

print(f"Query ↔ Doc1 similarity: {cosine_similarity(q_vec, d1_vec):.4f}")  # High ~0.85
print(f"Query ↔ Doc2 similarity: {cosine_similarity(q_vec, d2_vec):.4f}")  # Low ~0.20
```

---

## Step 4: Vector Store with ChromaDB

```python
import chromadb
from chromadb.api.types import EmbeddingFunction

class OllamaEmbeddingFunction(EmbeddingFunction):
    def __init__(self, model: str = "nomic-embed-text"):
        self.model = model

    def __call__(self, input: list[str]) -> list[list[float]]:
        embeddings = []
        for text in input:
            vec = embed_text(text, self.model)
            embeddings.append(vec)
        return embeddings


# Setup ChromaDB
client = chromadb.PersistentClient(path="./rag_data")
embedding_fn = OllamaEmbeddingFunction()

collection = client.get_or_create_collection(
    name="knowledge_base",
    embedding_function=embedding_fn,
    metadata={"hnsw:space": "cosine"}
)

# Index documents
def index_documents(documents: list[dict]) -> None:
    """Add documents to ChromaDB collection."""
    for i, doc in enumerate(documents):
        chunks = chunk_by_markdown_sections(doc["text"])
        
        for j, chunk in enumerate(chunks):
            doc_id = f"{doc['metadata']['source']}_chunk{j}"
            
            # Check if already indexed (idempotent)
            existing = collection.get(ids=[doc_id], include=[])
            if existing["ids"]:
                continue
            
            collection.add(
                documents=[chunk],
                ids=[doc_id],
                metadatas=[{
                    **doc["metadata"],
                    "chunk_index": j,
                }]
            )
    
    print(f"Collection now has {collection.count()} chunks")


# Query the vector store
def retrieve(query: str, top_k: int = 5, topic: str = None) -> list[dict]:
    """Retrieve top-k relevant chunks for a query."""
    where = {"topic": topic} if topic else None
    
    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"]
    )
    
    hits = []
    for i, doc_id in enumerate(results["ids"][0]):
        hits.append({
            "id": doc_id,
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "similarity": 1 - results["distances"][0][i],
        })
    
    return hits
```

---

## Step 5: Generation with Context / Tạo sinh với ngữ cảnh

```python
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage

llm = ChatOllama(model="gemma3:4b", temperature=0.3)

def rag_query(user_question: str, topic: str = None) -> str:
    """
    Full RAG pipeline: retrieve → augment → generate.
    
    Args:
        user_question: The user's question.
        topic: Optional topic filter for retrieval.
    
    Returns:
        LLM-generated answer grounded in retrieved context.
    """
    # Step 1: Retrieve relevant context
    hits = retrieve(user_question, top_k=5, topic=topic)
    
    if not hits:
        context = "No relevant context found in knowledge base."
    else:
        context_parts = []
        for i, hit in enumerate(hits, 1):
            context_parts.append(
                f"[Source {i}: {hit['metadata'].get('source', 'unknown')}]\n"
                f"{hit['text']}"
            )
        context = "\n\n---\n\n".join(context_parts)
    
    # Step 2: Build augmented prompt
    system_prompt = f"""You are a helpful Python tutor. Answer the user's question 
based on the following retrieved context from our knowledge base.

If the context contains the answer, use it. 
If not, answer from your general knowledge but indicate it's not from the knowledge base.

RETRIEVED CONTEXT:
{context}
"""
    
    # Step 3: Generate response
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_question),
    ]
    
    response = llm.invoke(messages)
    return response.content


# Usage
answer = rag_query("How does merge sort work?", topic="dsa")
print(answer)
```

---

## Advanced RAG Techniques / Kỹ thuật RAG nâng cao

### HyDE — Hypothetical Document Embeddings

```python
def hyde_retrieve(query: str, top_k: int = 5) -> list[dict]:
    """
    HyDE: Generate a hypothetical answer first, then embed it for retrieval.
    Often retrieves more relevant chunks than embedding the query directly.
    """
    # Generate hypothetical answer
    hyp_response = llm.invoke([
        HumanMessage(content=f"Write a brief technical answer to: {query}")
    ])
    hypothetical_answer = hyp_response.content
    
    # Embed the hypothetical answer (not the original query)
    hits = retrieve(hypothetical_answer, top_k=top_k)
    return hits
```

### Re-ranking

```python
def rerank_results(query: str, hits: list[dict], top_k: int = 3) -> list[dict]:
    """
    Use LLM to re-rank retrieved results by relevance.
    More accurate than vector similarity alone.
    """
    if len(hits) <= top_k:
        return hits
    
    docs_text = "\n\n".join([
        f"[{i+1}] {h['text'][:300]}" for i, h in enumerate(hits)
    ])
    
    response = llm.invoke([
        SystemMessage(content="Rank documents by relevance to the query. Output only numbers."),
        HumanMessage(content=f"Query: {query}\n\nDocuments:\n{docs_text}\n\nRank (best first, top {top_k}):"),
    ])
    
    # Parse ranking (simplified)
    try:
        ranks = [int(n.strip()) - 1 for n in response.content.split(",")]
        return [hits[r] for r in ranks if 0 <= r < len(hits)][:top_k]
    except Exception:
        return hits[:top_k]
```

---

## RAG Evaluation / Đánh giá RAG

```python
# Key RAG metrics:
# 1. Faithfulness — Is the answer supported by retrieved context?
# 2. Answer Relevance — Does the answer address the question?
# 3. Context Recall — Was relevant info retrieved?
# 4. Context Precision — Is the retrieved info relevant?

def evaluate_faithfulness(answer: str, context: str) -> float:
    """Simple LLM-based faithfulness check."""
    response = llm.invoke([
        SystemMessage(content="Rate faithfulness 0-10. Output only a number."),
        HumanMessage(content=f"Context: {context}\n\nAnswer: {answer}\n\nFaithfulness score:")
    ])
    try:
        return float(response.content.strip()) / 10
    except ValueError:
        return 0.5
```

---

## Summary: RAG Pipeline Steps

| Step | Task | Tool |
|------|------|------|
| 1. Load | Read source files | Python pathlib, pypdf, httpx |
| 2. Chunk | Split into pieces | Custom chunker, RecursiveTextSplitter |
| 3. Embed | Vectorise chunks | Ollama `nomic-embed-text` |
| 4. Store | Save to vector DB | ChromaDB, FAISS, Pinecone |
| 5. Retrieve | Find relevant chunks | Cosine similarity search |
| 6. Augment | Build prompt with context | f-strings, templates |
| 7. Generate | LLM response | Ollama, OpenAI, Claude |
| 8. Evaluate | Measure quality | RAGAS, custom metrics |
