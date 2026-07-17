# FastAPI Basics — Modern Python Web Framework

## Giới thiệu

**FastAPI** là web framework Python hiện đại, hiệu suất cao, dựa trên **Pydantic** và **Starlette**. Tự động sinh OpenAPI docs, hỗ trợ async/await, type hints.

```bash
pip install fastapi uvicorn[standard] pydantic
```

---

## 1. Your First FastAPI App

```python
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional

app = FastAPI(
    title="Python Learning API",
    description="API for learning Python programming",
    version="1.0.0",
)

# --- Models ---
class Topic(BaseModel):
    id: str
    name: str
    description: str
    difficulty: int  # 1-5

class TopicCreate(BaseModel):
    name: str
    description: str
    difficulty: int = 3

# --- In-memory DB (demo) ---
topics_db: dict[str, Topic] = {
    "dsa": Topic(id="dsa", name="DSA", description="Data Structures & Algorithms", difficulty=3),
    "oop": Topic(id="oop", name="OOP", description="Object-Oriented Programming", difficulty=2),
}

# --- Endpoints ---
@app.get("/")
async def root():
    return {"message": "Python Learning Hub API", "version": "1.0.0"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/topics", response_model=list[Topic])
async def get_topics():
    return list(topics_db.values())

@app.get("/topics/{topic_id}", response_model=Topic)
async def get_topic(topic_id: str):
    if topic_id not in topics_db:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Topic '{topic_id}' not found")
    return topics_db[topic_id]

@app.post("/topics", response_model=Topic, status_code=201)
async def create_topic(topic_data: TopicCreate):
    topic_id = topic_data.name.lower().replace(" ", "_")
    topic = Topic(id=topic_id, **topic_data.dict())
    topics_db[topic_id] = topic
    return topic

# Run: uvicorn main:app --reload --port 8000
# Docs: http://localhost:8000/docs
```

---

## 2. Path, Query & Body Parameters

```python
from fastapi import Query, Path, Body
from typing import Annotated

@app.get("/topics/{topic_id}/questions")
async def get_questions(
    # Path parameter with validation
    topic_id: Annotated[str, Path(description="Topic ID", min_length=2)],
    
    # Query parameters with defaults and validation
    difficulty: Annotated[int, Query(ge=1, le=5, description="Difficulty 1-5")] = 3,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    search: Optional[str] = None,
):
    """
    Get questions for a topic with optional filtering.
    
    - **topic_id**: The topic identifier (path param)
    - **difficulty**: Filter by difficulty level 1-5 (query param)
    - **limit**: Max questions to return (query param)
    - **search**: Search term (optional query param)
    """
    return {
        "topic_id": topic_id,
        "difficulty": difficulty,
        "limit": limit,
        "search": search,
        "questions": [],  # Would fetch from DB
    }

# Multiple path params
@app.get("/users/{user_id}/topics/{topic_id}")
async def get_user_topic_progress(user_id: int, topic_id: str):
    return {"user_id": user_id, "topic_id": topic_id, "progress": 45}
```

---

## 3. Request & Response Models

```python
from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional
from datetime import datetime
from enum import Enum

class DifficultyLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000,
                         description="User's message")
    topic: str = Field(default="general",
                       description="Learning topic")
    use_rag: bool = Field(default=True,
                          description="Use knowledge base context")
    session_id: Optional[str] = Field(default=None)

    @validator("topic")
    def validate_topic(cls, v):
        valid = {"dsa", "oop", "database", "llm_ai", "web", "automation", "general"}
        if v not in valid:
            raise ValueError(f"Invalid topic. Must be one of: {valid}")
        return v

    class Config:
        schema_extra = {
            "example": {
                "message": "Explain binary search",
                "topic": "dsa",
                "use_rag": True,
            }
        }

class ChatResponse(BaseModel):
    session_id: str
    message: str
    topic: str
    model_used: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

# Usage in endpoint
@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    return ChatResponse(
        session_id=request.session_id or "new_session",
        message="Response from AI...",
        topic=request.topic,
        model_used="gemma3:4b",
    )
```

---

## 4. Dependency Injection

```python
from fastapi import Depends, Header, HTTPException
from functools import lru_cache

# Settings dependency
class Settings:
    def __init__(self):
        self.ollama_url = "http://localhost:11434"
        self.model = "gemma3:4b"

@lru_cache()
def get_settings() -> Settings:
    return Settings()

# Authentication dependency
async def get_current_user(
    authorization: Annotated[str | None, Header()] = None
) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ")[1]
    # In real app: validate JWT token
    if token != "dev-token-123":
        raise HTTPException(status_code=403, detail="Invalid token")
    return {"user_id": "user_123", "username": "learner"}

# Database dependency
async def get_db():
    """Yield a database session and ensure it's closed after request."""
    from pymongo import MongoClient
    client = MongoClient("mongodb://localhost:27017/")
    try:
        db = client["python_learning"]
        yield db
    finally:
        client.close()

# Use dependencies in endpoints
@app.get("/profile")
async def get_profile(
    current_user: Annotated[dict, Depends(get_current_user)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    return {
        "user": current_user,
        "model": settings.model,
    }

@app.get("/my-progress")
async def my_progress(
    current_user: Annotated[dict, Depends(get_current_user)],
    db=Depends(get_db),
):
    progress = db.progress.find_one({"user_id": current_user["user_id"]})
    return progress or {"topics": {}}
```

---

## 5. Routers — Organizing Large Apps

```python
# routes/learn.py
from fastapi import APIRouter

router = APIRouter(prefix="/api/learn", tags=["Learning"])

@router.post("/chat")
async def learn_chat(request: ChatRequest):
    return {"response": "..."}

@router.get("/topics")
async def get_topics():
    return {"topics": [...]}

# routes/quiz.py
quiz_router = APIRouter(prefix="/api/quiz", tags=["Quiz"])

@quiz_router.post("/generate")
async def generate_quiz(topic: str, difficulty: str = "intermediate"):
    return {"questions": [...]}

# main.py
from fastapi import FastAPI
from routes.learn import router as learn_router
from routes.quiz import quiz_router

app = FastAPI()
app.include_router(learn_router)
app.include_router(quiz_router)
```

---

## 6. Error Handling

```python
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

# Standard HTTP exceptions
@app.get("/topics/{topic_id}")
async def get_topic(topic_id: str):
    if topic_id not in topics_db:
        raise HTTPException(
            status_code=404,
            detail={"message": f"Topic '{topic_id}' not found",
                    "available": list(topics_db.keys())}
        )
    return topics_db[topic_id]

# Custom exception class
class LLMNotAvailableError(Exception):
    def __init__(self, model: str):
        self.model = model

# Custom exception handler
@app.exception_handler(LLMNotAvailableError)
async def llm_error_handler(request, exc: LLMNotAvailableError):
    return JSONResponse(
        status_code=503,
        content={
            "error": "LLM_NOT_AVAILABLE",
            "message": f"Model '{exc.model}' is not available. Is Ollama running?",
            "hint": f"Run: ollama pull {exc.model}",
        }
    )

# Validation error handler
@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "VALIDATION_ERROR",
            "details": exc.errors(),
        }
    )
```

---

## 7. Streaming Responses (SSE)

```python
from fastapi.responses import StreamingResponse
import asyncio
import json

@app.post("/chat/stream")
async def stream_chat(request: ChatRequest):
    """Stream AI response as Server-Sent Events."""
    
    async def generate():
        try:
            # Simulate streaming from LLM
            llm = ChatOllama(model="gemma3:4b")
            messages = [HumanMessage(content=request.message)]
            
            async for chunk in llm.astream(messages):
                if chunk.content:
                    data = json.dumps({"chunk": chunk.content})
                    yield f"data: {data}\n\n"
            
            yield "data: [DONE]\n\n"
        
        except Exception as e:
            error = json.dumps({"error": str(e)})
            yield f"data: {error}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        }
    )
```

---

## 8. Lifespan — Startup & Shutdown

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup resources."""
    # STARTUP
    print("Starting Python Learning Hub...")
    
    # Initialize services
    from services.llm_service import get_llm_service
    llm = get_llm_service()
    llm.configure(base_url="http://localhost:11434", model="gemma3:4b")
    print("LLM service ready")
    
    # Seed knowledge base
    from services.knowledge_service import get_knowledge_service
    kb = get_knowledge_service()
    await kb.seed_if_empty()
    print("Knowledge base ready")
    
    yield  # App runs here
    
    # SHUTDOWN
    print("Shutting down...")
    from services.db_service import get_db_service
    db = get_db_service()
    if db:
        db.close()

app = FastAPI(title="Python Learning Hub", lifespan=lifespan)
```

---

## Tóm tắt

| Feature | Code |
|---------|------|
| Basic endpoint | `@app.get("/path")` |
| Path params | `async def f(id: str)` |
| Query params | `query: int = Query(default=10)` |
| Request body | `class Model(BaseModel)` |
| Dependency injection | `Depends(get_db)` |
| Router grouping | `APIRouter(prefix="/api/...")` |
| Error handling | `raise HTTPException(404, detail=...)` |
| Streaming | `StreamingResponse(generator())` |
| Startup/shutdown | `@asynccontextmanager async def lifespan(app)` |
