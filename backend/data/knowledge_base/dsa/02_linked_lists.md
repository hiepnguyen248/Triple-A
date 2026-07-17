# Linked Lists in Python
# Danh Sách Liên Kết trong Python

## What is a Linked List? / Danh sách liên kết là gì?

A **linked list** is a linear data structure where elements (called **nodes**) are stored in memory non-contiguously. Each node contains:
1. **Data** — the stored value
2. **Next** — a pointer (reference) to the next node

Unlike arrays, linked lists do NOT support O(1) random access but DO support O(1) insertions/deletions at known positions.

Một **danh sách liên kết** là cấu trúc dữ liệu tuyến tính nơi các phần tử được lưu trữ không liên tục trong bộ nhớ. Mỗi nút chứa dữ liệu và con trỏ đến nút tiếp theo.

---

## Types of Linked Lists / Các loại danh sách liên kết

```
Singly Linked:    head → [1|→] → [2|→] → [3|None]
Doubly Linked:    head ↔ [←|1|→] ↔ [←|2|→] ↔ [←|3|None]
Circular:         head → [1|→] → [2|→] → [3|→] → (back to head)
```

---

## Singly Linked List Implementation / Danh sách liên kết đơn

```python
class Node:
    """A single node in a singly linked list."""

    def __init__(self, data):
        self.data = data
        self.next = None  # Reference to the next node

    def __repr__(self):
        return f"Node({self.data})"


class SinglyLinkedList:
    """
    Singly Linked List implementation.

    Operations:
    - append(data)       O(n) — add to tail
    - prepend(data)      O(1) — add to head
    - delete(data)       O(n) — find and delete
    - search(data)       O(n) — linear search
    - length()           O(n) — count nodes
    - to_list()          O(n) — convert to Python list
    """

    def __init__(self):
        self.head = None

    def __repr__(self):
        return " → ".join(str(n) for n in self)

    def __iter__(self):
        current = self.head
        while current:
            yield current.data
            current = current.next

    def __len__(self):
        return sum(1 for _ in self)

    def is_empty(self) -> bool:
        return self.head is None

    # ── Insert ────────────────────────────────────────────────────────────────

    def prepend(self, data) -> None:
        """Insert at the beginning. O(1)"""
        new_node = Node(data)
        new_node.next = self.head
        self.head = new_node

    def append(self, data) -> None:
        """Insert at the end. O(n)"""
        new_node = Node(data)
        if not self.head:
            self.head = new_node
            return
        current = self.head
        while current.next:
            current = current.next
        current.next = new_node

    def insert_after(self, target_data, new_data) -> bool:
        """Insert new_data after the first node with target_data. O(n)"""
        current = self.head
        while current:
            if current.data == target_data:
                new_node = Node(new_data)
                new_node.next = current.next
                current.next = new_node
                return True
            current = current.next
        return False

    def insert_at_index(self, index: int, data) -> None:
        """Insert at a specific index position. O(n)"""
        if index < 0:
            raise IndexError("Index cannot be negative")
        if index == 0:
            self.prepend(data)
            return
        new_node = Node(data)
        current = self.head
        for _ in range(index - 1):
            if current is None:
                raise IndexError("Index out of range")
            current = current.next
        if current is None:
            raise IndexError("Index out of range")
        new_node.next = current.next
        current.next = new_node

    # ── Delete ────────────────────────────────────────────────────────────────

    def delete(self, data) -> bool:
        """Delete the first node with the given data. O(n)"""
        if not self.head:
            return False
        if self.head.data == data:
            self.head = self.head.next
            return True
        current = self.head
        while current.next:
            if current.next.data == data:
                current.next = current.next.next
                return True
            current = current.next
        return False

    def delete_at_index(self, index: int):
        """Delete node at specific index, return its data. O(n)"""
        if not self.head:
            raise IndexError("List is empty")
        if index == 0:
            data = self.head.data
            self.head = self.head.next
            return data
        current = self.head
        for _ in range(index - 1):
            if current.next is None:
                raise IndexError("Index out of range")
            current = current.next
        if current.next is None:
            raise IndexError("Index out of range")
        data = current.next.data
        current.next = current.next.next
        return data

    # ── Search ────────────────────────────────────────────────────────────────

    def search(self, data) -> int:
        """Return index of first occurrence of data, or -1. O(n)"""
        for i, value in enumerate(self):
            if value == data:
                return i
        return -1

    def get(self, index: int):
        """Return data at index. O(n)"""
        for i, value in enumerate(self):
            if i == index:
                return value
        raise IndexError("Index out of range")

    # ── Utility ───────────────────────────────────────────────────────────────

    def to_list(self) -> list:
        return list(self)

    def reverse(self) -> None:
        """Reverse the linked list in-place. O(n)"""
        prev = None
        current = self.head
        while current:
            next_node = current.next
            current.next = prev
            prev = current
            current = next_node
        self.head = prev


# Usage example
ll = SinglyLinkedList()
ll.append(1)
ll.append(2)
ll.append(3)
ll.prepend(0)
print(ll)           # 0 → 1 → 2 → 3
print(len(ll))      # 4
ll.delete(2)
print(ll)           # 0 → 1 → 3
ll.reverse()
print(ll)           # 3 → 1 → 0
```

---

## Doubly Linked List Implementation / Danh sách liên kết đôi

```python
class DNode:
    """Node for a doubly linked list."""

    def __init__(self, data):
        self.data = data
        self.prev = None
        self.next = None


class DoublyLinkedList:
    """
    Doubly Linked List — supports O(1) insertions/deletions at head and tail.
    Each node has both next and prev pointers.
    """

    def __init__(self):
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def __repr__(self):
        parts = []
        current = self.head
        while current:
            parts.append(str(current.data))
            current = current.next
        return " ↔ ".join(parts)

    def append(self, data) -> None:
        """Add to tail. O(1)"""
        node = DNode(data)
        if not self.tail:
            self.head = self.tail = node
        else:
            node.prev = self.tail
            self.tail.next = node
            self.tail = node
        self._size += 1

    def prepend(self, data) -> None:
        """Add to head. O(1)"""
        node = DNode(data)
        if not self.head:
            self.head = self.tail = node
        else:
            node.next = self.head
            self.head.prev = node
            self.head = node
        self._size += 1

    def pop(self):
        """Remove and return tail. O(1)"""
        if not self.tail:
            raise IndexError("List is empty")
        data = self.tail.data
        if self.head == self.tail:
            self.head = self.tail = None
        else:
            self.tail = self.tail.prev
            self.tail.next = None
        self._size -= 1
        return data

    def popleft(self):
        """Remove and return head. O(1)"""
        if not self.head:
            raise IndexError("List is empty")
        data = self.head.data
        if self.head == self.tail:
            self.head = self.tail = None
        else:
            self.head = self.head.next
            self.head.prev = None
        self._size -= 1
        return data


dll = DoublyLinkedList()
dll.append(1)
dll.append(2)
dll.append(3)
dll.prepend(0)
print(dll)      # 0 ↔ 1 ↔ 2 ↔ 3
print(dll.pop())       # 3
print(dll.popleft())   # 0
print(dll)      # 1 ↔ 2
```

---

## Classic Linked List Interview Problems / Bài toán phỏng vấn

### 1. Detect Cycle (Floyd's Tortoise & Hare)

```python
def has_cycle(head: Node) -> bool:
    """
    Detect if linked list has a cycle.
    Time: O(n), Space: O(1)
    Uses two pointers: slow (1 step) and fast (2 steps).
    """
    slow = fast = head
    while fast and fast.next:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            return True
    return False
```

### 2. Find Middle of Linked List

```python
def find_middle(head: Node) -> Node:
    """
    Find middle node using two-pointer technique.
    Time: O(n), Space: O(1)
    When fast reaches end, slow is at middle.
    """
    slow = fast = head
    while fast and fast.next:
        slow = slow.next
        fast = fast.next.next
    return slow
```

### 3. Reverse a Linked List (Iterative & Recursive)

```python
def reverse_iterative(head: Node) -> Node:
    """Reverse linked list iteratively. O(n) time, O(1) space."""
    prev = None
    current = head
    while current:
        next_temp = current.next
        current.next = prev
        prev = current
        current = next_temp
    return prev


def reverse_recursive(head: Node) -> Node:
    """Reverse linked list recursively. O(n) time, O(n) space (call stack)."""
    if not head or not head.next:
        return head
    new_head = reverse_recursive(head.next)
    head.next.next = head
    head.next = None
    return new_head
```

### 4. Merge Two Sorted Linked Lists

```python
def merge_sorted(l1: Node, l2: Node) -> Node:
    """
    Merge two sorted linked lists into one sorted list.
    Time: O(m + n), Space: O(1)
    """
    dummy = Node(0)
    current = dummy
    while l1 and l2:
        if l1.data <= l2.data:
            current.next = l1
            l1 = l1.next
        else:
            current.next = l2
            l2 = l2.next
        current = current.next
    current.next = l1 or l2
    return dummy.next
```

### 5. LRU Cache using Doubly Linked List + HashMap

```python
class LRUCache:
    """
    Least Recently Used Cache.
    Time: O(1) for get and put.
    Uses a doubly linked list + hash map.
    """

    class _Node:
        def __init__(self, key=0, val=0):
            self.key = key
            self.val = val
            self.prev = self.next = None

    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = {}  # key → node
        # Sentinel head and tail
        self.head = self._Node()
        self.tail = self._Node()
        self.head.next = self.tail
        self.tail.prev = self.head

    def get(self, key: int) -> int:
        if key in self.cache:
            node = self.cache[key]
            self._move_to_front(node)
            return node.val
        return -1

    def put(self, key: int, value: int) -> None:
        if key in self.cache:
            node = self.cache[key]
            node.val = value
            self._move_to_front(node)
        else:
            if len(self.cache) >= self.capacity:
                lru = self.tail.prev
                self._remove(lru)
                del self.cache[lru.key]
            node = self._Node(key, value)
            self.cache[key] = node
            self._insert_front(node)

    def _remove(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev

    def _insert_front(self, node):
        node.next = self.head.next
        node.prev = self.head
        self.head.next.prev = node
        self.head.next = node

    def _move_to_front(self, node):
        self._remove(node)
        self._insert_front(node)


# Test LRU Cache
cache = LRUCache(3)
cache.put(1, 10)
cache.put(2, 20)
cache.put(3, 30)
print(cache.get(1))  # 10 — moves 1 to front
cache.put(4, 40)     # evicts 2 (least recently used)
print(cache.get(2))  # -1 — evicted
print(cache.get(3))  # 30
```

---

## Time & Space Complexity Summary / Tóm tắt độ phức tạp

| Operation | Singly LL | Doubly LL | Array/List |
|-----------|-----------|-----------|------------|
| Access by index | O(n) | O(n) | **O(1)** |
| Insert at head | **O(1)** | **O(1)** | O(n) |
| Insert at tail | O(n)* | **O(1)** | **O(1)** amortised |
| Insert in middle | O(n) | O(n) | O(n) |
| Delete head | **O(1)** | **O(1)** | O(n) |
| Delete tail | O(n) | **O(1)** | **O(1)** |
| Search | O(n) | O(n) | O(n) |
| Memory | Less | More | Less |

*O(1) with tail pointer

---

## When to Use Linked Lists / Khi nào dùng danh sách liên kết?

**Use linked list when:**
- Frequent insertions/deletions at arbitrary positions
- Unknown or highly variable size at runtime
- Implementing queues, stacks, or LRU caches

**Prefer arrays/lists when:**
- Frequent random access by index
- Fixed or predictable size
- Cache locality matters (arrays store data contiguously)

**In Python practice:** Most use cases are covered by `list` (dynamic array) or `collections.deque`. Explicit linked list nodes are used mainly in interviews and specialized data structures like LRU cache.
