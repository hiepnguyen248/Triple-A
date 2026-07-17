"""
Evaluate generator quality against golden cases.

Default mode is offline: validate each case's candidate_script through the same
quality gate used by the API. This makes it safe for CI and does not require an
LLM or Codebeamer connection.

Usage:
    python backend/scripts/evaluate_generator.py
    python backend/scripts/evaluate_generator.py --case-dir backend/evaluation/golden_cases --out backend/evaluation/reports
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from services.generator_quality import build_quality_report  # noqa: E402


@dataclass
class CaseResult:
    case_id: str
    status: str
    expected_status: str
    score: int
    valid: bool
    report: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "status": self.status,
            "expected_status": self.expected_status,
            "score": self.score,
            "valid": self.valid,
            "report": self.report,
        }


def load_cases(case_dir: Path) -> List[Dict[str, Any]]:
    cases = []
    for path in sorted(case_dir.glob("*.json")):
        with path.open("r", encoding="utf-8") as fh:
            case = json.load(fh)
        case["_path"] = str(path)
        cases.append(case)
    return cases


def evaluate_case(case: Dict[str, Any], *, run_dryrun: bool = False) -> CaseResult:
    script = case.get("candidate_script", "")
    if not script:
        raise ValueError(f"Case {case.get('id')} has no candidate_script")

    test_items = case.get("test_items", [])
    report = build_quality_report(
        script,
        case.get("keyword_records", []),
        expected_test_count=len(test_items),
        test_items=test_items,
        run_dryrun=run_dryrun,
    )
    report_dict = report.to_dict()
    expected_status = case.get("expected_status", "pass")
    return CaseResult(
        case_id=case.get("id") or Path(case.get("_path", "case")).stem,
        status=report.status,
        expected_status=expected_status,
        score=report.score,
        valid=report.valid,
        report=report_dict,
    )


def summarize(results: List[CaseResult]) -> Dict[str, Any]:
    total = len(results)
    passed = sum(1 for result in results if result.status == "pass")
    expected_matched = sum(1 for result in results if result.status == result.expected_status)
    scores = [result.score for result in results]
    return {
        "total_cases": total,
        "pass_count": passed,
        "review_or_fail_count": total - passed,
        "expected_status_match_count": expected_matched,
        "expected_status_match_rate": round(expected_matched / total, 4) if total else 0,
        "average_score": round(sum(scores) / total, 2) if total else 0,
        "min_score": min(scores) if scores else 0,
        "max_score": max(scores) if scores else 0,
    }


def write_reports(results: List[CaseResult], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": summarize(results),
        "results": [result.to_dict() for result in results],
    }
    json_path = out_dir / f"generator_quality_{timestamp}.json"
    md_path = out_dir / f"generator_quality_{timestamp}.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(_markdown_report(payload), encoding="utf-8")
    return json_path


def _markdown_report(payload: Dict[str, Any]) -> str:
    summary = payload["summary"]
    lines = [
        "# Generator Quality Report",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "## Summary",
        "",
        f"- Total cases: {summary['total_cases']}",
        f"- Pass count: {summary['pass_count']}",
        f"- Review/fail count: {summary['review_or_fail_count']}",
        f"- Expected status match rate: {summary['expected_status_match_rate']}",
        f"- Average score: {summary['average_score']}",
        "",
        "## Cases",
        "",
        "| Case | Status | Expected | Score | Missing Keywords | Errors |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for result in payload["results"]:
        report = result["report"]
        validation = report.get("validation", {})
        lines.append(
            "| {case_id} | {status} | {expected_status} | {score} | {missing} | {errors} |".format(
                case_id=result["case_id"],
                status=result["status"],
                expected_status=result["expected_status"],
                score=result["score"],
                missing=len(report.get("missing_keywords", [])),
                errors=len(validation.get("errors", [])),
            )
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Robot generator quality")
    parser.add_argument("--case-dir", default=str(BACKEND_ROOT / "evaluation" / "golden_cases"))
    parser.add_argument("--out", default=str(BACKEND_ROOT / "evaluation" / "reports"))
    parser.add_argument("--run-dryrun", action="store_true", help="Run robot --dryrun when Robot Framework is installed")
    parser.add_argument("--fail-under", type=int, default=80, help="Fail process when average score is below threshold")
    args = parser.parse_args()

    cases = load_cases(Path(args.case_dir))
    if not cases:
        print(f"No golden cases found in {args.case_dir}", file=sys.stderr)
        return 2

    results = [evaluate_case(case, run_dryrun=args.run_dryrun) for case in cases]
    report_path = write_reports(results, Path(args.out))
    summary = summarize(results)
    print(json.dumps(summary, indent=2))
    print(f"Report: {report_path}")

    if summary["average_score"] < args.fail_under:
        return 1
    if summary["expected_status_match_count"] != summary["total_cases"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
