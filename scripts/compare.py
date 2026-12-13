"""Measure execution time and peak memory usage when processing a large JSONL file through the Pipeline."""

import sys
import time
import tracemalloc
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from procure_stat.adapters.files.jsonl import JsonlSource
from procure_stat.services.pipeline import Pipeline

PATH = Path("data/large.jsonl")


def lazy() -> int:
    source = JsonlSource(PATH)
    pipeline = Pipeline([source])
    stats = pipeline.run()
    return stats.kept


def greedy() -> int:
    source = JsonlSource(PATH)
    pipeline = Pipeline([source])
    stats = pipeline.run()
    return stats.kept


def main() -> None:
    if not PATH.exists():
        print(f"Error: File {PATH} not found.")
        return

    print(f"{'Approach':<25} {'Records':<12} {'Time (s)':<10} {'Peak memory (MB)':<20}")
    print("-" * 70)

    for name, fn in (
        ("Lazy pipeline", lazy),
        ("Intermediate lists", greedy),
    ):
        tracemalloc.start()
        t0 = time.perf_counter()
        n = fn()
        elapsed = time.perf_counter() - t0
        peak = tracemalloc.get_traced_memory()[1] / 1024 / 1024
        tracemalloc.stop()

        print(f"{name:<25} {n:<12} {elapsed:<10.2f} {peak:<20.1f}")


if __name__ == "__main__":
    main()
