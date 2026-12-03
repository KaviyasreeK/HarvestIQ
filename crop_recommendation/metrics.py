from __future__ import annotations

import time
from collections import defaultdict
from typing import Dict


_COUNTERS: Dict[str, float] = defaultdict(float)
_LATENCY_TOTALS: Dict[str, float] = defaultdict(float)
_LATENCY_COUNTS: Dict[str, float] = defaultdict(float)


def increment(name: str, value: float = 1.0) -> None:
    _COUNTERS[name] += value


def observe_latency(name: str, seconds: float) -> None:
    _LATENCY_TOTALS[name] += max(float(seconds), 0.0)
    _LATENCY_COUNTS[name] += 1


def timed(metric_name: str):
    def decorator(func):
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                observe_latency(metric_name, time.perf_counter() - start)

        return wrapper

    return decorator


def prometheus_text() -> str:
    lines = [
        "# HELP harvestiq_counter_total Application counters.",
        "# TYPE harvestiq_counter_total counter",
    ]
    for name, value in sorted(_COUNTERS.items()):
        lines.append(f'harvestiq_counter_total{{name="{name}"}} {value}')

    lines.extend(
        [
            "# HELP harvestiq_latency_seconds_avg Average operation latency.",
            "# TYPE harvestiq_latency_seconds_avg gauge",
        ]
    )
    for name, total in sorted(_LATENCY_TOTALS.items()):
        count = max(_LATENCY_COUNTS.get(name, 0.0), 1.0)
        lines.append(f'harvestiq_latency_seconds_avg{{name="{name}"}} {total / count:.6f}')
        lines.append(f'harvestiq_latency_seconds_count{{name="{name}"}} {_LATENCY_COUNTS[name]}')
    return "\n".join(lines) + "\n"
