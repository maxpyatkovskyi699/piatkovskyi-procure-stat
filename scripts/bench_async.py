from __future__ import annotations

"""Бенчмарк синхронного та асинхронного завантаження сторінок із порівнянням із теорією й CPU-дослід."""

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
    # 1. Послідовно
    t0 = time.perf_counter()
    seq_res = [cpu_work() for _ in range(tasks)]
    t_seq = time.perf_counter() - t0

    # 2. У потоках через asyncio.to_thread
    async def _in_threads() -> list[int]:
        return list(await asyncio.gather(*(asyncio.to_thread(cpu_work) for _ in range(tasks))))

    t0 = time.perf_counter()
    thr_res = asyncio.run(_in_threads())
    t_thr = time.perf_counter() - t0

    # 3. У процесах через ProcessPoolExecutor
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=tasks) as pool:
        proc_res = list(pool.map(cpu_work, range(tasks)))
    t_proc = time.perf_counter() - t0

    assert seq_res == thr_res == proc_res

    print("\n=== CPU-bound дослід (4 задачі) ===")
    print(f"Послідовно:            {t_seq:.3f} с (*1.00)")
    print(f"У потоках (asyncio):   {t_thr:.3f} с (*{t_seq / t_thr:.2f})")
    print(f"У процесах (pool):     {t_proc:.3f} с (*{t_seq / t_proc:.2f})")


def main() -> None:
    sync_time, total_items = measure_sync()
    pages = math.ceil(total_items / PER_PAGE)
    print(f"Записів: {total_items}, сторінок (per_page={PER_PAGE}): {pages}")
    print(f"Послідовно (ApiSource): {sync_time:.3f} с")

    results: list[tuple[int, int, float]] = []
    for c in CONCURRENCY_VALUES:
        elapsed, count = measure_async(c)
        assert count == total_items
        waves = math.ceil(max(pages - 1, 0) / c) if pages > 1 else 0
        results.append((c, waves, elapsed))
        speedup = sync_time / elapsed if elapsed > 0 else 0.0
        print(f"Семафор {c:2d}: {elapsed:.3f} с (*{speedup:.2f}, хвиль після 1-ї: {waves})")

    # Оцінка середньої затримки однієї сторінки за послідовним проходом
    per_page_delay = sync_time / max(pages, 1)
    print("\n=== Порівняння з теорією ===")
    print("Семафор | Хвиль (після стор. 1) | Теорія (с) | Факт (с) | Накладні (с)")
    for c, waves, elapsed in results:
        theory = waves * per_page_delay
        overhead = elapsed - theory
        print(f"{c:7d} | {waves:21d} | {theory:10.3f} | {elapsed:8.3f} | {overhead:12.3f}")

    run_cpu_experiment(4)


if __name__ == "__main__":
    main()
