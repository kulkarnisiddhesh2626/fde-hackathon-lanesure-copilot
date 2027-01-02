# Evaluation

The full evaluation — both end-to-end scenario scoring and standalone retrieval benchmarking — is now documented in the main README's [Evaluation section](README.md#evaluation), with reproducibility commands and measured numbers.

Raw evaluation outputs are in [`eval/`](eval/):

- `eval/live_answers_gcp.jsonl` — every answer returned by the live `/ask` endpoint on the official question set.
- `eval/retrieval_bench.py` — reproducible retrieval-only benchmark.
- `eval/retrieval_questions.jsonl` — the labelled question set.
- `eval/retrieval_results.md` — per-question retrieval results.

Per-scenario outcomes are in [`SCORECARD.md`](SCORECARD.md).
