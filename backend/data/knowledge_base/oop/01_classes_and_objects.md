# Classes and Objects in Python
# Lớp và Đối tượng trong Python

## What is OOP? / OOP là gì?

**Object-Oriented Programming (OOP)** is a paradigm that organises code around **objects** — instances of **classes** that bundle data (attributes) and behaviour (methods) together.

The four pillars of OOP are:
1. **Encapsulation** — bundling data and methods, hiding implementation details
2. **Inheritance** — deriving new classes from existing ones
3. **Polymorphism** — different classes responding to the same interface
4. **Abstraction** — hiding complexity behind simple interfaces

---

## Defining a Class / Định nghĩa một lớp

```python
class BankAccount:
    """
    A simple bank account class demonstrating OOP fundamentals.
    
    Attributes:
        owner (str): Account holder's name.
        balance (float): Current account balance.
        _transaction_count (int): Protected — track number of transactions.
        __account_number (str): Private — not accessible outside class.
    """

    # Class attribute — shared across ALL instances
    bank_name = "Python Bank"
    _interest_rate = 0.05  # "Protected" by convention

    def __init__(self, owner: str, initial_balance: float = 0.0) -> None:
        """
        Constructor — called when creating a new instance.
        
        Args:
            owner: Account holder's name.
            initial_balance: Starting balance (default 0).
        """
        # Instance attributes — unique to each object
        self.owner = owner
        self.balance = initial_balance
        self._transaction_count = 0      # "Protected" by convention
        self.__account_number = self._generate_account_number()  # "Private" (name-mangled)

    @staticmethod
    def _generate_account_number() -> str:
        """Generate a pseudo-random account number."""
        import random
        return f"ACC-{random.randint(100000, 999999)}"

    # ── Instance Methods ───────────────────────────────────────────────────────

    def deposit(self, amount: float) -> float:
        """
        Deposit money into the account.
        
        Args:
            amount: Amount to deposit (must be positive).
            
        Returns:
            New balance after deposit.
            
        Raises:
            ValueError: If amount is not positive.
        """
        if amount <= 0:
            raise ValueError(f"Deposit amount must be positive, got {amount}")
        self.balance += amount
        self._transaction_count += 1
        return self.balance

    def withdraw(self, amount: float) -> float:
        """
        Withdraw money from the account.
        
        Raises:
            ValueError: If amount is negative or exceeds balance.
        """
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive")
        if amount > self.balance:
            raise ValueError(f"Insufficient funds. Balance: {self.balance}, Requested: {amount}")
        self.balance -= amount
        self._transaction_count += 1
        return self.balance

    def get_statement(self) -> str:
        """Return account summary string."""
        return (
            f"Account: {self.__account_number}\n"
            f"Owner: {self.owner}\n"
            f"Balance: ${self.balance:.2f}\n"
            f"Transactions: {self._transaction_count}"
        )

    # ── Class Methods ──────────────────────────────────────────────────────────

    @classmethod
    def set_interest_rate(cls, rate: float) -> None:
        """
        Update the interest rate for ALL accounts.
        Class methods receive the class (cls) as first argument.
        """
        if not 0 <= rate <= 1:
            raise ValueError("Interest rate must be between 0 and 1")
        cls._interest_rate = rate

    @classmethod
    def from_dict(cls, data: dict) -> "BankAccount":
        """
        Alternative constructor — create account from a dictionary.
        Factory method pattern using classmethod.
        """
        return cls(
            owner=data["owner"],
            initial_balance=data.get("balance", 0.0)
        )

    # ── Static Methods ─────────────────────────────────────────────────────────

    @staticmethod
    def validate_amount(amount: float) -> bool:
        """
        Static method — no access to class or instance.
        Used for utility functions logically related to the class.
        """
        return isinstance(amount, (int, float)) and amount > 0

    # ── Dunder Methods ─────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        """
        Unambiguous representation — for developers.
        Should ideally be valid Python to recreate the object.
        """
        return f"BankAccount(owner={self.owner!r}, initial_balance={self.balance})"

    def __str__(self) -> str:
        """Human-readable representation — for end users."""
        return f"BankAccount[{self.owner}] = ${self.balance:.2f}"

    def __eq__(self, other: object) -> bool:
        """Equality comparison — compare by owner and balance."""
        if not isinstance(other, BankAccount):
            return NotImplemented
        return self.owner == other.owner and self.balance == other.balance

    def __lt__(self, other: "BankAccount") -> bool:
        """Less-than — enables sorting by balance."""
        return self.balance < other.balance

    def __add__(self, other: "BankAccount") -> "BankAccount":
        """Merge two accounts — returns new account with combined balance."""
        return BankAccount(
            owner=f"{self.owner} & {other.owner}",
            initial_balance=self.balance + other.balance
        )

    def __len__(self) -> int:
        """Return transaction count as the 'length' of the account."""
        return self._transaction_count

    def __bool__(self) -> bool:
        """Account is truthy if it has a positive balance."""
        return self.balance > 0


# ── Usage Example ──────────────────────────────────────────────────────────────

acc1 = BankAccount("Alice", 1000.0)
acc2 = BankAccount("Bob", 500.0)

acc1.deposit(200.0)
acc1.withdraw(150.0)

print(str(acc1))             # BankAccount[Alice] = $1050.00
print(repr(acc1))            # BankAccount(owner='Alice', initial_balance=1050.0)
print(acc1.get_statement())  # Full statement
print(len(acc1))             # 2 (transactions)
print(bool(acc2))            # True (positive balance)

# Sorting accounts by balance
accounts = [acc2, acc1]
accounts.sort()  # Uses __lt__
print([str(a) for a in accounts])

# Alternative constructor
acc3 = BankAccount.from_dict({"owner": "Charlie", "balance": 750.0})
print(acc3)
```

---

## Properties — Getter, Setter, Deleter / Thuộc tính có kiểm soát

```python
class Temperature:
    """Demonstrates Python property decorator for controlled attribute access."""

    def __init__(self, celsius: float = 0.0):
        self._celsius = celsius  # Store internally in Celsius

    @property
    def celsius(self) -> float:
        """Getter — access like an attribute."""
        return self._celsius

    @celsius.setter
    def celsius(self, value: float) -> None:
        """Setter — validate before storing."""
        if value < -273.15:
            raise ValueError(f"Temperature below absolute zero: {value}°C")
        self._celsius = value

    @celsius.deleter
    def celsius(self) -> None:
        """Deleter — called with `del obj.celsius`."""
        self._celsius = 0.0

    @property
    def fahrenheit(self) -> float:
        """Computed property — no separate storage needed."""
        return self._celsius * 9 / 5 + 32

    @fahrenheit.setter
    def fahrenheit(self, value: float) -> None:
        self.celsius = (value - 32) * 5 / 9  # Goes through celsius setter

    @property
    def kelvin(self) -> float:
        return self._celsius + 273.15

    def __repr__(self) -> str:
        return f"Temperature({self._celsius}°C / {self.fahrenheit}°F / {self.kelvin}K)"


t = Temperature(100)
print(t)               # Temperature(100°C / 212.0°F / 373.15K)
t.fahrenheit = 32      # Set via Fahrenheit
print(t.celsius)       # 0.0
del t.celsius          # Reset to 0
```

---

## Dataclasses — Modern Python Classes

```python
from dataclasses import dataclass, field
from typing import ClassVar

@dataclass(order=True, frozen=False)
class Point:
    """
    2D point using dataclass.
    @dataclass auto-generates __init__, __repr__, __eq__.
    order=True: generates __lt__, __le__, __gt__, __ge__.
    frozen=True: makes immutable (generates __hash__).
    """
    x: float
    y: float
    label: str = ""                    # Default value
    history: list = field(default_factory=list)  # Mutable default — use field()
    
    # ClassVar — not included in __init__
    dimensions: ClassVar[int] = 2

    def distance_to(self, other: "Point") -> float:
        """Euclidean distance to another point."""
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5

    def __post_init__(self):
        """Called after __init__ — for validation or post-processing."""
        if not self.label:
            self.label = f"({self.x}, {self.y})"


p1 = Point(1.0, 2.0)
p2 = Point(4.0, 6.0, label="destination")
print(p1)                       # Point(x=1.0, y=2.0, label='(1.0, 2.0)', history=[])
print(p1.distance_to(p2))       # 5.0
print(p1 < p2)                  # True (compares by x, then y)
print(Point.dimensions)         # 2
```

---

## __slots__ — Memory Optimisation

```python
class SlottedPoint:
    """
    Using __slots__ prevents dynamic attribute creation and reduces memory.
    Typically 30-50% less memory per instance.
    """
    __slots__ = ('x', 'y')  # Only these attributes allowed

    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y

# Memory comparison
import sys
regular_point = type('Point', (), {'__init__': lambda s, x, y: (setattr(s,'x',x), setattr(s,'y',y))})(1, 2)
slotted_point = SlottedPoint(1, 2)

# __slots__ objects cannot have arbitrary attributes added
try:
    slotted_point.z = 3  # AttributeError!
except AttributeError as e:
    print(e)  # 'SlottedPoint' object has no attribute 'z'
```

---

## Summary of Key Dunder Methods

| Method | Purpose | Example |
|--------|---------|---------|
| `__init__` | Constructor | `obj = MyClass(x)` |
| `__repr__` | Developer repr | `repr(obj)` |
| `__str__` | User string | `str(obj)`, `print(obj)` |
| `__eq__` | Equality | `obj1 == obj2` |
| `__lt__`, `__le__` etc. | Ordering | `obj1 < obj2`, `sorted()` |
| `__len__` | Length | `len(obj)` |
| `__bool__` | Truthiness | `if obj:` |
| `__add__` | Addition | `obj1 + obj2` |
| `__contains__` | Membership | `item in obj` |
| `__iter__` | Iteration | `for item in obj:` |
| `__getitem__` | Subscript | `obj[key]` |
| `__setitem__` | Assignment | `obj[key] = val` |
| `__enter__/exit__` | Context manager | `with obj:` |
| `__call__` | Callable | `obj()` |
| `__hash__` | Hashing | `hash(obj)`, dict keys |
| `__del__` | Destructor | When GC collects object |
