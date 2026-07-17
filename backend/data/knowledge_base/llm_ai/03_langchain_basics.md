# LangChain Basics — Building LLM Applications

## Giới thiệu

**LangChain** là framework Python để xây dựng ứng dụng với LLMs. Nó cung cấp các abstractions cho: LLMs, prompts, chains, memory, tools và RAG.

```bash
pip install langchain langchain-ollama langchain-community chromadb
```

---

## 1. Core Components

### 1.1 LLMs & Chat Models

```python
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

# Initialize local LLM via Ollama
llm = ChatOllama(
    model="gemma3:4b",
    base_url="http://localhost:11434",
    temperature=0.7,
)

# Simple invoke
response = llm.invoke([HumanMessage(content="What is a Python decorator?")])
print(response.content)

# With system message
messages = [
    SystemMessage(content="You are an expert Python tutor. Be concise."),
    HumanMessage(content="Explain list comprehensions"),
]
response = llm.invoke(messages)
print(response.content)

# Streaming
for chunk in llm.stream(messages):
    print(chunk.content, end="", flush=True)
```

### 1.2 Prompt Templates

```python
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# Basic template
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a {role}. Topic: {topic}"),
    ("human", "{question}"),
])

# Format and invoke
chain = prompt | llm
response = chain.invoke({
    "role": "Python expert",
    "topic": "DSA",
    "question": "What is the time complexity of dict lookup?",
})
print(response.content)

# With chat history
chat_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful Python tutor."),
    MessagesPlaceholder("history"),
    ("human", "{question}"),
])

# Build chain with history
chat_chain = chat_prompt | llm

history = []
def ask(question: str) -> str:
    response = chat_chain.invoke({
        "history": history,
        "question": question,
    })
    history.append(HumanMessage(content=question))
    history.append(AIMessage(content=response.content))
    return response.content

print(ask("What is a generator?"))
print(ask("How is it different from a list?"))  # Uses history context
```

### 1.3 Output Parsers

```python
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from langchain_core.pydantic_v1 import BaseModel, Field
from typing import List

# String output (default)
chain = prompt | llm | StrOutputParser()
result: str = chain.invoke({...})

# Structured JSON output
class QuizQuestion(BaseModel):
    question: str = Field(description="The question text")
    options: List[str] = Field(description="4 answer options")
    correct_index: int = Field(description="Index of correct answer (0-3)")
    explanation: str = Field(description="Why this answer is correct")

json_parser = JsonOutputParser(pydantic_object=QuizQuestion)

quiz_prompt = ChatPromptTemplate.from_messages([
    ("system", "Generate quiz questions as JSON. {format_instructions}"),
    ("human", "Generate a question about {topic}"),
]).partial(format_instructions=json_parser.get_format_instructions())

quiz_chain = quiz_prompt | llm | json_parser
question = quiz_chain.invoke({"topic": "Python decorators"})
print(question)  # QuizQuestion object
```

---

## 2. LCEL — LangChain Expression Language

LCEL cho phép compose chains bằng cách dùng `|` operator.

```python
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

llm = ChatOllama(model="gemma3:4b")

# Basic chain: prompt → llm → parser
simple_chain = (
    ChatPromptTemplate.from_template("Explain {concept} in Python")
    | llm
    | StrOutputParser()
)

result = simple_chain.invoke({"concept": "closures"})

# Parallel chains with RunnablePassthrough
from langchain_core.runnables import RunnableParallel

parallel_chain = RunnableParallel({
    "answer": simple_chain,
    "concept": RunnablePassthrough(),  # passes original input
})

result = parallel_chain.invoke({"concept": "generators"})
print(result["concept"])  # {"concept": "generators"}
print(result["answer"])   # explanation of generators

# Custom transform with RunnableLambda
def add_code_request(inputs: dict) -> dict:
    inputs["concept"] = inputs["concept"] + " with a code example"
    return inputs

chain_with_transform = (
    RunnableLambda(add_code_request)
    | ChatPromptTemplate.from_template("Explain {concept} in Python")
    | llm
    | StrOutputParser()
)
```

---

## 3. Memory & Conversation History

```python
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory

# In-memory chat history
store = {}

def get_session_history(session_id: str) -> ChatMessageHistory:
    if session_id not in store:
        store[session_id] = ChatMessageHistory()
    return store[session_id]

# Prompt with history
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a Python tutor. Be concise and use examples."),
    MessagesPlaceholder("history"),
    ("human", "{input}"),
])

chain = prompt | llm | StrOutputParser()

# Wrap with history management
chain_with_history = RunnableWithMessageHistory(
    chain,
    get_session_history,
    input_messages_key="input",
    history_messages_key="history",
)

# Multi-turn conversation
config = {"configurable": {"session_id": "user_123"}}

response1 = chain_with_history.invoke(
    {"input": "What is a Python decorator?"},
    config=config
)
print(response1)

response2 = chain_with_history.invoke(
    {"input": "Can you show me a real-world example?"},
    config=config  # Same session = has context from response1
)
print(response2)
```

---

## 4. Document Loaders & Text Splitters

```python
from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader,
    DirectoryLoader,
)
from langchain.text_splitter import RecursiveCharacterTextSplitter

# Load a text file
loader = TextLoader("python_notes.txt", encoding="utf-8")
documents = loader.load()
print(f"Loaded {len(documents)} documents")

# Load all markdown files in a directory
dir_loader = DirectoryLoader(
    path="./knowledge_base",
    glob="**/*.md",
    loader_cls=TextLoader,
)
docs = dir_loader.load()

# Split into chunks
splitter = RecursiveCharacterTextSplitter(
    chunk_size=800,        # Max characters per chunk
    chunk_overlap=150,     # Overlap between chunks
    separators=["\n## ", "\n### ", "\n\n", "\n", " "],  # Split priority
)

chunks = splitter.split_documents(docs)
print(f"Split into {len(chunks)} chunks")
print(f"Sample chunk: {chunks[0].page_content[:200]}")
print(f"Metadata: {chunks[0].metadata}")
```

---

## 5. Vector Stores with LangChain

```python
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OllamaEmbeddings
from langchain_core.documents import Document

# Initialize Ollama embeddings
embeddings = OllamaEmbeddings(
    model="nomic-embed-text",
    base_url="http://localhost:11434",
)

# Create vector store from documents
vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    collection_name="python_learning",
    persist_directory="./chroma_db",
)

# Or load existing
vectorstore = Chroma(
    collection_name="python_learning",
    embedding_function=embeddings,
    persist_directory="./chroma_db",
)

# Similarity search
query = "How does binary search work?"
results = vectorstore.similarity_search(query, k=3)
for doc in results:
    print(f"Source: {doc.metadata.get('source', 'unknown')}")
    print(f"Content: {doc.page_content[:150]}\n")

# Search with scores
results_with_scores = vectorstore.similarity_search_with_score(query, k=3)
for doc, score in results_with_scores:
    print(f"Score: {score:.4f} | {doc.page_content[:100]}")
```

---

## 6. Complete RAG Chain

```python
from langchain_core.runnables import RunnablePassthrough

def format_docs(docs):
    return "\n\n---\n\n".join(doc.page_content for doc in docs)

# Create retriever
retriever = vectorstore.as_retriever(
    search_type="similarity",
    search_kwargs={"k": 4},
)

# RAG prompt
rag_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a Python learning assistant.
    
Answer based on the following context from the knowledge base:

{context}

If the context doesn't contain the answer, say so honestly.
Always include Python code examples when relevant."""),
    ("human", "{question}"),
])

# RAG chain
rag_chain = (
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | rag_prompt
    | llm
    | StrOutputParser()
)

# Use it
answer = rag_chain.invoke("What is the time complexity of QuickSort?")
print(answer)

# Streaming RAG
async def stream_rag(question: str):
    async for chunk in rag_chain.astream(question):
        print(chunk, end="", flush=True)
```

---

## 7. LangChain Tools

```python
from langchain_core.tools import tool
from langchain.agents import create_react_agent, AgentExecutor
from langchain import hub

@tool
def calculate_complexity(algorithm: str) -> str:
    """Look up the time complexity of a common algorithm."""
    complexities = {
        "binary_search": "O(log n)",
        "bubble_sort": "O(n²)",
        "merge_sort": "O(n log n)",
        "quicksort": "O(n log n) average, O(n²) worst",
        "dict_lookup": "O(1) average",
        "list_search": "O(n)",
    }
    return complexities.get(
        algorithm.lower().replace(" ", "_"),
        f"Unknown algorithm: {algorithm}"
    )

@tool
def run_python_code(code: str) -> str:
    """Execute Python code and return the output. Use for simple calculations."""
    import io, sys
    old_stdout = sys.stdout
    sys.stdout = buffer = io.StringIO()
    try:
        exec(code, {"__builtins__": __builtins__})
        output = buffer.getvalue()
    except Exception as e:
        output = f"Error: {e}"
    finally:
        sys.stdout = old_stdout
    return output or "No output"

# Create ReAct agent
tools = [calculate_complexity, run_python_code]
prompt = hub.pull("hwchase17/react")

agent = create_react_agent(llm, tools, prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

result = agent_executor.invoke({
    "input": "What is the complexity of merge sort, and compute 2**10?"
})
print(result["output"])
```

---

## Tóm tắt / Key Takeaways

| Component | Use Case |
|-----------|----------|
| `ChatOllama` | Local LLM via Ollama |
| `ChatPromptTemplate` | Structured prompt design |
| `LCEL (|)` | Compose chains declaratively |
| `RunnableWithMessageHistory` | Multi-turn conversations |
| `RecursiveCharacterTextSplitter` | Document chunking |
| `Chroma` | Vector store for RAG |
| `@tool` | Define agent tools |
| `AgentExecutor` | Run ReAct agents |
