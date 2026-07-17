# Pytest — Python Testing Framework

## 1. Pytest Basics

```bash
pip install pytest pytest-asyncio pytest-cov httpx
```

```python
# test_basics.py
import pytest

# Basic test
def test_addition():
    assert 1 + 1 == 2

def test_string_upper():
    assert "hello".upper() == "HELLO"

# Test with exception
def test_divide_by_zero():
    with pytest.raises(ZeroDivisionError):
        1 / 0

def test_value_error():
    with pytest.raises(ValueError, match="invalid literal"):
        int("not a number")

# Run: pytest test_basics.py -v
```

---

## 2. Fixtures

```python
import pytest
from typing import Generator

# Simple fixture
@pytest.fixture
def sample_user() -> dict:
    return {"id": 1, "username": "alice", "topic": "dsa"}

def test_user_username(sample_user):
    assert sample_user["username"] == "alice"

# Fixture with setup and teardown
@pytest.fixture
def temp_database() -> Generator:
    # Setup
    db = {"users": {}, "sessions": {}}
    print("\nDatabase created")
    
    yield db  # Test runs here
    
    # Teardown
    db.clear()
    print("\nDatabase cleaned up")

def test_save_to_db(temp_database):
    temp_database["users"]["1"] = {"name": "Bob"}
    assert "1" in temp_database["users"]

# Scope: function (default), class, module, session
@pytest.fixture(scope="module")
def llm_client():
    """Shared across all tests in the module."""
    client = {"model": "gemma3:4b", "ready": True}
    yield client

# conftest.py — shared fixtures available to all test files
# conftest.py
@pytest.fixture(scope="session")
def app_settings():
    return {"debug": True, "ollama_url": "http://localhost:11434"}
```

---

## 3. Parametrize

```python
import pytest

# Run same test with multiple inputs
@pytest.mark.parametrize("text,expected", [
    ("hello", "HELLO"),
    ("World", "WORLD"),
    ("python", "PYTHON"),
    ("", ""),
])
def test_uppercase(text, expected):
    assert text.upper() == expected

# Parametrize with IDs
@pytest.mark.parametrize("n,expected", [
    (0, 1),
    (1, 1),
    (5, 120),
    (10, 3628800),
], ids=["zero", "one", "five", "ten"])
def test_factorial(n, expected):
    from math import factorial
    assert factorial(n) == expected

# Multiple parametrize decorators (cartesian product)
@pytest.mark.parametrize("topic", ["dsa", "oop", "database"])
@pytest.mark.parametrize("difficulty", ["beginner", "advanced"])
def test_quiz_generation(topic, difficulty):
    """Tests 6 combinations: 3 topics × 2 difficulties."""
    assert topic in ["dsa", "oop", "database"]
    assert difficulty in ["beginner", "advanced"]
```

---

## 4. Marks & Skipping

```python
import pytest

# Skip test
@pytest.mark.skip(reason="Feature not implemented yet")
def test_future_feature():
    pass

# Skip conditionally
@pytest.mark.skipif(
    condition=True,  # In practice: sys.platform == "win32"
    reason="Not supported on Windows"
)
def test_linux_only():
    pass

# Custom marks — register in pytest.ini or pyproject.toml
# [pytest]
# markers = slow: marks tests as slow

@pytest.mark.slow
def test_model_loading():
    import time
    time.sleep(2)
    assert True

# Run only fast tests: pytest -m "not slow"
# Run only slow tests: pytest -m slow

@pytest.mark.xfail(reason="Known bug, being fixed")
def test_known_bug():
    assert 1 == 2  # Expected to fail
```

---

## 5. Testing FastAPI with TestClient

```python
# test_api.py
import pytest
from fastapi.testclient import TestClient
from main import app  # Your FastAPI app

@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)

class TestTopicsAPI:
    def test_get_all_topics(self, client):
        response = client.get("/api/learn/topics")
        assert response.status_code == 200
        data = response.json()
        assert "topics" in data
        assert len(data["topics"]) > 0

    def test_chat_requires_message(self, client):
        response = client.post("/api/learn/chat", json={})
        assert response.status_code == 422  # Validation error

    def test_chat_with_valid_request(self, client):
        payload = {
            "message": "What is a Python list?",
            "topic": "dsa",
            "use_rag": False,
            "stream": False,
        }
        response = client.post("/api/learn/chat", json=payload)
        # Either 200 OK or 503 if LLM not running
        assert response.status_code in [200, 503]

    def test_invalid_topic_rejected(self, client):
        payload = {"message": "test", "topic": "invalid_topic"}
        response = client.post("/api/learn/chat", json=payload)
        assert response.status_code == 422

class TestKnowledgeAPI:
    def test_get_stats(self, client):
        response = client.get("/api/knowledge/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_documents" in data

    def test_search_knowledge(self, client):
        payload = {"query": "binary search", "topic": "dsa"}
        response = client.post("/api/knowledge/search", json=payload)
        assert response.status_code == 200

# Async test with pytest-asyncio
@pytest.mark.asyncio
async def test_async_endpoint():
    import httpx
    async with httpx.AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
```

---

## 6. Mocking

```python
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

# Mock external service
def test_llm_chat_with_mock():
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content="Mocked response")
    
    with patch("services.llm_service.get_llm_service", return_value=mock_llm):
        from services.learning_service import LearningService
        service = LearningService()
        # Test without real LLM

# Mock async function
@pytest.mark.asyncio
async def test_async_rag_service():
    mock_rag = AsyncMock()
    mock_rag.search_formatted.return_value = "Mocked RAG context"
    
    with patch("services.rag_service.get_rag_service", return_value=mock_rag):
        result = await mock_rag.search_formatted("binary search", top_k=3)
        assert result == "Mocked RAG context"
        mock_rag.search_formatted.assert_called_once_with("binary search", top_k=3)

# Fixture with mock
@pytest.fixture
def mock_mongodb():
    with patch("services.db_service.MongoClient") as mock_client:
        mock_db = MagicMock()
        mock_client.return_value.__getitem__.return_value = mock_db
        yield mock_db
```

---

## 7. Coverage Report

```bash
# Run with coverage
pytest --cov=. --cov-report=html --cov-report=term-missing

# In pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
markers = ["slow: slow tests", "integration: integration tests"]

[tool.coverage.run]
source = ["."]
omit = ["tests/*", "venv/*", "*.pyc"]
```
