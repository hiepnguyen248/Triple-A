"""
services/robot_validator.py - Lightweight validation for generated Robot files.

This does not replace `robot --dryrun`; it catches common generation mistakes
without requiring a complete execution environment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Set


BUILTIN_KEYWORDS: Set[str] = {
    "log",
    "log to console",
    "should be equal",
    "should be equal as strings",
    "should contain",
    "should not contain",
    "should be true",
    "should not be true",
    "sleep",
    "fail",
    "run keyword",
    "run keyword if",
    "wait until keyword succeeds",
    "set variable",
    "create list",
    "create dictionary",
    "no operation",
    "if",
    "else",
    "else if",
    "end",
    "for",
}


@dataclass
class ValidationResult:
    valid: bool
    errors: List[str]
    warnings: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def normalise_keyword(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def validate_robot_script(
    script: str,
    keyword_records: Iterable[Dict[str, Any]],
    *,
    expected_test_count: int = 0,
) -> ValidationResult:
    errors: List[str] = []
    warnings: List[str] = []

    sections = _parse_sections(script)
    for required in ("settings", "test cases"):
        if required not in sections:
            errors.append(f"Missing required section: *** {required.title()} ***")

    test_names = _test_case_names(sections.get("test cases", []))
    if expected_test_count and len(test_names) != expected_test_count:
        errors.append(
            f"Expected {expected_test_count} test case(s), found {len(test_names)}"
        )

    catalog = {
        normalise_keyword(record.get("keyword_name", "")): record
        for record in keyword_records
        if record.get("keyword_name")
    }

    local_keywords = {
        normalise_keyword(name)
        for name in _keyword_names(sections.get("keywords", []))
    }
    invented_local_keywords = sorted(local_keywords - set(catalog))
    for keyword in invented_local_keywords:
        errors.append(f"Generated custom keyword is not in catalog: {keyword}")

    allowed = set(catalog) | BUILTIN_KEYWORDS

    for call in _keyword_calls(sections.get("test cases", [])):
        keyword = normalise_keyword(call["keyword"])
        if not keyword or keyword.startswith("#") or keyword.startswith("["):
            continue
        if keyword not in allowed:
            errors.append(f"Unknown keyword call: {call['keyword']}")
            continue
        record = catalog.get(keyword)
        if record:
            expected_args = int(record.get("argument_count") or 0)
            if expected_args and len(call["args"]) < expected_args:
                errors.append(
                    f"Keyword '{call['keyword']}' expects at least {expected_args} argument(s), got {len(call['args'])}"
                )

    if "TODO: Implement keyword for:" in script:
        warnings.append("Script contains TODO keyword placeholders")

    return ValidationResult(valid=not errors, errors=errors, warnings=warnings)


def _parse_sections(script: str) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {}
    current = None
    for line in script.splitlines():
        match = re.match(r"^\s*\*{3}\s*(.+?)\s*\*{3}\s*$", line, flags=re.I)
        if match:
            current = match.group(1).strip().lower()
            sections.setdefault(current, [])
            continue
        if current:
            sections[current].append(line.rstrip())
    return sections


def _test_case_names(lines: List[str]) -> List[str]:
    names = []
    for line in lines:
        stripped = line.strip()
        if stripped and not line.startswith((" ", "\t")) and not stripped.startswith("#"):
            names.append(stripped)
    return names


def _keyword_names(lines: List[str]) -> List[str]:
    names = []
    for line in lines:
        stripped = line.strip()
        if stripped and not line.startswith((" ", "\t")) and not stripped.startswith("#"):
            names.append(stripped)
    return names


def _keyword_calls(lines: List[str]) -> List[Dict[str, Any]]:
    calls = []
    for line in lines:
        if not line.startswith((" ", "\t")):
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "[")):
            continue
        cells = [cell.strip() for cell in re.split(r"\s{2,}|\t+", stripped) if cell.strip()]
        if not cells:
            continue
        calls.append({"keyword": cells[0], "args": cells[1:]})
    return calls
