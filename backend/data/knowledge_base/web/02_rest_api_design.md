# REST API Design & HTTP Fundamentals

## 1. HTTP Fundamentals

```
HTTP Request:
  Method  URL              Version
  GET     /api/users/123   HTTP/1.1
  Host: localhost:8000
  Authorization: Bearer <token>
  Content-Type: application/json
  
  {"name": "Alice"}   ← Body (for POST/PUT)

HTTP Response:
  HTTP/1.1 200 OK
  Content-Type: application/json
  
  {"id": 123, "name": "Alice"}
```

### HTTP Methods (CRUD mapping)
```
GET    /topics          → List all topics           (Read)
GET    /topics/{id}     → Get specific topic        (Read)
POST   /topics          → Create new topic          (Create)
PUT    /topics/{id}     → Replace topic fully       (Update)
PATCH  /topics/{id}     → Partial update            (Update)
DELETE /topics/{id}     → Delete topic              (Delete)
```

### HTTP Status Codes
```python
# 2xx Success
200 OK           - Request succeeded
201 Created      - Resource created (use with POST)
204 No Content   - Success, no body (use with DELETE)

# 4xx Client Error
400 Bad Request  - Invalid request data
401 Unauthorized - Not authenticated
403 Forbidden    - Authenticated but not authorized
404 Not Found    - Resource doesn't exist
409 Conflict     - Resource already exists
422 Unprocessable Entity - Validation failed

# 5xx Server Error
500 Internal Server Error - Unexpected server error
503 Service Unavailable   - Server temporarily unavailable
```

---

## 2. REST Principles

```python
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import Optional

app = FastAPI()

# RESTful resource: /topics
# ✅ Nouns for resources, not verbs
# ✅ Plural for collections
# ❌ /getTopics, /createTopic, /deleteTopicById

class Topic(BaseModel):
    id: str
    name: str
    description: str

topics = {}

# Collection endpoint
@app.get("/topics", response_model=list[Topic])
async def list_topics(
    skip: int = 0,
    limit: int = 20,
    search: Optional[str] = None,
):
    """GET /topics — returns paginated list."""
    result = list(topics.values())
    if search:
        result = [t for t in result if search.lower() in t.name.lower()]
    return result[skip : skip + limit]

# Item endpoint
@app.get("/topics/{topic_id}", response_model=Topic)
async def get_topic(topic_id: str):
    """GET /topics/{id} — returns single item."""
    if topic_id not in topics:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Topic '{topic_id}' not found"
        )
    return topics[topic_id]

@app.post("/topics", response_model=Topic, status_code=status.HTTP_201_CREATED)
async def create_topic(topic: Topic):
    """POST /topics — creates new resource."""
    if topic.id in topics:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Topic '{topic.id}' already exists"
        )
    topics[topic.id] = topic
    return topic

@app.patch("/topics/{topic_id}", response_model=Topic)
async def update_topic(topic_id: str, updates: dict):
    """PATCH /topics/{id} — partial update."""
    if topic_id not in topics:
        raise HTTPException(status_code=404, detail="Not found")
    topic = topics[topic_id]
    updated = topic.copy(update=updates)
    topics[topic_id] = updated
    return updated

@app.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(topic_id: str):
    """DELETE /topics/{id} — removes resource."""
    if topic_id not in topics:
        raise HTTPException(status_code=404, detail="Not found")
    del topics[topic_id]
    # 204: no return body
```

---

## 3. Authentication

### API Key Authentication
```python
from fastapi import Security, HTTPException
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
VALID_API_KEYS = {"key-123", "key-456"}

async def verify_api_key(api_key: str = Security(api_key_header)):
    if api_key not in VALID_API_KEYS:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return api_key

@app.get("/protected", dependencies=[Depends(verify_api_key)])
async def protected_route():
    return {"message": "You have access!"}
```

### JWT Authentication
```python
import jwt
from datetime import datetime, timedelta
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

SECRET_KEY = "your-secret-key-here"
ALGORITHM = "HS256"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def create_access_token(data: dict, expires_minutes: int = 60) -> str:
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(minutes=expires_minutes)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"user_id": payload["sub"], "username": payload["username"]}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

@app.post("/token")
async def login(form: OAuth2PasswordRequestForm = Depends()):
    # In real app: verify against database
    if form.username == "admin" and form.password == "secret":
        token = create_access_token({"sub": "user_1", "username": form.username})
        return {"access_token": token, "token_type": "bearer"}
    raise HTTPException(status_code=401, detail="Wrong credentials")

@app.get("/me")
async def get_me(user: dict = Depends(get_current_user)):
    return user
```

---

## 4. CORS & Middleware

```python
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
import time

# CORS — allow frontend to call API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://myapp.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Gzip compression for large responses
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Custom middleware — request logging + timing
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        elapsed = time.time() - start
        response.headers["X-Process-Time"] = f"{elapsed:.3f}s"
        print(f"{request.method} {request.url.path} → {response.status_code} ({elapsed:.3f}s)")
        return response

app.add_middleware(TimingMiddleware)
```

---

## 5. API Versioning

```python
from fastapi import APIRouter

# Version 1
v1 = APIRouter(prefix="/api/v1")

@v1.get("/topics")
async def get_topics_v1():
    return {"version": "v1", "topics": [...]}

# Version 2 (breaking changes)
v2 = APIRouter(prefix="/api/v2")

@v2.get("/topics")
async def get_topics_v2():
    return {"version": "v2", "data": {"topics": [...], "meta": {"total": 10}}}

app.include_router(v1)
app.include_router(v2)
```

---

## 6. Testing REST APIs

```python
from fastapi.testclient import TestClient
import pytest

client = TestClient(app)

def test_get_topics():
    response = client.get("/topics")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_create_topic():
    payload = {"id": "test", "name": "Test Topic", "description": "For testing"}
    response = client.post("/topics", json=payload)
    assert response.status_code == 201
    assert response.json()["id"] == "test"

def test_topic_not_found():
    response = client.get("/topics/nonexistent")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

def test_protected_route_no_key():
    response = client.get("/protected")
    assert response.status_code == 403

def test_protected_route_with_key():
    response = client.get("/protected", headers={"X-API-Key": "key-123"})
    assert response.status_code == 200
```
