"""Measures execution time and peak memory usage when reading `data/large.jsonl` as a generator and as a list."""

import time
import tracemalloc
from pathlib import Path

# Add the project root / src folder to the module search paths
# sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from procure_stat.adapters.files.jsonl import read_rows_jsonl

path = Path("data/large.jsonl")

for lazy in (True, False):
    tracemalloc.start()
    t0 = time.perf_counter()

    rows = read_rows_jsonl(path) if lazy else list(read_rows_jsonl(path))
    total = sum(1 for _ in rows)

    peak = tracemalloc.get_traced_memory()[1] / 1024 / 1024
    tracemalloc.stop()

    mode = "generator" if lazy else "list"
    print(f"{mode}: {total} recordings, {time.perf_counter() - t0:.2f} s, peak {peak:.1f} MB")
