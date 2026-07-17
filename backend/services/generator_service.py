"""
services/generator_service.py - Robot Framework test script generator.

Pipeline:
1. Retrieve structured keyword records from RAG.
2. Generate a draft Robot Framework suite.
3. Validate the generated suite.
4. Run one repair pass when validation fails.
5. Stream the final script to the frontend.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional

import httpx

from services.generator_quality import build_quality_report
from services.rag_service import get_rag_service
from services.robot_validator import validate_robot_script

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert Robot Framework test automation engineer.
Your task is to generate a valid, executable Robot Framework (.robot) test suite file.

STRICT RULES:
1. ONLY call keywords listed in the "Available Keywords" section, plus standard Robot Framework BuiltIn keywords.
2. Do NOT invent custom keywords, libraries, resources, variables, or fixtures that are not provided.
3. If no suitable keyword exists for a test step, write an indented comment:  # TODO: Implement keyword for: <description>
4. Generate exactly one Robot Framework test case for each input test item.
5. Preserve traceability: every generated test case must include tags for the source item id when provided.
6. Always include proper *** Settings *** and *** Test Cases *** sections.
7. Output ONLY the raw .robot file content. No markdown code fences. No explanations before or after.

ROBOT FRAMEWORK FORMAT REMINDER:
*** Settings ***
Documentation    <Suite description>

*** Variables ***
${VAR}    value

*** Test Cases ***
Test Case Name
    [Documentation]    Description
    [Tags]    source_id_123
    Keyword Name    arg1    arg2
    # TODO: Implement keyword for: missing step
"""


class GeneratorService:
    """Generate Robot Framework .robot test scripts from test case definitions."""

    _instance: "GeneratorService | None" = None

    def __new__(cls) -> "GeneratorService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def generate_stream(
        self,
        test_items: List[Dict[str, Any]],
        suite_name: str = "Generated Test Suite",
        ollama_base_url: str = "http://localhost:11434",
        model: str = "qwen3.5:4b",
        top_k_keywords: int = 20,
        oem: Optional[str] = None,
        project_type: Optional[str] = None,
        run_dryrun: bool = False,
        usage: Optional[dict] = None,
    ) -> Generator[str, None, None]:
        """Generate a .robot script and yield SSE-formatted events."""

        yield self._sse({"type": "phase", "phase": 1, "message": "Searching structured keyword catalog..."})

        keyword_context = self._discover_keywords(
            test_items=test_items,
            top_k=top_k_keywords,
            oem=oem,
            project_type=project_type,
        )

        yield self._sse({
            "type": "phase",
            "phase": 2,
            "message": f"Found {len(keyword_context)} keyword record(s). Generating draft...",
        })

        total_tokens = 0
        try:
            prompt = self._build_prompt(test_items, keyword_context, suite_name)
            draft, draft_tokens = self._generate_text(
                ollama_base_url=ollama_base_url,
                model=model,
                prompt=prompt,
            )
            total_tokens += draft_tokens
            draft = self._strip_markdown_fences(draft)
            repair_history: List[Dict[str, Any]] = []

            validation = validate_robot_script(
                draft,
                keyword_context,
                expected_test_count=len(test_items),
            )
            final_script = draft

            if not validation.valid:
                first_validation_errors = list(validation.errors)
                yield self._sse({
                    "type": "phase",
                    "phase": 3,
                    "message": "Validation failed. Running one repair pass...",
                    "validation": validation.to_dict(),
                })
                repair_prompt = self._build_repair_prompt(
                    script=draft,
                    validation_errors=validation.errors,
                    test_items=test_items,
                    keyword_context=keyword_context,
                    suite_name=suite_name,
                )
                repaired, repaired_tokens = self._generate_text(
                    ollama_base_url=ollama_base_url,
                    model=model,
                    prompt=repair_prompt,
                )
                total_tokens += repaired_tokens
                repaired = self._strip_markdown_fences(repaired)
                repaired_validation = validate_robot_script(
                    repaired,
                    keyword_context,
                    expected_test_count=len(test_items),
                )
                if repaired_validation.valid:
                    final_script = repaired
                    validation = repaired_validation
                    repair_history.append({
                        "attempt": 1,
                        "status": "fixed",
                        "before_errors": first_validation_errors,
                        "after_errors": repaired_validation.errors,
                    })
                else:
                    repair_history.append({
                        "attempt": 1,
                        "status": "unresolved",
                        "before_errors": first_validation_errors,
                        "after_errors": repaired_validation.errors,
                    })
                    validation.warnings.append(
                        "Repair pass did not fully resolve validation errors; review validation output."
                    )

            quality_report = build_quality_report(
                final_script,
                keyword_context,
                expected_test_count=len(test_items),
                test_items=test_items,
                run_dryrun=run_dryrun,
            )

            yield self._sse({
                "type": "validation",
                "validation": validation.to_dict(),
                "quality_report": quality_report.to_dict(),
                "repair_history": repair_history,
            })
            yield self._sse({"type": "phase", "phase": 4, "message": "Streaming final script..."})
            for token in self._chunk_for_stream(final_script):
                yield self._sse({"type": "token", "content": token})

            if usage is not None:
                usage["tokens"] = total_tokens

            yield self._sse({
                "type": "done",
                "message": "Script generation complete",
                "validation": validation.to_dict(),
                "quality_report": quality_report.to_dict(),
                "repair_history": repair_history,
            })

        except Exception as exc:
            logger.error("LLM generation failed: %s", exc)
            yield self._sse({"type": "error", "message": str(exc)})

    def _discover_keywords(
        self,
        test_items: List[Dict[str, Any]],
        top_k: int = 20,
        oem: Optional[str] = None,
        project_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Search RAG and return structured keyword records when available."""
        rag = get_rag_service()
        if not rag.is_configured():
            return []

        query = self._build_keyword_query(test_items)
        if not query.strip():
            return []

        try:
            exact_hits = []
            if hasattr(rag, "search_keywords_exact"):
                exact_hits = rag.search_keywords_exact(
                    query=query,
                    top_k=top_k,
                    oem=oem,
                    project_type=project_type,
                )

            semantic_hits = rag.search(
                query=query,
                top_k=top_k,
                oem=oem,
                project_type=project_type,
            )
        except Exception as exc:
            logger.warning("RAG keyword discovery failed: %s", exc)
            return []

        keyword_hits: List[Dict[str, Any]] = []
        fallback_hits: List[Dict[str, Any]] = []
        seen = set()

        for hit in [*exact_hits, *semantic_hits]:
            doc = hit.get("document", "")
            meta = hit.get("metadata", {})
            key = meta.get("keyword_name") or doc[:120]
            if key in seen:
                continue
            seen.add(key)
            record = {
                "content": doc,
                "source": meta.get("source", ""),
                "file_path": meta.get("file_path", ""),
                "distance": hit.get("distance", 0),
                "search_type": hit.get("search_type", "unknown"),
                "keyword_name": meta.get("keyword_name", ""),
                "arguments": self._metadata_arguments(meta),
                "argument_count": int(meta.get("argument_count") or 0),
                "doc_type": meta.get("doc_type", "chunk"),
                "oem": meta.get("oem", ""),
                "project_type": meta.get("project_type", ""),
            }
            if meta.get("doc_type") == "keyword":
                keyword_hits.append(record)
            else:
                fallback_hits.append(record)

        return keyword_hits or fallback_hits

    def _build_keyword_query(self, test_items: List[Dict[str, Any]]) -> str:
        query_parts: List[str] = []
        for item in test_items:
            query_parts.extend([
                str(item.get("name", "")),
                str(item.get("summary", "")),
                str(item.get("description", "")),
                str(item.get("preconditions", "")),
                str(item.get("expected_results", "")),
            ])
            for step in item.get("test_steps", []):
                if isinstance(step, dict):
                    query_parts.append(str(step.get("action", "")))
                    query_parts.append(str(step.get("expected", "")))
                elif isinstance(step, str):
                    query_parts.append(step)
        return " ".join(part for part in query_parts if part)[:3000]

    def _build_prompt(
        self,
        test_items: List[Dict[str, Any]],
        keyword_context: List[Dict[str, Any]],
        suite_name: str,
    ) -> str:
        lines = [f"Generate a Robot Framework test suite named: {suite_name}", ""]

        lines.append("=== Available Keywords ===")
        if keyword_context:
            for kw in keyword_context:
                if kw.get("keyword_name"):
                    lines.append(f"Keyword: {kw['keyword_name']}")
                    lines.append(f"Source: {kw.get('source', 'unknown')}")
                    if kw.get("arguments"):
                        lines.append(f"Arguments: {'    '.join(kw['arguments'])}")
                else:
                    lines.append(f"Source: {kw.get('source', 'unknown')}")
                lines.append(kw.get("content", ""))
                lines.append("---")
        else:
            lines.append("No reusable project keywords were found. Use TODO comments instead of inventing keywords.")
        lines.append("")

        lines.append("=== Test Items ===")
        for i, item in enumerate(test_items, 1):
            lines.append(f"\n[Test Item {i}]")
            lines.append(f"Name: {item.get('name', f'Test Case {i}')}")
            if item.get("id"):
                lines.append(f"Source ID: {item['id']}")
            if item.get("summary"):
                lines.append(f"Summary: {item['summary']}")
            if item.get("description"):
                lines.append(f"Description: {item['description']}")
            if item.get("preconditions"):
                lines.append(f"Preconditions: {item['preconditions']}")
            if item.get("status"):
                lines.append(f"Status: {item['status']}")
            if item.get("priority"):
                lines.append(f"Priority: {item['priority']}")

            steps = item.get("test_steps", [])
            if steps:
                lines.append("Test Steps:")
                for j, step in enumerate(steps, 1):
                    if isinstance(step, dict):
                        action = step.get("action", step.get("description", ""))
                        expected = step.get("expected", "")
                        lines.append(f"  {j}. Action: {action}")
                        if expected:
                            lines.append(f"     Expected: {expected}")
                    elif isinstance(step, str):
                        lines.append(f"  {j}. {step}")

            if item.get("expected_results"):
                lines.append(f"Expected Results: {item['expected_results']}")

        lines.append("\n=== Required Output Rules ===")
        lines.append("- Output one test case per input item, in the same order.")
        lines.append("- Add [Documentation] with the test intent and source id when available.")
        lines.append("- Add [Tags] with source_id_<id> when an item id exists.")
        lines.append("- Use only Available Keywords or BuiltIn keywords.")
        lines.append("- Do not add a custom *** Keywords *** section to bypass missing project keywords.")
        lines.append("- Prefer TODO comments over invented keywords.")
        lines.append("\n=== Now generate the complete .robot file ===")
        return "\n".join(lines)

    def _build_repair_prompt(
        self,
        script: str,
        validation_errors: List[str],
        test_items: List[Dict[str, Any]],
        keyword_context: List[Dict[str, Any]],
        suite_name: str,
    ) -> str:
        return (
            self._build_prompt(test_items, keyword_context, suite_name)
            + "\n\n=== Validation Errors To Fix ===\n"
            + "\n".join(f"- {err}" for err in validation_errors)
            + "\n\n=== Current Script ===\n"
            + script
            + "\n\n=== Repair Instructions ===\n"
            "Return the full corrected .robot file only. Preserve source_id tags. "
            "Replace unknown keyword calls with TODO comments if no allowed keyword matches."
        )

    def _generate_text(self, *, ollama_base_url: str, model: str, prompt: str) -> tuple[str, int]:
        from config import get_settings
        settings = get_settings()

        if settings.llm_provider == "exacode":
            base_url = settings.exacode_base_url.rstrip("/")
            target_model = settings.exacode_model
            headers = {}
            if settings.exacode_api_key:
                headers["Authorization"] = f"Bearer {settings.exacode_api_key}"

            with httpx.Client(timeout=180.0) as client:
                response = client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json={
                        "model": target_model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.05,
                    },
                )
                response.raise_for_status()
                res_json = response.json()
                text = res_json.get("choices", [{}])[0].get("message", {}).get("content", "")
                usage = res_json.get("usage", {})
                tokens = usage.get("total_tokens", 0)
                return text, tokens
        else:
            with httpx.Client(timeout=180.0) as client:
                response = client.post(
                    f"{ollama_base_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "system": SYSTEM_PROMPT,
                        "stream": False,
                        "options": {"temperature": 0.05, "top_p": 0.85},
                    },
                )
                response.raise_for_status()
                res_json = response.json()
                text = res_json.get("response", "")
                prompt_eval_count = res_json.get("prompt_eval_count", 0)
                eval_count = res_json.get("eval_count", 0)
                tokens = prompt_eval_count + eval_count
                return text, tokens

    def save_script(self, content: str, script_name: str, output_dir: str) -> Dict[str, Any]:
        dir_path = Path(output_dir)
        dir_path.mkdir(parents=True, exist_ok=True)

        safe_name = re.sub(r"[^\w\-. ]", "_", script_name)
        if not safe_name.endswith(".robot"):
            safe_name += ".robot"

        file_path = dir_path / safe_name
        file_path.write_text(content, encoding="utf-8")
        logger.info("Saved robot script: %s", file_path)
        return {"path": str(file_path), "name": safe_name, "size": len(content)}

    def validate_script(
        self,
        content: str,
        *,
        keyword_context: Optional[List[Dict[str, Any]]] = None,
        expected_test_count: int = 0,
        run_dryrun: bool = False,
    ) -> Dict[str, Any]:
        """Validate an edited/generated script through the same quality gate."""
        if keyword_context is None:
            keyword_context = self._keyword_catalog_records()
        report = build_quality_report(
            content,
            keyword_context,
            expected_test_count=expected_test_count,
            run_dryrun=run_dryrun,
        )
        return report.to_dict()

    def _keyword_catalog_records(self) -> List[Dict[str, Any]]:
        rag = get_rag_service()
        if not rag.is_configured() or not hasattr(rag, "keyword_catalog"):
            return []
        records: List[Dict[str, Any]] = []
        try:
            hits = rag.keyword_catalog()
        except Exception as exc:
            logger.warning("Keyword catalog lookup failed: %s", exc)
            return []
        for hit in hits:
            meta = hit.get("metadata", {})
            records.append({
                "content": hit.get("document", ""),
                "source": meta.get("source", ""),
                "file_path": meta.get("file_path", ""),
                "distance": hit.get("distance", 0),
                "search_type": hit.get("search_type", "catalog"),
                "keyword_name": meta.get("keyword_name", ""),
                "arguments": self._metadata_arguments(meta),
                "argument_count": int(meta.get("argument_count") or 0),
                "doc_type": meta.get("doc_type", "keyword"),
            })
        return records

    def list_scripts(self, scripts_dir: str) -> List[Dict[str, Any]]:
        scripts = []
        base = Path(scripts_dir)
        if not base.exists():
            return scripts
        for file_path in sorted(base.rglob("*.robot")):
            scripts.append({
                "name": file_path.name,
                "path": str(file_path),
                "relative_path": str(file_path.relative_to(base)),
                "size": file_path.stat().st_size,
                "modified": file_path.stat().st_mtime,
            })
        return scripts

    def browse_directory(self, path: str) -> Dict[str, Any]:
        target = Path(path) if path else Path(".")
        try:
            target = target.resolve()
        except Exception:
            return {"error": "Invalid path"}

        entries = []
        try:
            for item in sorted(target.iterdir()):
                if item.is_dir():
                    entries.append({"name": item.name, "path": str(item), "type": "directory"})
        except PermissionError:
            return {"error": "Permission denied", "path": str(target)}

        parent = str(target.parent) if target.parent != target else None
        return {"current": str(target), "parent": parent, "entries": entries}

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:robotframework|robot|text)?\s*", "", text, flags=re.I)
            text = re.sub(r"\s*```$", "", text)
        return text.strip() + "\n"

    @staticmethod
    def _chunk_for_stream(text: str, size: int = 700) -> Iterable[str]:
        for i in range(0, len(text), size):
            yield text[i : i + size]

    @staticmethod
    def _metadata_arguments(meta: Dict[str, Any]) -> List[str]:
        raw = meta.get("arguments") or ""
        if isinstance(raw, list):
            return [str(item) for item in raw]
        return [arg.strip() for arg in str(raw).split(",") if arg.strip()]

    @staticmethod
    def _sse(event: Dict[str, Any]) -> str:
        return f"data: {json.dumps(event)}\n\n"


_generator_service: GeneratorService | None = None


def get_generator_service() -> GeneratorService:
    global _generator_service
    if _generator_service is None:
        _generator_service = GeneratorService()
    return _generator_service
