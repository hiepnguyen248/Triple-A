# MongoDB with Python (PyMongo)
# MongoDB với Python (PyMongo)

## What is MongoDB? / MongoDB là gì?

MongoDB is a **document-oriented NoSQL database** that stores data in flexible, JSON-like documents (BSON format). Unlike relational databases, there is no fixed schema — each document in a collection can have different fields.

**Key MongoDB Concepts / Khái niệm chính:**
- **Database** → Database (SQLite/MySQL)
- **Collection** → Table
- **Document** → Row
- **Field** → Column
- **`_id`** → Primary Key (auto-generated ObjectId)

---

## Connection Setup / Kết nối

```python
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection
from bson import ObjectId
from datetime import datetime, timezone

def get_db(uri: str = "mongodb://localhost:27017/", db_name: str = "learning_hub") -> Database:
    """Create and return a MongoDB database connection."""
    client = MongoClient(
        uri,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
    )
    # Verify connection
    client.admin.command("ping")
    return client[db_name]


db = get_db()
users: Collection = db["users"]
courses: Collection = db["courses"]
```

---

## CRUD Operations / Thao tác CRUD

### Create / Tạo

```python
# Insert one document
result = users.insert_one({
    "username": "alice",
    "email": "alice@example.com",
    "age": 25,
    "skills": ["Python", "FastAPI", "MongoDB"],
    "profile": {
        "bio": "Python developer",
        "location": "Hanoi, Vietnam",
        "avatar_url": None
    },
    "is_active": True,
    "created_at": datetime.now(timezone.utc),
    "updated_at": datetime.now(timezone.utc),
})
print(f"Inserted document with _id: {result.inserted_id}")

# Insert many documents
result = users.insert_many([
    {"username": "bob", "email": "bob@example.com", "age": 30, "skills": ["Django", "PostgreSQL"]},
    {"username": "charlie", "email": "charlie@example.com", "age": 22, "skills": ["Flask", "Redis"]},
    {"username": "diana", "email": "diana@example.com", "age": 28, "skills": ["FastAPI", "ML"]},
])
print(f"Inserted {len(result.inserted_ids)} documents")
print(result.inserted_ids)  # List of ObjectIds
```

### Read / Đọc

```python
# Find one — returns first matching document or None
user = users.find_one({"username": "alice"})
print(user)  # Full document dict with _id

# Find by ObjectId
user = users.find_one({"_id": ObjectId("64a1b2c3d4e5f6a7b8c9d0e1")})

# Find many — returns Cursor (lazy iterator)
all_users = users.find()  # All documents
for u in all_users:
    print(u["username"])

# Find with filter
active_users = users.find({"is_active": True})

# Field projection — include/exclude fields (1=include, 0=exclude)
users_names = users.find(
    {"is_active": True},
    {"username": 1, "email": 1, "_id": 0}  # _id excluded explicitly
)
for u in users_names:
    print(u)  # {"username": "...", "email": "..."}

# Sorting, limit, skip (pagination)
page_1 = (
    users.find()
    .sort("created_at", -1)  # -1 = descending
    .skip(0)
    .limit(10)
)

# Count
total = users.count_documents({})
active_count = users.count_documents({"is_active": True})
```

### Advanced Query Operators / Toán tử truy vấn nâng cao

```python
# Comparison operators
young = users.find({"age": {"$lt": 25}})              # age < 25
experienced = users.find({"age": {"$gte": 25}})       # age >= 25
not_alice = users.find({"username": {"$ne": "alice"}}) # username != "alice"

# Range query
mid_age = users.find({"age": {"$gte": 22, "$lte": 30}})

# IN / NOT IN
selected = users.find({"username": {"$in": ["alice", "bob"]}})
others = users.find({"username": {"$nin": ["alice", "bob"]}})

# Array operators
has_python = users.find({"skills": "Python"})           # Element in array
has_all = users.find({"skills": {"$all": ["Python", "FastAPI"]}})  # All in array
size_3 = users.find({"skills": {"$size": 3}})          # Array size == 3

# EXISTS and TYPE
has_bio = users.find({"profile.bio": {"$exists": True}})  # Field exists
has_avatar = users.find({"profile.avatar_url": {"$ne": None}})

# Regex search
starts_with_a = users.find({"username": {"$regex": "^a", "$options": "i"}})

# Nested document query
hanoi_users = users.find({"profile.location": "Hanoi, Vietnam"})

# Logical operators: $and, $or, $not, $nor
complex_query = users.find({
    "$or": [
        {"age": {"$lt": 25}},
        {"skills": "ML"}
    ],
    "is_active": True
})
```

### Update / Cập nhật

```python
# Update one — modifies first matching document
result = users.update_one(
    {"username": "alice"},          # Filter
    {"$set": {"age": 26, "updated_at": datetime.now(timezone.utc)}}  # Update
)
print(f"Matched: {result.matched_count}, Modified: {result.modified_count}")

# Update many
result = users.update_many(
    {"is_active": False},
    {"$set": {"deactivated_at": datetime.now(timezone.utc)}}
)

# Update operators
users.update_one(
    {"username": "alice"},
    {
        "$set": {"profile.bio": "Senior Python Developer"},
        "$push": {"skills": "Docker"},           # Add to array
        "$inc": {"login_count": 1},              # Increment
        "$unset": {"profile.avatar_url": ""},    # Remove field
        "$currentDate": {"updated_at": True},    # Set to current date
    }
)

# $addToSet — add to array only if not already present
users.update_one(
    {"username": "alice"},
    {"$addToSet": {"skills": "Kubernetes"}}  # Won't duplicate
)

# $pull — remove element from array
users.update_one(
    {"username": "alice"},
    {"$pull": {"skills": "Docker"}}
)

# Upsert — insert if not found, update if found
users.update_one(
    {"email": "newuser@example.com"},
    {"$set": {"username": "newuser", "created_at": datetime.now(timezone.utc)}},
    upsert=True
)

# Find and update atomically — returns the document
updated_doc = users.find_one_and_update(
    {"username": "alice"},
    {"$inc": {"login_count": 1}},
    return_document=True  # Return updated document
)
```

### Delete / Xóa

```python
# Delete one
result = users.delete_one({"username": "charlie"})
print(f"Deleted: {result.deleted_count}")

# Delete many
result = users.delete_many({"is_active": False})

# Delete all (be careful!)
result = users.delete_many({})
```

---

## Aggregation Pipeline / Pipeline tổng hợp

The aggregation pipeline is MongoDB's data transformation and analysis engine.

```python
# Count users by skill
pipeline = [
    {"$unwind": "$skills"},           # Flatten skills array
    {"$group": {
        "_id": "$skills",
        "count": {"$sum": 1},
        "avg_age": {"$avg": "$age"}
    }},
    {"$sort": {"count": -1}},         # Sort by count descending
    {"$limit": 10}
]
skill_stats = list(users.aggregate(pipeline))
for stat in skill_stats:
    print(f"{stat['_id']}: {stat['count']} users, avg age {stat['avg_age']:.1f}")


# Complex pipeline with $lookup (JOIN equivalent)
enrollment_stats = list(db["enrollments"].aggregate([
    # Stage 1: Join with users collection
    {"$lookup": {
        "from": "users",
        "localField": "user_id",
        "foreignField": "_id",
        "as": "user_info"
    }},
    # Stage 2: Unwind the joined array (1:1 join)
    {"$unwind": "$user_info"},
    # Stage 3: Join with courses
    {"$lookup": {
        "from": "courses",
        "localField": "course_id",
        "foreignField": "_id",
        "as": "course_info"
    }},
    {"$unwind": "$course_info"},
    # Stage 4: Project only needed fields
    {"$project": {
        "username": "$user_info.username",
        "course_title": "$course_info.title",
        "grade": 1,
        "enrolled_at": 1,
        "_id": 0
    }},
    # Stage 5: Group by course
    {"$group": {
        "_id": "$course_title",
        "student_count": {"$sum": 1},
        "avg_grade": {"$avg": "$grade"},
        "students": {"$push": "$username"}
    }},
    {"$sort": {"avg_grade": -1}}
]))


# $facet — multiple aggregations in one pipeline
facet_result = list(users.aggregate([
    {"$facet": {
        "age_distribution": [
            {"$bucket": {
                "groupBy": "$age",
                "boundaries": [18, 22, 26, 30, 40],
                "default": "Other"
            }}
        ],
        "skill_counts": [
            {"$unwind": "$skills"},
            {"$group": {"_id": "$skills", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 5}
        ],
        "total_active": [
            {"$match": {"is_active": True}},
            {"$count": "count"}
        ]
    }}
]))
```

---

## Indexes / Chỉ mục

```python
from pymongo import ASCENDING, DESCENDING, TEXT, GEOSPHERE

# Single field index
users.create_index("email", unique=True)

# Compound index
users.create_index([("username", ASCENDING), ("created_at", DESCENDING)])

# Text index for full-text search
db["articles"].create_index([("title", TEXT), ("content", TEXT)])
results = db["articles"].find({"$text": {"$search": "Python tutorial"}})

# Sparse index — only indexes documents where field exists
users.create_index("phone", sparse=True, unique=True)

# TTL index — auto-delete documents after expiry
db["sessions"].create_index(
    "expires_at",
    expireAfterSeconds=0  # Delete when expires_at is reached
)

# View all indexes
for index in users.list_indexes():
    print(index)

# Drop an index
users.drop_index("email_1")
```

---

## Transactions (Multi-document) / Giao dịch đa tài liệu

```python
def transfer_course_enrollment(db, user_id: str, from_course: str, to_course: str) -> None:
    """Atomically move enrollment from one course to another."""
    with db.client.start_session() as session:
        with session.start_transaction():
            try:
                # Remove from old course
                db.enrollments.delete_one(
                    {"user_id": ObjectId(user_id), "course_id": ObjectId(from_course)},
                    session=session
                )
                # Add to new course
                db.enrollments.insert_one(
                    {
                        "user_id": ObjectId(user_id),
                        "course_id": ObjectId(to_course),
                        "enrolled_at": datetime.now(timezone.utc)
                    },
                    session=session
                )
                session.commit_transaction()
            except Exception as e:
                session.abort_transaction()
                raise
```

---

## Summary: MongoDB vs SQL

| Concept | MongoDB | SQL |
|---------|---------|-----|
| Database | Database | Database |
| Table | Collection | Table |
| Row | Document | Row |
| Column | Field | Column |
| Primary Key | `_id` (ObjectId) | Primary Key |
| Join | `$lookup` | JOIN |
| Group By | `$group` | GROUP BY |
| Index | `create_index()` | CREATE INDEX |
| Transaction | `start_session()` | BEGIN/COMMIT |

**MongoDB strengths:**
- Flexible schema — evolve without migrations
- Horizontal scaling (sharding)
- Native arrays and nested documents
- Fast for document-centric workloads

**MongoDB weaknesses:**
- No native complex joins
- Higher memory usage
- Transactions available only since v4.0
