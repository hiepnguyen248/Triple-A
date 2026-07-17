# Sorting Algorithms in Python
# Các thuật toán sắp xếp trong Python

## Overview / Tổng quan

| Algorithm | Best | Average | Worst | Space | Stable |
|-----------|------|---------|-------|-------|--------|
| Bubble Sort | O(n) | O(n²) | O(n²) | O(1) | ✅ |
| Selection Sort | O(n²) | O(n²) | O(n²) | O(1) | ❌ |
| Insertion Sort | O(n) | O(n²) | O(n²) | O(1) | ✅ |
| Merge Sort | O(n log n) | O(n log n) | O(n log n) | O(n) | ✅ |
| Quick Sort | O(n log n) | O(n log n) | O(n²) | O(log n) | ❌ |
| Heap Sort | O(n log n) | O(n log n) | O(n log n) | O(1) | ❌ |
| Tim Sort | O(n) | O(n log n) | O(n log n) | O(n) | ✅ |

Python's built-in `sort()` and `sorted()` use **Timsort** — a hybrid of Merge Sort + Insertion Sort.

---

## Bubble Sort / Sắp xếp nổi bọt

```python
def bubble_sort(arr: list) -> list:
    """
    Repeatedly swap adjacent elements if they are in wrong order.
    Largest elements "bubble up" to the end.
    
    Best case: O(n) — already sorted (with early exit)
    Average/Worst: O(n²)
    Space: O(1) — in-place
    Stable: Yes
    """
    arr = arr.copy()
    n = len(arr)
    
    for i in range(n):
        swapped = False
        # Last i elements are already in place
        for j in range(0, n - i - 1):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swapped = True
        # Early exit if no swaps in a pass → already sorted
        if not swapped:
            break
    
    return arr


print(bubble_sort([64, 34, 25, 12, 22, 11, 90]))
# [11, 12, 22, 25, 34, 64, 90]
```

---

## Insertion Sort / Sắp xếp chèn

```python
def insertion_sort(arr: list) -> list:
    """
    Build sorted array one item at a time by inserting each
    element into its correct position.
    
    Excellent for: small arrays, nearly-sorted data (adaptive).
    Best: O(n), Average/Worst: O(n²), Space: O(1), Stable: Yes
    """
    arr = arr.copy()
    
    for i in range(1, len(arr)):
        key = arr[i]
        j = i - 1
        # Shift elements greater than key one position to the right
        while j >= 0 and arr[j] > key:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = key
    
    return arr


print(insertion_sort([12, 11, 13, 5, 6]))
# [5, 6, 11, 12, 13]
```

---

## Merge Sort / Sắp xếp trộn

```python
def merge_sort(arr: list) -> list:
    """
    Divide-and-conquer: split in half, sort each half, merge.
    
    Guaranteed O(n log n) in all cases.
    Space: O(n) — requires auxiliary array.
    Stable: Yes — preferred for linked lists, external sorting.
    """
    if len(arr) <= 1:
        return arr
    
    mid = len(arr) // 2
    left = merge_sort(arr[:mid])
    right = merge_sort(arr[mid:])
    return _merge(left, right)


def _merge(left: list, right: list) -> list:
    """Merge two sorted arrays into one sorted array. O(n)"""
    result = []
    i = j = 0
    
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    
    result.extend(left[i:])
    result.extend(right[j:])
    return result


print(merge_sort([38, 27, 43, 3, 9, 82, 10]))
# [3, 9, 10, 27, 38, 43, 82]


def merge_sort_inplace(arr: list, left: int = 0, right: int = None) -> None:
    """In-place merge sort using index ranges."""
    if right is None:
        right = len(arr) - 1
    if left >= right:
        return
    mid = (left + right) // 2
    merge_sort_inplace(arr, left, mid)
    merge_sort_inplace(arr, mid + 1, right)
    _merge_inplace(arr, left, mid, right)


def _merge_inplace(arr, left, mid, right):
    left_part = arr[left:mid + 1]
    right_part = arr[mid + 1:right + 1]
    i = j = 0
    k = left
    while i < len(left_part) and j < len(right_part):
        if left_part[i] <= right_part[j]:
            arr[k] = left_part[i]; i += 1
        else:
            arr[k] = right_part[j]; j += 1
        k += 1
    while i < len(left_part):
        arr[k] = left_part[i]; i += 1; k += 1
    while j < len(right_part):
        arr[k] = right_part[j]; j += 1; k += 1
```

---

## Quick Sort / Sắp xếp nhanh

```python
def quick_sort(arr: list) -> list:
    """
    Pick a pivot, partition array into < pivot and > pivot, recurse.
    
    Average: O(n log n), Worst: O(n²) — poor pivot choice.
    Space: O(log n) call stack.
    In-place variant is cache-friendly.
    Not stable.
    """
    if len(arr) <= 1:
        return arr
    
    pivot = arr[len(arr) // 2]  # Median-of-three is better in practice
    left = [x for x in arr if x < pivot]
    middle = [x for x in arr if x == pivot]
    right = [x for x in arr if x > pivot]
    
    return quick_sort(left) + middle + quick_sort(right)


def quick_sort_inplace(arr: list, low: int = 0, high: int = None) -> None:
    """
    In-place quicksort with Lomuto partition scheme.
    Uses last element as pivot.
    """
    if high is None:
        high = len(arr) - 1
    if low < high:
        pivot_idx = _partition(arr, low, high)
        quick_sort_inplace(arr, low, pivot_idx - 1)
        quick_sort_inplace(arr, pivot_idx + 1, high)


def _partition(arr: list, low: int, high: int) -> int:
    """Lomuto partition — puts pivot in correct position."""
    pivot = arr[high]
    i = low - 1  # Index of smaller element
    
    for j in range(low, high):
        if arr[j] <= pivot:
            i += 1
            arr[i], arr[j] = arr[j], arr[i]
    
    arr[i + 1], arr[high] = arr[high], arr[i + 1]
    return i + 1


arr = [10, 7, 8, 9, 1, 5]
quick_sort_inplace(arr)
print(arr)  # [1, 5, 7, 8, 9, 10]
```

---

## Heap Sort / Sắp xếp vun đống

```python
def heap_sort(arr: list) -> list:
    """
    Build a max-heap, then repeatedly extract max.
    
    Time: O(n log n) guaranteed (no worst-case degradation).
    Space: O(1) — in-place.
    Not stable.
    """
    arr = arr.copy()
    n = len(arr)
    
    # Build max-heap (heapify from last non-leaf node up to root)
    for i in range(n // 2 - 1, -1, -1):
        _heapify(arr, n, i)
    
    # Extract elements from heap one by one
    for i in range(n - 1, 0, -1):
        arr[0], arr[i] = arr[i], arr[0]  # Move current root (max) to end
        _heapify(arr, i, 0)              # Restore heap property
    
    return arr


def _heapify(arr: list, n: int, i: int) -> None:
    """Ensure subtree rooted at i satisfies max-heap property."""
    largest = i          # Assume root is largest
    left = 2 * i + 1
    right = 2 * i + 2
    
    if left < n and arr[left] > arr[largest]:
        largest = left
    if right < n and arr[right] > arr[largest]:
        largest = right
    
    if largest != i:
        arr[i], arr[largest] = arr[largest], arr[i]
        _heapify(arr, n, largest)


print(heap_sort([12, 11, 13, 5, 6, 7]))
# [5, 6, 7, 11, 12, 13]
```

---

## Python's Built-in Sort / Sắp xếp tích hợp của Python

Python uses **Timsort** — adaptive, stable, O(n log n).

```python
# list.sort() — in-place, returns None
nums = [3, 1, 4, 1, 5, 9, 2, 6]
nums.sort()
print(nums)  # [1, 1, 2, 3, 4, 5, 6, 9]

# sorted() — returns new sorted list, original unchanged
nums = [3, 1, 4, 1, 5, 9]
sorted_nums = sorted(nums)
print(nums)          # [3, 1, 4, 1, 5, 9] — unchanged
print(sorted_nums)   # [1, 1, 3, 4, 5, 9]

# Descending order
nums.sort(reverse=True)
sorted_desc = sorted(nums, reverse=True)

# Custom sort key
words = ["banana", "apple", "cherry", "kiwi"]
words.sort(key=len)                    # Sort by string length
print(words)  # ['kiwi', 'apple', 'banana', 'cherry']

words.sort(key=lambda w: (len(w), w)) # Sort by length, then alphabetically

# Sort objects by attribute
class Student:
    def __init__(self, name, grade):
        self.name = name
        self.grade = grade
    def __repr__(self):
        return f"Student({self.name}, {self.grade})"

students = [Student("Alice", 90), Student("Bob", 85), Student("Charlie", 92)]
students.sort(key=lambda s: s.grade, reverse=True)
print(students)  # Highest grade first

# Multi-key sort
data = [(1, 'b'), (2, 'a'), (1, 'a'), (2, 'b')]
data.sort(key=lambda x: (x[0], x[1]))
print(data)  # [(1, 'a'), (1, 'b'), (2, 'a'), (2, 'b')]

# Using operator.attrgetter / itemgetter (faster than lambda)
from operator import attrgetter, itemgetter
students.sort(key=attrgetter('grade'))
data.sort(key=itemgetter(0, 1))
```

---

## Binary Search / Tìm kiếm nhị phân

```python
def binary_search(arr: list[int], target: int) -> int:
    """
    Search sorted array for target.
    Time: O(log n), Space: O(1)
    Returns index if found, else -1.
    """
    left, right = 0, len(arr) - 1
    
    while left <= right:
        mid = left + (right - left) // 2  # Avoid integer overflow
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    
    return -1


# bisect module — built-in binary search
import bisect

sorted_list = [1, 3, 5, 7, 9, 11]
# bisect_left: index to insert to keep sorted (left of equals)
idx = bisect.bisect_left(sorted_list, 7)   # 3
# bisect_right: index to insert to keep sorted (right of equals)
idx = bisect.bisect_right(sorted_list, 7)  # 4

# insort — insert while keeping sorted
bisect.insort(sorted_list, 6)
print(sorted_list)  # [1, 3, 5, 6, 7, 9, 11]
```

---

## Counting Sort & Radix Sort (Linear Time)

```python
def counting_sort(arr: list[int]) -> list[int]:
    """
    Sort non-negative integers using counting.
    Time: O(n + k) where k = max value.
    Space: O(k). Only works for integers with small range.
    Stable: Yes.
    """
    if not arr:
        return arr
    max_val = max(arr)
    count = [0] * (max_val + 1)
    
    for num in arr:
        count[num] += 1
    
    result = []
    for i, c in enumerate(count):
        result.extend([i] * c)
    return result


print(counting_sort([4, 2, 2, 8, 3, 3, 1]))
# [1, 2, 2, 3, 3, 4, 8]
```

---

## When to Choose Which Algorithm / Khi nào dùng thuật toán nào?

| Scenario | Recommended Algorithm |
|----------|----------------------|
| General purpose | Python's `sorted()` / `.sort()` (Timsort) |
| Nearly sorted data | Insertion Sort or Timsort |
| Small arrays (< 20 elements) | Insertion Sort |
| Memory-constrained, guaranteed O(n log n) | Heap Sort |
| Stable sort needed | Merge Sort or Timsort |
| Average case performance + in-place | Quick Sort |
| Integer data with small range | Counting Sort |
| Large integers | Radix Sort |

**Key rule: Always use Python's built-in sort unless you have a specific reason not to.**
