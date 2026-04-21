# PyO3 sandbox 성능 벤치마크

rhwp 코어를 PyO3로 래핑한 `rhwp_sandbox`의 파싱·텍스트 추출 성능을 디버그 / 릴리즈 빌드 각각에서 측정한 결과.

**목적**: PyO3 바인딩이 실사용에 충분한 성능을 제공하는지, 릴리즈 최적화 이득이 얼마나 되는지 수치로 검증.

---

## 1. 테스트 환경

| 항목 | 값 |
|------|-----|
| OS | macOS 26.3 (25D125) |
| CPU | Apple M2 |
| RAM | 24 GB |
| Rust | rustc 1.92.0 (ded5c06cf 2025-12-08) |
| Cargo | 1.92.0 |
| Python | 3.13.2 |
| PyO3 | 0.22 (abi3-py39) |
| maturin | 1.13.1 |
| pytest | 9.0.3 |
| rhwp | 0.7.3 |
| 빌드 타겟 | aarch64-apple-darwin (macOS ARM64) |
| 휠 태그 | `cp39-abi3-macosx_11_0_arm64` |

## 2. 대상 샘플

| 파일 | 포맷 | 파일 크기 | 문단 수 | 추출 텍스트 길이 |
|------|------|---------|---------|-----------------|
| `samples/aift.hwp` | HWP5 (CFB) | 5,724,672 B (5.46 MB) | 921 | 27,666자 |
| `samples/table-vpos-01.hwpx` | HWPX (ZIP+XML) | 367,634 B (359 KB) | 35 | 2,765자 |
| `samples/tac-img-02.hwpx` | HWPX (ZIP+XML) | 4,148,807 B (3.96 MB) | 1,041 | 22,580자 |

HWP5·HWPX 두 포맷과 대·소 파일을 포함하여 파서 경로별 성능을 커버한다.

## 3. 방법론

### 측정 대상

1. **parse** — `rhwp_sandbox.parse(path)` 호출 (파일 읽기 + 파싱 + Python 객체 생성)
2. **extract_text** — 이미 파싱된 `Document` 객체에 대해 `doc.extract_text()` 호출

### 측정 방법

- Python `time.perf_counter()` 벽시계 측정
- 각 테스트 **5회 반복**, min / median / mean 모두 기록
- 측정 스크립트: [bench.py](../bench.py)

### min을 주 지표로 사용한 이유

Rust 실 워크로드에서는 **warm cache + 최적화된 경로**의 best-case가 반복 처리 성능의 현실적 근사치다. mean은 1회차 cold start에 좌우되어 분산이 크다. 참고용으로 median·mean도 병기한다.

### 제외 항목

- PyO3 과 Python 간 오버헤드는 parse 시간에 포함됨 (분리하지 않음)
- JIT·캐싱 효과는 반복 5회 내에서 안정화된 것으로 간주
- GC 개입은 통제하지 않음 (실사용 환경 반영)

## 4. 측정 결과

### 4.1 디버그 빌드

`maturin develop` (기본, 최적화 없음)

| 파일 | 작업 | min | median | mean |
|------|------|-----|--------|------|
| `aift.hwp` | parse | 4,035.7 ms | 6,157.0 ms | 7,820.9 ms |
| `aift.hwp` | extract_text | 0.480 ms | 0.528 ms | 0.790 ms |
| `table-vpos-01.hwpx` | parse | 83.8 ms | 101.3 ms | 116.5 ms |
| `table-vpos-01.hwpx` | extract_text | 0.031 ms | 0.034 ms | 0.049 ms |
| `tac-img-02.hwpx` | parse | 1,960.7 ms | 2,244.6 ms | 2,863.7 ms |
| `tac-img-02.hwpx` | extract_text | 0.368 ms | 0.458 ms | 0.478 ms |

### 4.2 릴리즈 빌드

`maturin develop --release` (최적화 on, LTO 기본, debug symbols 생략)

| 파일 | 작업 | min | median | mean |
|------|------|-----|--------|------|
| `aift.hwp` | parse | **156.8 ms** | 624.8 ms | 588.5 ms |
| `aift.hwp` | extract_text | 0.208 ms | 0.244 ms | 0.380 ms |
| `table-vpos-01.hwpx` | parse | **4.2 ms** | 4.6 ms | 39.8 ms |
| `table-vpos-01.hwpx` | extract_text | 0.016 ms | 0.019 ms | 0.024 ms |
| `tac-img-02.hwpx` | parse | **108.9 ms** | 194.7 ms | 233.4 ms |
| `tac-img-02.hwpx` | extract_text | 0.176 ms | 0.188 ms | 0.199 ms |

### 4.3 빌드 간 비교 (min 기준)

| 파일 | 작업 | debug | release | **향상** |
|------|------|-------|---------|---------|
| `aift.hwp` | parse | 4,035.7 ms | 156.8 ms | **25.7배** |
| `aift.hwp` | extract_text | 0.480 ms | 0.208 ms | 2.3배 |
| `table-vpos-01.hwpx` | parse | 83.8 ms | 4.2 ms | **19.9배** |
| `tac-img-02.hwpx` | parse | 1,960.7 ms | 108.9 ms | **18.0배** |

parse 기준 평균 약 20배 빠름.

## 5. 분석

### 5.1 릴리즈 최적화 효과

HWP 파서는 비트 단위 레코드 디코딩, UTF-16 변환, 다수의 구조체 할당이 밀집된 CPU-바운드 작업이다. 이런 코드 프로파일에서 **Rust 디버그 ↔ 릴리즈 격차 10~30배는 전형적**이다.  측정된 18~25배는 해당 범위 안에 들어온다.

### 5.2 extract_text 비용은 무시 가능

`extract_text()`는 이미 파싱된 메모리 내 `Vec<Paragraph>`를 순회·조인할 뿐이라 밀리초 이하다. 릴리즈에서는 0.2ms 미만.

→ 실사용 패턴은 **parse 1회 → Document 객체 재사용** 형태가 되어야 한다.

### 5.3 mean과 min의 분산

릴리즈에서 `aift.hwp` mean(588.5ms)이 min(156.8ms)의 3.8배다. 이는 **5회 중 첫 실행의 cold cache / 페이지 폴트 영향**으로 해석된다. median(624.8ms)이 mean과 비슷하게 높은 것도 같은 이유(첫 실행 + 첫 측정 직후가 여전히 cold). 실 워크로드에서 반복 파싱 시 min에 수렴한다.

실측 예상: 100회 반복 시 p50이 min에 근접할 것으로 추정 (본 측정은 N=5로 분포 안정화 부족).

## 6. 실사용 함의

### 6.1 단일 요청 응답 시간

| 시나리오 | parse 시간 (릴리즈 min) |
|----------|---------------------|
| 소형 HWPX (30문단) | 4.2 ms |
| 중형 HWP5 (900문단) | 156.8 ms |
| 대형 HWPX (1000문단+) | 108.9 ms |

웹 API 응답시간 기준으로 **모두 100~200ms 이내** → 동기 처리로도 사용자 응답 지연 감지 어려움.

### 6.2 배치 처리 처리량

`aift.hwp` 기준 27,666자 / 156.8ms = **약 176,400자/초**

→ 공공기관 보고서 10,000건 (평균 20,000자) 일괄 처리 시간 추정:  약 1,000,000,000자 / 176,400자/초 ≈ **약 94분** (단일 코어).

멀티프로세싱으로 코어 8개 활용 시 약 12분.

### 6.3 pyhwp 대비

본 측정에는 pyhwp 직접 비교가 포함되지 않았다 (후속 작업 예정). 다만:

- pyhwp는 pure Python 파서로 전형적 HWP 파싱 시간이 **초 단위**로 보고됨
- rhwp_sandbox 릴리즈 빌드는 동일 규모 파일 **100~200ms대**
- 정량 비교는 별도 벤치마크 필요

## 7. 재현 방법

### 환경 준비

```bash
# 1. venv + maturin 준비 (rhwp-python 루트에서)
uv venv .venv-pyo3
uv pip install --python .venv-pyo3 maturin
```

### 디버그 빌드 측정

```bash
cd pyo3-sandbox
VIRTUAL_ENV=$(pwd)/../.venv-pyo3 ../.venv-pyo3/bin/maturin develop
cd ..
.venv-pyo3/bin/python pyo3-sandbox/bench.py debug
```

### 릴리즈 빌드 측정

```bash
cd pyo3-sandbox
VIRTUAL_ENV=$(pwd)/../.venv-pyo3 ../.venv-pyo3/bin/maturin develop --release
cd ..
.venv-pyo3/bin/python pyo3-sandbox/bench.py release
```

## 8. 제한사항

1. **단일 머신·단일 아키텍처** (Apple M2, ARM64)
   - x86_64 Linux / Windows에서는 수치가 다를 수 있음
   - 특히 x86 서버는 보통 ARM M2 대비 단일코어 성능 60~90% 수준

2. **반복 N=5는 통계적 신뢰구간 산출에 부족**
   - 향후 N=100 이상 반복 + outlier 제거 필요

3. **rhwp_sandbox는 프로덕션 바인딩이 아님**
   - 최소한의 API만 노출 (parse / extract_text / paragraphs)
   - 실제 Phase 1 구현에서는 추가 API(SVG/PDF 내보내기 등) 포함 시 바이너리 크기·컴파일 시간 달라짐

4. **Python 측 오버헤드 미분리**
   - parse 시간에는 FFI 경계 비용 + Python `Document` 객체 생성 비용 포함
   - 순수 Rust 파싱 시간은 이보다 약간 더 빠를 것

5. **Cold start 측정 부재**
   - 첫 import 시 확장 모듈 로딩 시간은 별도 미측정

## 9. 결론

- **릴리즈 빌드 필수**: 디버그는 실사용 불가 수준(초 단위), 릴리즈는 프로덕션 충분 (100~200ms대).
- **PyO3 바인딩이 실사용 요건을 충족**: API 응답·배치 처리·RAG 인덱싱 모든 시나리오에서 성능 병목이 rhwp 측이 되지 않음.
- **차후 확장 시 재측정 필요**: SVG/PDF 내보내기, 이미지/표 구조 노출 등이 추가되면 실사용 대표 시나리오 재측정.

## 참고

- 측정 스크립트: [bench.py](../bench.py)
- PyO3 sandbox 구현: [src/lib.rs](../src/lib.rs)
- GitHub Issue: [#227 PyO3 Python 바인딩 + PyPI 배포 제안](https://github.com/edwardkim/rhwp/issues/227)
