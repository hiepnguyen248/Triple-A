"""
services/keyword_extractor.py - Extract structured Robot Framework keyword records.

The generator works best when RAG returns keyword-level records instead of
generic text chunks. This module extracts records from Robot resource files,
raw Robot syntax embedded in Markdown, and Python keyword libraries.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


ROBOT_EXTENSIONS = {".robot", ".resource", ".txt", ".md"}
PYTHON_EXTENSIONS = {".py"}


def _normalise_keyword_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip())


def _safe_doc_id_part(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_\-]+", "_", value.strip())
    return value.strip("_")[:120] or "keyword"


def format_keyword_record(record: Dict[str, Any]) -> str:
    """Return a compact, RAG-friendly text representation of a keyword."""
    args = record.get("arguments") or []
    lines = [
        f"Keyword: {record.get('keyword_name', '')}",
        f"Source: {record.get('source', '')}",
    ]
    if args:
        lines.append(f"Arguments: {'    '.join(args)}")
    if record.get("documentation"):
        lines.append(f"Documentation: {record['documentation']}")
    if record.get("example_usage"):
        lines.append(f"Example Usage: {record['example_usage']}")
    if record.get("implementation"):
        lines.append("Implementation:")
        lines.append(record["implementation"])
    return "\n".join(line for line in lines if line is not None)


def make_keyword_doc_id(file_path: Path, keyword_name: str, index: int) -> str:
    parent = _safe_doc_id_part(file_path.parent.name)
    source = _safe_doc_id_part(file_path.name)
    keyword = _safe_doc_id_part(keyword_name)
    return f"keyword__{parent}__{source}__{index}__{keyword}"


def extract_keyword_records(
    file_path: Path,
    text: str,
    topic: str,
    *,
    is_upload: bool = False,
) -> List[Dict[str, Any]]:
    """Extract keyword records from a source file or raw text."""
    suffix = file_path.suffix.lower()
    if suffix in PYTHON_EXTENSIONS:
        return _extract_python_keywords(file_path, text, topic, is_upload=is_upload)
    if suffix in ROBOT_EXTENSIONS or "*** Keywords ***" in text:
        return _extract_robot_keywords(file_path, text, topic, is_upload=is_upload)
    return []


def _extract_robot_keywords(
    file_path: Path,
    text: str,
    topic: str,
    *,
    is_upload: bool,
) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    in_keywords = False
    current_name: Optional[str] = None
    current_body: List[str] = []

    def flush() -> None:
        nonlocal current_name, current_body
        if not current_name:
            return
        record = _build_robot_record(file_path, current_name, current_body, topic, is_upload)
        if record:
            records.append(record)
        current_name = None
        current_body = []

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        section_match = re.match(r"^\*{3}\s*(.+?)\s*\*{3}$", stripped, flags=re.I)
        if section_match:
            flush()
            section = section_match.group(1).strip().lower()
            in_keywords = section == "keywords"
            continue
        if not in_keywords or not stripped or stripped.startswith("#"):
            continue

        is_indented = raw_line.startswith((" ", "\t"))
        if not is_indented and not stripped.startswith("["):
            flush()
            current_name = _normalise_keyword_name(stripped)
            current_body = []
        elif current_name:
            current_body.append(stripped)

    flush()
    return records


def _build_robot_record(
    file_path: Path,
    keyword_name: str,
    body: List[str],
    topic: str,
    is_upload: bool,
) -> Optional[Dict[str, Any]]:
    if not keyword_name:
        return None

    arguments: List[str] = []
    documentation: List[str] = []
    steps: List[str] = []

    for line in body:
        lower = line.lower()
        cells = re.split(r"\s{2,}|\t+", line)
        cells = [cell.strip() for cell in cells if cell.strip()]
        if lower.startswith("[arguments]"):
            arguments.extend(cells[1:])
        elif lower.startswith("[documentation]"):
            documentation.extend(cells[1:] or [line.split("]", 1)[-1].strip()])
        elif not lower.startswith(("[tags]", "[timeout]", "[teardown]", "[setup]")):
            steps.append(line)

    example_args = [arg for arg in arguments if arg.startswith("${")]
    example_usage = keyword_name
    if example_args:
        example_usage = f"{keyword_name}    " + "    ".join(example_args)

    return {
        "doc_type": "keyword",
        "keyword_name": keyword_name,
        "arguments": arguments,
        "argument_count": len(arguments),
        "documentation": " ".join(documentation).strip(),
        "example_usage": example_usage,
        "implementation": "\n".join(steps[:20]).strip(),
        "source": file_path.name,
        "file_path": str(file_path),
        "topic": topic,
        "is_upload": is_upload,
    }


def _extract_python_keywords(
    file_path: Path,
    text: str,
    topic: str,
    *,
    is_upload: bool,
) -> List[Dict[str, Any]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []

    records: List[Dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("_"):
            continue

        explicit_name = _decorated_keyword_name(node)
        keyword_name = explicit_name or node.name.replace("_", " ").title()
        args = _python_arguments(node)
        doc = ast.get_docstring(node) or ""

        records.append({
            "doc_type": "keyword",
            "keyword_name": keyword_name,
            "arguments": args,
            "argument_count": len(args),
            "documentation": doc,
            "example_usage": f"{keyword_name}" + (f"    {'    '.join('${' + a + '}' for a in args)}" if args else ""),
            "implementation": "",
            "source": file_path.name,
            "file_path": str(file_path),
            "topic": topic,
            "is_upload": is_upload,
        })
    return records


def _decorated_keyword_name(node: ast.FunctionDef | ast.AsyncFunctionDef) -> Optional[str]:
    for decorator in node.decorator_list:
        call = decorator if isinstance(decorator, ast.Call) else None
        name = None
        if isinstance(decorator, ast.Name):
            name = decorator.id
        elif isinstance(decorator, ast.Attribute):
            name = decorator.attr
        elif isinstance(call, ast.Call):
            if isinstance(call.func, ast.Name):
                name = call.func.id
            elif isinstance(call.func, ast.Attribute):
                name = call.func.attr
        if name != "keyword":
            continue
        if call and call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
            return _normalise_keyword_name(call.args[0].value)
    return None


def _python_arguments(node: ast.FunctionDef | ast.AsyncFunctionDef) -> List[str]:
    args = [arg.arg for arg in node.args.args]
    if args and args[0] in {"self", "cls"}:
        args = args[1:]
    return args
