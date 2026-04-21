"""GIL 해제 효과 측정 — 단일 vs 멀티스레드 처리 시간 비교.

parse()와 render_pdf()에 py.allow_threads 적용 후,
ThreadPoolExecutor를 이용한 병렬 처리가 실제로 빨라지는지 검증.
"""
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import rhwp_sandbox

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLES = REPO_ROOT / "samples"


def time_it(fn, *args):
    start = time.perf_counter()
    result = fn(*args)
    elapsed = time.perf_counter() - start
    return elapsed, result


def bench_parse(file_list: list[str], workers: int) -> float:
    times = []
    for _ in range(3):
        start = time.perf_counter()
        if workers == 1:
            results = [rhwp_sandbox.parse(p) for p in file_list]
        else:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                results = list(ex.map(rhwp_sandbox.parse, file_list))
        times.append(time.perf_counter() - start)
        assert len(results) == len(file_list)
    return min(times)


def bench_pdf(docs: list, workers: int) -> float:
    times = []
    for _ in range(2):
        start = time.perf_counter()
        if workers == 1:
            results = [d.render_pdf() for d in docs]
        else:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                results = list(ex.map(lambda d: d.render_pdf(), docs))
        times.append(time.perf_counter() - start)
        assert len(results) == len(docs)
    return min(times)


def main():
    # 여러 파일 섞어서 반복
    files = [
        str(SAMPLES / "aift.hwp"),
        str(SAMPLES / "table-vpos-01.hwpx"),
        str(SAMPLES / "tac-img-02.hwpx"),
    ]
    # 8회 파싱 시뮬레이션 (3 파일 × 반복)
    parse_workload = files * 3  # 9개 태스크

    print(f"시스템 코어 수: {__import__('os').cpu_count()}")
    print()
    print("=" * 70)
    print(f"Parse 벤치마크 — 9개 파일 (aift + table-vpos + tac-img, 각 3회)")
    print("=" * 70)
    print(f"{'워커 수':<12} {'처리 시간':<15} {'단일 대비':<15} {'이상적 가속':<15}")
    print("-" * 70)

    baseline = bench_parse(parse_workload, workers=1)
    print(f"{'1 (순차)':<12} {f'{baseline*1000:.0f}ms':<15} {'1.00x':<15} {'1.00x':<15}")

    for workers in [2, 4, 8]:
        t = bench_parse(parse_workload, workers=workers)
        speedup = baseline / t
        ideal = min(workers, len(parse_workload))
        print(f"{workers:<12} {f'{t*1000:.0f}ms':<15} {f'{speedup:.2f}x':<15} {f'{ideal:.0f}x (이상치)':<15}")

    print()
    print("=" * 70)
    print("PDF 렌더링 벤치마크 — 3개 문서 각각 render_pdf()")
    print("=" * 70)

    # 미리 파싱 (parse 자체는 비교 대상 아님)
    docs = [rhwp_sandbox.parse(f) for f in files]

    print(f"{'워커 수':<12} {'처리 시간':<15} {'단일 대비':<15}")
    print("-" * 70)

    pdf_baseline = bench_pdf(docs, workers=1)
    print(f"{'1 (순차)':<12} {f'{pdf_baseline*1000:.0f}ms':<15} {'1.00x':<15}")

    for workers in [2, 3]:
        t = bench_pdf(docs, workers=workers)
        speedup = pdf_baseline / t
        print(f"{workers:<12} {f'{t*1000:.0f}ms':<15} {f'{speedup:.2f}x':<15}")


if __name__ == "__main__":
    main()
