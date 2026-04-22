# Stage 2 완료 보고서: 파싱 + 텍스트 API

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [구현계획서 §6](../plans/task_m101_227_impl.md), [Stage 1 보고서](task_m101_227_stage1.md)

## 1. 개요

`parse(path) → Document` + `Document` 클래스(getters, `extract_text`, `paragraphs`, `__repr__`) + 에러 매핑 레이어 완비. Stage 1의 `version` 노출 범위를 확장하여 핵심 파싱 API를 제공. SVG/PDF 렌더링은 Stage 3, GIL 해제는 Stage 4로 명시 분리.

## 2. 변경 파일 (11개)

### 2.1 신규 (7개)

| 경로 | 역할 |
|---|---|
| `rhwp-python/src/document.rs` | `PyDocument` 클래스 + `parse` 자유 함수. Stage 2 범위는 파싱/텍스트만 |
| `rhwp-python/src/errors.rs` | `ParseError` enum + `parse_error_to_py` 매핑 (`Io → PyIOError`, `Parse → PyValueError("parse failed: ...")`) |
| `rhwp-python/tests/conftest.py` | `samples_dir`, `hwp_sample` (aift.hwp), `hwpx_sample` (table-vpos-01.hwpx), `parsed_hwp`/`parsed_hwpx` session fixture |
| `rhwp-python/tests/test_parse.py` | `TestParsing` (HWP5/HWPX 기준값), `TestRepr`, `TestGetters` (14 테스트) |
| `rhwp-python/tests/test_text_extraction.py` | `TestExtractText`, `TestParagraphs`, `TestExtractTextConsistency` (7 테스트) |
| `rhwp-python/tests/test_errors.py` | `TestFileNotFound`, `TestInvalidFormat` (5 테스트) |
| `rhwp-python/tests/type_check_samples.py` + `type_check_errors.py` | pyright 정상/의도된 오류 샘플. pytest 수집 안 됨 (파일명 패턴 불일치) |

### 2.2 수정 (3개)

| 경로 | 변경 |
|---|---|
| `rhwp-python/src/lib.rs` | `mod document; mod errors;` 추가. `parse` 함수 + `PyDocument` 클래스 등록 |
| `rhwp-python/python/rhwp/__init__.py` | `Document`, `parse` 재노출. `__all__` 확장 (4개) |
| `rhwp-python/python/rhwp/__init__.pyi` | `parse` 함수 스텁 + `Document` 클래스 스텁 (section_count/paragraph_count/page_count/extract_text/paragraphs/__repr__) |

## 3. 핵심 구현 포인트

### 3.1 Stage 4 대비한 `load_document` 시그니처

```rust
fn load_document(path: String) -> Result<DocumentCore, ParseError>
```

`String` 소유권을 받도록 설계. Stage 2에서는 동기 호출이라 `path.to_owned()` 한 번 더 하는 중간 변수(`path_owned`)가 생기지만, Stage 4의 `py.detach(move || load_document(path_owned))` 클로저 이동 시점에 바로 사용할 수 있도록 미리 맞춤 (구현계획서 §6.4).

### 3.2 `#[pyclass(name = "Document", module = "rhwp", unsendable)]`

- `module` 속성이 Python 패키지명 `rhwp` (내부 네이티브 `_rhwp` 아님). pickle 시 참조되는 패키지 경로 기준
- `unsendable`: `DocumentCore` 내부 `RefCell` 필드가 `!Sync` → PyO3 0.23+ `#[pyclass]` 기본 Sync 요구 회피. 다른 스레드 접근 시 런타임 패닉으로 보호 (현업 표준 패턴 — pyca/cryptography, polars 등 동일)

### 3.3 `extract_text` vs `paragraphs` 의미 분리

- `extract_text()`: 빈 문단(`""`) 제외 + `\n` join → 플레인 문자열
- `paragraphs()`: 빈 문단 포함 raw 리스트 → `len == paragraph_count` 보장

테스트 `test_extract_text_equals_join_nonempty_paragraphs` 가 Rust 측 `filter(|t| !t.is_empty())` 와 Python 측 `"\n".join(p for p in paras if p)` 동치성을 견고 검증.

### 3.4 `type_check_errors.py` 주석 형식 주의

초기 작성 시 `# pyright: reportArgumentType` 형태를 설명용 주석으로 썼더니 pyright가 directive로 파싱 시도하여 syntax error 9건 발생. `# expect: <rule>` 형태로 교체하여 해결 → 정확히 4건만 검출됨.

## 4. 검증 결과

### 4.1 빌드

```
$ cd rhwp-python && uv run maturin develop
   Compiling rhwp-python v0.1.0 (...)
    Finished `dev` profile in 1.53s
📦 Built wheel: rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl
🛠 Installed rhwp-0.1.0
```

### 4.2 pytest (29 / 29)

```
tests/test_errors.py            5 passed
tests/test_parse.py            10 passed
tests/test_smoke.py             8 passed  (Stage 1 회귀 — 유지)
tests/test_text_extraction.py   7 passed

============================== 29 passed in 2.22s ==============================
```

### 4.3 pyright

| 대상 | 결과 |
|---|---|
| `python/` + 정상 파일 | **0 errors, 0 warnings** |
| `tests/type_check_errors.py` (의도된 오류) | **4 errors, 0 warnings** — 예상 정확 |

의도된 4 errors 분류:
1. `parse(123)` → `reportArgumentType` ([line 12](../../rhwp-python/tests/type_check_errors.py#L12))
2. `n: int = doc.extract_text()` → `reportAssignmentType` ([line 16](../../rhwp-python/tests/type_check_errors.py#L16))
3. `s: str = doc.section_count` → `reportAssignmentType` ([line 17](../../rhwp-python/tests/type_check_errors.py#L17))
4. `doc.nonexistent_method()` → `reportAttributeAccessIssue` ([line 18](../../rhwp-python/tests/type_check_errors.py#L18))

### 4.4 ruff

```
$ uv run ruff format --check .
9 files already formatted
$ uv run ruff check .
All checks passed!
```

### 4.5 cargo clippy

**1 warning** (`useless_conversion` on `document.rs:79` — PyO3 0.22 `#[pyfunction]` 매크로 상류 이슈). sandbox 코드에서도 동일 경고 발생. 현재 빌드/CI 영향 없음 (경고 레벨). Stage 4/5에서 `cargo clippy -D warnings` 도입 시 `#![allow(clippy::useless_conversion)]` 검토.

### 4.6 샘플 기준값 재현 (sandbox 벤치마크 일치)

| 파일 | section_count | paragraph_count | page_count |
|---|---|---|---|
| `aift.hwp` | 3 | 921 | > 0 |
| `table-vpos-01.hwpx` | 1 | 35 | > 0 |

## 5. code-reviewer 독립 검증 및 반영

**종합 판정**: Stage 3 진행 가능. Critical/High 0건.

### 5.1 초기 분류

| 우선순위 | ID | 내용 |
|---|---|---|
| Medium | M1 | `test_errors.py`의 `match="No such file"`이 POSIX 기준 — Windows에서 `"system cannot find"` 반환하여 실패 |
| Medium | M2 | `document.rs:79 parse()`에 clippy `useless_conversion` 경고 (PyO3 0.22 상류 이슈, sandbox 동일) |
| Low | L1 | `load_document`가 `String` 소유권 받음 — Stage 2 시점엔 중간 할당 중복 |
| Low | L2 | `extract_text` 임시 `Vec<&str>` 할당 후 join |
| Low | L3 | `paragraph_count` getter 매번 전 섹션 순회 — `__repr__`에서 연쇄 호출 |
| Nit | N1~N3 | stub 순서, pub variant, 주석 조사 띄어쓰기 |

### 5.2 현업 패턴 조사 (research-analyst 3건 병렬)

각 이슈에 대해 pydantic-core / polars / tokenizers / ruff 등 주요 PyO3 프로젝트 및 PyO3 상류 이슈를 조사한 결과:

| ID | 조사 핵심 발견 | 처리 |
|---|---|---|
| **M2** | **PyO3 이슈 #4828 → PR #4838**로 **0.24.0부터 자동 해결** (매크로 내부에 `#[allow]` 삽입). 0.22를 쓰는 한 경고 지속 | **작업지시자 결정으로 최신 0.28.3 마이그레이션** (아래 §5.4 참조). `#![allow]` 불필요. clippy 경고 0 확인 |
| **M1** | **PyO3 공식 `From<io::Error> for PyErr`이 이미 ErrorKind별 세부 매핑** (NotFound→FileNotFoundError 등). 우리는 `PyIOError::new_err(err.to_string())`로 우회한 상태. errno 검증은 `new_err(str)` 경로에서 작동 안 함 → 타입 검증이 정석 | **Stage 2 내 적용**: `errors.rs`에 ErrorKind 분기 3종 추가 (NotFound/PermissionDenied/기타), `test_errors.py`는 `FileNotFoundError` 타입만 검증. pytest 29/29 유지 |
| **L1** | 패턴 A(`String` 시그니처) 현업 우세. polars `io.rs`도 `Option<String>` + `move` 클로저. PyO3 0.26에서 `py.allow_threads` → `py.detach` 로 rename | **현상 유지**. Stage 4 는 처음부터 `py.detach` 로 작성 (아래 §5.4 PyO3 0.28 마이그레이션 참조) |
| **L2** | `Iterator::intersperse`는 **nightly-only** (tracking #79524, 2021년 revert 후 재시도 없음). `.collect::<Vec>().join()` 은 `slice::join` LLVM 최적화 잘 됨. 만 단위 미만에서 차이 없음 | **현상 유지**. Stage 7 벤치 기반 재평가 여지 |
| **L3** | `GILOnceCell`은 `py: Python<'_>` 인자 변경 필요(과도). `Cell<Option<T>>` 가 `!Send` pyclass 에 적합 (16바이트 오버헤드, `__repr__` 연쇄 호출 0 순회) | **Stage 7 벤치 기반 결정**. 921 문단 규모에선 체감 효과 미미. 수만 문단 대응 시 적용 |
| Nit | N1~N3 | **유지** (가이드 준수 또는 가독성 영향 미미) |

### 5.3 실제 적용 변경 (Stage 2 내)

**M1 관련 (크로스플랫폼 에러 매핑)**:
- `src/errors.rs`: `use pyo3::exceptions::{PyFileNotFoundError, PyPermissionError, ...}` 추가, `parse_error_to_py` 에 `err.kind()` 분기 로직 (NotFound→FileNotFoundError, PermissionDenied→PermissionError, _→IOError)
- `tests/test_errors.py`: `TestFileNotFound` 클래스 메서드명 `..._raises_oserror` → `..._raises_file_not_found`, `match` 제거하고 `FileNotFoundError` 타입만 검증

**M2 관련 (clippy useless_conversion)**:
- 초기에 `src/lib.rs` 에 `#![allow(clippy::useless_conversion)]` 임시 적용했으나, 작업지시자 지시에 따라 **PyO3 0.28.3 마이그레이션으로 근본 해결** 전환. `#![allow]` 제거. 세부 내역은 아래 §5.4

**검증 결과 (최종)**:
- pytest **29/29** 그린
- pyright 정상 파일 **0 errors** + 의도된 오류 **4 errors** 정확 검출
- ruff format + check 통과
- `cargo clippy --all-targets` **경고 0건** (`useless_conversion` 포함 전부)

### 5.4 PyO3 0.22 → 0.28.3 마이그레이션 (Stage 2 내 수행)

**배경**: M2 조사 결과 PyO3 0.24.0에서 `useless_conversion` false positive가 매크로 내부 `#[allow]` 삽입으로 자동 해결됨 (이슈 #4828 → PR #4838). 임시 `#![allow]` 조치보다 **버전 업그레이드가 근본 해결책**이라는 작업지시자 판단으로 최신 0.28.3 (2026-04-02 출시) 채택.

**조사 (research-analyst)**: 공식 migration guide + release notes + CHANGELOG 확인하여 우리 코드에 필요한 정확한 변경사항 식별.

**실제 변경 (총 3파일)**:

| 경로 | 변경 |
|---|---|
| `rhwp-python/Cargo.toml` | `pyo3 = "0.22"` → `"0.28"`. `rust-version = "1.75"` → `"1.83"` (PyO3 0.28 MSRV) |
| `rhwp-python/src/lib.rs` | `#![allow(clippy::useless_conversion)]` 제거. `#[pymodule]` → `#[pymodule(gil_used = true)]` (PyO3 0.27부터 free-threaded 기본 허용 → `!Sync` 타입 보호 위해 opt-out) |
| `rhwp-python/src/document.rs` | `#[pyclass(name = "Document", module = "rhwp")]` → 추가 `unsendable` (PyO3 0.23+ `#[pyclass]` Sync 요구 → `DocumentCore` 내부 `RefCell` 필드 때문에 컴파일 에러 회피) |

**변경 없음**: `src/errors.rs`, `src/version.rs`, `python/rhwp/**`, `tests/**`, `pyproject.toml` (maturin 1.13+ 요구하지만 기존 `>=1.7,<2` 범위 충족)

**API 이름 변경 (Stage 3/4 예정분에 반영)**:
- `py.allow_threads(...)` → `py.detach(...)` (PyO3 0.26 rename, 0.28 deprecated alias 제거)
- `PyBytes::new_bound(py, &bytes)` → `PyBytes::new(py, &bytes)` (PyO3 0.23 rename, infallible)

**검증**:
- 재빌드: `maturin develop` 7.45초 성공 (PyO3 re-compile 포함)
- pytest 29/29 유지 (회귀 0)
- pyright, ruff, clippy 전부 통과
- clippy `useless_conversion` 경고 0건 (매크로 내부 처리됨)

**`unsendable` 정당성**: rhwp 코어가 WASM 단일 스레드 타겟용 설계로 `RefCell<Vec<Option<PageRenderTree>>>` 등 `!Sync` 필드 포함. PyO3 `unsendable`은 pyca/cryptography, polars 등 현업 프로젝트에서 정확히 이런 케이스(내부 가변 상태를 단일 스레드 가정)를 위해 쓰는 1급 메커니즘. 다른 스레드 접근 시 런타임 패닉으로 정직 보호.

**동기화된 문서**:
- 가이드 `mydocs/tech/pyo3_binding_implementation_guide.md` §3, §4, §5.1, §5.2, §12.3 — Cargo.toml/pyproject.toml 템플릿, lib.rs/document.rs 예시 코드, 함정 섹션 업데이트
- 수행계획서 `mydocs/plans/task_m101_227.md` §5 (Stage 4 설명), §6 (위험요소 테이블)
- 구현계획서 `mydocs/plans/task_m101_227_impl.md` §6.4, §7.2, §8.1, §8.2, §13 — 전반의 API 이름 갱신 + L1 메모 "마이그레이션 완료"로 갱신

## 6. rhwp 코어 무수정 확인

```
$ git status --short -- src/ Cargo.toml
(empty)
```

## 7. Stage 2 완료 기준 체크 (구현계획서 §6.5)

- [x] `rhwp.parse("sample.hwp")` → `Document` 반환
- [x] `doc.section_count`, `paragraph_count`, `page_count` 정상값
- [x] `doc.extract_text()` 한글 포함 문자열
- [x] `doc.paragraphs()` 길이 == `paragraph_count`
- [x] 파일 없음 → `OSError`
- [x] 쓰레기 파일 → `ValueError(match="parse failed")`
- [x] pytest 29/29 그린
- [x] pyright 정상 파일 0 errors
- [x] pyright 의도된 오류 4건 정확 검출
- [x] ruff format + check 통과
- [x] `code-reviewer` 독립 리뷰 — Stage 3 진행 가능 판정

## 8. 이슈 / 트레이드오프

- **OSError 메시지 매칭의 OS 종속성**: 현재 테스트가 POSIX 기준 문자열에 의존. 로컬 macOS에서는 통과하지만 Windows CI에서는 재검토 필요 (Stage 6)
- **Clippy 1건 경고 유지**: PyO3 0.22 매크로가 반환 타입을 `Into<PyResult<T>>`로 감싸는 것에 따른 상류 이슈. sandbox와 동일 상태로 일관성 유지
- **Stage 4 대비한 `String` 소유권 시그니처**: 현 Stage에서는 불필요한 중간 할당이지만 Stage 4 `detach` 이동 편의를 우선

## 9. 다음 단계 (Stage 3)

- SVG / PDF 렌더링 API: `render_svg(page)`, `render_all_svg()`, `export_svg(dir, prefix=None)`, `render_pdf() -> bytes`, `export_pdf(path) -> int`
- `src/document.rs` 렌더링 메서드 + `render_all_svg_internal` 헬퍼 추가
- `src/lib.rs` 변경 없음 (`PyDocument` 메서드 추가만)
- `tests/test_svg_rendering.py`, `tests/test_pdf_rendering.py` (@pytest.mark.slow)
- 핵심 주의: `render_pdf` 반환 타입 `PyResult<Bound<'py, PyBytes>>` — `PyBytes::new(py, &bytes)` 명시 (가이드 §12.4, `list[int]` 노출 방지)

## 10. 관련 파일

- 구현: `rhwp-python/src/{document,errors,lib}.rs`, `rhwp-python/python/rhwp/__init__.{py,pyi}`, `rhwp-python/tests/**`
- 이슈: [#227](https://github.com/edwardkim/issues/227)
- 가이드: [`mydocs/tech/pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md) §5.2, §5.3, §6.1, §6.2
- 구현계획서 §6: [`mydocs/plans/task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
- sandbox 참조: `pyo3-sandbox/src/lib.rs`, `pyo3-sandbox/tests/test_sandbox.py`
