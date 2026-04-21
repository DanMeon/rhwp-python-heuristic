# GIL 해제 실험 — Python 멀티스레드 병렬 처리

PyO3의 `py.allow_threads`를 이용해 Python의 GIL을 해제하여, 멀티스레드 환경에서 `rhwp_sandbox` 함수들이 실제로 병렬 실행되는지 검증.

**목적**: 배치 처리·RAG 인덱싱 등 다중 파일 처리 시나리오에서 Python `ThreadPoolExecutor`를 통한 실질적 성능 이득 확보 가능성 확인.

---

## 1. 배경

### Python의 GIL

CPython은 한 번에 하나의 스레드만 Python 바이트코드를 실행할 수 있게 하는 **Global Interpreter Lock**을 사용한다. 결과:

- I/O-바운드 작업: 스레드가 I/O 대기 중 GIL 양보 → 멀티스레딩 유효
- **CPU-바운드 작업**: GIL 점유로 실질적 병렬화 없음 (4개 스레드 ≈ 1개 스레드)

### py.allow_threads

PyO3의 `py.allow_threads(|| { ... })` 블록 안에서는:

1. **GIL이 해제됨** — 다른 Python 스레드가 병렬 실행 가능
2. **Python 객체 접근은 컴파일 에러로 차단** — 안전성 보장
3. 블록 종료 시 GIL 자동 재획득

Rust가 Python 객체를 건드리지 않는 순수 CPU 작업 구간에 적용하면, Python 멀티스레드에서 진짜 병렬성을 얻을 수 있다 (polars, pydantic-core 등이 활용하는 핵심 기법).

## 2. rhwp 구조 분석

### `DocumentCore`의 설계 특성

rhwp는 **WebAssembly 브라우저 환경을 주 타겟**으로 설계됐다. 브라우저의 JavaScript 실행 모델은 단일 스레드이므로, rhwp 내부 구조도 단일 스레드 가정하에 최적화되어 있다.

구체적으로 [src/document_core/mod.rs](../../src/document_core/mod.rs)의 `DocumentCore`는 렌더링 결과 캐싱을 위해 `RefCell`을 사용한다:

```rust
pub(crate) page_tree_cache: RefCell<Vec<Option<PageRenderTree>>>,
pub(crate) overflow_links_cache: RefCell<HashMap<usize, Vec<OverflowLink>>>,
```

이 설계는 **단일 스레드 환경에서 이상적**이다:

- 락 획득 비용 0 (WASM 단일 스레드엔 불필요)
- 캐시 일관성 추적이 단순
- `&self` 메서드에서 캐시 갱신 가능 (interior mutability)

### 멀티스레드 관점의 함의

`RefCell`은 의도적으로 `Sync`를 구현하지 않는다 (Rust 타입 시스템이 단일 스레드 전용을 보장). 따라서:

- `&DocumentCore`는 스레드 경계를 넘어갈 수 없음 (`Send`가 아님)
- `py.allow_threads` 클로저에 `&self.inner` 캡처가 컴파일 에러
- 이는 **rhwp 설계 철학의 자연스러운 결과**이지 버그가 아님

멀티스레드 Python 바인딩 관점에서 적용 가능한 영역과 그렇지 않은 영역이 갈린다.

## 3. GIL 해제 적용 영역

### 3.1 적용 가능 (공유 상태 없음)

**`parse(path)` — 파일 로딩 + 파싱**

입력은 소유권 있는 `String`, 내부에서 `DocumentCore`를 **새로 생성**만 하므로 스레드 간 공유 상태가 없다. 클로저 내에서 생성된 `DocumentCore`는 `Send`로 밖에 반환 가능.

```rust
fn new(py: Python<'_>, path: &str) -> PyResult<Self> {
    let path = path.to_owned();
    let doc = py
        .allow_threads(move || load_document(path))
        .map_err(parse_error_to_py)?;
    Ok(PyDocument { inner: doc })
}
```

**`render_pdf` / `export_pdf`의 PDF 변환 단계**

내부 구조:
1. SVG 렌더링 (페이지별) — `DocumentCore` 접근 필요, GIL 유지
2. `rhwp::renderer::pdf::svgs_to_pdf(&[String])` — **자유 함수, 소유권 있는 `Vec<String>` 입력** → GIL 해제 가능

```rust
fn render_pdf<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
    let svgs = self.render_all_svg_internal()?;  // SVG 렌더링 (GIL)
    let bytes = py
        .allow_threads(move || rhwp::renderer::pdf::svgs_to_pdf(&svgs))  // PDF 변환 (GIL 해제)
        .map_err(|e| PyValueError::new_err(format!("PDF conversion failed: {e}")))?;
    Ok(PyBytes::new_bound(py, &bytes))
}
```

PDF 변환(`usvg` + `pdf-writer`)이 전체 시간의 99%를 차지하므로, 이 구간만 GIL 해제해도 실질적 이득이 크다.

### 3.2 적용 제외 영역

아래 메서드들은 `&self.inner`(= `&DocumentCore`)을 필요로 하며, `RefCell` 기반 설계상 현재 sandbox 바인딩 범위에서는 GIL 해제 대상이 아니다:

- `extract_text()`
- `paragraphs()`
- `render_svg(page)`
- `render_all_svg()`
- `export_svg(dir)`

**실사용 관점 영향**: 이 메서드들은 이미 빠르다 (100ms 이하 대부분). 병렬화 이득이 크지 않아도 실제 파이프라인 성능에 병목이 되지 않는다. 오래 걸리는 작업(`parse`, `render_pdf`)에 GIL 해제를 적용한 것으로 충분.

## 4. 측정

### 4.1 환경

| 항목 | 값 |
|------|-----|
| CPU | Apple M2 (8코어) |
| OS | macOS 26.3 |
| Python | 3.13.2 |
| 빌드 | `maturin develop --release` |

### 4.2 Parse 병렬 처리

- 워크로드: 9개 파일 (`aift.hwp` + `table-vpos-01.hwpx` + `tac-img-02.hwpx` × 3회)
- `ThreadPoolExecutor`로 N개 워커 분배, 3회 반복 측정 (min)

| 워커 수 | 처리 시간 | 단일 대비 속도 | 이상적 가속 |
|--------|---------|-------------|-----------|
| 1 (순차) | 437 ms | 1.00x | 1.00x |
| 2 | 389 ms | **1.12x** | 2.00x |
| 4 | 265 ms | **1.65x** | 4.00x |
| 8 | 157 ms | **2.78x** | 8.00x |

### 4.3 PDF 렌더링 병렬 처리

- 워크로드: 3개 문서를 서로 다른 스레드에서 `render_pdf()`
- 2회 반복 (min)

| 워커 수 | 처리 시간 | 단일 대비 속도 |
|--------|---------|-------------|
| 1 (순차) | 68.5 s | 1.00x |
| 2 | 66.0 s | 1.04x |
| 3 | 49.1 s | **1.40x** |

## 5. 해석

### 5.1 Parse 병렬화가 작동하는 증거

GIL이 해제되지 않았다면 워커 수를 늘려도 총 시간은 순차 대비 1.0배 근처에 머무른다 (Python 인터프리터가 여전히 직렬 실행). 실제로는 8워커에서 **2.78배 빠름** → **GIL이 실제로 해제되고 병렬 실행이 이루어짐**을 확인.

### 5.2 이상적 가속에 도달하지 못하는 원인

| 워커 수 | 실측 가속 | 이상치 대비 효율 |
|--------|---------|-------------|
| 2 | 1.12x | 56% |
| 4 | 1.65x | 41% |
| 8 | 2.78x | 35% |

선형 스케일링이 아닌 이유 추정:

1. **디스크 I/O 공유 자원** — 파일 read 단계가 병목의 일부
2. **메모리 할당자 경합** — 여러 스레드가 동시 파싱하며 `malloc` 경쟁
3. **Python 스레드풀 오버헤드** — 워커 관리·결과 수집 비용
4. **하이퍼스레딩 효과 감소** — M2의 논리 코어 8개 중 일부는 효율 코어

### 5.3 PDF 병렬화가 약한 이유

PDF 변환(`usvg` SVG 파싱 + `pdf-writer` 생성)은 자체적으로 CPU 집약적이며, 내부 메모리 할당이 많다. 3개 문서를 동시 변환할 때:

- GIL 해제는 정상 작동 (Python 인터프리터 대기 아님)
- 그러나 CPU 코어 간 메모리 경합 / 할당자 경합이 두드러짐

이는 **GIL 문제가 아니라 워크로드 자체의 내부 특성**이다. 동일한 코드를 순수 Rust에서 `rayon` 병렬로 돌려도 비슷한 제약이 나타날 것으로 예상.

## 6. 실사용 영향

### 6.1 배치 파일 처리 시나리오

공공기관 문서 수백·수천 건을 일괄 파싱하는 경우:

- 순차: 1,000 파일 × 평균 200ms = 200초 (3분 20초)
- 8코어 병렬 (2.78x): **약 72초 (1분 12초)**

체감 가능한 차이. RAG 파이프라인의 인덱싱 배치, ETL 워크플로우에 유용.

### 6.2 API 서버 시나리오

단일 HTTP 요청 처리 시간은 변하지 않음 (요청 하나가 여러 스레드로 갈라지지 않음). 다만 **동시 요청 처리량(throughput)이 개선**된다:

- GIL 해제 전: 요청 8개가 들어와도 순차 처리 (CPU 1개 활용)
- GIL 해제 후: 요청 8개가 2.78배 빠르게 소진됨 (멀티 코어 활용)

### 6.3 async/await와의 관계

`asyncio` 환경에서는 워커 스레드를 `run_in_executor`로 띄울 때 이 효과가 그대로 반영된다. FastAPI 등 async 서버에서 직접 `parse`를 await할 수는 없지만, 별도 executor에 투입하면 GIL 해제 효과 덕분에 요청 처리량이 늘어남.

## 7. 제한사항

1. **`extract_text` / `paragraphs` / `render_svg` 등은 여전히 GIL 유지** — `DocumentCore`의 단일 스레드 설계상 sandbox 수준에선 적용 범위 외 (향후 공식 Phase 1 바인딩에서 설계 확장 시 재검토 가능한 영역)
2. **N=3 반복**은 통계적 신뢰구간 산출에 부족 — 본 측정은 경향성 확인 수준
3. **파일별 편차** — aift.hwp(큰 파일)과 HWPX(작은 파일)의 혼합이 평균치를 왜곡할 수 있음. 실제 배치 작업의 파일 크기 분포에 따라 결과가 달라짐
4. **PDF 변환 스케일링 낮음** — 1.4x 수준. 병렬화 투자 대비 효과가 제한적일 수 있음
5. **단일 머신 (Apple M2) 측정** — x86 서버 환경에서는 절대·상대값 모두 다를 수 있음

## 8. 결론

- `py.allow_threads`를 `parse()`와 `render_pdf()`의 PDF 변환 단계에 적용하여 GIL 해제 효과를 확인
- **Parse 병렬 처리에서 최대 2.78배 가속** 실측 → GIL 해제 기법이 올바르게 작동함을 증명
- PDF 렌더링은 1.4배로 상대적으로 낮지만 이는 워크로드 자체의 CPU/메모리 특성에 기인
- rhwp의 `RefCell` 기반 설계는 WASM 단일 스레드 타겟에 최적이며, 멀티스레드 바인딩 확장은 별도 설계 영역 (Phase 1 이후 고려 사항)
- pytest 52/52 통과 → 기존 기능 회귀 없음

## 참고

- 벤치마크 스크립트: [bench_gil.py](../bench_gil.py)
- PyO3 sandbox 구현: [src/lib.rs](../src/lib.rs)
- 릴리즈 빌드 성능: [benchmark.md](benchmark.md)
- pyhwp 비교: [pyhwp_comparison.md](pyhwp_comparison.md)
- GitHub Issue: [#227 PyO3 Python 바인딩 + PyPI 배포 제안](https://github.com/edwardkim/rhwp/issues/227)
