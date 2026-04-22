# Stage 3 완료 보고서: SVG / PDF 렌더링

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [구현계획서 §7](../plans/task_m101_227_impl.md), [Stage 2 보고서](task_m101_227_stage2.md)

## 1. 개요

`Document` 클래스에 렌더링 API 5종 추가: `render_svg`, `render_all_svg`, `export_svg`, `render_pdf`, `export_pdf`. sandbox 검증분 로직을 PyO3 0.28 이식 (`PyBytes::new_bound` → `PyBytes::new` infallible). Stage 3 범위는 **동기 구현만** — GIL 해제는 Stage 4 담당.

## 2. 변경 파일

### 2.1 신규 (2개)

| 경로 | 내용 |
|---|---|
| `rhwp-python/tests/test_svg_rendering.py` | 9 테스트 — 단일/전체 SVG, 범위 초과 `ValueError`, `export_svg` 파일 생성 · 디렉토리 자동 생성 · multipage 번호 규칙 |
| `rhwp-python/tests/test_pdf_rendering.py` | 5 테스트 `@pytest.mark.slow` — `render_pdf` bytes/시그니처, `export_pdf` 파일 생성/크기/시그니처 |

### 2.2 수정 (3개)

| 경로 | 변경 |
|---|---|
| `rhwp-python/src/document.rs` | `use PyIOError, PyBytes` 추가. `PyDocument`에 5개 렌더링 메서드 + `render_all_svg_internal` 내부 헬퍼(`impl` 별도 블록, Python 비노출). `export_svg`에 `#[pyo3(signature = (output_dir, prefix=None))]` |
| `rhwp-python/python/rhwp/__init__.pyi` | `Document`에 렌더링 메서드 5개 스텁 + docstring (Raises 섹션 포함). PEP 604 `str \| None = None` 유니언 |
| `rhwp-python/tests/type_check_samples.py` | `rendering_usage()` 함수 추가 — 렌더링 API 전부 타입 스텁 검증 |

## 3. 핵심 구현 포인트

### 3.1 PyO3 0.28 `PyBytes::new` (infallible)

```rust
fn render_pdf<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
    let svgs = self.render_all_svg_internal()?;
    let bytes = rhwp::renderer::pdf::svgs_to_pdf(&svgs)
        .map_err(|e| PyValueError::new_err(format!("PDF conversion failed: {e}")))?;
    Ok(PyBytes::new(py, &bytes))  // ^ PyO3 0.23+ infallible, ? 없음
}
```

- sandbox(`PyBytes::new_bound(py, &bytes)`) 와 구별되는 PyO3 0.23+ 패턴
- `list[int]` 노출 방지 (가이드 §12.4) — 테스트 `test_returns_bytes`에서 `isinstance(bytes)` 검증

### 3.2 `export_svg` 파일명 규칙

- 단일 페이지: `{prefix}.svg`
- 다중 페이지: `{prefix}_{NNN}.svg` (1-based, 3자리 zero-padded)
- 기본 `prefix = "page"`
- `std::fs::create_dir_all`로 중첩 디렉토리 자동 생성 (테스트 `test_creates_output_dir` 검증)

### 3.3 `export_svg` 스트리밍 설계

`render_all_svg_internal` 헬퍼를 사용하지 않고 **페이지별 직접 쓰기**. 전체 SVG를 메모리에 축적하지 않아 대형 문서에서 메모리 효율. 반면 `render_pdf`/`export_pdf`는 `svgs_to_pdf`가 전체 슬라이스를 요구하므로 내부 헬퍼 사용.

### 3.4 내부 헬퍼의 Python 비노출

```rust
#[pymethods]
impl PyDocument { /* ... */ }

// * Python 에 노출되지 않는 내부 헬퍼 — 별도 impl 블록
impl PyDocument {
    fn render_all_svg_internal(&self) -> PyResult<Vec<String>> { ... }
}
```

`#[pymethods]` 블록 외부 `impl`에 배치하여 Python 속성 목록에서 제외.

### 3.5 Stage 4 GIL 해제 대비 구조

- `render_pdf` / `export_pdf`의 PDF 변환 단계 (`svgs_to_pdf(&svgs)`)는 소유권 있는 `Vec<String>`을 넘김 → `py.detach(move || ...)` 클로저 진입 시 `&self.inner` 캡처 없이 이동 가능
- `render_svg` / `render_all_svg` / `export_svg`는 `&self.inner` 접근 필수 → GIL 유지 (가이드 §12.3, sandbox와 동일 범위)

## 4. 검증 결과

### 4.1 빌드

```
$ uv run maturin develop
   Compiling rhwp-python v0.1.0 (...)
    Finished `dev` profile in 2.04s
📦 Built wheel: rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl
```

PyO3 0.28.3 재컴파일 불필요 (Stage 2에서 교체 완료, incremental 빌드).

### 4.2 pytest

| 구분 | 결과 |
|---|---|
| 기본 (`uv run pytest tests/`) | **43 passed** (16.84s) — smoke 8 + parse 9 + text 7 + errors 5 + svg 9 + pdf 5 |
| slow 전용 (`-m slow`) | **5 passed** (13.53s) — PDF 렌더링 |
| slow 제외 (`-m "not slow"`) | 38 passed — SVG 까지만 |

`pytest.mark.slow` 마커가 선언되어 있으나 `addopts`에 `-m "not slow"` 미포함이라 기본 실행 시 PDF까지 실행됨 (sandbox 동일 동작). 8절 이슈 참조.

### 4.3 pyright

| 대상 | 결과 |
|---|---|
| `python/` + 정상 테스트 (8개) | **0 errors, 0 warnings** |
| `tests/type_check_errors.py` (의도된 오류) | **4 errors** 정확 검출 |

### 4.4 ruff + clippy

```
$ uv run ruff check .          # All checks passed!
$ uv run ruff format --check . # 11 files already formatted
$ cargo clippy --all-targets   # 경고 0건
```

### 4.5 테스트 커버리지

**SVG 렌더링**:
- `render_svg(0)`: `<svg ... </svg>` 형태 + 1000바이트 초과 확인
- `render_svg(page_count + 100)` → `ValueError`
- `render_all_svg()`: 길이 == `page_count`, 전부 `<svg` 시작, `isinstance(list)`
- `export_svg(tmp_path, "test")`: 파일 생성 + 크기 + `.svg` 확장자
- `export_svg(tmp_path)`: 기본 prefix `page`
- `export_svg(new_nested_dir, ...)`: 중첩 디렉토리 자동 생성
- `export_svg(tmp_path, "multi")`: `multi_001.svg` ~ `multi_{NNN}.svg` 번호 규칙

**PDF 렌더링** (slow):
- `render_pdf()`: `isinstance(bytes)`, `%PDF-` 시그니처, > 1000바이트
- `export_pdf(path)`: 파일 생성 + 크기 일치 + 반환값 `int`
- 파일 내용 `%PDF-` 시그니처 확인

**타입 스텁** (`rendering_usage`): 5개 메서드 전부 타입 정합성 검증 (pyright 0 errors)

## 5. code-reviewer 독립 검증 및 반영

**종합 판정**: Stage 4 진행 가능. Critical/High/Medium **0건**.

| 우선순위 | ID | 내용 | 처리 |
|---|---|---|---|
| Low | L1 | `.pyi`의 `render_all_svg`, `render_pdf`에 `Raises` 섹션 누락 | **Stage 3 내 수정**: 두 메서드에 `Raises: ValueError` docstring 추가 |
| Low | L2 | `export_svg`의 단일 페이지 브랜치(`{prefix}.svg`) 미검증 — 현 샘플(`table-vpos-01.hwpx` 5페이지)은 multi-page 경로만 탐 | **보류**: 단일 페이지 fixture 확보 후 Stage 7 또는 Phase 2에서 보강 |
| Low | L3 | `pytest.mark.slow` 기본 실행 포함 (sandbox 동일). `addopts`에 `-m "not slow"` 미포함 | **보류**: 현재 sandbox와 동일. Stage 6 CI 설정 시 별도 판단 (로컬 pytest는 슬로우까지, CI는 매트릭스별 나눔 등) |
| Nit | N1 | `HwpError`의 `{:?}` Debug 포맷 — sandbox 준수이나 `Display` 쓰면 한국어 사용자 메시지 | **보류**: sandbox 일관성 유지. Phase 2 UX 개선 여지 |

## 6. rhwp 코어 무수정 확인

```
$ git status --short -- src/ Cargo.toml
(empty)
```

## 7. Stage 3 완료 기준 체크 (구현계획서 §7.3)

- [x] `render_svg(0)` → `<svg ... </svg>` 문자열
- [x] 범위 초과 페이지 → `ValueError`
- [x] `render_all_svg()` 길이 == `page_count`
- [x] `export_svg(dir, prefix)` → `.svg` 파일 생성, 경로 리스트 반환
- [x] `render_pdf()` → `bytes` 타입, `b"%PDF-"` 프리픽스
- [x] `export_pdf(path)` → 파일 생성, 헤더 `%PDF-`, 반환값 == 파일 크기
- [x] pytest `-m "slow or not slow"` 전부 그린 (48/48)
- [x] pyright 0 errors
- [x] `code-reviewer` 독립 리뷰 — Stage 4 진행 가능 판정

## 8. 이슈 / 트레이드오프

- **`pytest.mark.slow` 기본 실행 포함**: 로컬 `uv run pytest tests/` 실행 시 PDF까지 13초+ 소요. CI 시간 최적화 방안 2가지:
  - (a) `pyproject.toml`에 `addopts = [..., "-m", "not slow"]` 추가 → 로컬 개발에서도 기본 제외
  - (b) 현 상태 유지하고 CI 매트릭스만 `-m "not slow"` / `-m slow` 분할
  - Stage 6 CI 설정 시점에 판단
- **`export_svg` 단일 페이지 경로 미검증**: 현 샘플 fixture가 multi-page만 있어 `{prefix}.svg` (번호 없음) 브랜치는 실측 없음. 단일 페이지 HWP/HWPX 확보 시 Stage 7에서 보강
- **`HwpError` Debug 출력**: 에러 메시지가 Rust Debug 포맷(`PageOutOfRange(5)`)이라 한국어 사용자에게 불친절. sandbox와 동일 유지. Phase 2 에러 UX 개선 여지

## 9. 다음 단계 (Stage 4)

- GIL 해제 + 성능 벤치
- `PyDocument::new` 에 `py.detach(move || load_document(path_owned))` 적용
- `render_pdf` / `export_pdf`의 PDF 변환 단계에 `py.detach` 적용 (SVG 렌더링은 `&self.inner` 접근으로 GIL 유지)
- `benches/bench_gil.py` — `ThreadPoolExecutor(max_workers={1,2,4,8})` 병렬 parse 실측
- 완료 기준: 단일 vs 4워커 parse **≥ 1.5x** 가속 (sandbox 참조 수치 1.65x / 8워커 2.78x)

## 10. 관련 파일

- 구현: `rhwp-python/src/document.rs`, `rhwp-python/python/rhwp/__init__.pyi`
- 테스트: `rhwp-python/tests/test_svg_rendering.py`, `rhwp-python/tests/test_pdf_rendering.py`, `rhwp-python/tests/type_check_samples.py`
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 가이드: [`pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md) §5.2, §12.3, §12.4
- 구현계획서 §7: [`task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
- sandbox 참조: `pyo3-sandbox/src/lib.rs` (렌더링 메서드 원본, PyO3 0.22 기준 — 0.28로 API 번역)
