# SQL Basics with Python
# Cơ bản về SQL với Python

## What is SQL? / SQL là gì?

**SQL (Structured Query Language)** is the standard language for interacting with relational databases. Python provides built-in support for SQLite via the `sqlite3` module, making it an excellent tool for learning SQL.

**Relational Database Concepts / Khái niệm CSDL quan hệ:**
- **Table** — stores data in rows (records) and columns (fields)
- **Primary Key** — unique identifier for each row
- **Foreign Key** — references a primary key in another table
- **Index** — speeds up queries (like a book index)
- **Transaction** — group of operations that succeed or fail together (ACID)

---

## SQLite with Python / SQLite với Python

```python
import sqlite3
from contextlib import contextmanager

@contextmanager
def get_connection(db_path: str = ":memory:"):
    """Context manager for safe database connection handling."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Access columns by name: row["name"]
    conn.execute("PRAGMA foreign_keys = ON")  # Enable FK constraints
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Create tables
with get_connection("school.db") as conn:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            email       TEXT UNIQUE NOT NULL,
            age         INTEGER CHECK (age >= 0),
            gpa         REAL DEFAULT 0.0,
            enrolled_at TEXT DEFAULT (date('now'))
        );

        CREATE TABLE IF NOT EXISTS courses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT NOT NULL,
            credits     INTEGER NOT NULL DEFAULT 3,
            instructor  TEXT
        );

        CREATE TABLE IF NOT EXISTS enrollments (
            student_id  INTEGER REFERENCES students(id) ON DELETE CASCADE,
            course_id   INTEGER REFERENCES courses(id) ON DELETE CASCADE,
            grade       REAL,
            enrolled_at TEXT DEFAULT (date('now')),
            PRIMARY KEY (student_id, course_id)
        );

        CREATE INDEX IF NOT EXISTS idx_students_email ON students(email);
        CREATE INDEX IF NOT EXISTS idx_enrollments_student ON enrollments(student_id);
    """)
    print("Tables created successfully")
```

---

## CRUD Operations / Thao tác CRUD

```python
import sqlite3

with get_connection("school.db") as conn:
    # ── CREATE (INSERT) ────────────────────────────────────────────────────────
    
    # Single insert with parameters (prevents SQL injection!)
    conn.execute(
        "INSERT INTO students (name, email, age, gpa) VALUES (?, ?, ?, ?)",
        ("Alice Johnson", "alice@school.edu", 20, 3.8)
    )

    # Insert many rows at once
    students_data = [
        ("Bob Smith", "bob@school.edu", 22, 3.2),
        ("Charlie Brown", "charlie@school.edu", 19, 3.6),
        ("Diana Prince", "diana@school.edu", 21, 3.9),
    ]
    conn.executemany(
        "INSERT INTO students (name, email, age, gpa) VALUES (?, ?, ?, ?)",
        students_data
    )

    # Insert and get the new row's ID
    cursor = conn.execute(
        "INSERT INTO courses (title, credits, instructor) VALUES (?, ?, ?)",
        ("Python Programming", 3, "Prof. Van Rossum")
    )
    new_course_id = cursor.lastrowid
    print(f"New course ID: {new_course_id}")

    # ── READ (SELECT) ──────────────────────────────────────────────────────────
    
    # Fetch all rows
    rows = conn.execute("SELECT * FROM students ORDER BY name").fetchall()
    for row in rows:
        print(f"{row['name']} — GPA: {row['gpa']}")

    # Fetch one row
    alice = conn.execute(
        "SELECT * FROM students WHERE email = ?", ("alice@school.edu",)
    ).fetchone()
    print(f"Found: {alice['name']}, age {alice['age']}")

    # Fetch with conditions
    honor_students = conn.execute(
        "SELECT name, gpa FROM students WHERE gpa >= ? ORDER BY gpa DESC",
        (3.5,)
    ).fetchall()

    # ── UPDATE ─────────────────────────────────────────────────────────────────
    
    updated = conn.execute(
        "UPDATE students SET gpa = ? WHERE email = ?",
        (3.95, "alice@school.edu")
    ).rowcount
    print(f"Updated {updated} row(s)")

    # ── DELETE ─────────────────────────────────────────────────────────────────
    
    deleted = conn.execute(
        "DELETE FROM students WHERE age < ?", (18,)
    ).rowcount
    print(f"Deleted {deleted} underage students")
```

---

## JOINs / Phép nối

```python
with get_connection("school.db") as conn:
    # Insert sample enrollment data first
    conn.execute("INSERT INTO enrollments (student_id, course_id, grade) VALUES (1, 1, 92.5)")
    conn.execute("INSERT INTO enrollments (student_id, course_id, grade) VALUES (2, 1, 85.0)")

    # INNER JOIN — only matched rows
    results = conn.execute("""
        SELECT s.name, c.title, e.grade
        FROM students s
        INNER JOIN enrollments e ON s.id = e.student_id
        INNER JOIN courses c ON e.course_id = c.id
        ORDER BY s.name
    """).fetchall()
    for r in results:
        print(f"{r['name']} enrolled in '{r['title']}' — Grade: {r['grade']}")

    # LEFT JOIN — all students, even unenrolled
    results = conn.execute("""
        SELECT s.name, c.title, e.grade
        FROM students s
        LEFT JOIN enrollments e ON s.id = e.student_id
        LEFT JOIN courses c ON e.course_id = c.id
        ORDER BY s.name
    """).fetchall()

    # Self-join — find students with same GPA range
    results = conn.execute("""
        SELECT a.name AS student1, b.name AS student2, a.gpa
        FROM students a
        JOIN students b ON a.id < b.id  -- Avoid duplicates
            AND ABS(a.gpa - b.gpa) < 0.1
        ORDER BY a.gpa DESC
    """).fetchall()
```

---

## Aggregations & GROUP BY

```python
with get_connection("school.db") as conn:
    # Basic aggregations
    stats = conn.execute("""
        SELECT
            COUNT(*)        AS total_students,
            AVG(gpa)        AS avg_gpa,
            MAX(gpa)        AS highest_gpa,
            MIN(gpa)        AS lowest_gpa,
            SUM(gpa)        AS gpa_sum
        FROM students
    """).fetchone()
    print(f"Total: {stats['total_students']}, Avg GPA: {stats['avg_gpa']:.2f}")

    # GROUP BY — aggregate per group
    results = conn.execute("""
        SELECT
            c.title,
            COUNT(e.student_id) AS enrolled_count,
            AVG(e.grade)         AS avg_grade,
            MAX(e.grade)         AS top_grade
        FROM courses c
        LEFT JOIN enrollments e ON c.id = e.course_id
        GROUP BY c.id, c.title
        HAVING COUNT(e.student_id) > 0
        ORDER BY avg_grade DESC
    """).fetchall()
    for r in results:
        print(f"{r['title']}: {r['enrolled_count']} students, avg={r['avg_grade']:.1f}")

    # Window functions (SQLite 3.25+)
    results = conn.execute("""
        SELECT
            name,
            gpa,
            RANK() OVER (ORDER BY gpa DESC)              AS rank,
            DENSE_RANK() OVER (ORDER BY gpa DESC)        AS dense_rank,
            ROW_NUMBER() OVER (ORDER BY gpa DESC)        AS row_num,
            AVG(gpa) OVER ()                             AS overall_avg,
            gpa - AVG(gpa) OVER ()                       AS above_avg_by
        FROM students
    """).fetchall()
```

---

## Subqueries / Truy vấn con

```python
with get_connection("school.db") as conn:
    # Scalar subquery — students above average GPA
    above_avg = conn.execute("""
        SELECT name, gpa
        FROM students
        WHERE gpa > (SELECT AVG(gpa) FROM students)
        ORDER BY gpa DESC
    """).fetchall()

    # EXISTS — students enrolled in at least one course
    enrolled = conn.execute("""
        SELECT name
        FROM students s
        WHERE EXISTS (
            SELECT 1 FROM enrollments e WHERE e.student_id = s.id
        )
    """).fetchall()

    # IN — students in specific courses
    results = conn.execute("""
        SELECT name FROM students
        WHERE id IN (
            SELECT student_id FROM enrollments
            WHERE course_id IN (
                SELECT id FROM courses WHERE credits >= 3
            )
        )
    """).fetchall()

    # CTE (Common Table Expression) — with clause for readability
    results = conn.execute("""
        WITH honor_roll AS (
            SELECT id, name, gpa
            FROM students
            WHERE gpa >= 3.5
        ),
        enrolled_honors AS (
            SELECT hr.name, hr.gpa, COUNT(e.course_id) AS course_count
            FROM honor_roll hr
            LEFT JOIN enrollments e ON hr.id = e.student_id
            GROUP BY hr.id
        )
        SELECT * FROM enrolled_honors ORDER BY gpa DESC
    """).fetchall()
```

---

## Indexes & Query Optimisation / Chỉ mục & tối ưu hóa truy vấn

```python
with get_connection("school.db") as conn:
    # View query plan (EXPLAIN)
    plan = conn.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM students WHERE email = 'alice@school.edu'"
    ).fetchall()
    for step in plan:
        print(step)
    # With index: SEARCH TABLE students USING INDEX idx_students_email
    # Without index: SCAN TABLE students

    # Create composite index for common query patterns
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_students_gpa_age
        ON students(gpa DESC, age)
    """)

    # Full-text search with LIKE (use FTS for production)
    results = conn.execute("""
        SELECT name FROM students
        WHERE name LIKE 'A%'  -- Good: leading literal
    """).fetchall()
    # WARNING: LIKE '%alice%' cannot use B-tree index!

    # Covering index — index contains all needed columns
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_students_covering
        ON students(email, name, gpa)
    """)
```

---

## Transactions / Giao dịch

```python
def transfer_credits(
    conn: sqlite3.Connection,
    from_student: int,
    to_student: int,
    amount: float
) -> None:
    """
    Transfer GPA points atomically.
    All operations succeed or all are rolled back.
    """
    try:
        conn.execute("BEGIN TRANSACTION")
        
        # Check balance
        sender = conn.execute(
            "SELECT gpa FROM students WHERE id = ?", (from_student,)
        ).fetchone()
        if not sender or sender["gpa"] < amount:
            raise ValueError("Insufficient GPA balance")
        
        conn.execute(
            "UPDATE students SET gpa = gpa - ? WHERE id = ?",
            (amount, from_student)
        )
        conn.execute(
            "UPDATE students SET gpa = gpa + ? WHERE id = ?",
            (amount, to_student)
        )
        conn.execute("COMMIT")
        
    except Exception:
        conn.execute("ROLLBACK")
        raise


# ACID Properties:
# A — Atomicity: all or nothing
# C — Consistency: DB stays valid after transaction
# I — Isolation: concurrent transactions don't interfere
# D — Durability: committed data survives crashes
```

---

## Summary: SQL Cheat Sheet

```sql
-- SELECT with all clauses (logical order)
SELECT column1, AGG(column2)
FROM table1
JOIN table2 ON table1.id = table2.fk_id
WHERE condition
GROUP BY column1
HAVING agg_condition
ORDER BY column1 DESC
LIMIT 10 OFFSET 20;

-- Index creation
CREATE INDEX idx_name ON table(column);
CREATE UNIQUE INDEX idx_unique ON table(column);

-- Common aggregate functions
COUNT(*), COUNT(DISTINCT col)
SUM(col), AVG(col), MIN(col), MAX(col)

-- String functions
UPPER(col), LOWER(col), LENGTH(col)
SUBSTR(col, start, len), TRIM(col)
REPLACE(col, old, new), INSTR(col, substr)
```
