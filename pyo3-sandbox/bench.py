"""debug / release 빌드 성능 비교용 벤치마크."""
import statistics
import sys
import time
from pathlib import Path

import rhwp_sandbox

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLES = REPO_ROOT / "samples"

CASES = [
    ("aift.hwp", "HWP5, 921문단 / 27.6KB 텍스트"),
    ("table-vpos-01.hwpx", "HWPX, 35문단 / 2.7KB 텍스트"),
    ("tac-img-02.hwpx", "HWPX, 1041문단 / 22.5KB 텍스트"),
]
N_RUNS = 5


def measure(fn, runs=N_RUNS) -> tuple[float, float, float]:
    """min, median, mean 반환 (초)."""
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return min(times), statistics.median(times), statistics.mean(times)


def main(label: str):
    print(f"[{label} 빌드] {N_RUNS}회 실행, min/median/mean (ms)")
    print()
    print(f"{'파일':<24} {'설명':<36} {'min':>8} {'median':>8} {'mean':>8}")
    print("-" * 96)

    for filename, desc in CASES:
        path = str(SAMPLES / filename)

        parse_min, parse_med, parse_mean = measure(lambda p=path: rhwp_sandbox.parse(p))

        doc = rhwp_sandbox.parse(path)
        ext_min, ext_med, ext_mean = measure(lambda d=doc: d.extract_text())

        print(f"{filename:<24} {desc:<36} {parse_min*1000:>8.1f} {parse_med*1000:>8.1f} {parse_mean*1000:>8.1f}  (parse)")
        print(f"{'':<24} {'':<36} {ext_min*1000:>8.3f} {ext_med*1000:>8.3f} {ext_mean*1000:>8.3f}  (extract_text)")
        print()


if __name__ == "__main__":
    label = sys.argv[1] if len(sys.argv) > 1 else "?"
    main(label)
