# Trees and Graphs in Python
# Cây và Đồ thị trong Python

## Binary Tree / Cây nhị phân

A **binary tree** is a hierarchical data structure where each node has at most two children: **left** and **right**.

```
        1          ← Root
       / \
      2   3
     / \   \
    4   5   6
```

```python
class TreeNode:
    """Node for a binary tree."""

    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right

    def __repr__(self):
        return f"TreeNode({self.val})"


# Build the example tree above
root = TreeNode(1)
root.left = TreeNode(2)
root.right = TreeNode(3)
root.left.left = TreeNode(4)
root.left.right = TreeNode(5)
root.right.right = TreeNode(6)
```

---

## Tree Traversals / Duyệt cây

### DFS Traversals (Depth-First Search)

```python
def inorder(root: TreeNode) -> list[int]:
    """Left → Root → Right. Gives sorted order for BST. O(n)"""
    if not root:
        return []
    return inorder(root.left) + [root.val] + inorder(root.right)


def preorder(root: TreeNode) -> list[int]:
    """Root → Left → Right. Good for copying/serialising tree. O(n)"""
    if not root:
        return []
    return [root.val] + preorder(root.left) + preorder(root.right)


def postorder(root: TreeNode) -> list[int]:
    """Left → Right → Root. Good for deletion / expression trees. O(n)"""
    if not root:
        return []
    return postorder(root.left) + postorder(root.right) + [root.val]


print(inorder(root))    # [4, 2, 5, 1, 3, 6]
print(preorder(root))   # [1, 2, 4, 5, 3, 6]
print(postorder(root))  # [4, 5, 2, 6, 3, 1]
```

### BFS / Level-Order Traversal

```python
from collections import deque

def level_order(root: TreeNode) -> list[list[int]]:
    """
    Level-by-level BFS traversal.
    Time: O(n), Space: O(w) where w = max tree width.
    """
    if not root:
        return []

    result = []
    queue = deque([root])

    while queue:
        level_size = len(queue)
        level = []

        for _ in range(level_size):
            node = queue.popleft()
            level.append(node.val)
            if node.left:
                queue.append(node.left)
            if node.right:
                queue.append(node.right)

        result.append(level)

    return result


print(level_order(root))  # [[1], [2, 3], [4, 5, 6]]
```

---

## Binary Search Tree (BST) / Cây tìm kiếm nhị phân

A BST is a binary tree where for every node:
- All values in the **left subtree** are **less than** the node's value
- All values in the **right subtree** are **greater than** the node's value

```python
class BST:
    """Binary Search Tree with insert, search, delete operations."""

    def __init__(self):
        self.root = None

    def insert(self, val: int) -> None:
        """Insert value. O(h) — h = height (O(log n) balanced, O(n) worst)"""
        self.root = self._insert(self.root, val)

    def _insert(self, node: TreeNode, val: int) -> TreeNode:
        if not node:
            return TreeNode(val)
        if val < node.val:
            node.left = self._insert(node.left, val)
        elif val > node.val:
            node.right = self._insert(node.right, val)
        # Equal values: ignore (or handle duplicates as needed)
        return node

    def search(self, val: int) -> bool:
        """Check if value exists. O(h)"""
        return self._search(self.root, val)

    def _search(self, node: TreeNode, val: int) -> bool:
        if not node:
            return False
        if val == node.val:
            return True
        if val < node.val:
            return self._search(node.left, val)
        return self._search(node.right, val)

    def delete(self, val: int) -> None:
        """Delete value. O(h)"""
        self.root = self._delete(self.root, val)

    def _delete(self, node: TreeNode, val: int) -> TreeNode:
        if not node:
            return None
        if val < node.val:
            node.left = self._delete(node.left, val)
        elif val > node.val:
            node.right = self._delete(node.right, val)
        else:
            # Node to delete found
            if not node.left:
                return node.right  # Replace with right child
            if not node.right:
                return node.left   # Replace with left child
            # Node has two children: replace with in-order successor (min of right subtree)
            successor = self._find_min(node.right)
            node.val = successor.val
            node.right = self._delete(node.right, successor.val)
        return node

    def _find_min(self, node: TreeNode) -> TreeNode:
        while node.left:
            node = node.left
        return node

    def inorder(self) -> list[int]:
        result = []
        self._inorder(self.root, result)
        return result

    def _inorder(self, node: TreeNode, result: list) -> None:
        if node:
            self._inorder(node.left, result)
            result.append(node.val)
            self._inorder(node.right, result)


# Usage
bst = BST()
for val in [5, 3, 7, 1, 4, 6, 8]:
    bst.insert(val)

print(bst.inorder())    # [1, 3, 4, 5, 6, 7, 8] — sorted!
print(bst.search(4))    # True
print(bst.search(9))    # False
bst.delete(3)
print(bst.inorder())    # [1, 4, 5, 6, 7, 8]
```

---

## Graph Representations / Biểu diễn đồ thị

```python
# Adjacency List (most common)
graph_adj_list = {
    0: [1, 2],
    1: [0, 3, 4],
    2: [0, 5],
    3: [1],
    4: [1, 5],
    5: [2, 4],
}

# Adjacency Matrix (for dense graphs)
# matrix[i][j] = 1 means edge from i to j
n = 6
matrix = [[0] * n for _ in range(n)]
edges = [(0,1),(0,2),(1,3),(1,4),(2,5),(4,5)]
for u, v in edges:
    matrix[u][v] = 1
    matrix[v][u] = 1  # Undirected

# Edge List
edge_list = [(0,1), (0,2), (1,3), (1,4), (2,5), (4,5)]
```

---

## Graph BFS / DFS

```python
from collections import deque

def bfs_graph(graph: dict, start: int) -> list[int]:
    """
    BFS — finds shortest path in unweighted graphs.
    Time: O(V + E), Space: O(V)
    """
    visited = set([start])
    queue = deque([start])
    order = []

    while queue:
        node = queue.popleft()
        order.append(node)
        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    return order


def dfs_iterative(graph: dict, start: int) -> list[int]:
    """
    DFS using explicit stack — avoids Python recursion limit.
    Time: O(V + E), Space: O(V)
    """
    visited = set()
    stack = [start]
    order = []

    while stack:
        node = stack.pop()
        if node not in visited:
            visited.add(node)
            order.append(node)
            for neighbor in reversed(graph.get(node, [])):
                if neighbor not in visited:
                    stack.append(neighbor)

    return order


def dfs_recursive(graph: dict, node: int, visited: set = None) -> list[int]:
    """DFS recursive version."""
    if visited is None:
        visited = set()
    visited.add(node)
    result = [node]
    for neighbor in graph.get(node, []):
        if neighbor not in visited:
            result.extend(dfs_recursive(graph, neighbor, visited))
    return result


graph = {0: [1, 2], 1: [0, 3, 4], 2: [0, 5], 3: [1], 4: [1, 5], 5: [2, 4]}
print(bfs_graph(graph, 0))       # [0, 1, 2, 3, 4, 5]
print(dfs_iterative(graph, 0))   # [0, 2, 5, 4, 1, 3]
```

---

## Shortest Path — Dijkstra's Algorithm

```python
import heapq

def dijkstra(graph: dict, start: int) -> dict[int, int]:
    """
    Dijkstra's shortest path algorithm.
    graph: {node: [(neighbor, weight), ...]}
    Time: O((V + E) log V), Space: O(V)
    """
    distances = {node: float('inf') for node in graph}
    distances[start] = 0
    heap = [(0, start)]  # (distance, node)

    while heap:
        dist, node = heapq.heappop(heap)

        if dist > distances[node]:
            continue  # Skip outdated entries

        for neighbor, weight in graph.get(node, []):
            new_dist = dist + weight
            if new_dist < distances[neighbor]:
                distances[neighbor] = new_dist
                heapq.heappush(heap, (new_dist, neighbor))

    return distances


weighted_graph = {
    0: [(1, 4), (2, 1)],
    1: [(3, 1)],
    2: [(1, 2), (3, 5)],
    3: []
}
print(dijkstra(weighted_graph, 0))
# {0: 0, 1: 3, 2: 1, 3: 4}
```

---

## Classic Tree Problems / Bài toán cây cổ điển

### Maximum Depth of Binary Tree

```python
def max_depth(root: TreeNode) -> int:
    """Time: O(n), Space: O(h)"""
    if not root:
        return 0
    return 1 + max(max_depth(root.left), max_depth(root.right))
```

### Lowest Common Ancestor

```python
def lca(root: TreeNode, p: TreeNode, q: TreeNode) -> TreeNode:
    """
    Find Lowest Common Ancestor of p and q.
    Time: O(n), Space: O(h)
    """
    if not root or root is p or root is q:
        return root
    left = lca(root.left, p, q)
    right = lca(root.right, p, q)
    if left and right:
        return root  # p and q are in different subtrees
    return left or right
```

### Validate BST

```python
def is_valid_bst(root: TreeNode, low=float('-inf'), high=float('inf')) -> bool:
    """
    Validate that a tree satisfies BST property.
    Time: O(n), Space: O(h)
    """
    if not root:
        return True
    if root.val <= low or root.val >= high:
        return False
    return (is_valid_bst(root.left, low, root.val) and
            is_valid_bst(root.right, root.val, high))
```

---

## Summary: Tree & Graph Complexity

| Operation | BST (balanced) | BST (worst) | BFS/DFS |
|-----------|---------------|-------------|---------|
| Search | O(log n) | O(n) | O(V + E) |
| Insert | O(log n) | O(n) | N/A |
| Delete | O(log n) | O(n) | N/A |
| Min/Max | O(log n) | O(n) | N/A |

**When to use BFS vs DFS:**
- **BFS**: Shortest path, level-order, "closest" nodes first
- **DFS**: Path existence, topological sort, cycle detection, backtracking
