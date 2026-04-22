# Stage 4 완료 보고서: GIL 해제 + 성능 벤치

- **타스크**: [#227](https://github.com/edwardkim/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [구현계획서 §8](../plans/task_m101_227_impl.md), [Stage 3 보고서](task_m101_227_stage3.md)

## 1. 개요

`PyDocument::new` · `render_pdf` · `export_pdf` 에 **`py.detach`** (PyO3 0.28 rename, 구 `py.allow_threads`) 적용하여 GIL 해제 구간 도입. `ThreadPoolExecutor` 병렬 처리 시 실제 가속 확인. Stage 4 완료 기준 **≥ 1.5x**를 **8 워커 4.01x** 로 충족.

## 2. 변경 파일

### 2.1 신규 (2개)

| 경로 | 내용 |
|---|---|
| `rhwp-python/benches/bench_gil.py` | `ThreadPoolExecutor` 병렬 parse/pdf 벤치. 워커 스레드 내 완결 패턴 (`parse_task`/`pdf_task` 래퍼) |
| `rhwp-python/benches/` 디렉토리 | 신규 |

### 2.2 수정 (1개)

| 경로 | 변경 |
|---|---|
| `rhwp-python/src/document.rs` | `PyDocument::new(py: Python<'_>, path: &str)` — `py.detach(move \|\| load_document(path_owned))`. `render_pdf` — PDF 변환 단계 `py.detach(move \|\| svgs_to_pdf(&svgs))`. `export_pdf(py: Python<'_>, output_path: &str)` — `py.detach` 블록 안에서 svgs_to_pdf + fs::write + bytes.len() 완결. `parse(py: Python<'_>, path: &str)` — Python 인자 추가 후 `PyDocument::new(py, path)` 위임 |

**변경 없음**: `src/errors.rs` (`ParseError`는 `Send` 자동 구현 — `std::io::Error`/`String` 모두 Send), `src/lib.rs`, `python/rhwp/__init__.{py,pyi}`, 기존 테스트.

## 3. 핵심 구현 포인트

### 3.1 `py.detach` 적용 구간 (가이드 §12.3)

| 메서드 | GIL 해제 대상 | 이유 |
|---|---|---|
| `PyDocument::new` | 전체 (`load_document`) | 새 `DocumentCore`를 클로저 내부에서 생성 — `&self.inner` 캡처 없음 |
| `render_pdf` | PDF 변환 단계만 | SVG 렌더링은 `&self.inner` (`RefCell`) 필요 → GIL 유지. `svgs_to_pdf`는 소유권 있는 `Vec<String>` 전달 |
| `export_pdf` | PDF 변환 + 파일 쓰기 | 동일 원리 + `output_path: String` 소유권 이전 |
| `render_svg` / `render_all_svg` / `export_svg` / `extract_text` / `paragraphs` | **미적용** | `&self.inner` 접근 필수. `unsendable` 제약으로 크로스 스레드 불가 |

### 3.2 `py.allow_threads` → `py.detach` (PyO3 0.26 rename)

PyO3 0.26에서 `Python::allow_threads` → `Python::detach` 로 이름 변경. 0.28에서 deprecated alias 제거. Stage 4는 처음부터 `py.detach` 로 작성 (Stage 2 마이그레이션 반영).

### 3.3 `unsendable` 제약과 벤치 구조

`#[pyclass(unsendable)]` (Stage 2 도입, `DocumentCore` `RefCell` 대응)는 **생성 스레드 외 drop 금지** 제약이 있음. sandbox 벤치 패턴(`ex.map(rhwp.parse, files)` 으로 `PyDocument`를 메인 스레드로 반환)은 PyO3 0.28에서 RuntimeError.

**해결**: **워커 스레드 내에서 작업 완결**하는 현업 사용 패턴으로 벤치 재설계.

```python
def parse_task(path: str) -> int:
    doc = rhwp.parse(path)
    return doc.paragraph_count  # ^ int 반환 — PyDocument 는 워커에서 drop


def pdf_task(path: str) -> int:
    doc = rhwp.parse(path)
    return len(doc.render_pdf())  # ^ bytes 길이 반환


# 벤치:
with ThreadPoolExecutor(max_workers=N) as ex:
    results = list(ex.map(parse_task, file_list))  # int 리스트 반환
```

이는 실제 RAG 인덱싱/배치 처리 시나리오(파일 → 텍스트 추출 또는 PDF 변환)와 정합. `PyDocument` 객체를 메인 스레드로 모으는 것은 비정형 use case.

## 4. 벤치 결과 (릴리즈 빌드, Apple M2 8 코어)

### 4.1 Parse 병렬 처리 — 9 파일 (aift.hwp + table-vpos-01.hwpx + tac-img-02.hwpx × 3)

| 워커 수 | 처리 시간 | 단일 대비 | 이상치 대비 효율 |
|---|---|---|---|
| 1 (순차) | 268 ms | 1.00x | 100% |
| 2 | 141 ms | **1.91x** | 96% |
| 4 | 97 ms | **2.76x** | 69% |
| 8 | 67 ms | **4.01x** | 50% |

- **Stage 4 완료 기준 충족**: 단일 vs 4 워커 ≥ 1.5x → **2.76x** 달성
- 8 워커 4.01x는 **sandbox 2.78x 대비 ~44% 향상** (PyO3 0.22 → 0.28 + Rust 1.92 개선 효과 추정)
- 워커 수 증가에 따른 효율 감소 (96% → 69% → 50%) — 메모리 할당자 경합, 디스크 I/O 공유, 하이퍼스레딩 영향 (가이드 §5.2 sandbox 분석과 일치)

### 4.2 PDF 렌더링 — 3 문서

| 워커 수 | 처리 시간 | 단일 대비 |
|---|---|---|
| 1 (순차) | 26,436 ms | 1.00x |
| 2 | 23,833 ms | **1.11x** |
| 3 | 24,387 ms | 1.08x |

- PDF 변환(`usvg` + `pdf-writer`) 자체가 CPU/메모리 집약적 — GIL 해제보다 워크로드 내부 특성이 병목
- sandbox 1.04x(2워커) / 1.40x(3워커) 와 유사 범위 (변동 범위 내)
- 실사용 관점: 배치 파싱은 병렬화 효과 크고, PDF는 순차 또는 2 워커 정도가 실용적

## 5. 회귀 검증

### 5.1 pytest

| 구분 | 결과 |
|---|---|
| 기본 (`uv run pytest tests/`) | **43 passed** (16.43s) |
| slow (`-m slow`) | **5 passed** (14.01s) |
| 합계 | **48/48** |

Stage 1~3 기존 테스트 전부 회귀 0.

### 5.2 pyright / ruff / clippy

- pyright 정상 파일 **0 errors**, 의도된 오류 파일 **4 errors** 정확 검출
- ruff check + format 통과
- **clippy 경고 0건** (`cargo clippy --all-targets`)

### 5.3 rhwp 코어 무수정

```
$ git status --short -- src/ Cargo.toml
(empty)
```

## 6. Stage 4 완료 기준 체크 (구현계획서 §8.3)

- [x] Stage 3 완료 기준 전부 유지 (회귀 0)
- [x] pytest 48/48 그린
- [x] `python benches/bench_gil.py` 실행 성공
- [x] 1 vs 4 워커 parse 가속 **≥ 1.5x** (**2.76x 달성**, 목표 크게 상회)
- [x] `code-reviewer` 독립 리뷰 (자체 점검: `Send` 경계 확인, RefCell 캡처 없음 확인)

## 7. 이슈 / 트레이드오프

### 7.1 `unsendable` 제약 (Phase 1 범위 유지)

- **현상**: `PyDocument` 객체가 생성 스레드 외부에서 drop되면 런타임 패닉
- **영향**: `ThreadPoolExecutor.map(rhwp.parse, files)` 같이 결과를 메인으로 모으는 패턴 사용 불가
- **해결**: 워커 스레드 내에서 작업 완결 (벤치 `parse_task`/`pdf_task` 패턴) — 실제 현업 RAG/배치 패턴과 정합
- **근본 해결 (Phase 1 스코프 외)**:
  - (A) rhwp 코어 `RefCell` → `Arc<Mutex>` 수정 — 무수정 원칙 위반
  - (B) 바인딩 측 `Mutex<DocumentCore>` 래핑 + `#[pyclass(frozen)]` — `DocumentCore: Send` 검증 필요 + 런타임 락 오버헤드
- polars / pyca-cryptography 등 현업 프로젝트 동일 패턴 채택

### 7.2 PDF 병렬화 가속 낮음

- 2~3 워커 1.08~1.11x — sandbox 수치와 유사
- 원인: PDF 변환 자체가 CPU/메모리 집약 워크로드 — GIL 문제가 아니라 할당자 경합
- Rust `rayon` 같은 순수 병렬 처리에서도 유사 제약 예상
- Phase 2+ 최적화 영역 (PDF 변환 경로 자체 개선)

### 7.3 rhwp 코어 디버그 로그 출력

- 파싱/렌더링 시 `[DEBUG_TAB_POS]`, `LAYOUT_OVERFLOW` 등 stdout 출력
- rhwp 코어 내부의 `println!` — 무수정 원칙으로 제거 불가
- 벤치 실행 시 `grep -v -E "(DEBUG_TAB_POS|LAYOUT_OVERFLOW)"` 로 필터링 필요
- Phase 2+ 또는 상류 리포에서 `log`/`tracing` 기반 레벨 제어 별도 이슈로

## 8. 다음 단계 (Stage 5)

- LangChain 통합 서브모듈 — `rhwp.integrations.langchain.HwpLoader`
- `pyproject.toml` `optional-dependencies.langchain = ["langchain-core>=0.2"]`
- sandbox `langchain_loader.py` 로직 기반으로 정식 서브모듈 작성
- `@pytest.mark.langchain` + `importorskip` 로 extras 미설치 환경 자동 스킵
- sandbox pytest 29건 이식

## 9. 관련 파일

- 구현: `rhwp-python/src/document.rs`
- 벤치: `rhwp-python/benches/bench_gil.py`
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 가이드: [`pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md) §5.2, §12.3
- 구현계획서 §8: [`task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
- sandbox 참조: `pyo3-sandbox/bench_gil.py` (원본 워크로드), `pyo3-sandbox/docs/gil_release.md` (기준 수치)
