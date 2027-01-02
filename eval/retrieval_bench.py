"""
Retrieval-only benchmark.

Measures the HybridIndex against a labelled question set:
  - Recall@5 (expected file appears in top 5 results)
  - Freshness (top result is NOT from the _archive folder)
  - Latency p50, p95

Outputs a markdown report to eval/retrieval_results.md.

Run from the repo root:
    python3 eval/retrieval_bench.py
"""
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "app"))

from rag.corpus import build_corpus          # noqa: E402
from rag.chunk import build_chunks           # noqa: E402
from rag.index import HybridIndex            # noqa: E402

DATA_DIR = os.path.join(ROOT, "data")
CACHE_DIR = os.path.join(ROOT, "app", "cache")
QUESTIONS_FILE = os.path.join(HERE, "retrieval_questions.jsonl")
OUTPUT_FILE = os.path.join(HERE, "retrieval_results.md")


def load_questions():
    items = []
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                items.append(json.loads(line))
    return items


def run():
    print("Building the index...")
    t0 = time.time()
    documents = build_corpus(DATA_DIR, CACHE_DIR)
    chunks = build_chunks(documents)
    index = HybridIndex(chunks)
    build_s = time.time() - t0
    print(f"  Indexed {len(documents)} docs, {len(chunks)} chunks in {build_s:.1f}s\n")

    questions = load_questions()
    print(f"Running {len(questions)} retrieval queries...\n")

    results = []
    latencies = []
    for q in questions:
        t0 = time.time()
        hits = index.search(q["question"], k=5)
        latency_ms = (time.time() - t0) * 1000
        latencies.append(latency_ms)

        top5_sources = [h.get("source", "") for h in hits[:5]]
        expected = q["expected_file"].lower()
        found_in_top5 = any(expected in s.lower() for s in top5_sources)

        top1_source = top5_sources[0] if top5_sources else ""
        fresh = "_archive" not in top1_source.lower()

        results.append({
            "id": q["id"],
            "question": q["question"],
            "category": q.get("category", ""),
            "expected_file": q["expected_file"],
            "top1": top1_source,
            "found_in_top5": found_in_top5,
            "fresh": fresh,
            "latency_ms": round(latency_ms, 1),
        })
        mark = "OK " if found_in_top5 else "MISS"
        print(f"  {q['id']}  {mark}  {latency_ms:5.0f} ms  top1={os.path.basename(top1_source)}")

    n = len(results)
    recall_at_5 = sum(1 for r in results if r["found_in_top5"]) / n * 100
    freshness = sum(1 for r in results if r["fresh"]) / n * 100
    p50 = statistics.median(latencies)
    p95 = sorted(latencies)[int(n * 0.95)]

    print()
    print(f"Recall@5:    {recall_at_5:.1f}%")
    print(f"Freshness:   {freshness:.1f}%")
    print(f"Latency p50: {p50:.1f} ms")
    print(f"Latency p95: {p95:.1f} ms")

    md = []
    md.append("# Retrieval benchmark")
    md.append("")
    md.append(f"Measured on {n} labelled questions against the live data room "
              f"({len(documents)} documents, {len(chunks)} clause chunks).")
    md.append("")
    md.append("## Summary")
    md.append("")
    md.append("| Metric | Value |")
    md.append("|---|---:|")
    md.append(f"| Recall @ 5 (expected file in top 5) | **{recall_at_5:.1f}%** |")
    md.append(f"| Freshness (top result is in-force, not archived) | **{freshness:.1f}%** |")
    md.append(f"| Latency p50 | {p50:.1f} ms |")
    md.append(f"| Latency p95 | {p95:.1f} ms |")
    md.append(f"| Index build time | {build_s:.1f}s |")
    md.append("")
    md.append("## Per-question results")
    md.append("")
    md.append("| ID | Category | Found in top 5 | Fresh | Latency | Top-1 source |")
    md.append("|---|---|:---:|:---:|---:|---|")
    for r in results:
        found = "YES" if r["found_in_top5"] else "no"
        fresh = "YES" if r["fresh"] else "no"
        top1 = os.path.basename(r["top1"])
        md.append(f"| {r['id']} | {r['category']} | {found} | {fresh} | {r['latency_ms']:.0f} ms | `{top1}` |")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"\nWrote {OUTPUT_FILE}")


if __name__ == "__main__":
    run()
