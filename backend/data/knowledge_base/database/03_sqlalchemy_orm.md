# SQLAlchemy ORM in Python
# SQLAlchemy ORM trong Python

## What is SQLAlchemy? / SQLAlchemy là gì?

SQLAlchemy is the most popular Python SQL toolkit and ORM (Object-Relational Mapper). It provides two main layers:
1. **Core** — SQL expression language; generates SQL from Python objects
2. **ORM** — Maps Python classes to database tables; work with objects, not SQL strings

---

## Setup and Engine / Cài đặt và Engine

```python
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# SQLite (local file / in-memory)
engine = create_engine("sqlite:///school.db", echo=True)  # echo=True logs all SQL
engine_memory = create_engine("sqlite:///:memory:")

# PostgreSQL
pg_engine = create_engine(
    "postgresql+psycopg2://user:password@localhost:5432/mydb",
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=1800,
)

# MySQL
mysql_engine = create_engine("mysql+pymysql://user:password@localhost/mydb")

# Test connection
with engine.connect() as conn:
    result = conn.execute(text("SELECT 1"))
    print(result.scalar())  # 1
```

---

## Defining Models / Định nghĩa Model

```python
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text,
    ForeignKey, UniqueConstraint, Index, CheckConstraint
)
from sqlalchemy.orm import DeclarativeBase, relationship, Mapped, mapped_column
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, List


class Base(DeclarativeBase):
    """All ORM models inherit from this base class."""
    pass


class User(Base):
    """User model — maps to 'users' table."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        Index("idx_users_username", "username"),
        CheckConstraint("age >= 0", name="ck_users_age"),
    )

    # Modern SQLAlchemy 2.0 style with type annotations
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gpa: Mapped[float] = mapped_column(Float, default=0.0, server_default="0.0")
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        onupdate=func.now()
    )

    # Relationships
    enrollments: Mapped[List["Enrollment"]] = relationship(
        "Enrollment", back_populates="user", cascade="all, delete-orphan"
    )
    courses: Mapped[List["Course"]] = relationship(
        "Course", secondary="enrollments", back_populates="students", viewonly=True
    )

    def __repr__(self) -> str:
        return f"User(id={self.id}, username={self.username!r}, gpa={self.gpa})"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "age": self.age,
            "gpa": self.gpa,
            "is_active": self.is_active,
        }


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    credits: Mapped[int] = mapped_column(Integer, default=3)
    instructor_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    enrollments: Mapped[List["Enrollment"]] = relationship(
        "Enrollment", back_populates="course", cascade="all, delete-orphan"
    )
    students: Mapped[List["User"]] = relationship(
        "User", secondary="enrollments", back_populates="courses", viewonly=True
    )
    instructor: Mapped[Optional["User"]] = relationship("User", foreign_keys=[instructor_id])

    def __repr__(self) -> str:
        return f"Course(id={self.id}, title={self.title!r})"


class Enrollment(Base):
    """Association table with extra data (grade)."""

    __tablename__ = "enrollments"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    grade: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships back to parent models
    user: Mapped["User"] = relationship("User", back_populates="enrollments")
    course: Mapped["Course"] = relationship("Course", back_populates="enrollments")


# Create all tables
Base.metadata.create_all(engine)
```

---

## Sessions and CRUD / Session và CRUD

```python
# Session factory — reuse this throughout your app
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

# Context manager for safe session handling
from contextlib import contextmanager

@contextmanager
def get_session():
    """Provide a transactional scope around database operations."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ── CREATE ─────────────────────────────────────────────────────────────────────

with get_session() as session:
    alice = User(username="alice", email="alice@example.com", age=25, gpa=3.8)
    bob = User(username="bob", email="bob@example.com", age=22)

    session.add(alice)
    session.add_all([bob])  # Add multiple at once
    session.flush()         # Write to DB but don't commit (alice gets an id)
    print(f"Alice's ID: {alice.id}")  # Available after flush

# ── READ ───────────────────────────────────────────────────────────────────────

with get_session() as session:
    # Get by primary key
    user = session.get(User, 1)

    # Simple query
    all_users = session.query(User).all()

    # Filter
    active = session.query(User).filter(User.is_active == True).all()
    alice = session.query(User).filter(User.username == "alice").first()

    # SQLAlchemy 2.0 style with select()
    from sqlalchemy import select
    stmt = select(User).where(User.gpa >= 3.5).order_by(User.gpa.desc())
    honor_students = session.execute(stmt).scalars().all()

    # Scalar query — single value
    count = session.query(User).count()
    max_gpa = session.query(func.max(User.gpa)).scalar()

# ── UPDATE ─────────────────────────────────────────────────────────────────────

with get_session() as session:
    alice = session.query(User).filter(User.username == "alice").first()
    if alice:
        alice.gpa = 3.95           # Change attribute directly
        alice.bio = "ML Engineer"  # session tracks changes automatically
    # Changes committed at end of context manager

    # Bulk update (more efficient for many rows)
    session.query(User).filter(User.gpa < 2.0).update({"is_active": False})

# ── DELETE ─────────────────────────────────────────────────────────────────────

with get_session() as session:
    user = session.get(User, 5)
    if user:
        session.delete(user)  # Cascade deletes enrollments too

    # Bulk delete
    session.query(User).filter(User.is_active == False).delete()
```

---

## Advanced Queries / Truy vấn nâng cao

```python
from sqlalchemy import and_, or_, not_, func, case, literal_column

with get_session() as session:
    # Complex filter
    results = (
        session.query(User)
        .filter(
            and_(
                User.is_active == True,
                or_(User.age < 25, User.gpa > 3.7)
            )
        )
        .order_by(User.gpa.desc())
        .limit(10)
        .offset(0)
        .all()
    )

    # JOIN
    results = (
        session.query(User, Course, Enrollment.grade)
        .join(Enrollment, User.id == Enrollment.user_id)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(Enrollment.grade >= 80)
        .all()
    )
    for user, course, grade in results:
        print(f"{user.username} enrolled in {course.title} — Grade: {grade}")

    # Relationship-based join (cleaner)
    results = (
        session.query(User)
        .join(User.enrollments)
        .join(Enrollment.course)
        .filter(Course.credits >= 3)
        .distinct()
        .all()
    )

    # Aggregation
    from sqlalchemy import func
    stats = (
        session.query(
            Course.title,
            func.count(Enrollment.user_id).label("student_count"),
            func.avg(Enrollment.grade).label("avg_grade"),
        )
        .outerjoin(Course.enrollments)
        .group_by(Course.id)
        .having(func.count(Enrollment.user_id) > 0)
        .order_by(func.avg(Enrollment.grade).desc())
        .all()
    )

    # Subquery
    from sqlalchemy import select
    avg_subq = select(func.avg(User.gpa)).scalar_subquery()
    above_avg = session.query(User).filter(User.gpa > avg_subq).all()

    # Eager loading — avoid N+1 problem
    from sqlalchemy.orm import joinedload, selectinload, subqueryload
    
    # Load users with their enrollments in a single query
    users_with_enrollments = (
        session.query(User)
        .options(joinedload(User.enrollments).joinedload(Enrollment.course))
        .filter(User.is_active == True)
        .all()
    )
    for user in users_with_enrollments:
        for enr in user.enrollments:
            print(f"{user.username} → {enr.course.title}")  # No extra queries!
```

---

## Database Migrations with Alembic / Di cư cơ sở dữ liệu với Alembic

```bash
# Install
pip install alembic

# Initialise alembic in your project
alembic init alembic

# Configure alembic.ini: set sqlalchemy.url
# Configure alembic/env.py: set target_metadata = Base.metadata

# Generate a migration (auto-detect changes)
alembic revision --autogenerate -m "add_user_phone_column"

# Run pending migrations
alembic upgrade head

# Rollback one version
alembic downgrade -1

# View migration history
alembic history

# View current version
alembic current
```

```python
# Example migration file: alembic/versions/001_add_phone.py
def upgrade():
    op.add_column("users", sa.Column("phone", sa.String(20), nullable=True))
    op.create_index("idx_users_phone", "users", ["phone"], unique=True)

def downgrade():
    op.drop_index("idx_users_phone")
    op.drop_column("users", "phone")
```

---

## FastAPI Integration Pattern / Tích hợp với FastAPI

```python
from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session

app = FastAPI()

def get_db():
    """FastAPI dependency for database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/users/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="User not found")
    return user.to_dict()


@app.post("/users/")
def create_user(username: str, email: str, db: Session = Depends(get_db)):
    user = User(username=username, email=email)
    db.add(user)
    db.commit()
    db.refresh(user)  # Reload to get server-generated values
    return user.to_dict()
```

---

## Summary

| Task | SQLAlchemy Code |
|------|----------------|
| Define model | `class User(Base): ...` |
| Create tables | `Base.metadata.create_all(engine)` |
| Get session | `SessionLocal()` |
| Insert | `session.add(obj); session.commit()` |
| Query all | `session.query(Model).all()` |
| Filter | `.filter(Model.field == value)` |
| Join | `.join(Model.relationship)` |
| Update | `obj.field = value; session.commit()` |
| Delete | `session.delete(obj); session.commit()` |
| Eager load | `.options(joinedload(Model.rel))` |
