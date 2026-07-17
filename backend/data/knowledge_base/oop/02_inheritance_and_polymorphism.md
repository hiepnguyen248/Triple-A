# Inheritance and Polymorphism in Python
# Kế thừa và Đa hình trong Python

## Inheritance / Kế thừa

Inheritance allows a **child class** to acquire attributes and methods from a **parent class**, enabling code reuse and hierarchical relationships.

```python
class Animal:
    """Base class for all animals."""

    def __init__(self, name: str, species: str):
        self.name = name
        self.species = species
        self._energy = 100

    def eat(self, food: str) -> str:
        self._energy += 10
        return f"{self.name} eats {food}"

    def speak(self) -> str:
        return f"{self.name} makes a sound"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r})"


class Dog(Animal):
    """Dog inherits from Animal."""

    def __init__(self, name: str, breed: str):
        # Call parent's __init__ first
        super().__init__(name=name, species="Canis familiaris")
        self.breed = breed
        self.tricks = []

    def speak(self) -> str:
        """Override parent method."""
        return f"{self.name} says: Woof!"

    def learn_trick(self, trick: str) -> None:
        self.tricks.append(trick)

    def perform(self) -> str:
        if not self.tricks:
            return f"{self.name} doesn't know any tricks yet"
        return f"{self.name} performs: {', '.join(self.tricks)}"


class Cat(Animal):
    """Cat inherits from Animal."""

    def __init__(self, name: str, indoor: bool = True):
        super().__init__(name=name, species="Felis catus")
        self.indoor = indoor

    def speak(self) -> str:
        return f"{self.name} says: Meow!"

    def purr(self) -> str:
        return f"{self.name} purrs contentedly..."


# Usage
dog = Dog("Rex", "German Shepherd")
cat = Cat("Whiskers")

print(dog.speak())    # Rex says: Woof!
print(cat.speak())    # Whiskers says: Meow!
print(dog.eat("kibble"))  # Rex eats kibble (inherited from Animal)
print(repr(dog))      # Dog(name='Rex')

dog.learn_trick("sit")
dog.learn_trick("shake")
print(dog.perform())  # Rex performs: sit, shake

# isinstance / issubclass
print(isinstance(dog, Dog))     # True
print(isinstance(dog, Animal))  # True (Dog IS-A Animal)
print(isinstance(dog, Cat))     # False
print(issubclass(Dog, Animal))  # True
print(issubclass(Cat, Animal))  # True
```

---

## Method Resolution Order (MRO) / Thứ tự phân giải phương thức

Python uses the **C3 Linearisation** algorithm to determine which class's method to call in the case of multiple inheritance.

```python
class A:
    def method(self):
        return "A"

class B(A):
    def method(self):
        return f"B → {super().method()}"

class C(A):
    def method(self):
        return f"C → {super().method()}"

class D(B, C):
    def method(self):
        return f"D → {super().method()}"

# MRO: D → B → C → A
print(D.__mro__)
# (<class 'D'>, <class 'B'>, <class 'C'>, <class 'A'>, <class 'object'>)

d = D()
print(d.method())  # D → B → C → A
# super() in B calls C (not A!) because C comes before A in MRO
```

---

## Multiple Inheritance with Mixins / Đa kế thừa với Mixins

**Mixins** are small, focused classes that add specific behaviour to other classes without being a "standalone" class.

```python
class JSONMixin:
    """Mixin to add JSON serialisation to any class."""

    def to_json(self) -> str:
        import json
        return json.dumps(self.__dict__, default=str, indent=2)

    @classmethod
    def from_json(cls, json_str: str):
        import json
        data = json.loads(json_str)
        obj = cls.__new__(cls)
        obj.__dict__.update(data)
        return obj


class LoggingMixin:
    """Mixin to add logging to any class."""

    def log(self, message: str) -> None:
        import logging
        logger = logging.getLogger(self.__class__.__name__)
        logger.info("[%s] %s", self.__class__.__name__, message)


class TimestampMixin:
    """Mixin to add created_at/updated_at timestamps."""

    from datetime import datetime

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from datetime import datetime
        self.created_at = datetime.utcnow().isoformat()
        self.updated_at = None

    def touch(self):
        from datetime import datetime
        self.updated_at = datetime.utcnow().isoformat()


class User(JSONMixin, LoggingMixin, TimestampMixin):
    """User model with multiple mixins."""

    def __init__(self, username: str, email: str):
        super().__init__()  # Triggers TimestampMixin.__init__ via MRO
        self.username = username
        self.email = email

    def update_email(self, new_email: str) -> None:
        old = self.email
        self.email = new_email
        self.touch()
        self.log(f"Email updated from {old} to {new_email}")


user = User("alice", "alice@example.com")
print(user.to_json())    # JSON representation
user.update_email("alice@new.com")
print(user.created_at)
```

---

## Polymorphism / Đa hình

Polymorphism allows objects of different types to be treated through the same interface.

### Method Overriding

```python
class Shape:
    def area(self) -> float:
        raise NotImplementedError("Subclasses must implement area()")

    def perimeter(self) -> float:
        raise NotImplementedError("Subclasses must implement perimeter()")

    def describe(self) -> str:
        return (
            f"{self.__class__.__name__}: "
            f"area={self.area():.2f}, perimeter={self.perimeter():.2f}"
        )


class Circle(Shape):
    def __init__(self, radius: float):
        self.radius = radius

    def area(self) -> float:
        import math
        return math.pi * self.radius ** 2

    def perimeter(self) -> float:
        import math
        return 2 * math.pi * self.radius


class Rectangle(Shape):
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height

    def area(self) -> float:
        return self.width * self.height

    def perimeter(self) -> float:
        return 2 * (self.width + self.height)


class Triangle(Shape):
    def __init__(self, a: float, b: float, c: float):
        self.a, self.b, self.c = a, b, c

    def area(self) -> float:
        s = (self.a + self.b + self.c) / 2
        return (s * (s - self.a) * (s - self.b) * (s - self.c)) ** 0.5

    def perimeter(self) -> float:
        return self.a + self.b + self.c


# Polymorphic behaviour — same interface, different implementations
shapes: list[Shape] = [
    Circle(5),
    Rectangle(4, 6),
    Triangle(3, 4, 5),
]

for shape in shapes:
    print(shape.describe())

# Circle: area=78.54, perimeter=31.42
# Rectangle: area=24.00, perimeter=20.00
# Triangle: area=6.00, perimeter=12.00

total_area = sum(shape.area() for shape in shapes)
print(f"Total area: {total_area:.2f}")
```

---

## Duck Typing / Gõ vịt

Python uses **duck typing**: "If it walks like a duck and quacks like a duck, it's a duck." No formal interface needed.

```python
class PDFReport:
    def render(self, data: dict) -> bytes:
        return b"PDF content"


class HTMLReport:
    def render(self, data: dict) -> str:
        return "<html>...</html>"


class JSONReport:
    def render(self, data: dict) -> str:
        import json
        return json.dumps(data)


def generate_report(renderer, data: dict):
    """
    Works with ANY object that has a render() method.
    No need for a common base class or interface.
    """
    return renderer.render(data)


data = {"title": "Sales Report", "total": 50000}
for renderer in [PDFReport(), HTMLReport(), JSONReport()]:
    result = generate_report(renderer, data)
    print(type(result), repr(result)[:50])
```

---

## Abstract Base Classes (ABC) / Lớp cơ sở trừu tượng

For explicit contracts (similar to interfaces in Java/C#):

```python
from abc import ABC, abstractmethod

class PaymentProcessor(ABC):
    """Abstract base class defining the payment processor interface."""

    @abstractmethod
    def charge(self, amount: float, currency: str) -> dict:
        """Process a payment charge."""
        ...

    @abstractmethod
    def refund(self, transaction_id: str, amount: float) -> dict:
        """Process a refund."""
        ...

    def validate_amount(self, amount: float) -> bool:
        """Concrete method — shared by all subclasses."""
        return amount > 0

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Abstract property — must be implemented."""
        ...


class StripeProcessor(PaymentProcessor):
    @property
    def provider_name(self) -> str:
        return "Stripe"

    def charge(self, amount: float, currency: str) -> dict:
        return {"provider": "stripe", "amount": amount, "status": "success"}

    def refund(self, transaction_id: str, amount: float) -> dict:
        return {"provider": "stripe", "transaction": transaction_id, "refunded": amount}


class PayPalProcessor(PaymentProcessor):
    @property
    def provider_name(self) -> str:
        return "PayPal"

    def charge(self, amount: float, currency: str) -> dict:
        return {"provider": "paypal", "amount": amount, "status": "completed"}

    def refund(self, transaction_id: str, amount: float) -> dict:
        return {"provider": "paypal", "transaction": transaction_id, "refunded": amount}


# Cannot instantiate abstract class
try:
    p = PaymentProcessor()  # TypeError!
except TypeError as e:
    print(e)

# Usage
processors: list[PaymentProcessor] = [StripeProcessor(), PayPalProcessor()]
for proc in processors:
    result = proc.charge(99.99, "USD")
    print(f"{proc.provider_name}: {result}")
```

---

## Protocol (Structural Subtyping — Python 3.8+)

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class Drawable(Protocol):
    """Structural type — any class with a draw() method is Drawable."""
    def draw(self) -> None: ...
    def get_color(self) -> str: ...


class Circle:
    def draw(self) -> None:
        print("Drawing a circle")
    def get_color(self) -> str:
        return "red"


class Square:
    def draw(self) -> None:
        print("Drawing a square")
    def get_color(self) -> str:
        return "blue"


def render_all(drawables: list[Drawable]) -> None:
    for item in drawables:
        print(f"Color: {item.get_color()}")
        item.draw()


items: list[Drawable] = [Circle(), Square()]
render_all(items)

# isinstance check works with @runtime_checkable
print(isinstance(Circle(), Drawable))  # True
```

---

## Summary

| Feature | Use Case |
|---------|----------|
| **Single Inheritance** | IS-A relationship, code reuse |
| **Multiple Inheritance** | Combine behaviours from multiple parents |
| **Mixins** | Add specific functionality without IS-A |
| **super()** | Call parent class methods cleanly |
| **Method Overriding** | Customise inherited behaviour |
| **Duck Typing** | Flexible, interface-based design |
| **ABC** | Enforce interface contracts explicitly |
| **Protocol** | Structural subtyping without inheritance |
