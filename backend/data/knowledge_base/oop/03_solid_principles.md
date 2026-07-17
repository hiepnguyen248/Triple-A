# SOLID Principles in Python
# Nguyên tắc SOLID trong Python

## Overview / Tổng quan

**SOLID** is an acronym for five design principles that make software more maintainable, flexible, and scalable.

| Letter | Principle | One-liner |
|--------|-----------|-----------|
| **S** | Single Responsibility | One class = one reason to change |
| **O** | Open/Closed | Open for extension, closed for modification |
| **L** | Liskov Substitution | Subclasses must be substitutable for their parent |
| **I** | Interface Segregation | Many specific interfaces > one general interface |
| **D** | Dependency Inversion | Depend on abstractions, not concretions |

---

## S — Single Responsibility Principle (SRP)

> A class should have **one and only one reason to change**.

```python
# ❌ Violates SRP — UserManager does too many things
class UserManagerBad:
    def create_user(self, username: str, email: str) -> dict:
        user = {"username": username, "email": email}
        # Database logic mixed with business logic
        import sqlite3
        conn = sqlite3.connect("users.db")
        conn.execute("INSERT INTO users VALUES (?, ?)", (username, email))
        conn.commit()
        # Email logic mixed in too
        import smtplib
        # send welcome email...
        return user


# ✅ Follows SRP — each class has one responsibility
class UserRepository:
    """Responsible for: database operations for users."""

    def save(self, user: dict) -> None:
        import sqlite3
        conn = sqlite3.connect("users.db")
        conn.execute("INSERT INTO users VALUES (?, ?)",
                     (user["username"], user["email"]))
        conn.commit()

    def find_by_email(self, email: str) -> dict | None:
        # DB query logic
        pass


class EmailService:
    """Responsible for: sending emails."""

    def send_welcome_email(self, email: str) -> None:
        print(f"Sending welcome email to {email}")

    def send_password_reset(self, email: str, token: str) -> None:
        print(f"Sending reset link to {email}")


class UserService:
    """Responsible for: user business logic and orchestration."""

    def __init__(self, repo: UserRepository, email_svc: EmailService):
        self._repo = repo
        self._email_svc = email_svc

    def create_user(self, username: str, email: str) -> dict:
        user = {"username": username, "email": email}
        self._repo.save(user)
        self._email_svc.send_welcome_email(email)
        return user
```

---

## O — Open/Closed Principle (OCP)

> Software entities should be **open for extension** but **closed for modification**.

```python
from abc import ABC, abstractmethod

# ❌ Violates OCP — must modify class to add new discount types
class OrderBad:
    def calculate_discount(self, order_type: str, amount: float) -> float:
        if order_type == "regular":
            return amount * 0.0
        elif order_type == "premium":
            return amount * 0.1
        elif order_type == "vip":
            return amount * 0.2
        # Adding new type requires CHANGING this class


# ✅ Follows OCP — extend by adding new classes, not modifying existing ones
class DiscountStrategy(ABC):
    """Abstract base for discount strategies."""

    @abstractmethod
    def calculate(self, amount: float) -> float: ...


class NoDiscount(DiscountStrategy):
    def calculate(self, amount: float) -> float:
        return 0.0


class PremiumDiscount(DiscountStrategy):
    def calculate(self, amount: float) -> float:
        return amount * 0.10


class VIPDiscount(DiscountStrategy):
    def calculate(self, amount: float) -> float:
        return amount * 0.20


class SeasonalDiscount(DiscountStrategy):
    """New type: just add this class — no existing code modified!"""
    def calculate(self, amount: float) -> float:
        return amount * 0.15


class Order:
    """Closed for modification, open for extension via strategy injection."""

    def __init__(self, amount: float, discount: DiscountStrategy):
        self.amount = amount
        self._discount = discount

    def total(self) -> float:
        return self.amount - self._discount.calculate(self.amount)


order = Order(100.0, VIPDiscount())
print(f"Total: ${order.total():.2f}")  # Total: $80.00

order2 = Order(100.0, SeasonalDiscount())
print(f"Total: ${order2.total():.2f}")  # Total: $85.00
```

---

## L — Liskov Substitution Principle (LSP)

> Subclasses must be **substitutable** for their base classes without breaking functionality.

```python
# ❌ Violates LSP — Square breaks Rectangle's contract
class Rectangle:
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height

    def area(self) -> float:
        return self.width * self.height


class SquareBad(Rectangle):
    """Square violates LSP — it changes the meaning of width/height."""

    def __init__(self, side: float):
        super().__init__(side, side)

    @Rectangle.width.setter
    def width(self, value: float):
        # Setting width also changes height — breaks Rectangle contract!
        self._width = self._height = value


# Code that works for Rectangle breaks for SquareBad
def double_width(rect: Rectangle) -> None:
    rect.width *= 2
    assert rect.area() == rect.width * rect.height  # Fails for Square!


# ✅ Follows LSP — use shared abstraction instead of inheritance
class Shape(ABC):
    @abstractmethod
    def area(self) -> float: ...
    @abstractmethod
    def perimeter(self) -> float: ...


class Rectangle(Shape):
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height

    def area(self) -> float: return self.width * self.height
    def perimeter(self) -> float: return 2 * (self.width + self.height)


class Square(Shape):
    def __init__(self, side: float):
        self.side = side

    def area(self) -> float: return self.side ** 2
    def perimeter(self) -> float: return 4 * self.side


# Both work correctly in code expecting Shape
shapes: list[Shape] = [Rectangle(4, 6), Square(5)]
for s in shapes:
    print(f"{type(s).__name__}: area={s.area()}")
```

---

## I — Interface Segregation Principle (ISP)

> Clients should not be forced to depend on **interfaces they don't use**.

```python
# ❌ Violates ISP — one fat interface forces unnecessary implementations
class WorkerBad(ABC):
    @abstractmethod
    def work(self) -> None: ...
    @abstractmethod
    def eat(self) -> None: ...
    @abstractmethod
    def sleep(self) -> None: ...
    @abstractmethod
    def manage_team(self) -> None: ...  # Not all workers manage!


# ✅ Follows ISP — small, focused interfaces
class Workable(ABC):
    @abstractmethod
    def work(self) -> None: ...


class Eatable(ABC):
    @abstractmethod
    def eat(self) -> None: ...


class Sleepable(ABC):
    @abstractmethod
    def sleep(self) -> None: ...


class Manageable(ABC):
    @abstractmethod
    def manage_team(self) -> None: ...


class HumanWorker(Workable, Eatable, Sleepable):
    """Human implements only what's relevant."""

    def work(self) -> None:
        print("Human working")

    def eat(self) -> None:
        print("Human eating lunch")

    def sleep(self) -> None:
        print("Human sleeping")


class Robot(Workable):
    """Robot only needs to work — no eating or sleeping!"""

    def work(self) -> None:
        print("Robot working 24/7")


class Manager(HumanWorker, Manageable):
    """Manager adds team management to human worker."""

    def manage_team(self) -> None:
        print("Manager reviewing PRs and planning sprints")


# Each class only implements what it needs
robot = Robot()
robot.work()

manager = Manager()
manager.work()
manager.eat()
manager.manage_team()
```

---

## D — Dependency Inversion Principle (DIP)

> Depend on **abstractions**, not on **concretions**.
> High-level modules should not depend on low-level modules.

```python
# ❌ Violates DIP — high-level service directly depends on low-level MySQL
class MySQLDatabase:
    def execute(self, query: str) -> list: ...


class UserServiceBad:
    def __init__(self):
        self.db = MySQLDatabase()  # Hardcoded dependency!

    def get_users(self) -> list:
        return self.db.execute("SELECT * FROM users")


# ✅ Follows DIP — depend on abstract interface
class Database(ABC):
    """Abstraction that high-level modules depend on."""

    @abstractmethod
    def find_all(self, collection: str) -> list[dict]: ...

    @abstractmethod
    def insert(self, collection: str, data: dict) -> str: ...

    @abstractmethod
    def find_by_id(self, collection: str, doc_id: str) -> dict | None: ...


class MySQLDatabase(Database):
    def find_all(self, collection: str) -> list[dict]:
        print(f"MySQL: SELECT * FROM {collection}")
        return []

    def insert(self, collection: str, data: dict) -> str:
        print(f"MySQL: INSERT INTO {collection}")
        return "new_id"

    def find_by_id(self, collection: str, doc_id: str) -> dict | None:
        return None


class MongoDatabase(Database):
    def find_all(self, collection: str) -> list[dict]:
        print(f"MongoDB: {collection}.find({{}})")
        return []

    def insert(self, collection: str, data: dict) -> str:
        print(f"MongoDB: {collection}.insert_one()")
        return "new_id"

    def find_by_id(self, collection: str, doc_id: str) -> dict | None:
        return None


class InMemoryDatabase(Database):
    """For testing — no real database needed."""

    def __init__(self):
        self._store: dict[str, list] = {}

    def find_all(self, collection: str) -> list[dict]:
        return self._store.get(collection, [])

    def insert(self, collection: str, data: dict) -> str:
        self._store.setdefault(collection, []).append(data)
        return str(len(self._store[collection]))

    def find_by_id(self, collection: str, doc_id: str) -> dict | None:
        items = self._store.get(collection, [])
        return next((i for i in items if i.get("id") == doc_id), None)


class UserService:
    """High-level module — depends only on Database abstraction."""

    def __init__(self, db: Database):
        self._db = db  # Injected from outside

    def get_all_users(self) -> list[dict]:
        return self._db.find_all("users")

    def create_user(self, username: str, email: str) -> str:
        return self._db.insert("users", {"username": username, "email": email})


# Inject different implementations without changing UserService
prod_service = UserService(MongoDatabase())
test_service = UserService(InMemoryDatabase())

# Both work identically from UserService's perspective
test_service.create_user("alice", "alice@test.com")
test_service.create_user("bob", "bob@test.com")
print(test_service.get_all_users())
```

---

## Summary: SOLID Quick Reference

```
S — Single Responsibility: Split large classes into focused ones
O — Open/Closed:           Use strategy/template patterns for extensions
L — Liskov Substitution:   Design hierarchies so subtypes ARE the parent
I — Interface Segregation: Multiple small protocols > one large ABC  
D — Dependency Inversion:  Inject abstractions; code to interfaces
```

**Benefits of following SOLID:**
- Easier to test (inject mocks via DIP)
- Easier to extend (OCP prevents regression)
- Easier to understand (SRP reduces cognitive load)
- Easier to refactor (ISP reduces coupling)
