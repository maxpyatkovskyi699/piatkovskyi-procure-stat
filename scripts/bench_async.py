from __future__ import annotations

"""Benchmark synchronous and asynchronous page loading, compare results with theoretical estimates, and run a CPU-bound experiment."""

import asyncio
import math
import time
from concurrent.futures import ProcessPoolExecutor

from procure_stat.adapters.prozorro.api import ApiSource
from procure_stat.adapters.prozorro.async_api import AsyncApiSource

BASE_URL = "http://127.0.0.1:8099"
PER_PAGE = 100
CONCURRENCY_VALUES = [2, 5, 10, 20]


def measure_sync() -> tuple[float, int]:
    t0 = time.perf_counter()
    items = list(ApiSource(BASE_URL, per_page=PER_PAGE).read())
    return time.perf_counter() - t0, len(items)


def measure_async(concurrency: int) -> tuple[float, int]:
    async def _run() -> list[dict[str, object]]:
        return await AsyncApiSource(
            BASE_URL,
            per_page=PER_PAGE,
            concurrency=concurrency,
        ).fetch_all()

    t0 = time.perf_counter()
    items = asyncio.run(_run())
    return time.perf_counter() - t0, len(items)


def cpu_work(_: int = 0) -> int:
    return sum(i * i for i in range(3_000_000))


def run_cpu_experiment(tasks: int = 4) -> None:
    # 1. Sequential execution
    t0 = time.perf_counter()
    seq_res = [cpu_work() for _ in range(tasks)]
    t_seq = time.perf_counter() - t0

    # 2. Thread-based execution using asyncio.to_thread
    async def _in_threads() -> list[int]:
        return list(await asyncio.gather(*(asyncio.to_thread(cpu_work) for _ in range(tasks))))

    t0 = time.perf_counter()
    thr_res = asyncio.run(_in_threads())
    t_thr = time.perf_counter() - t0

    # 3. Process-based execution using ProcessPoolExecutor
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=tasks) as pool:
        proc_res = list(pool.map(cpu_work, range(tasks)))
    t_proc = time.perf_counter() - t0

    assert seq_res == thr_res == proc_res

    print("\n=== CPU-bound experiment (4 tasks) ===")
    print(f"Sequential:             {t_seq:.3f} s (*1.00)")
    print(f"Threads (asyncio):      {t_thr:.3f} s (*{t_seq / t_thr:.2f})")
    print(f"Processes (pool):       {t_proc:.3f} s (*{t_seq / t_proc:.2f})")


def main() -> None:
    sync_time, total_items = measure_sync()
    pages = math.ceil(total_items / PER_PAGE)
    print(f"Records: {total_items}, pages (per_page={PER_PAGE}): {pages}")
    print(f"Sequential (ApiSource): {sync_time:.3f} s")

    results: list[tuple[int, int, float]] = []
    for c in CONCURRENCY_VALUES:
        elapsed, count = measure_async(c)
        assert count == total_items
        waves = math.ceil(max(pages - 1, 0) / c) if pages > 1 else 0
        results.append((c, waves, elapsed))
        speedup = sync_time / elapsed if elapsed > 0 else 0.0
        print(
            f"Semaphore {c:2d}: {elapsed:.3f} s (*{speedup:.2f}, waves after first page: {waves})"
        )

    # Estimate the average page latency from the sequential run
    per_page_delay = sync_time / max(pages, 1)
    print("\n=== Theoretical comparison ===")
    print("Semaphore | Waves (after page 1) | Theory (s) | Actual (s) | Overhead (s)")
    for c, waves, elapsed in results:
        theory = waves * per_page_delay
        overhead = elapsed - theory
        print(f"{c:9d} | {waves:21d} | {theory:10.3f} | {elapsed:10.3f} | {overhead:12.3f}")

    run_cpu_experiment(4)


if __name__ == "__main__":
    main()
