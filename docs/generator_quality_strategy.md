# Generator Quality Strategy

This project treats generated Robot Framework scripts as reviewable artifacts,
not as automatically perfect output.

## Quality Pipeline

1. Retrieve exact keyword records from the RAG catalog.
2. Fill remaining context with hybrid semantic/BM25 retrieval.
3. Generate the draft Robot suite.
4. Validate local structure and keyword usage.
5. Run one repair pass when validation fails.
6. Produce a quality report with score, errors, warnings, sources, and repair history.
7. Optionally run `robot --dryrun` when Robot Framework is installed.

## Quality Metrics

- `score`: 0-100 local confidence score.
- `status`: `pass`, `review`, or `fail`.
- `missing_keywords`: generated keyword calls not found in catalog or BuiltIn.
- `hallucination_risks`: TODO/TBD/placeholders that require review.
- `traceability_warnings`: source item ids missing from tags.
- `dry_run`: optional Robot Framework dry-run result.

## Golden Dataset

Golden cases live in:

```text
backend/evaluation/golden_cases
```

Run offline evaluation:

```bash
python backend/scripts/evaluate_generator.py
```

Reports are written to:

```text
backend/evaluation/reports
```

## Release Gate

Before release, run:

```bash
python -m compileall backend
python backend/scripts/evaluate_generator.py
cd frontend && npm run build
```

Recommended thresholds:

- average quality score >= 80
- expected status match rate = 1.0
- no frontend build error
- no backend import/compile error

## Limitations

The quality gate cannot guarantee business correctness. A script can pass syntax
and keyword checks while still using wrong data, wrong locator assumptions, or
wrong domain flow. Human review and environment execution remain required for
production use.
