"""
services/generator_quality.py - Quality gates for generated Robot scripts.

The generator should not only produce text; it should return evidence about
syntax, keyword usage, traceability, and remaining review risks.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from services.robot_validator import ValidationResult, normalise_keyword, validate_robot_script


PLACEHOLDER_PATTERNS = [
    r"\bTODO\b",
    r"\bTBD\b",
    r"<[^>\n]+>",
    r"\$\{(?:TODO|PLACEHOLDER|VALUE|USERNAME|PASSWORD)\}",
]


@dataclass
class DryRunResult:
    attempted: bool
    passed: bool
    return_code: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    skipped_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "attempted": self.attempted,
            "passed": self.passed,
            "return_code": self.return_code,
            "stdout": self.stdout[-4000:],
            "stderr": self.stderr[-4000:],
            "skipped_reason": self.skipped_reason,
        }


@dataclass
class QualityReport:
    valid: bool
    score: int
    status: str
    validation: ValidationResult
    dry_run: DryRunResult
    metrics: Dict[str, Any] = field(default_factory=dict)
    used_keywords: List[str] = field(default_factory=list)
    catalog_keywords: List[str] = field(default_factory=list)
    missing_keywords: List[str] = field(default_factory=list)
    hallucination_risks: List[str] = field(default_factory=list)
    traceability_warnings: List[str] = field(default_factory=list)
    sources: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "score": self.score,
            "status": self.status,
            "validation": self.validation.to_dict(),
            "dry_run": self.dry_run.to_dict(),
            "metrics": self.metrics,
            "used_keywords": self.used_keywords,
            "catalog_keywords": self.catalog_keywords,
            "missing_keywords": self.missing_keywords,
            "hallucination_risks": self.hallucination_risks,
            "traceability_warnings": self.traceability_warnings,
            "sources": self.sources,
        }


def build_quality_report(
    script: str,
    keyword_records: Iterable[Dict[str, Any]],
    *,
    expected_test_count: int = 0,
    test_items: Optional[List[Dict[str, Any]]] = None,
    run_dryrun: bool = False,
) -> QualityReport:
    """Run all available local quality checks for a generated script."""
    records = list(keyword_records)
    validation = validate_robot_script(
        script,
        records,
        expected_test_count=expected_test_count,
    )
    catalog_keywords = sorted(
        {
            record.get("keyword_name", "").strip()
            for record in records
            if record.get("keyword_name")
        },
        key=str.lower,
    )
    used_keywords = sorted(_used_keyword_names(script), key=str.lower)
    missing_keywords = sorted(_missing_keywords(used_keywords, catalog_keywords), key=str.lower)
    hallucination_risks = _placeholder_risks(script)
    traceability_warnings = _traceability_warnings(script, test_items or [])
    dry_run = run_robot_dryrun(script) if run_dryrun else DryRunResult(
        attempted=False,
        passed=False,
        skipped_reason="dry-run disabled",
    )
    sources = _keyword_sources(records)

    score = _score_report(
        validation=validation,
        dry_run=dry_run,
        missing_keywords=missing_keywords,
        hallucination_risks=hallucination_risks,
        traceability_warnings=traceability_warnings,
    )
    valid = validation.valid and not missing_keywords and not hallucination_risks
    if dry_run.attempted:
        valid = valid and dry_run.passed

    status = "pass" if valid else "review"
    if validation.errors or (dry_run.attempted and not dry_run.passed):
        status = "fail"

    metrics = {
        "test_case_count": len(_test_case_names(script)),
        "expected_test_count": expected_test_count,
        "used_keyword_count": len(used_keywords),
        "catalog_keyword_count": len(catalog_keywords),
        "missing_keyword_count": len(missing_keywords),
        "validation_error_count": len(validation.errors),
        "validation_warning_count": len(validation.warnings),
        "traceability_warning_count": len(traceability_warnings),
        "hallucination_risk_count": len(hallucination_risks),
    }

    return QualityReport(
        valid=valid,
        score=score,
        status=status,
        validation=validation,
        dry_run=dry_run,
        metrics=metrics,
        used_keywords=used_keywords,
        catalog_keywords=catalog_keywords,
        missing_keywords=missing_keywords,
        hallucination_risks=hallucination_risks,
        traceability_warnings=traceability_warnings,
        sources=sources,
    )


def run_robot_dryrun(script: str) -> DryRunResult:
    """Run `robot --dryrun` when Robot Framework is available locally."""
    robot_bin = shutil.which("robot")
    if not robot_bin:
        return DryRunResult(
            attempted=False,
            passed=False,
            skipped_reason="robot executable not found",
        )

    with tempfile.TemporaryDirectory(prefix="triple_a_robot_") as tmp:
        suite_path = Path(tmp) / "generated_suite.robot"
        suite_path.write_text(script, encoding="utf-8")
        result = subprocess.run(
            [robot_bin, "--dryrun", "--output", "NONE", "--log", "NONE", "--report", "NONE", str(suite_path)],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        return DryRunResult(
            attempted=True,
            passed=result.returncode == 0,
            return_code=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )


def write_quality_report(report: QualityReport, path: Path) -> None:
    """Persist a quality report as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")


def _used_keyword_names(script: str) -> set[str]:
    sections = _parse_sections(script)
    used = set()
    for line in sections.get("test cases", []):
        if not line.startswith((" ", "\t")):
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "[")):
            continue
        cells = [cell.strip() for cell in re.split(r"\s{2,}|\t+", stripped) if cell.strip()]
        if cells:
            used.add(cells[0])
    return used


def _missing_keywords(used_keywords: Iterable[str], catalog_keywords: Iterable[str]) -> List[str]:
    from services.robot_validator import BUILTIN_KEYWORDS

    allowed = {normalise_keyword(keyword) for keyword in catalog_keywords} | BUILTIN_KEYWORDS
    missing = []
    for keyword in used_keywords:
        normalized = normalise_keyword(keyword)
        if normalized.startswith("#") or normalized.startswith("["):
            continue
        if normalized not in allowed:
            missing.append(keyword)
    return missing


def _placeholder_risks(script: str) -> List[str]:
    risks = []
    for pattern in PLACEHOLDER_PATTERNS:
        for match in re.finditer(pattern, script, flags=re.I):
            line = script.count("\n", 0, match.start()) + 1
            risks.append(f"Line {line}: placeholder-like text '{match.group(0)}'")
    return risks[:50]


def _traceability_warnings(script: str, test_items: List[Dict[str, Any]]) -> List[str]:
    warnings = []
    for item in test_items:
        item_id = item.get("id")
        if item_id and f"source_id_{item_id}" not in script:
            warnings.append(f"Missing source tag for item id {item_id}")
    return warnings


def _keyword_sources(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sources = []
    seen = set()
    for record in records:
        keyword = record.get("keyword_name", "")
        source = record.get("source", "")
        key = (keyword, source)
        if not keyword or key in seen:
            continue
        seen.add(key)
        sources.append({
            "keyword_name": keyword,
            "source": source,
            "file_path": record.get("file_path", ""),
            "arguments": record.get("arguments", []),
        })
    return sources


def _score_report(
    *,
    validation: ValidationResult,
    dry_run: DryRunResult,
    missing_keywords: List[str],
    hallucination_risks: List[str],
    traceability_warnings: List[str],
) -> int:
    score = 100
    score -= min(60, len(validation.errors) * 20)
    score -= min(20, len(validation.warnings) * 5)
    score -= min(30, len(missing_keywords) * 15)
    score -= min(20, len(hallucination_risks) * 5)
    score -= min(15, len(traceability_warnings) * 5)
    if dry_run.attempted and not dry_run.passed:
        score -= 30
    return max(0, score)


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


def _test_case_names(script: str) -> List[str]:
    names = []
    for line in _parse_sections(script).get("test cases", []):
        stripped = line.strip()
        if stripped and not line.startswith((" ", "\t")) and not stripped.startswith("#"):
            names.append(stripped)
    return names
