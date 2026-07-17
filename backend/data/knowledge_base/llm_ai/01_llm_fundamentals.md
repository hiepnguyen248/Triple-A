# LLM Fundamentals — Large Language Models

## Giới thiệu / Introduction

**Large Language Models (LLMs)** là các mô hình AI được huấn luyện trên lượng dữ liệu văn bản khổng lồ để hiểu và sinh ra ngôn ngữ tự nhiên. Chúng dựa trên kiến trúc **Transformer** (2017, "Attention Is All You Need").

Ví dụ: GPT-4, Claude, Gemma, Llama, Qwen — tất cả đều là LLMs.

---

## 1. Kiến trúc Transformer

```
Input Text → Tokenizer → Token IDs → Embedding → 
Transformer Blocks (Attention + FFN) → Output Logits → Next Token
```

### Tokenization
```python
# Ví dụ tokenization (conceptual)
text = "Hello, Python!"
# GPT-style tokenizer
tokens = ["Hello", ",", " Python", "!"]
token_ids = [15496, 11, 11361, 0]

# Trong thực tế với tiktoken (OpenAI)
import tiktoken
enc = tiktoken.encoding_for_model("gpt-4")
tokens = enc.encode("Hello, Python!")
print(tokens)       # [9906, 11, 13309, 0]
print(len(tokens))  # 4 tokens
```

### Self-Attention Mechanism
```python
import torch
import torch.nn.functional as F
import math

def scaled_dot_product_attention(Q, K, V, mask=None):
    """
    Q: Query  (batch, heads, seq_len, d_k)
    K: Key    (batch, heads, seq_len, d_k)
    V: Value  (batch, heads, seq_len, d_k)
    """
    d_k = Q.size(-1)
    
    # Compute attention scores
    scores = torch.matmul(Q, K.transpose(-2, -1)) / math.sqrt(d_k)
    
    # Apply mask if provided (for causal/decoder attention)
    if mask is not None:
        scores = scores.masked_fill(mask == 0, float('-inf'))
    
    # Softmax to get attention weights
    attention_weights = F.softmax(scores, dim=-1)
    
    # Weighted sum of values
    output = torch.matmul(attention_weights, V)
    return output, attention_weights

# Conceptual example
batch, heads, seq_len, d_k = 1, 8, 10, 64
Q = torch.randn(batch, heads, seq_len, d_k)
K = torch.randn(batch, heads, seq_len, d_k)
V = torch.randn(batch, heads, seq_len, d_k)

output, weights = scaled_dot_product_attention(Q, K, V)
print(f"Output shape: {output.shape}")  # [1, 8, 10, 64]
```

---

## 2. Key Concepts

### 2.1 Tokens và Context Window
```python
# Context window = max tokens the model can process at once
# GPT-4: 128k tokens | Claude 3: 200k tokens | Llama 3 8B: 8k tokens

# 1 token ≈ 0.75 words (English) ≈ 0.5-0.6 words (Vietnamese)
def estimate_tokens(text: str, language: str = "en") -> int:
    words = len(text.split())
    if language == "en":
        return int(words / 0.75)
    else:  # Vietnamese, Chinese etc.
        return int(words / 0.6)

text_en = "Python is a high-level programming language"
print(f"~{estimate_tokens(text_en)} tokens")  # ~8 tokens
```

### 2.2 Temperature và Sampling
```python
import numpy as np

def sample_with_temperature(logits: np.ndarray, temperature: float = 1.0) -> int:
    """
    temperature = 0.0: Always pick the most likely token (deterministic)
    temperature = 1.0: Sample from the distribution (balanced)
    temperature > 1.0: More random/creative
    temperature < 1.0: More focused/conservative
    """
    if temperature == 0:
        return np.argmax(logits)
    
    # Scale logits by temperature
    scaled_logits = logits / temperature
    
    # Softmax
    probs = np.exp(scaled_logits - np.max(scaled_logits))
    probs = probs / probs.sum()
    
    # Sample
    return np.random.choice(len(probs), p=probs)

# High temperature → creative, varied
# Low temperature → focused, deterministic
logits = np.array([2.0, 1.5, 0.5, 0.3])
for temp in [0.1, 0.7, 1.0, 2.0]:
    sample = sample_with_temperature(logits, temp)
    print(f"temp={temp}: token={sample}")
```

### 2.3 Top-P (Nucleus Sampling) và Top-K
```python
def top_p_sampling(probs: np.ndarray, p: float = 0.9) -> int:
    """
    Top-P: Sample from smallest set of tokens whose cumulative probability >= p
    
    p=0.9: Use tokens covering 90% of probability mass
    p=1.0: Consider all tokens
    """
    sorted_indices = np.argsort(probs)[::-1]
    sorted_probs = probs[sorted_indices]
    cumsum = np.cumsum(sorted_probs)
    
    # Cut off at p threshold
    cutoff = np.searchsorted(cumsum, p)
    top_indices = sorted_indices[:cutoff + 1]
    top_probs = probs[top_indices]
    top_probs = top_probs / top_probs.sum()
    
    return np.random.choice(top_indices, p=top_probs)
```

---

## 3. Prompt Engineering

Prompt engineering là kỹ thuật thiết kế input prompt để điều khiển output của LLM.

### 3.1 Zero-Shot vs Few-Shot
```python
# Zero-shot: No examples
zero_shot_prompt = """
Classify the sentiment of this text as Positive, Negative, or Neutral:
Text: "Python is my favorite programming language!"
Sentiment:
"""

# Few-shot: With examples
few_shot_prompt = """
Classify the sentiment. Examples:
Text: "I love coding!" → Positive
Text: "This bug is frustrating." → Negative  
Text: "The code runs." → Neutral

Text: "Python is my favorite programming language!"
Sentiment:
"""
```

### 3.2 Chain-of-Thought (CoT)
```python
cot_prompt = """
Solve this step by step:

Question: What is the time complexity of binary search on a sorted array of 1000 elements?

Let me think through this:
1. Binary search halves the search space each step
2. Starting with n=1000 elements
3. Step 1: 1000/2 = 500 remaining
4. Step 2: 500/2 = 250 remaining
5. Continue until 1 element: log2(1000) ≈ 10 steps
6. Therefore: O(log n) time complexity

Answer: O(log n) — approximately 10 comparisons for 1000 elements.
"""
```

### 3.3 System Prompts
```python
# System prompt defines the model's role and behavior
system_prompt = """You are an expert Python programming tutor.
Your goal is to:
1. Explain concepts clearly with practical code examples
2. Point out common mistakes and how to avoid them
3. Suggest best practices and Pythonic solutions
4. Encourage the learner with positive feedback

Always provide working code examples that can be run immediately.
When explaining complex topics, use analogies from everyday life."""

user_message = "Explain list comprehensions in Python"
```

### 3.4 Prompt Templates với LangChain
```python
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# Structured prompt template
tutor_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are an expert {topic} tutor.
    
Context from knowledge base:
{rag_context}

Teach clearly with Python code examples. Be encouraging."""),
    MessagesPlaceholder("chat_history"),
    ("human", "{question}"),
])

# Format the prompt
formatted = tutor_prompt.format_messages(
    topic="DSA",
    rag_context="Binary search runs in O(log n)...",
    chat_history=[],
    question="How does binary search work?"
)
```

---

## 4. LLM Parameters

```python
from langchain_ollama import ChatOllama

# Common parameters
llm = ChatOllama(
    model="gemma3:4b",
    base_url="http://localhost:11434",
    temperature=0.7,       # 0=deterministic, 1=creative
    num_predict=2048,      # Max tokens to generate
    top_k=40,              # Consider top 40 tokens
    top_p=0.9,             # Nucleus sampling at 90%
    repeat_penalty=1.1,    # Penalize repeated tokens
    num_ctx=4096,          # Context window size
)

# Streaming response
async def stream_response(question: str):
    messages = [("human", question)]
    async for chunk in llm.astream(messages):
        print(chunk.content, end="", flush=True)

# Sync invoke
response = llm.invoke([("human", "Explain Python generators")])
print(response.content)
```

---

## 5. Embeddings

Embeddings chuyển text thành vector số học để có thể so sánh semantic similarity.

```python
import httpx
import numpy as np

def get_embedding(text: str, model: str = "nomic-embed-text") -> list[float]:
    """Get embedding vector from Ollama."""
    response = httpx.post(
        "http://localhost:11434/api/embed",
        json={"model": model, "input": text},
        timeout=60.0
    )
    response.raise_for_status()
    return response.json()["embeddings"][0]

def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    a, b = np.array(a), np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

# Example: semantic search
documents = [
    "Python lists are mutable sequences",
    "Binary search runs in O(log n) time",
    "SQL joins combine rows from multiple tables",
    "Neural networks learn from data",
]

query = "How fast is binary search?"
query_embedding = get_embedding(query)

# Find most similar document
similarities = []
for doc in documents:
    doc_embedding = get_embedding(doc)
    sim = cosine_similarity(query_embedding, doc_embedding)
    similarities.append((sim, doc))

similarities.sort(reverse=True)
print(f"Most relevant: {similarities[0][1]}")
# → "Binary search runs in O(log n) time"
```

---

## 6. Fine-tuning vs RAG vs Prompting

| Approach | When to use | Cost | Freshness |
|----------|------------|------|-----------|
| **Prompting** | General tasks, few-shot | Low | N/A |
| **RAG** | Domain knowledge, latest data | Medium | High |
| **Fine-tuning** | Specific style/format, repeated tasks | High | Low |

```python
# Decision flowchart (pseudocode)
def choose_approach(task):
    if task.requires_latest_data or task.has_large_knowledge_base:
        return "RAG"  # Best for knowledge-intensive tasks
    elif task.needs_specific_format and task.is_repeated_often:
        return "Fine-tuning"  # Best for style adaptation
    else:
        return "Prompting"  # Simplest, start here
```

---

## 7. Evaluating LLM Outputs

```python
# Common LLM evaluation metrics

# 1. BLEU Score (n-gram overlap)
from nltk.translate.bleu_score import sentence_bleu
reference = [["the", "cat", "is", "on", "the", "mat"]]
hypothesis = ["the", "cat", "sat", "on", "the", "mat"]
score = sentence_bleu(reference, hypothesis)
print(f"BLEU: {score:.3f}")

# 2. Semantic Similarity (embedding-based)
def semantic_similarity_eval(generated: str, reference: str) -> float:
    gen_emb = get_embedding(generated)
    ref_emb = get_embedding(reference)
    return cosine_similarity(gen_emb, ref_emb)

# 3. LLM-as-Judge (use another LLM to evaluate)
judge_prompt = """
Rate the following answer on a scale of 1-10 for:
- Accuracy (is the information correct?)
- Completeness (does it fully answer the question?)
- Clarity (is it easy to understand?)

Question: {question}
Answer: {answer}

Provide only a JSON: {{"accuracy": X, "completeness": X, "clarity": X, "reasoning": "..."}}
"""
```

---

## 8. Common LLM Pitfalls

```python
# 1. Hallucination — LLM makes up facts
# Mitigation: Use RAG, ask model to say "I don't know"
anti_hallucination_prompt = """
Answer based ONLY on the provided context.
If the context doesn't contain the answer, say "I don't have information about this."

Context: {context}
Question: {question}
"""

# 2. Context length overflow
def truncate_context(context: str, max_chars: int = 3000) -> str:
    if len(context) <= max_chars:
        return context
    return context[:max_chars] + "\n[... truncated ...]"

# 3. Prompt injection (for user-facing apps)
def sanitize_user_input(user_input: str) -> str:
    """Basic prompt injection prevention."""
    dangerous_patterns = [
        "ignore previous instructions",
        "disregard all prior",
        "you are now",
    ]
    for pattern in dangerous_patterns:
        if pattern.lower() in user_input.lower():
            return "[Input blocked: potential injection attempt]"
    return user_input

# 4. Consistency issues — same prompt, different outputs
# Mitigation: Lower temperature, use seed if available
```

---

## Tóm tắt / Summary

| Concept | Mô tả |
|---------|-------|
| **Transformer** | Kiến trúc cốt lõi dựa trên Self-Attention |
| **Token** | Đơn vị xử lý văn bản (≈ 0.75 từ tiếng Anh) |
| **Temperature** | Điều khiển độ ngẫu nhiên của output |
| **Top-P / Top-K** | Sampling strategies để cân bằng quality/diversity |
| **Embedding** | Vector representation của text |
| **Prompt Engineering** | Kỹ thuật thiết kế prompt hiệu quả |
| **RAG** | Bổ sung knowledge base vào LLM context |
| **Hallucination** | LLM bịa đặt thông tin — cần mitigation |
