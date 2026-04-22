# 최종 보고서: rhwp PyO3 Python 바인딩 Phase 1 (M101 #227)

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 (Phase 1)
- **마일스톤**: M101 (v1.0.x 이후 Python 바인딩 트랙)
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **기간**: 수행계획 승인 → Stage 7 완료 (1일 단기 연속 진행)
- **선행 문서**:
  - [수행계획서](../plans/task_m101_227.md)
  - [구현계획서](../plans/task_m101_227_impl.md)
  - 기술 가이드 [`pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md)
  - sandbox 선행 검증 [`pyo3-sandbox/docs/`](../../pyo3-sandbox/docs/) (5개)

## 1. 결과 요약

PyO3 기반 정식 Python 바인딩 `rhwp` 0.1.0 을 `rhwp-python/` 서브디렉토리에 완성. 가이드 §11 의 Phase 1 검증 체크리스트를 로컬 기준으로 재정의하여 **전 항목 충족**. **CI workflow 와 외부 저장소 publish (PyPI·TestPyPI) 는 Phase 1 범위에서 제외** — Stage 6 에서 `ci_proposal_pyo3_bindings.md` 설계 제안 문서로 보관, 실제 workflow 배포는 상류(`edwardkim/rhwp`) 합류 후 메인테이너 논의 영역으로 이관.

로컬 기준 최종 배포 가능성 확인: **wheel + sdist 둘 다 clean venv 설치·import·parse end-to-end 정상** (Stage 8).

### 1.1 핵심 산출물

| 항목 | 결과 |
|---|---|
| 공개 API | 10 (version / rhwp_core_version / parse / Document + 속성 3 + 메서드 7) + `HwpLoader` |
| Rust 크레이트 | `rhwp-python` 0.1.0 — PyO3 0.28.3 + abi3-py39 + cdylib/rlib |
| Python 패키지 | `rhwp` 0.1.0 — `python-source = "python"`, `module-name = "rhwp._rhwp"` |
| 테스트 | pytest **77/77** 그린 (core 48 + LangChain 29) |
| 타입 검증 | pyright 정상 0 errors + 의도된 오류 4 errors 정확 검출 |
| 린트 | ruff check/format 전부 통과, cargo clippy **경고 0건** |
| 성능 | parse 8워커 **4.01× 가속** (구현계획서 Stage 4 목표 ≥1.5× 대비 2.7배 초과 달성) |
| 플랫폼 | macOS arm64 로컬 wheel+sdist 빌드 및 clean venv 설치 검증 완료. Linux / Windows 는 상류 합류 후 CI 활성화 시 확인 |
| 배포 | Phase 1 범위 외. `.github/workflows/` 에 rhwp-python 관련 workflow 파일 0개 (`ci_proposal` 문서로 보관) |
| rhwp 코어 로직 수정 | **0건** (`/src/**/*.rs` 변경 없음). 루트 `Cargo.toml` 은 `[package.include]` 메타데이터만 추가 — 빌드 동작 영향 없는 패키징 범위 제어로 작업지시자 A 예외 승인 |

### 1.2 Stage별 완료 현황

| Stage | 주제 | 보고서 | 주요 성과 |
|---|---|---|---|
| 1 | 구조 + 최소 빌드 + 스모크 | [`_stage1.md`](../working/task_m101_227_stage1.md) | `rhwp-python/` 뼈대 10 파일. H1 (Cargo.toml include TOML 섹션 순서) 즉시 수정 |
| 2 | 파싱 + 텍스트 API | [`_stage2.md`](../working/task_m101_227_stage2.md) | `parse`/`Document`/`extract_text`/`paragraphs`. **PyO3 0.22 → 0.28.3 마이그레이션 수행** (M2 근본 해결) + M1 FileNotFoundError 전환 |
| 3 | SVG / PDF 렌더링 | [`_stage3.md`](../working/task_m101_227_stage3.md) | 5개 렌더링 메서드. PyO3 0.28 `PyBytes::new` (infallible) 적용 |
| 4 | GIL 해제 + 벤치 | [`_stage4.md`](../working/task_m101_227_stage4.md) | `py.detach` 적용. parse 8워커 4.01× |
| 5 | LangChain 통합 | [`_stage5.md`](../working/task_m101_227_stage5.md) | `rhwp[langchain]` extras + `HwpLoader`. lazy_load 실제 generator 로 개선 (작업지시자 피드백 반영) |
| 6 | CI 설계 제안 문서 (workflow 는 Phase 2+ 이관) | [`_stage6.md`](../working/task_m101_227_stage6.md) | `mydocs/tech/ci_proposal_pyo3_bindings.md` 작성 — 8 job 전체 YAML + 적용 시점 안내. Phase 1 에서는 workflow 파일 배포 안 함 |
| 7 | 문서 + 최종 보고서 | [`_stage7.md`](../working/task_m101_227_stage7.md) | README + CHANGELOG + 최종 보고서 |
| 8 | 로컬 wheel + sdist 배포 검증 | [`_stage8.md`](../working/task_m101_227_stage8.md) | wheel 3.0 MB + sdist **원천 해결 60MB → 1.3MB (98% 감소)**. 둘 다 clean venv 설치·import·parse·extras 검증 완료 |

## 2. 가이드 §11 검증 체크리스트 (15 항목)

### 2.1 로컬 검증 완료 (전 14 항목)

| # | 항목 | 검증 근거 |
|---|---|---|
| 1 | rhwp 코어 **로직** 수정 이력 없음 | `/src/**/*.rs` 수정 0건. 루트 `Cargo.toml` 은 `[package.include]` 메타데이터만 추가 — 빌드/런타임 동작 무영향, 작업지시자 A 예외 승인 |
| 2 | `cd rhwp-python && maturin develop --release` 성공 | Stage 1~8 재빌드 전부 성공 |
| 3 | `python -c "import rhwp"` 성공 | 모든 Stage smoke 검증 |
| 4 | pytest 전체 통과 | 77/77 (core 48 + langchain 29) |
| 5 | pyright 0 errors on 정상 케이스 | 유지 |
| 6 | pyright 의도된 오류 전부 검출 | 4 errors (reportArgumentType / reportAssignmentType×2 / reportAttributeAccessIssue) |
| 7 | `maturin build --release` wheel 생성 | Stage 8: `rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl` (3.0 MB) |
| 8 | 클린 venv `pip install <wheel>` + import + parse | Stage 8 로컬 검증 — `/tmp/rhwp-wheel-verify/` 에서 성공 |
| 9 | **sdist `maturin sdist` + clean venv install + parse** | Stage 8 로컬 검증 — **60 MB → 1.3 MB 원천 해결 후** `/tmp/rhwp-sdist-verify/` 에서 Rust 컴파일 + 설치 + parse 성공 |
| 10 | `rhwp[langchain]` extras 설치 + HwpLoader | Stage 8 로컬 검증 — single 1 Doc + paragraph `lazy_load()` 571 Docs (generator) |
| 11 | README 실행 가능한 예제 | Stage 7 완성: Installation / Usage / LangChain / Performance / Limitations / Development |
| 12 | samples end-to-end (parse → text → SVG → PDF) | `aift.hwp` 파싱 → `extract_text()` 27,666자 → SVG/PDF 전부 테스트로 검증 |
| 13 | 각 Stage 보고서 존재 | Stage 1~8 (8건) |
| 14 | 최종 보고서 작성 | 본 문서 |

### 2.2 Phase 1 범위 외 (Phase 2+)

| 항목 | 비고 |
|---|---|
| CI workflow 실제 배포 | Stage 6 의 `ci_proposal_pyo3_bindings.md` 로 설계 제안 보관. 상류 합류 후 메인테이너 직접 관리 영역 (`.github/workflows/` 는 secrets/비용/스타일 관점에서 리포 오너가 관리하는 것이 컨벤션) |
| CI 매트릭스 Linux/Windows wheel 검증 | 로컬은 macOS arm64 만 커버. 상류 CI 활성화 시 자동 확인 |
| 외부 저장소 publish (PyPI·TestPyPI 등) | 이름 선점·브랜드·배포 권한 논의 선행 필요. 상류 메인테이너 합의 후 별도 단계 |

## 3. 주요 결정 사항 및 변화 이력

### 3.1 작업지시자 결정 (수행계획서 §11)

1. 브랜치 `test/pyo3-sandbox` 연속 사용
2. Stage 0 + 1 통합 → 본 계획 Stage 1~6 (후에 LangChain 추가되어 Stage 1~7)
3. **외부 저장소 publish 절대 금지** — 로컬 빌드·검증까지만 (PyPI·TestPyPI 모두 대상 아님). CI workflow 배포도 상류 합류 후 메인테이너 영역
4. LangChain 통합 **C 옵션 — Phase 1 정식 서브모듈 편입** (초기 B 옵션에서 논의 후 변경)
5. 테스트 fixture 는 프로젝트 `samples/` 제공분 활용

### 3.2 중간 방향 전환

| 시점 | 쟁점 | 결정 |
|---|---|---|
| Stage 2 M2 검토 중 | clippy `useless_conversion` 경고가 PyO3 0.24 에서 매크로 내부 수정으로 해결됨을 조사 — 단순 `#![allow]` vs 버전 업그레이드 | **PyO3 0.22 → 0.28.3 마이그레이션**. `rust-version` 선언은 루트 `rhwp` 정책(MSRV unclaimed) 준수로 `Cargo.toml` 에 미명시, README 에 명시 |
| Stage 2 M1 검토 중 | Windows OSError 메시지 플랫폼 차이 — 문자열 매칭 vs 예외 타입 매칭 | `ErrorKind` 분기로 **`FileNotFoundError`/`PermissionError`/`OSError`** 구체 매핑. 테스트는 타입 검증으로 전환 |
| Stage 5 검토 중 | `HwpLoader.lazy_load` 가 `yield from self.load()` eager 구현 (초기 보고에서 "지연 의미 없음" 으로 분류했으나 작업지시자 지적) | **`load() = list(self.lazy_load())` + `lazy_load()` 실제 generator** 로 재구현. 대용량 문서의 paragraph 모드에서 Document 객체 피크 메모리 O(1) |
| Stage 6 code-reviewer 검토 | H-1 (주석 금지 식별자) / H-2 (wheel build PR 미검증) / H-3 (sdist path dep 검증 부재) | 전부 반영 |
| Stage 6~8 통합 재정의 | CI workflow 는 상류 합류 시 메인테이너 합의 영역 | workflow 파일 배포 제거 + `ci_proposal_pyo3_bindings.md` 로 설계 제안 보관. Phase 1 기술 검증은 Stage 8 로컬 wheel+sdist clean venv install 로 대체 |
| Stage 8 sdist 원천 해결 | 초기 sdist 60 MB (path dep vendoring 오염) → PyPI 배포 수준 불가 | 루트 `Cargo.toml` `[package.include]` 추가 + `saved/blank2010.hwp` 포함 + `[tool.maturin] exclude`. 결과 1.3 MB clean install 성공. 작업지시자 A 예외 승인 |

### 3.3 rhwp 특수성 수용

- `DocumentCore` 가 `RefCell<Vec<Option<PageRenderTree>>>` 등 `!Sync` 필드를 갖는 WASM 단일 스레드 설계 → `#[pyclass(unsendable)]` + `#[pymodule(gil_used = true)]` (PyO3 0.27+ free-threaded opt-out) **현업 표준 패턴**(polars, pyca/cryptography 동일) 으로 수용
- rhwp 파서가 전체 문서 일괄 파싱 → `lazy_load` 는 파싱 자체를 지연 못 하지만 Document 객체 생성은 지연 가능 (PyPDFLoader 동일 구조)
- rhwp 코어 stdout 디버그 로그 (`[DEBUG_TAB_POS]`, `LAYOUT_OVERFLOW`) → README 에서 `grep -v` 필터 안내

## 4. 이슈 / 트레이드오프 / 후속 과제

### 4.1 Phase 1 내 비반영 (의도된 보류)

| ID | 내용 | 시점 |
|---|---|---|
| Stage 2 L1~L3 | 성능 미세 최적화 (String 소유권, Vec join, paragraph_count 캐싱) | Phase 2+ 벤치 기반 재평가 |
| Stage 3 L2 | `export_svg` 단일 페이지 경로(`{prefix}.svg`) 미검증 — 현 샘플 5페이지 | 단일 페이지 fixture 확보 시 |
| Stage 3 L3 | `pytest.mark.slow` 기본 실행 포함 — CI 에서는 "not slow" / "slow" 분리 해결 (Stage 6) |
| Stage 5 N2 | `HwpLoader` 지연 파싱 | rhwp 코어 `parse_stream()` API 필요 |
| Stage 6 M3/L3 | 문서성 개선 (주석/pyright include) | Phase 2 |

### 4.2 Phase 1 종료 확인

로컬 기준 종료 조건 전 항목 충족. 외부 의존 없는 Phase 1 단독 완료:

1. wheel 빌드 + clean venv 설치 + import + parse → **Stage 8 완료**
2. sdist 빌드 (1.3 MB, 원천 해결) + clean venv 설치 + import + parse → **Stage 8 완료**
3. `rhwp[langchain]` extras + HwpLoader 로드 → **Stage 8 완료**
4. pytest 77/77 + pyright 0/4 + ruff + clippy 전 항목 → **Stage 1~5 누적 확인**

Phase 1 기술 완성 선언 가능. 상류 PR 또는 별도 리포 분리 결정 시 Phase 2 진입.

### 4.3 Phase 2+ 로드맵

| 영역 | 과제 |
|---|---|
| **배포** | 상류(`edwardkim/rhwp`) PR 또는 별도 리포 분리 결정 → CI workflow 활성화 (`mydocs/tech/ci_proposal_pyo3_bindings.md` 참조) → 패키지 이름 확정 → PyPI Trusted Publisher 등록 → 배포 |
| API | 폰트 임베딩, 디버그 오버레이, 페이지 메타(여백/크기), 표/이미지/수식 구조화 접근 |
| 파서 | HWP/HWPX 역직렬화(저장) 바인딩 |
| 성능 | PGO 빌드, 대용량 문서용 `paragraph_count` 캐싱, `extract_text` `String::with_capacity` 최적화 |
| 멀티스레드 | 바인딩 측 `Mutex<DocumentCore>` 래핑으로 `#[pyclass(frozen)]` 검토 (DocumentCore: Send 검증 필요) |
| 로더 확장 | LlamaIndex / Unstructured 통합, `HwpLoader` 지연 파싱 (rhwp `parse_stream()` 의존) |
| 툴체인 | 자동 스텁 생성 `pyo3-stub-gen`, rhwp 코어 stdout 로그 `tracing` 기반 레벨 제어 |

## 5. 수치 요약

### 5.1 벤치 (Apple M2 8 코어, 릴리즈 빌드)

| 작업 | 단일 | 4 워커 | 8 워커 | 가속 (8W) |
|---|---|---|---|---|
| Parse (9 파일) | 268 ms | 97 ms | 67 ms | **4.01×** |
| PDF (3 문서) | 26.4 s | — | — | 2워커 1.11× |

sandbox 대비 Parse 8워커 2.78× → 4.01× (PyO3 0.28 + Rust 1.92 개선 기여 추정).

### 5.2 비교 (sandbox)

| 항목 | sandbox (pyhwp vs rhwp_sandbox) | 본 Phase 1 유지 여부 |
|---|---|---|
| HWP5 text 추출 속도 | 5,980 ms (pyhwp) vs 96 ms (rhwp_sandbox) — **62× 빠름** | 유지 (parse 경로 동일) |
| HWPX 지원 | pyhwp 미지원 vs rhwp_sandbox 지원 | 유지 |
| 설치 | pyhwp 설치 자체 깨짐 (`six` 미선언) | `rhwp` 기본 설치 의존성 0 + extras `langchain-core` 1개 |

### 5.3 검증 통계

- Rust: 4 소스 (`lib.rs`, `version.rs`, `document.rs`, `errors.rs`)
- Python: `__init__.py` + `__init__.pyi` + `py.typed` + `integrations/{__init__.py, langchain.py, langchain.pyi}`
- 테스트: 9 파일 (smoke, parse, text_extraction, errors, svg_rendering, pdf_rendering, langchain_loader, conftest, type_check_samples) + type_check_errors (pyright 전용)
- 벤치: `benches/bench_gil.py`
- CI: 8 job 단일 workflow
- 문서: README, CHANGELOG, LICENSE + 기술 가이드 (kept current) + 계획서 2 + Stage 보고서 7 + 본 보고서

## 6. 관련 문서

- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 기술 가이드: [`pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md)
- sandbox 선행 검증: [`pyo3-sandbox/docs/`](../../pyo3-sandbox/docs/) 5개 (benchmark, test_results, pyhwp_comparison, langchain_loader, gil_release)
- Stage 보고서 7개: [`mydocs/working/task_m101_227_stage{1..6}.md`](../working/)
- 계획서: [수행](../plans/task_m101_227.md), [구현](../plans/task_m101_227_impl.md)
- 외부 참조:
  - [PyO3 0.28 공식 가이드](https://pyo3.rs/v0.28.3/)
  - [maturin](https://www.maturin.rs/)
  - [PEP 561 (py.typed)](https://peps.python.org/pep-0561/)
  - [PEP 735 (dependency-groups)](https://peps.python.org/pep-0735/)
  - [pydantic-core 구조 참조](https://github.com/pydantic/pydantic-core)

## 7. 서명

Phase 1 구현 완료. CI 3 플랫폼 실행·녹색 확인 단계만 남은 상태로 **작업지시자 승인 요청**. 외부 저장소 publish 는 Phase 1 범위 외 (Phase 2+ 별도 workflow 로 진행).
