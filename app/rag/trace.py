"""
Structured JSON logging + lightweight in-memory counters for observability.

Emits one JSON log line per /ask request to stdout. On Cloud Run, stdout
is automatically captured by Cloud Logging and parsed as structured data
(look at "jsonPayload" in the log viewer).

In-memory counters reset on each container cold-start — fine for a demo;
production would use Cloud Monitoring metrics or an external counter store.
"""
import json
import logging
import statistics
import sys
import time
import uuid
from collections import defaultdict
from threading import Lock

logger = logging.getLogger("lanesure")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


_stats_lock = Lock()
_stats = {
    "started_at": time.time(),
    "total": 0,
    "refused": 0,
    "errors": 0,
    "by_role": defaultdict(int),
    "by_route": defaultdict(int),
    "latencies_ms": [],
}


class AskTrace:
    """Captures trace fields during an /ask request, emits one JSON log on finish()."""

    def __init__(self, question, user, conversation_id=None):
        self.request_id = str(uuid.uuid4())[:8]
        self.start_time = time.time()
        self.question_preview = (question or "")[:120]
        self.user_role = user.get("role", "unknown")
        self.user_id = user.get("id", "unknown")
        self.conversation_id = conversation_id
        self.route = None
        self.error = None

    def set_route(self, route_name):
        self.route = route_name

    def set_error(self, err):
        self.error = f"{type(err).__name__}: {err}"[:200]

    def finish(self, response):
        """Emit the structured log line and bump in-memory counters."""
        total_ms = round((time.time() - self.start_time) * 1000, 1)
        refused = bool(response.get("refused", False))
        value = response.get("value")
        sources = response.get("sources") or []

        log_entry = {
            "severity": "ERROR" if self.error else "INFO",
            "event": "ask_completed",
            "request_id": self.request_id,
            "user_role": self.user_role,
            "user_id": self.user_id,
            "question_preview": self.question_preview,
            "route": self.route,
            "refused": refused,
            "value_kind": type(value).__name__ if value is not None else "none",
            "sources_count": len(sources),
            "total_latency_ms": total_ms,
            "conversation_id": self.conversation_id,
        }
        if self.error:
            log_entry["error"] = self.error

        logger.info(json.dumps(log_entry))

        with _stats_lock:
            _stats["total"] += 1
            if refused:
                _stats["refused"] += 1
            if self.error:
                _stats["errors"] += 1
            _stats["by_role"][self.user_role] += 1
            if self.route:
                _stats["by_route"][self.route] += 1
            _stats["latencies_ms"].append(total_ms)
            if len(_stats["latencies_ms"]) > 1000:
                _stats["latencies_ms"] = _stats["latencies_ms"][-1000:]


def get_stats():
    """Snapshot of observability counters, for the /health endpoint."""
    with _stats_lock:
        lats = list(_stats["latencies_ms"])
        snapshot = {
            "uptime_seconds": round(time.time() - _stats["started_at"], 1),
            "requests_total": _stats["total"],
            "requests_refused": _stats["refused"],
            "requests_errors": _stats["errors"],
            "requests_by_role": dict(_stats["by_role"]),
            "requests_by_route": dict(_stats["by_route"]),
        }
    if lats:
        sorted_lats = sorted(lats)
        snapshot["latency_p50_ms"] = round(statistics.median(lats), 1)
        snapshot["latency_p95_ms"] = round(sorted_lats[int(len(sorted_lats) * 0.95)], 1)
        snapshot["latency_p99_ms"] = round(sorted_lats[int(len(sorted_lats) * 0.99)], 1)
        snapshot["latency_samples"] = len(lats)
    return snapshot
