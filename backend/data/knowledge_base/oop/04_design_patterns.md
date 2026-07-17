# Design Patterns in Python
# Các mẫu thiết kế trong Python

## Introduction / Giới thiệu

Design patterns are reusable solutions to commonly occurring problems in software design. They are categorised into:
- **Creational** — How objects are created (Factory, Singleton, Builder)
- **Structural** — How objects are composed (Decorator, Adapter, Facade)
- **Behavioural** — How objects communicate (Observer, Strategy, Command)

---

## Singleton Pattern / Mẫu Singleton

Ensures a class has **only one instance** and provides a global access point.

```python
import threading

class DatabaseConnection:
    """
    Thread-safe Singleton for database connection management.
    Ensures only one connection pool is created.
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:  # Thread-safe double-checked locking
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self, dsn: str = "sqlite:///app.db"):
        if self._initialized:
            return  # Skip re-initialisation
        self.dsn = dsn
        self._connection = None
        self._initialized = True
        print(f"DatabaseConnection initialised with {dsn}")

    def connect(self):
        if not self._connection:
            self._connection = f"Connection({self.dsn})"
        return self._connection

    @classmethod
    def reset(cls):
        """For testing — reset the singleton."""
        cls._instance = None


# Both variables point to the SAME instance
db1 = DatabaseConnection("postgresql://localhost/mydb")
db2 = DatabaseConnection("anything")  # dsn ignored — already initialised

print(db1 is db2)      # True
print(id(db1) == id(db2))  # True


# Modern approach using a module-level variable (Pythonic Singleton)
_connection_pool = None

def get_connection_pool():
    global _connection_pool
    if _connection_pool is None:
        _connection_pool = "ConnectionPool()"
    return _connection_pool
```

---

## Factory Pattern / Mẫu Factory

Creates objects without specifying the exact class to create.

```python
from abc import ABC, abstractmethod

# ── Products ───────────────────────────────────────────────────────────────────

class Notification(ABC):
    @abstractmethod
    def send(self, recipient: str, message: str) -> bool: ...

    @abstractmethod
    def preview(self, message: str) -> str: ...


class EmailNotification(Notification):
    def send(self, recipient: str, message: str) -> bool:
        print(f"Email → {recipient}: {message}")
        return True

    def preview(self, message: str) -> str:
        return f"[EMAIL] {message[:50]}..."


class SMSNotification(Notification):
    def send(self, recipient: str, message: str) -> bool:
        print(f"SMS → {recipient}: {message[:160]}")
        return True

    def preview(self, message: str) -> str:
        return f"[SMS] {message[:160]}"


class PushNotification(Notification):
    def send(self, recipient: str, message: str) -> bool:
        print(f"Push → {recipient}: {message}")
        return True

    def preview(self, message: str) -> str:
        return f"[PUSH] {message[:100]}"


# ── Simple Factory ─────────────────────────────────────────────────────────────

class NotificationFactory:
    """Simple Factory — centralises object creation logic."""

    _registry = {
        "email": EmailNotification,
        "sms": SMSNotification,
        "push": PushNotification,
    }

    @classmethod
    def create(cls, notification_type: str) -> Notification:
        creator = cls._registry.get(notification_type.lower())
        if not creator:
            raise ValueError(
                f"Unknown notification type: {notification_type}. "
                f"Available: {list(cls._registry.keys())}"
            )
        return creator()

    @classmethod
    def register(cls, name: str, notification_class: type) -> None:
        """Allow extending with new types without modifying factory."""
        cls._registry[name] = notification_class


# Usage
notif = NotificationFactory.create("email")
notif.send("alice@example.com", "Welcome to Python Learning Hub!")

# Register a new type without modifying factory
class SlackNotification(Notification):
    def send(self, recipient: str, message: str) -> bool:
        print(f"Slack → #{recipient}: {message}")
        return True
    def preview(self, message: str) -> str:
        return f"[SLACK] {message}"

NotificationFactory.register("slack", SlackNotification)
slack = NotificationFactory.create("slack")
slack.send("general", "New user joined!")
```

---

## Observer Pattern / Mẫu Observer

Defines a one-to-many dependency so that when one object changes state, all its dependants are notified.

```python
from typing import Protocol

class Observer(Protocol):
    """Any object with an update() method can be an observer."""
    def update(self, event: str, data: dict) -> None: ...


class EventEmitter:
    """
    Observable subject — maintains a list of observers and notifies them.
    Also called: Publisher, Subject, Observable.
    """

    def __init__(self):
        self._observers: dict[str, list] = {}

    def subscribe(self, event: str, observer) -> None:
        """Register an observer for an event type."""
        self._observers.setdefault(event, []).append(observer)

    def unsubscribe(self, event: str, observer) -> None:
        """Remove an observer."""
        if event in self._observers:
            self._observers[event].remove(observer)

    def emit(self, event: str, data: dict) -> None:
        """Notify all observers registered for the event."""
        for observer in self._observers.get(event, []):
            observer.update(event, data)


# Concrete observers
class EmailNotifier:
    def update(self, event: str, data: dict) -> None:
        print(f"[Email] Event '{event}': sending email to {data.get('email')}")


class LoggingService:
    def update(self, event: str, data: dict) -> None:
        print(f"[Log] {event}: {data}")


class AnalyticsService:
    def __init__(self):
        self.events = []

    def update(self, event: str, data: dict) -> None:
        self.events.append({"event": event, "data": data})
        print(f"[Analytics] Recorded event: {event}")


# Usage
emitter = EventEmitter()
email_notifier = EmailNotifier()
logger = LoggingService()
analytics = AnalyticsService()

emitter.subscribe("user.registered", email_notifier)
emitter.subscribe("user.registered", logger)
emitter.subscribe("user.registered", analytics)
emitter.subscribe("user.login", logger)
emitter.subscribe("user.login", analytics)

emitter.emit("user.registered", {"email": "alice@example.com", "username": "alice"})
emitter.emit("user.login", {"user_id": "123", "ip": "192.168.1.1"})
print(analytics.events)
```

---

## Strategy Pattern / Mẫu Strategy

Defines a family of algorithms, encapsulates each one, and makes them interchangeable.

```python
from typing import Protocol

class SortStrategy(Protocol):
    def sort(self, data: list) -> list: ...


class BubbleSortStrategy:
    def sort(self, data: list) -> list:
        arr = data.copy()
        for i in range(len(arr)):
            for j in range(0, len(arr) - i - 1):
                if arr[j] > arr[j + 1]:
                    arr[j], arr[j + 1] = arr[j + 1], arr[j]
        return arr


class QuickSortStrategy:
    def sort(self, data: list) -> list:
        if len(data) <= 1:
            return data
        pivot = data[len(data) // 2]
        return (
            self.sort([x for x in data if x < pivot]) +
            [x for x in data if x == pivot] +
            self.sort([x for x in data if x > pivot])
        )


class BuiltinSortStrategy:
    def sort(self, data: list) -> list:
        return sorted(data)


class DataProcessor:
    """Context that uses a sorting strategy."""

    def __init__(self, strategy: SortStrategy = None):
        self._strategy = strategy or BuiltinSortStrategy()

    def set_strategy(self, strategy: SortStrategy) -> None:
        self._strategy = strategy

    def process(self, data: list) -> list:
        return self._strategy.sort(data)


data = [64, 25, 12, 22, 11]
processor = DataProcessor()
print(processor.process(data))  # [11, 12, 22, 25, 64]

processor.set_strategy(BubbleSortStrategy())
print(processor.process(data))  # [11, 12, 22, 25, 64]
```

---

## Decorator Pattern / Mẫu Decorator

Adds responsibilities to objects dynamically without modifying their class.

```python
from functools import wraps
import time
import logging

# ── Python decorator as Decorator Pattern ─────────────────────────────────────

def retry(max_attempts: int = 3, delay: float = 1.0, exceptions: tuple = (Exception,)):
    """Retry decorator — retry on failure."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    if attempt == max_attempts:
                        raise
                    print(f"Attempt {attempt} failed: {exc}. Retrying in {delay}s...")
                    time.sleep(delay)
        return wrapper
    return decorator


def cache(func):
    """Simple memoization decorator."""
    _cache = {}
    @wraps(func)
    def wrapper(*args):
        if args not in _cache:
            _cache[args] = func(*args)
        return _cache[args]
    return wrapper


def log_calls(logger_name: str = None):
    """Log function calls with arguments and return values."""
    def decorator(func):
        log = logging.getLogger(logger_name or func.__module__)
        @wraps(func)
        def wrapper(*args, **kwargs):
            log.debug("Calling %s(%s, %s)", func.__name__, args, kwargs)
            result = func(*args, **kwargs)
            log.debug("%s returned %s", func.__name__, result)
            return result
        return wrapper
    return decorator


# Usage — stack multiple decorators
@retry(max_attempts=3, delay=0.1, exceptions=(ValueError,))
@log_calls()
@cache
def fetch_user(user_id: int) -> dict:
    """Simulate a flaky API call."""
    import random
    if random.random() < 0.3:
        raise ValueError("Network error!")
    return {"id": user_id, "name": f"User {user_id}"}


# ── Class-based Decorator Pattern ─────────────────────────────────────────────

class TimedOperation:
    """Wraps another operation and times its execution."""

    def __init__(self, operation):
        self._operation = operation
        self.last_duration = None

    def execute(self, *args, **kwargs):
        start = time.perf_counter()
        result = self._operation.execute(*args, **kwargs)
        self.last_duration = time.perf_counter() - start
        print(f"Executed in {self.last_duration*1000:.2f}ms")
        return result

    def __getattr__(self, name):
        """Proxy other attribute access to wrapped operation."""
        return getattr(self._operation, name)
```

---

## Summary of Design Patterns

| Pattern | Category | Purpose | Python Tool |
|---------|----------|---------|-------------|
| **Singleton** | Creational | One instance only | Module-level var / `__new__` |
| **Factory** | Creational | Create objects without specifying class | Class methods, registry dict |
| **Builder** | Creational | Step-by-step object construction | Method chaining |
| **Observer** | Behavioural | Event-driven notification | Event bus, callbacks |
| **Strategy** | Behavioural | Interchangeable algorithms | `Protocol`, dependency injection |
| **Command** | Behavioural | Encapsulate actions | Callable objects, functools |
| **Decorator** | Structural | Add behaviour dynamically | Python `@decorator` syntax |
| **Adapter** | Structural | Make incompatible interfaces work together | Wrapper classes |
| **Facade** | Structural | Simplify complex subsystem | Single entry-point class |
| **Repository** | Architectural | Abstract data access | ABC with multiple DB backends |
