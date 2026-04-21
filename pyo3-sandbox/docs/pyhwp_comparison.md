# pyhwp vs rhwp_sandbox 비교

기존 Python HWP 파서 `pyhwp`와 PyO3 기반 `rhwp_sandbox`의 성능·기능을 동일 샘플로 직접 비교.

**배경**: 이슈 #227에서 "pyhwp는 HWP5만 지원, 유지보수 정체"라는 주장의 정량 근거 확보.

---

## 1. 테스트 환경

| 항목 | 값 |
|------|-----|
| OS | macOS 26.3 (25D125) |
| CPU | Apple M2 |
| RAM | 24 GB |
| Python | 3.13.2 |
| rhwp_sandbox | 0.0.1 (rhwp 0.7.3 백엔드, `maturin develop --release`) |
| pyhwp | 0.1b15 (2016년 마지막 릴리즈) |

## 2. 설치 과정에서 드러난 문제

`pyhwp` 설치 후 **런타임 `ModuleNotFoundError: No module named 'six'`** 발생.

```
$ pip install pyhwp
Successfully installed pyhwp-0.1b15 ...

$ python -c "from hwp5.xmlmodel import Hwp5File"
ModuleNotFoundError: No module named 'six'
```

원인:
- `hwp5/dataio.py`가 `from six import with_metaclass` 호출
- `six`는 Python 2/3 호환 라이브러리 (Python 2 지원 종료 2020-01-01)
- `pyproject.toml`/`setup.py`에 의존성 미선언 → `pip install pyhwp`만으로는 동작 불가
- 사용자가 `pip install six` 수동 실행 필요

**유지보수 정체의 구체적 증거**:
- Python 2/3 호환 라이브러리를 여전히 사용
- 의존성 선언 누락 이슈가 방치
- 마지막 릴리즈 2016년 (pyhwp 0.1b15)

## 3. 측정 방법

### 비교 대상 API

**rhwp_sandbox** (`str → text`):
```python
doc = rhwp_sandbox.parse(path)
text = doc.extract_text()
```

**pyhwp** (`str → text`):
```python
from hwp5.hwp5txt import TextTransform
from hwp5.xmlmodel import Hwp5File
import io

tt = TextTransform()
hwp = Hwp5File(path)
buf = io.BytesIO()
tt.transform_hwp5_to_text(hwp, buf)
text = buf.getvalue().decode("utf-8")
```

### 측정 지표

- "파일 경로 → 텍스트" 전체 파이프라인 벽시계 시간
- `time.perf_counter()`, 각 케이스 5회 반복, min/median/mean
- 측정 스크립트: [bench_compare.py](../bench_compare.py)

### 대상 샘플

| 파일 | 포맷 | 크기 | 문단 수 |
|------|------|-----|---------|
| `samples/aift.hwp` | HWP5 | 5.46 MB | 921 |
| `samples/table-vpos-01.hwpx` | HWPX | 359 KB | 35 |
| `samples/tac-img-02.hwpx` | HWPX | 3.96 MB | 1,041 |

## 4. 측정 결과

### 4.1 HWP5 (aift.hwp)

| 라이브러리 | min | median | mean | 추출 텍스트 |
|-----------|-----|--------|------|-----------|
| **rhwp_sandbox** | **96.1 ms** | 96.3 ms | 101.7 ms | 27,666자 |
| pyhwp | 5,979.7 ms | 7,078.6 ms | 7,420.8 ms | 28,656자 |
| **속도비 (min)** | — | — | — | **rhwp_sandbox가 62.2배 빠름** |

### 4.2 HWPX

| 파일 | rhwp_sandbox | pyhwp |
|------|-------------|-------|
| `table-vpos-01.hwpx` (35문단) | 5.6 ms | **`InvalidHwp5FileError: Not an OLE2 Compound Binary File`** |
| `tac-img-02.hwpx` (1,041문단) | 87.9 ms | **`InvalidHwp5FileError: Not an OLE2 Compound Binary File`** |

pyhwp는 **HWPX 포맷을 완전히 인식하지 못함** — ZIP+XML 기반 HWPX를 OLE2 CFB로 열려다 실패.

## 5. 분석

### 5.1 성능 차이가 큰 이유

- **pyhwp**: pure Python + **XSLT 변환** 파이프라인 (바이너리 파싱 → XML 빌드 → lxml XSLT → 텍스트)
- **rhwp_sandbox**: Rust 네이티브 바이너리 파싱 + 문단 순회 직접
- 문서 구조 파싱 자체는 pyhwp가 더 많은 단계를 거치며, 중간 산출물(XML 트리)도 큼
- lxml은 C 라이브러리지만 Python ↔ XSLT 경계 오버헤드와 lxml 트리 구축 비용이 누적

### 5.2 텍스트 길이 차이 (990자, 약 3.5%)

rhwp_sandbox 27,666자 vs pyhwp 28,656자.

원인: pyhwp 출력에는 표 구조 마커가 포함됨.

```
$ python -c "...pyhwp_extract..." | head
<표>
  * 사업계획서 제출 시 상기 문구 삭제
<표>
목  차
...
```

**정확성 차이 아님** — 포함 정책 차이. 순수 본문 텍스트만 원할 경우 rhwp_sandbox 쪽이 더 깔끔.

### 5.3 HWPX 미지원의 의미

HWPX는 한컴이 2010년대 중반 도입한 XML 기반 포맷 (docx와 유사). 최근 한컴 오피스가 생성하는 파일 상당수가 HWPX. **pyhwp는 이 포맷을 완전히 지원하지 않아 미래 HWP 생태계에서 실용성이 제한적**.

rhwp_sandbox는 HWP5 + HWPX 모두 동일 API로 처리.

### 5.4 의존성 비교

| 라이브러리 | 직접 의존성 |
|-----------|-----------|
| rhwp_sandbox | 없음 (단일 `.so` 네이티브 모듈, abi3 휠) |
| pyhwp | `lxml` (~15MB 컴파일된 C 확장), `cryptography`, `olefile`, `pycparser`, **`six` (미선언)** |

## 6. 실사용 관점 비교

| 시나리오 | pyhwp | rhwp_sandbox |
|---------|-------|-------------|
| HWP5 텍스트 추출 | ✓ (수 초) | ✓ (수십~100ms) |
| HWPX 지원 | **✗** | ✓ |
| SVG/PDF 변환 | **✗** | ✓ |
| 유지보수 활성 | **✗** (2016 이후 정체) | ✓ (2026년 활발) |
| 의존성 선언 정확성 | **✗** (six 누락) | ✓ |
| 대용량 배치 처리 | **비현실적** (문서당 수 초) | **현실적** (문서당 수십ms) |
| AI/RAG 파이프라인 | 속도·HWPX 미지원으로 부적합 | 적합 |

## 7. 결론

정량 데이터 기반 결론:

1. **HWP5 텍스트 추출에서 rhwp_sandbox가 62배 빠름** (96ms vs 5,980ms, min 기준, aift.hwp)
2. **pyhwp는 HWPX를 전혀 처리하지 못함** — 한컴 오피스의 현재 기본 저장 포맷
3. **pyhwp 설치 자체가 깨져 있음** (`six` 의존성 미선언) → 유지보수 정체 근거
4. **텍스트 추출 결과 길이 3.5% 차이**는 표 마커 포함 정책 차이일 뿐, 정확성 격차 아님

이 결과는 이슈 #227의 "Python HWP 파서 공백" 주장을 정량적으로 뒷받침한다. 공공기관 문서 RAG·대용량 배치 처리 등 실사용 요건을 **pyhwp로는 실질적으로 충족하기 어렵고**, rhwp_sandbox (혹은 정식 Phase 1 PyO3 바인딩)이 유일한 실용적 대안.

## 8. 제한사항

정직성을 위한 한계점 명시:

1. **pyhwp 공식 CLI가 아닌 내부 Python API를 사용** — `TextTransform` 호출 경로가 CLI와 살짝 다를 수 있음 (CLI는 파일 I/O 포함, 본 측정은 in-memory). 다만 공정성 위해 양쪽 모두 "파일 경로 → 텍스트" 파이프라인으로 맞춤.
2. **단일 머신 (Apple M2)** — x86 서버나 Windows에서의 절대값은 다를 수 있음. 상대적 격차는 유지될 것으로 예상.
3. **샘플 편향** — 3개 파일만 사용. 표·이미지·수식·각주가 많은 문서는 결과가 달라질 수 있음.
4. **pyhwp mean이 min보다 24% 높음** — pyhwp의 분산이 rhwp_sandbox보다 큼. XSLT 처리가 외부 변수(메모리·GC)에 더 민감한 것으로 추정.
5. **N=5 반복**은 통계적 신뢰구간 산출에 부족.

## 참고

- 비교 스크립트: [bench_compare.py](../bench_compare.py)
- rhwp_sandbox 릴리즈 빌드 성능 상세: [benchmark.md](benchmark.md)
- 기능 테스트 결과: [test_results.md](test_results.md)
- GitHub Issue: [#227 PyO3 Python 바인딩 + PyPI 배포 제안](https://github.com/edwardkim/rhwp/issues/227)
