# Arrays and Lists in Python
# Mảng và Danh Sách trong Python

## Introduction / Giới thiệu

Python lists are one of the most versatile and commonly used data structures.
Unlike arrays in languages like C or Java, Python lists are **dynamic**, **heterogeneous**, and **reference-based**.

Danh sách Python là một trong những cấu trúc dữ liệu linh hoạt và được sử dụng phổ biến nhất.
Khác với mảng trong C hay Java, danh sách Python là **động**, **đa kiểu**, và **dựa trên tham chiếu**.

---

## Python List Internals / Cơ chế bên trong

Internally, a Python list is a **dynamic array of pointers** (object references).
When the list runs out of capacity, Python allocates a larger block and copies the pointers over.

Growth factor: ~1.125x (Python over-allocates to amortise the cost of repeated appends).

```python
import sys

lst = []
for i in range(10):
    print(f"len={len(lst)}, size={sys.getsizeof(lst)} bytes")
    lst.append(i)
```

---

## Creating Lists / Tạo danh sách

```python
# Empty list
empty = []
empty2 = list()

# Literal
fruits = ["apple", "banana", "cherry"]

# Mixed types (valid in Python, but generally avoid in practice)
mixed = [1, "hello", 3.14, True, None]

# From range
numbers = list(range(1, 11))       # [1, 2, 3, ..., 10]

# List comprehension — Pythonic way
squares = [x ** 2 for x in range(10)]
evens = [x for x in range(20) if x % 2 == 0]

# Nested list (2D grid)
matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
```

---

## Core Operations & Time Complexity / Các thao tác cơ bản & Độ phức tạp thời gian

| Operation | Method | Time Complexity | Notes |
|-----------|--------|-----------------|-------|
| Access by index | `lst[i]` | **O(1)** | Random access |
| Assign by index | `lst[i] = x` | **O(1)** | In-place |
| Append to end | `lst.append(x)` | **O(1)** amortised | Over-allocation |
| Pop from end | `lst.pop()` | **O(1)** | No shifting |
| Insert at index | `lst.insert(i, x)` | **O(n)** | Shifts elements |
| Delete by index | `del lst[i]` | **O(n)** | Shifts elements |
| Search (in) | `x in lst` | **O(n)** | Linear scan |
| Length | `len(lst)` | **O(1)** | Cached |
| Slice | `lst[a:b]` | **O(k)** | k = slice length |
| Sort | `lst.sort()` | **O(n log n)** | Timsort |
| Reverse | `lst.reverse()` | **O(n)** | In-place |
| Copy | `lst.copy()` | **O(n)** | Shallow copy |
| Extend | `lst.extend(other)` | **O(k)** | k = len(other) |

---

## Indexing and Slicing / Chỉ mục và cắt

```python
lst = [10, 20, 30, 40, 50]

# Positive indexing (0-based from left)
print(lst[0])   # 10 — first element
print(lst[2])   # 30 — third element
print(lst[-1])  # 50 — last element
print(lst[-2])  # 40 — second-to-last

# Slicing: lst[start:stop:step]
print(lst[1:4])    # [20, 30, 40]   — indices 1, 2, 3
print(lst[:3])     # [10, 20, 30]   — first 3
print(lst[2:])     # [30, 40, 50]   — from index 2 to end
print(lst[::2])    # [10, 30, 50]   — every other element
print(lst[::-1])   # [50, 40, 30, 20, 10] — reversed
```

---

## Common List Methods / Các phương thức phổ biến

```python
lst = [3, 1, 4, 1, 5, 9, 2, 6]

# Adding elements
lst.append(7)           # Adds 7 at end → [3,1,4,1,5,9,2,6,7]
lst.insert(0, 0)        # Insert 0 at index 0
lst.extend([8, 8])      # Extend with iterable

# Removing elements
lst.remove(1)           # Removes FIRST occurrence of 1
popped = lst.pop()      # Remove and return last element
popped_i = lst.pop(2)   # Remove and return element at index 2
lst.clear()             # Remove all elements

# Searching
lst = [3, 1, 4, 1, 5]
idx = lst.index(4)      # 2 — index of first occurrence
cnt = lst.count(1)      # 2 — count occurrences

# Sorting & reversing
lst.sort()                          # In-place, ascending
lst.sort(reverse=True)              # In-place, descending
lst.sort(key=lambda x: -x)         # Custom sort key
sorted_lst = sorted(lst)            # Returns NEW sorted list
lst.reverse()                       # In-place reversal
reversed_lst = list(reversed(lst))  # Returns new reversed list

# Copying
shallow = lst.copy()         # or lst[:]
import copy
deep = copy.deepcopy(lst)    # For nested lists
```

---

## List Comprehensions / Biểu thức tạo danh sách

List comprehensions are the most Pythonic way to create filtered/transformed lists.

```python
# Basic: [expression for item in iterable]
squares = [x**2 for x in range(10)]

# With filter: [expression for item in iterable if condition]
even_squares = [x**2 for x in range(10) if x % 2 == 0]

# Nested: flatten 2D list
matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
flat = [num for row in matrix for num in row]
# [1, 2, 3, 4, 5, 6, 7, 8, 9]

# Nested with condition
filtered = [num for row in matrix for num in row if num % 2 == 0]
# [2, 4, 6, 8]

# 2D comprehension (nested list)
identity = [[1 if i == j else 0 for j in range(3)] for i in range(3)]
# [[1,0,0], [0,1,0], [0,0,1]]
```

---

## Python `array` Module vs Lists / Module `array` vs Danh sách

For **numeric data only**, the `array` module is more memory-efficient:

```python
import array

# array.array(typecode, initializer)
int_arr = array.array('i', [1, 2, 3, 4, 5])  # signed int
float_arr = array.array('d', [1.0, 2.5, 3.7])  # double float

print(int_arr[0])          # 1
int_arr.append(6)
int_arr.remove(3)

# Memory comparison
import sys
py_list = list(range(1000))
py_array = array.array('i', range(1000))
print(f"list:  {sys.getsizeof(py_list)} bytes")    # ~8056 bytes
print(f"array: {sys.getsizeof(py_array)} bytes")   # ~4064 bytes
```

For heavy numerical work, use **NumPy arrays** instead — they support vectorised operations.

---

## NumPy Arrays (Overview) / Mảng NumPy (Tổng quan)

```python
import numpy as np

arr = np.array([1, 2, 3, 4, 5])
matrix = np.array([[1, 2, 3], [4, 5, 6]])

# Shape and dimensions
print(arr.shape)        # (5,)
print(matrix.shape)     # (2, 3)
print(matrix.ndim)      # 2
print(matrix.dtype)     # int64

# Vectorised operations (no loops needed!)
arr2 = arr * 2          # [2, 4, 6, 8, 10]
arr3 = arr + arr        # [2, 4, 6, 8, 10]
mean = arr.mean()       # 3.0
total = arr.sum()       # 15

# Boolean indexing
data = np.array([10, 20, 30, 40, 50])
mask = data > 25
print(data[mask])       # [30, 40, 50]
```

---

## Classic Interview Problems / Bài toán phỏng vấn cổ điển

### 1. Two Sum (LeetCode #1)

```python
def two_sum(nums: list[int], target: int) -> list[int]:
    """
    Find indices of two numbers that sum to target.
    Time: O(n), Space: O(n)
    """
    seen = {}  # value → index
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []

# Test
print(two_sum([2, 7, 11, 15], 9))  # [0, 1]
print(two_sum([3, 2, 4], 6))       # [1, 2]
```

### 2. Maximum Subarray — Kadane's Algorithm (LeetCode #53)

```python
def max_subarray(nums: list[int]) -> int:
    """
    Find the maximum sum of a contiguous subarray.
    Time: O(n), Space: O(1)
    """
    max_sum = current_sum = nums[0]
    for num in nums[1:]:
        current_sum = max(num, current_sum + num)
        max_sum = max(max_sum, current_sum)
    return max_sum

print(max_subarray([-2, 1, -3, 4, -1, 2, 1, -5, 4]))  # 6
```

### 3. Rotate Array in Place

```python
def rotate(nums: list[int], k: int) -> None:
    """
    Rotate array right by k steps. Time: O(n), Space: O(1)
    Uses three-reverse trick.
    """
    n = len(nums)
    k %= n  # Handle k > n

    def reverse(left: int, right: int) -> None:
        while left < right:
            nums[left], nums[right] = nums[right], nums[left]
            left += 1
            right -= 1

    reverse(0, n - 1)   # Reverse entire array
    reverse(0, k - 1)   # Reverse first k elements
    reverse(k, n - 1)   # Reverse remaining elements

nums = [1, 2, 3, 4, 5, 6, 7]
rotate(nums, 3)
print(nums)  # [5, 6, 7, 1, 2, 3, 4]
```

### 4. Sliding Window — Maximum Average Subarray

```python
def find_max_average(nums: list[int], k: int) -> float:
    """
    Find max average of any subarray of length k.
    Time: O(n), Space: O(1)
    """
    window_sum = sum(nums[:k])
    max_sum = window_sum

    for i in range(k, len(nums)):
        window_sum += nums[i] - nums[i - k]
        max_sum = max(max_sum, window_sum)

    return max_sum / k

print(find_max_average([1, 12, -5, -6, 50, 3], 4))  # 12.75
```

### 5. Two Pointers — Remove Duplicates from Sorted Array

```python
def remove_duplicates(nums: list[int]) -> int:
    """
    Remove duplicates in-place from sorted array.
    Time: O(n), Space: O(1)
    Returns the count of unique elements.
    """
    if not nums:
        return 0
    write_ptr = 1
    for read_ptr in range(1, len(nums)):
        if nums[read_ptr] != nums[read_ptr - 1]:
            nums[write_ptr] = nums[read_ptr]
            write_ptr += 1
    return write_ptr

nums = [1, 1, 2, 3, 3, 4]
k = remove_duplicates(nums)
print(nums[:k])  # [1, 2, 3, 4]
```

---

## Deque: Double-Ended Queue / Deque: Hàng đợi hai đầu

For frequent insertions/deletions at **both ends**, use `collections.deque` (O(1) vs list O(n)):

```python
from collections import deque

dq = deque([1, 2, 3])
dq.appendleft(0)      # O(1) — deque: [0, 1, 2, 3]
dq.append(4)          # O(1) — deque: [0, 1, 2, 3, 4]
dq.popleft()          # O(1) — removes 0
dq.pop()              # O(1) — removes 4

# Maxlen sliding window
window = deque(maxlen=3)
for x in [1, 2, 3, 4, 5]:
    window.append(x)
    print(list(window))
# [1]
# [1, 2]
# [1, 2, 3]
# [2, 3, 4]
# [3, 4, 5]
```

---

## Summary / Tóm tắt

| Aspect | Python List | array.array | NumPy ndarray |
|--------|-------------|-------------|---------------|
| Types | Any | Single numeric type | Single numeric type |
| Memory | High | Medium | Low |
| Speed | Fast | Medium | Very fast (vectorised) |
| Operations | Full | Limited | Vectorised |
| Best for | General use | Memory-constrained | Scientific computing |

**Key Takeaways:**
- Use **list** for general-purpose sequences.
- Use **deque** when you need O(1) at both ends.
- Use **array.array** for memory-constrained numeric sequences.
- Use **NumPy** for scientific/numerical computing.
- Prefer **list comprehensions** over `map()`/`filter()` for Pythonic code.
