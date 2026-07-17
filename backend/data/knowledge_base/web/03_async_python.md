# Async Python & asyncio

## 1. asyncio Fundamentals

```python
import asyncio

# Basic coroutine
async def fetch_data(url: str) -> str:
    await asyncio.sleep(1)  # Simulates I/O wait (non-blocking)
    return f"Data from {url}"

# Run a single coroutine
result = asyncio.run(fetch_data("http://example.com"))

# Run multiple concurrently
async def main():
    # Sequential: 3 seconds total
    r1 = await fetch_data("url1")  # 1s
    r2 = await fetch_data("url2")  # 1s
    r3 = await fetch_data("url3")  # 1s

    # Concurrent: ~1 second total
    r1, r2, r3 = await asyncio.gather(
        fetch_data("url1"),
        fetch_data("url2"),
        fetch_data("url3"),
    )
    print(r1, r2, r3)

asyncio.run(main())
```

---

## 2. async/await in FastAPI

```python
from fastapi import FastAPI
import httpx
import asyncio

app = FastAPI()

# Async endpoint (preferred for I/O operations)
@app.get("/topics/{topic_id}")
async def get_topic(topic_id: str):
    # Non-blocking database call
    topic = await db.fetch_one("SELECT * FROM topics WHERE id = ?", topic_id)
    return topic

# Sync endpoint (ok for CPU-bound tasks, runs in thread pool)
@app.get("/compute")
def compute_heavy():
    import time
    time.sleep(2)  # Blocks thread, but FastAPI handles it
    return {"result": "done"}

# Async HTTP calls with httpx
@app.get("/external")
async def call_external():
    async with httpx.AsyncClient() as client:
        response = await client.get("http://api.example.com/data")
        return response.json()
```

---

## 3. Async Generators — Streaming

```python
from fastapi.responses import StreamingResponse
import asyncio
import json

async def token_stream(message: str):
    """Simulate LLM token streaming."""
    words = message.split()
    for word in words:
        yield word + " "
        await asyncio.sleep(0.05)  # Simulate generation delay

async def sse_generator(message: str):
    """Server-Sent Events generator."""
    async for token in token_stream(message):
        data = json.dumps({"chunk": token})
        yield f"data: {data}\n\n"
    yield "data: [DONE]\n\n"

@app.post("/stream")
async def stream_response(request: dict):
    message = request.get("message", "Hello World")
    return StreamingResponse(
        sse_generator(message),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

---

## 4. Background Tasks

```python
from fastapi import BackgroundTasks

async def send_notification(user_id: str, message: str):
    """Background task — runs after response is sent."""
    await asyncio.sleep(0.1)  # Simulate async email sending
    print(f"Notification sent to {user_id}: {message}")

async def log_to_db(action: str, data: dict):
    """Log usage to database in background."""
    await asyncio.sleep(0.05)
    print(f"Logged: {action} — {data}")

@app.post("/quiz/submit")
async def submit_quiz(
    submission: dict,
    background_tasks: BackgroundTasks,
):
    result = {"score": 8, "total": 10}
    
    # Queue background tasks (run after response)
    background_tasks.add_task(
        send_notification,
        user_id=submission["user_id"],
        message=f"You scored {result['score']}/10!"
    )
    background_tasks.add_task(
        log_to_db,
        action="quiz_submit",
        data={"user": submission["user_id"], **result}
    )
    
    return result  # Response sent immediately
```

---

## 5. asyncio Patterns

```python
import asyncio

# Timeout
async def with_timeout():
    try:
        result = await asyncio.wait_for(
            fetch_data("slow_url"),
            timeout=5.0
        )
    except asyncio.TimeoutError:
        print("Request timed out!")
        return None

# Semaphore (rate limiting)
async def rate_limited_fetch():
    sem = asyncio.Semaphore(5)  # Max 5 concurrent requests
    
    async def fetch_with_limit(url):
        async with sem:
            return await fetch_data(url)
    
    urls = [f"http://example.com/{i}" for i in range(20)]
    results = await asyncio.gather(*[fetch_with_limit(u) for u in urls])
    return results

# Queue for producer-consumer
async def producer_consumer():
    queue = asyncio.Queue(maxsize=10)
    
    async def producer():
        for i in range(20):
            await queue.put(f"item_{i}")
            await asyncio.sleep(0.01)
    
    async def consumer(id: int):
        while True:
            item = await queue.get()
            await asyncio.sleep(0.1)  # Process item
            print(f"Consumer {id} processed: {item}")
            queue.task_done()
    
    consumers = [asyncio.create_task(consumer(i)) for i in range(3)]
    await producer()
    await queue.join()  # Wait until all items processed
    for c in consumers:
        c.cancel()
```
