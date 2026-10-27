"""Request latency recorder: p50 / p95 / max per endpoint, kept in memory, shown at GET /metrics."""
import threading
from collections import defaultdict, deque

import numpy as np

_lock = threading.Lock()
_data: dict = defaultdict(lambda: deque(maxlen=2000))


def record(name: str, ms: float) -> None:
    with _lock:
        _data[name].append(ms)


def summary() -> dict:
    with _lock:
        snap = {k: list(v) for k, v in _data.items()}
    return {k: {"count": len(v), "p50_ms": round(float(np.percentile(v, 50)), 2), "p95_ms": round(float(np.percentile(v, 95)), 2),
                "max_ms": round(max(v), 2)} for k, v in snap.items() if v}


def reset() -> None:
    with _lock:
        _data.clear()
