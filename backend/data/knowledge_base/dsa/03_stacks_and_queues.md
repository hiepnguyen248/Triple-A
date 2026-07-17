# Stacks and Queues in Python
# Ngăn xếp và Hàng đợi trong Python

## Stack — LIFO (Last In, First Out) / Ngăn xếp — Vào sau ra trước

A **stack** follows the LIFO principle: the last element added is the first to be removed.
Think of a stack of plates — you always add and remove from the top.

**Một ngăn xếp** theo nguyên tắc LIFO: phần tử thêm vào cuối cùng được lấy ra đầu tiên.

```
push(A) → [A]
push(B) → [A, B]
push(C) → [A, B, C]
pop()   → returns C, stack = [A, B]
peek()  → returns B (without removing)
```

---

## Stack Implementations / Các cách implement Stack

### 1. Using Python List (Simple & Fast)

```python
class Stack:
    """
    Stack implementation using Python list.
    push/pop/peek are all O(1) amortised.
    """

    def __init__(self):
        self._data = []

    def push(self, item) -> None:
        """Add item to the top. O(1)"""
        self._data.append(item)

    def pop(self):
        """Remove and return the top item. O(1)"""
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._data.pop()

    def peek(self):
        """Return top item without removing. O(1)"""
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0

    def size(self) -> int:
        return len(self._data)

    def __repr__(self):
        return f"Stack({self._data})"


# Usage
stack = Stack()
stack.push(1)
stack.push(2)
stack.push(3)
print(stack)         # Stack([1, 2, 3])
print(stack.peek())  # 3
print(stack.pop())   # 3
print(stack.size())  # 2
```

### 2. Using collections.deque (Thread-safe, faster for large data)

```python
from collections import deque

class DequeStack:
    """Stack backed by deque — better for concurrent access."""

    def __init__(self):
        self._data = deque()

    def push(self, item) -> None:
        self._data.append(item)     # O(1)

    def pop(self):
        if not self._data:
            raise IndexError("pop from empty stack")
        return self._data.pop()     # O(1)

    def peek(self):
        if not self._data:
            raise IndexError("empty stack")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0
```

---

## Queue — FIFO (First In, First Out) / Hàng đợi — Vào trước ra trước

A **queue** follows the FIFO principle: elements are added at the **rear** (enqueue) and removed from the **front** (dequeue).

Think of a line at a ticket counter — first person in line is first served.

```
enqueue(A) → [A]
enqueue(B) → [A, B]
enqueue(C) → [A, B, C]
dequeue()  → returns A, queue = [B, C]
front()    → returns B
```

---

## Queue Implementations / Các cách implement Queue

### 1. Using collections.deque (Recommended / Khuyên dùng)

```python
from collections import deque

class Queue:
    """
    Queue implementation using collections.deque.
    enqueue and dequeue are both O(1) — unlike list which is O(n) for popleft.
    """

    def __init__(self):
        self._data = deque()

    def enqueue(self, item) -> None:
        """Add to rear. O(1)"""
        self._data.append(item)

    def dequeue(self):
        """Remove and return from front. O(1)"""
        if self.is_empty():
            raise IndexError("dequeue from empty queue")
        return self._data.popleft()

    def front(self):
        """Peek at front without removing. O(1)"""
        if self.is_empty():
            raise IndexError("empty queue")
        return self._data[0]

    def rear(self):
        """Peek at rear without removing. O(1)"""
        if self.is_empty():
            raise IndexError("empty queue")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0

    def size(self) -> int:
        return len(self._data)

    def __repr__(self):
        return f"Queue(front={list(self._data)})"


# Usage
q = Queue()
q.enqueue("Alice")
q.enqueue("Bob")
q.enqueue("Charlie")
print(q)              # Queue(front=['Alice', 'Bob', 'Charlie'])
print(q.dequeue())    # Alice
print(q.front())      # Bob
```

### 2. Using queue.Queue (Thread-safe for concurrency)

```python
import queue

# Thread-safe FIFO queue
q = queue.Queue(maxsize=10)
q.put("task1")
q.put("task2")
item = q.get()       # "task1" — blocks if empty
q.task_done()        # Signal task completion

# Priority Queue (min-heap)
pq = queue.PriorityQueue()
pq.put((3, "low priority"))
pq.put((1, "high priority"))
pq.put((2, "medium priority"))
print(pq.get())  # (1, 'high priority') — lowest priority number first

# LIFO Queue (stack behavior)
lq = queue.LifoQueue()
lq.put("first")
lq.put("second")
print(lq.get())  # "second" — LIFO
```

---

## Priority Queue using heapq / Hàng đợi ưu tiên

```python
import heapq

class PriorityQueue:
    """
    Min-heap based priority queue.
    Items with lower priority numbers are served first.
    """

    def __init__(self):
        self._heap = []
        self._index = 0  # Tie-breaker for equal priorities

    def push(self, priority: int, item) -> None:
        """Add item with given priority. O(log n)"""
        heapq.heappush(self._heap, (priority, self._index, item))
        self._index += 1

    def pop(self):
        """Remove and return item with lowest priority. O(log n)"""
        if not self._heap:
            raise IndexError("empty priority queue")
        priority, _, item = heapq.heappop(self._heap)
        return priority, item

    def peek(self):
        """View item with lowest priority without removing. O(1)"""
        if not self._heap:
            raise IndexError("empty priority queue")
        return self._heap[0][0], self._heap[0][2]

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def size(self) -> int:
        return len(self._heap)


# Usage
pq = PriorityQueue()
pq.push(5, "low urgency task")
pq.push(1, "urgent task")
pq.push(3, "medium task")

while not pq.is_empty():
    priority, item = pq.pop()
    print(f"Priority {priority}: {item}")
# Priority 1: urgent task
# Priority 3: medium task
# Priority 5: low urgency task
```

---

## Monotonic Stack / Ngăn xếp đơn điệu

A **monotonic stack** maintains elements in strictly increasing or decreasing order. Essential for problems involving "next greater element" patterns.

```python
def next_greater_element(nums: list[int]) -> list[int]:
    """
    For each element, find the next greater element to its right.
    Returns -1 if no greater element exists.
    Time: O(n), Space: O(n)
    """
    result = [-1] * len(nums)
    stack = []  # Stores indices of elements awaiting their next greater

    for i, num in enumerate(nums):
        # While stack has elements and current is greater than stack top
        while stack and nums[stack[-1]] < num:
            idx = stack.pop()
            result[idx] = num
        stack.append(i)

    return result


print(next_greater_element([2, 1, 2, 4, 3]))
# [4, 2, 4, -1, -1]


def largest_rectangle_histogram(heights: list[int]) -> int:
    """
    Find the largest rectangle in a histogram.
    Time: O(n), Space: O(n) using monotonic stack.
    """
    stack = []  # Stores indices
    max_area = 0

    for i, h in enumerate(heights + [0]):  # Append 0 to flush stack
        while stack and heights[stack[-1]] > h:
            height = heights[stack.pop()]
            width = i if not stack else i - stack[-1] - 1
            max_area = max(max_area, height * width)
        stack.append(i)

    return max_area


print(largest_rectangle_histogram([2, 1, 5, 6, 2, 3]))  # 10
```

---

## Classic Stack Problems / Bài toán Stack cổ điển

### 1. Valid Parentheses

```python
def is_valid_parentheses(s: str) -> bool:
    """
    Check if brackets are correctly matched and nested.
    Time: O(n), Space: O(n)
    """
    stack = []
    matching = {')': '(', '}': '{', ']': '['}

    for char in s:
        if char in '({[':
            stack.append(char)
        elif char in ')}]':
            if not stack or stack[-1] != matching[char]:
                return False
            stack.pop()

    return len(stack) == 0


print(is_valid_parentheses("()[]{}"))   # True
print(is_valid_parentheses("([)]"))    # False
print(is_valid_parentheses("{[]}"))    # True
```

### 2. Evaluate Reverse Polish Notation

```python
def eval_rpn(tokens: list[str]) -> int:
    """
    Evaluate Reverse Polish Notation expression.
    e.g. ["2","1","+","3","*"] = (2+1)*3 = 9
    Time: O(n), Space: O(n)
    """
    stack = []
    operators = {
        '+': lambda a, b: a + b,
        '-': lambda a, b: a - b,
        '*': lambda a, b: a * b,
        '/': lambda a, b: int(a / b),  # Truncate toward zero
    }

    for token in tokens:
        if token in operators:
            b, a = stack.pop(), stack.pop()
            stack.append(operators[token](a, b))
        else:
            stack.append(int(token))

    return stack[0]


print(eval_rpn(["2", "1", "+", "3", "*"]))     # 9
print(eval_rpn(["4", "13", "5", "/", "+"]))    # 6
```

### 3. Min Stack — Get Minimum in O(1)

```python
class MinStack:
    """
    Stack that supports retrieving the minimum element in O(1).
    Uses an auxiliary stack to track minimums.
    """

    def __init__(self):
        self._stack = []
        self._min_stack = []  # Each entry: min value at that point

    def push(self, val: int) -> None:
        self._stack.append(val)
        current_min = min(val, self._min_stack[-1] if self._min_stack else val)
        self._min_stack.append(current_min)

    def pop(self) -> None:
        self._stack.pop()
        self._min_stack.pop()

    def top(self) -> int:
        return self._stack[-1]

    def get_min(self) -> int:
        return self._min_stack[-1]


ms = MinStack()
ms.push(5)
ms.push(3)
ms.push(7)
ms.push(2)
print(ms.get_min())  # 2
ms.pop()
print(ms.get_min())  # 3
```

---

## BFS using Queue / BFS dùng Hàng đợi

```python
from collections import deque

def bfs(graph: dict, start: str) -> list[str]:
    """
    Breadth-First Search using a queue.
    Visits all nodes level by level.
    Time: O(V + E), Space: O(V)
    """
    visited = set()
    queue = deque([start])
    visited.add(start)
    order = []

    while queue:
        node = queue.popleft()
        order.append(node)

        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    return order


graph = {
    'A': ['B', 'C'],
    'B': ['D', 'E'],
    'C': ['F'],
    'D': [], 'E': [], 'F': []
}
print(bfs(graph, 'A'))  # ['A', 'B', 'C', 'D', 'E', 'F']
```

---

## Summary / Tóm tắt

| Structure | Add | Remove | Peek | Order |
|-----------|-----|--------|------|-------|
| **Stack** | push O(1) | pop O(1) | top O(1) | LIFO |
| **Queue** | enqueue O(1) | dequeue O(1) | front O(1) | FIFO |
| **Priority Queue** | push O(log n) | pop O(log n) | peek O(1) | By priority |
| **Deque** | append/appendleft O(1) | pop/popleft O(1) | O(1) | Both ends |

**Python recommendations:**
- **Stack** → use `list` with `append()`/`pop()`
- **Queue** → use `collections.deque` with `append()`/`popleft()`
- **Priority Queue** → use `heapq` module
- **Thread-safe Queue** → use `queue.Queue`
