# AI Agents — Autonomous LLM-Powered Systems

## Giới thiệu

**AI Agents** là hệ thống sử dụng LLM để tự động lập kế hoạch và thực hiện các bước hành động nhằm đạt mục tiêu — thay vì chỉ trả lời một câu hỏi đơn lẻ.

```
User Goal → Agent (LLM + Tools + Memory) → Actions → Result
```

---

## 1. ReAct Pattern (Reason + Act)

ReAct là pattern phổ biến nhất: LLM lặp vòng **Thought → Action → Observation** đến khi đạt mục tiêu.

```python
from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.prompts import PromptTemplate

llm = ChatOllama(model="gemma3:4b", temperature=0)

@tool
def search_python_docs(query: str) -> str:
    """Search Python documentation for a given query."""
    # In real app, this would call an API or search a vector DB
    docs = {
        "list": "list: mutable sequence. Methods: append, extend, remove, pop, sort",
        "dict": "dict: key-value mapping. Methods: get, keys, values, items, update",
        "generator": "generator: lazy iterator. Use yield keyword. Memory-efficient.",
    }
    for key, value in docs.items():
        if key.lower() in query.lower():
            return value
    return "No specific documentation found. Try a different query."

@tool
def run_code(code: str) -> str:
    """Execute Python code snippet and return output."""
    import io, sys
    stdout = io.StringIO()
    sys.stdout = stdout
    try:
        exec(code, {"__builtins__": __builtins__})
        return stdout.getvalue() or "(no output)"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
    finally:
        sys.stdout = sys.__stdout__

@tool
def calculate(expression: str) -> str:
    """Safely evaluate a mathematical expression."""
    try:
        result = eval(expression, {"__builtins__": {}}, {})
        return str(result)
    except Exception as e:
        return f"Error: {e}"

# ReAct prompt
react_prompt = PromptTemplate.from_template("""
You are a Python learning assistant with access to tools.

TOOLS:
{tools}

Use this format:
Question: the input question you must answer
Thought: think about what to do
Action: the tool to use [{tool_names}]
Action Input: the input to the tool
Observation: the result of the action
... (repeat Thought/Action/Observation as needed)
Thought: I now know the final answer
Final Answer: the final answer to the original question

Question: {input}
Thought: {agent_scratchpad}
""")

tools = [search_python_docs, run_code, calculate]
agent = create_react_agent(llm, tools, react_prompt)
executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    max_iterations=5,
    handle_parsing_errors=True,
)

result = executor.invoke({"input": "What is a Python generator and what does this code output: [x**2 for x in range(5)]?"})
print(result["output"])
```

---

## 2. LangGraph — Stateful Multi-Step Agents

LangGraph allows building agents as **state machines** with explicit control flow.

```python
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from typing import TypedDict, Annotated, Sequence
import operator

# Define state
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    topic: str
    rag_context: str
    response: str

# Node functions
def retrieve_context(state: AgentState) -> AgentState:
    """RAG retrieval node."""
    query = state["messages"][-1].content
    topic = state.get("topic", "general")
    
    # Simulate RAG search
    context = f"Retrieved context for '{query}' on topic '{topic}'"
    return {"rag_context": context}

def generate_response(state: AgentState) -> AgentState:
    """LLM generation node."""
    llm = ChatOllama(model="gemma3:4b", temperature=0.7)
    
    messages = [
        SystemMessage(content=f"""You are a Python tutor.
        
Context: {state.get('rag_context', 'No context available')}

Answer helpfully with code examples."""),
        *state["messages"],
    ]
    
    response = llm.invoke(messages)
    return {
        "messages": [AIMessage(content=response.content)],
        "response": response.content
    }

def should_retrieve(state: AgentState) -> str:
    """Routing function — decide if RAG is needed."""
    last_message = state["messages"][-1].content
    
    # Skip RAG for simple greetings
    if len(last_message) < 20 or last_message.lower() in ["hi", "hello", "thanks"]:
        return "generate"
    return "retrieve"

# Build graph
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("retrieve", retrieve_context)
workflow.add_node("generate", generate_response)

# Conditional entry
workflow.set_conditional_entry_point(
    should_retrieve,
    {"retrieve": "retrieve", "generate": "generate"}
)

# Edges
workflow.add_edge("retrieve", "generate")
workflow.add_edge("generate", END)

# Compile
app = workflow.compile()

# Run
result = app.invoke({
    "messages": [HumanMessage(content="Explain Python decorators with examples")],
    "topic": "oop",
    "rag_context": "",
    "response": "",
})

print(result["response"])
```

---

## 3. Multi-Agent Systems

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, Literal

class ResearchState(TypedDict):
    question: str
    research_notes: str
    code_example: str
    final_answer: str
    next_agent: str

# Specialized agents
def researcher_agent(state: ResearchState) -> ResearchState:
    """Research agent — finds relevant information."""
    llm = ChatOllama(model="gemma3:4b", temperature=0)
    
    prompt = f"""You are a research expert. Find key facts about:
{state['question']}

Provide concise, accurate notes."""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        "research_notes": response.content,
        "next_agent": "coder"
    }

def coder_agent(state: ResearchState) -> ResearchState:
    """Coding agent — writes Python examples."""
    llm = ChatOllama(model="gemma3:4b", temperature=0.3)
    
    prompt = f"""Based on these research notes:
{state['research_notes']}

Write a clear Python code example demonstrating the concept.
Topic: {state['question']}"""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        "code_example": response.content,
        "next_agent": "reviewer"
    }

def reviewer_agent(state: ResearchState) -> ResearchState:
    """Review and combine into final answer."""
    llm = ChatOllama(model="gemma3:4b", temperature=0.5)
    
    prompt = f"""Combine this research and code into a clear tutorial:

Research: {state['research_notes']}
Code: {state['code_example']}

Question was: {state['question']}

Format as: 1. Concept explanation, 2. Code example, 3. Key takeaways"""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        "final_answer": response.content,
        "next_agent": "END"
    }

def route_agent(state: ResearchState) -> str:
    return state["next_agent"]

# Build multi-agent graph
workflow = StateGraph(ResearchState)
workflow.add_node("researcher", researcher_agent)
workflow.add_node("coder", coder_agent)
workflow.add_node("reviewer", reviewer_agent)

workflow.set_entry_point("researcher")
workflow.add_conditional_edges("researcher", route_agent, {"coder": "coder"})
workflow.add_conditional_edges("coder", route_agent, {"reviewer": "reviewer"})
workflow.add_conditional_edges("reviewer", route_agent, {"END": END})

multi_agent = workflow.compile()

result = multi_agent.invoke({
    "question": "How does Python's asyncio event loop work?",
    "research_notes": "",
    "code_example": "",
    "final_answer": "",
    "next_agent": "researcher",
})
print(result["final_answer"])
```

---

## 4. Memory Types for Agents

```python
# 1. Short-term: In-conversation context
from langchain_community.chat_message_histories import ChatMessageHistory

session_history = ChatMessageHistory()
session_history.add_user_message("What is a Python list?")
session_history.add_ai_message("A list is a mutable sequence...")

# 2. Long-term: Vector DB semantic memory
class SemanticMemory:
    def __init__(self, vectorstore):
        self.store = vectorstore
    
    def save(self, text: str, metadata: dict = None):
        from langchain_core.documents import Document
        doc = Document(page_content=text, metadata=metadata or {})
        self.store.add_documents([doc])
    
    def recall(self, query: str, k: int = 3) -> list[str]:
        results = self.store.similarity_search(query, k=k)
        return [r.page_content for r in results]

# 3. Episodic: Store conversation summaries
class EpisodicMemory:
    def __init__(self, llm):
        self.llm = llm
        self.episodes = []
    
    def summarize_conversation(self, messages: list) -> str:
        conversation = "\n".join(
            f"{m.type}: {m.content}" for m in messages
        )
        summary_prompt = f"Summarize this learning conversation in 2-3 sentences:\n{conversation}"
        response = self.llm.invoke([HumanMessage(content=summary_prompt)])
        return response.content
    
    def save_episode(self, messages: list, topic: str):
        summary = self.summarize_conversation(messages)
        self.episodes.append({"topic": topic, "summary": summary})
    
    def get_relevant_episodes(self, topic: str) -> list[dict]:
        return [e for e in self.episodes if e["topic"] == topic]
```

---

## 5. Tool Design Best Practices

```python
from langchain_core.tools import tool
from pydantic import BaseModel, Field

# Well-designed tool with proper schema
class SearchInput(BaseModel):
    query: str = Field(description="The search query")
    topic: str = Field(
        description="Topic filter: dsa, oop, database, llm_ai, web, automation",
        default="all"
    )
    limit: int = Field(description="Max results to return", default=3, ge=1, le=10)

@tool(args_schema=SearchInput)
def search_knowledge_base(query: str, topic: str = "all", limit: int = 3) -> str:
    """
    Search the Python learning knowledge base for relevant information.
    
    Use this when the user asks about a specific Python concept and you need
    accurate, up-to-date information from the knowledge base.
    """
    # Implementation would call RAG service
    return f"Found {limit} results for '{query}' in topic '{topic}'"

# Tool with error handling
@tool
def execute_python(code: str) -> str:
    """
    Execute Python code safely and return the output.
    Only use for simple, safe code snippets (no file I/O, no network calls).
    """
    import sys
    import io
    
    # Safety check
    dangerous = ["import os", "import sys", "__import__", "eval(", "exec("]
    for danger in dangerous:
        if danger in code:
            return f"Safety error: '{danger}' is not allowed"
    
    stdout = io.StringIO()
    sys.stdout = stdout
    try:
        safe_globals = {"__builtins__": {"print": print, "range": range, "len": len}}
        exec(code, safe_globals)
        return stdout.getvalue() or "(code ran successfully, no output)"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
    finally:
        sys.stdout = sys.__stdout__
```

---

## Tóm tắt

| Pattern | Mô tả | Dùng khi |
|---------|-------|----------|
| **ReAct** | Reason + Act loop | Simple tool-using agents |
| **LangGraph** | State machine workflow | Complex multi-step pipelines |
| **Multi-Agent** | Specialized collaborating agents | Large, complex tasks |
| **Short-term memory** | In-context messages | Single conversation |
| **Long-term memory** | Vector DB + summaries | Persistent user knowledge |
