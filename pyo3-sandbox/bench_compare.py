"""pyhwp vs rhwp_sandbox 성능·기능 비교 벤치마크.

동일 HWP 파일에 대해 "파일 경로 → 텍스트" 전체 파이프라인 시간을 측정한다.
"""
import io
import statistics
import time
import traceback
from pathlib import Path

import rhwp_sandbox
from hwp5.hwp5txt import TextTransform
from hwp5.xmlmodel import Hwp5File

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLES = REPO_ROOT / "samples"
N_RUNS = 5

CASES = [
    ("aift.hwp", "HWP5 (CFB)", True),
    ("table-vpos-01.hwpx", "HWPX (ZIP+XML)", False),
    ("tac-img-02.hwpx", "HWPX (ZIP+XML)", False),
]


def rhwp_extract(path: str) -> str:
    doc = rhwp_sandbox.parse(path)
    return doc.extract_text()


def pyhwp_extract(path: str) -> str:
    tt = TextTransform()
    hwp = Hwp5File(path)
    buf = io.BytesIO()
    tt.transform_hwp5_to_text(hwp, buf)
    return buf.getvalue().decode("utf-8")


def measure(fn, path: str, runs: int = N_RUNS):
    times = []
    result = None
    for _ in range(runs):
        start = time.perf_counter()
        result = fn(path)
        times.append(time.perf_counter() - start)
    return min(times), statistics.median(times), statistics.mean(times), result


def format_ms(seconds: float) -> str:
    return f"{seconds * 1000:.1f}ms"


def main() -> None:
    print(f"비교 벤치마크: pyhwp vs rhwp_sandbox  ({N_RUNS}회 반복)")
    print()
    print(
        f"{'파일':<24} {'포맷':<18} {'라이브러리':<16} "
        f"{'min':>10} {'median':>10} {'mean':>10} {'텍스트 길이':>12}"
    )
    print("-" * 110)

    for filename, fmt, is_hwp5 in CASES:
        path = str(SAMPLES / filename)

        # rhwp_sandbox 측정
        try:
            r_min, r_med, r_mean, r_text = measure(rhwp_extract, path)
            print(
                f"{filename:<24} {fmt:<18} {'rhwp_sandbox':<16} "
                f"{format_ms(r_min):>10} {format_ms(r_med):>10} "
                f"{format_ms(r_mean):>10} {len(r_text):>12,}자"
            )
        except Exception as e:
            print(
                f"{filename:<24} {fmt:<18} {'rhwp_sandbox':<16}  "
                f"FAIL: {type(e).__name__}: {e}"
            )

        # pyhwp 측정 (HWP5만)
        if is_hwp5:
            try:
                p_min, p_med, p_mean, p_text = measure(pyhwp_extract, path)
                print(
                    f"{'':<24} {'':<18} {'pyhwp':<16} "
                    f"{format_ms(p_min):>10} {format_ms(p_med):>10} "
                    f"{format_ms(p_mean):>10} {len(p_text):>12,}자"
                )

                ratio = p_min / r_min if r_min > 0 else float("inf")
                print(
                    f"{'':<24} {'':<18} {'→ 속도 차이':<16} "
                    f"{'':<10} {'':<10} {'':<10} "
                    f"{'rhwp_sandbox가 ' + f'{ratio:.1f}배 빠름':>20}"
                )
            except Exception as e:
                print(
                    f"{'':<24} {'':<18} {'pyhwp':<16}  "
                    f"FAIL: {type(e).__name__}: {str(e)[:60]}"
                )
        else:
            try:
                pyhwp_extract(path)
                print(
                    f"{'':<24} {'':<18} {'pyhwp':<16}  예상과 다르게 HWPX 지원함"
                )
            except Exception as e:
                print(
                    f"{'':<24} {'':<18} {'pyhwp':<16}  "
                    f"미지원: {type(e).__name__}: {str(e)[:60]}"
                )
        print()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
