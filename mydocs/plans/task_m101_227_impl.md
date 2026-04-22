---
타스크: #227 PyO3 Python 바인딩 + PyPI 배포 — Phase 1
브랜치: test/pyo3-sandbox (작업지시자 결정, 수행계획서 §11-1)
작성일: 2026-04-22
선행: mydocs/plans/task_m101_227.md (수행계획서, 승인됨)
선행 기술 가이드: mydocs/tech/pyo3_binding_implementation_guide.md
---

# 구현계획서: rhwp PyO3 Python 바인딩 Phase 1

## 0. 작업지시자 결정 사항 (수행계획서 §11)

| 항목 | 결정 |
|---|---|
| 브랜치 | `test/pyo3-sandbox` 연속 진행 |
| Stage 수 | 7단계 (Stage 1~7) |
| PyPI 정식 업로드 | **절대 금지**. TestPyPI까지만 |
| LangChain | Phase 1 정식 서브모듈 편입 (`rhwp.integrations.langchain.HwpLoader`) |
| 테스트 fixture | 작업지시자 별도 제공 또는 `samples/` 제공분 사용 |

## 1. 불변 제약 (모든 Stage 공통)

1. `/src/**/*.rs`, 루트 `/Cargo.toml`, 루트 `/pyproject.toml` **절대 수정 금지** — rhwp 코어 무수정 원칙 (가이드 0.1)
2. `pyo3-sandbox/` 파일 **직접 복사 금지** — 참조만, 코드는 가이드 5~6절 템플릿 기반으로 새로 작성
3. 모든 신규 파일은 `rhwp-python/` 내부에만 배치
4. 각 Stage 종료 후 ✋ 승인 대기. 작업지시자 "진행"/"다음"/"ok"/"proceed" 응답 전까지 다음 Stage 착수 금지
5. **PyPI 정식 업로드 절대 금지**. TestPyPI 외 실제 `pypi.org` 업로드 절대 금지
6. PostToolUse 린트 훅(`ruff format`, `ruff check --fix`, `pyright`)이 자동 실행됨. 에디터 편집 후 로그만 확인
7. `uv`로 venv 관리. `pip install` 금지 (글로벌·로컬 무관)

## 2. 환경 사전 요건 (Stage 1 시작 전 작업지시자 확인)

| 요건 | 확인 방법 |
|---|---|
| Rust 1.75+ | `cargo --version` |
| Python 3.10+ (3.9는 CI에서만) | `python --version` |
| `uv` 설치됨 | `uv --version` |
| `maturin` 1.7+ | `uv tool install maturin` 또는 dependency-group 내 |
| 루트 `Cargo.toml`에 `[workspace]` 섹션 유무 | 있으면 Stage 1 시작 전 작업지시자와 협의 (수행계획서 §6 위험 1) |
| 테스트 fixture 파일 | Stage 2 시작 전 작업지시자에게 목록 확인 |

## 3. 공통 네이밍 규약 (가이드 2.4)

| 항목 | 값 |
|---|---|
| PyPI 패키지명 | `rhwp` |
| Python import | `rhwp` |
| 내부 네이티브 모듈 | `rhwp._rhwp` |
| Cargo crate 이름 | `rhwp-python` |
| cdylib 출력 | `_rhwp` (= `#[pymodule]` 함수명) |
| 서브모듈 (Stage 5) | `rhwp.integrations.langchain` |

## 4. 최종 디렉토리 구조 (Phase 1 완료 시점)

```
rhwp-python/
├── Cargo.toml                           # S1
├── pyproject.toml                       # S1 → S5 extras 추가
├── README.md                            # S1 → S7 완성
├── LICENSE                              # S1 (MIT)
├── CHANGELOG.md                         # S7
├── src/
│   ├── lib.rs                           # S1 → S2,S3 확장
│   ├── version.rs                       # S1
│   ├── document.rs                      # S2 → S3,S4 확장
│   └── errors.rs                        # S2
├── python/rhwp/
│   ├── __init__.py                      # S1 → 각 Stage에서 재노출 추가
│   ├── __init__.pyi                     # S1 → 각 Stage에서 타입 추가
│   ├── py.typed                         # S1 (빈 파일)
│   └── integrations/                    # S5
│       ├── __init__.py
│       ├── langchain.py
│       └── langchain.pyi
├── tests/
│   ├── conftest.py                      # S2
│   ├── test_smoke.py                    # S1
│   ├── test_parse.py                    # S2
│   ├── test_text_extraction.py          # S2
│   ├── test_errors.py                   # S2
│   ├── test_svg_rendering.py            # S3
│   ├── test_pdf_rendering.py            # S3 (@pytest.mark.slow)
│   ├── test_langchain_loader.py         # S5 (@pytest.mark.langchain)
│   ├── test_types.py                    # S2 (pyright 의도된 오류)
│   └── samples/                         # S2 (작업지시자 제공 fixture)
├── benches/
│   └── bench_gil.py                     # S4
└── .github/workflows/
    └── release.yml                      # S6
```

## 5. Stage 1 — 프로젝트 구조 + 최소 빌드 + 스모크

### 5.1 목적

프로젝트 뼈대를 maturin/PyO3 현업 패턴으로 수립. `rhwp.version()`과 `rhwp.rhwp_core_version()` 두 함수만 동작. Python 타입 스텁/린트/테스트 인프라를 한꺼번에 완비하여 이후 Stage에서 API만 덧붙이면 되도록 기반을 마련.

### 5.2 생성 파일

| 경로 | 역할 | 참조 |
|---|---|---|
| `rhwp-python/Cargo.toml` | crate manifest, `[lib] crate-type=["cdylib","rlib"]`, `abi3-py39`, release profile (lto=fat, codegen-units=1, strip=true) | 가이드 §3 |
| `rhwp-python/pyproject.toml` | maturin build-system, `python-source = "python"`, `module-name = "rhwp._rhwp"`, dynamic version, classifiers, `[dependency-groups]` (dev/testing/linting), pyright/pytest/ruff 설정 | 가이드 §4 |
| `rhwp-python/src/lib.rs` | `#[pymodule] fn _rhwp`: `version`, `rhwp_core_version` 등록 | 가이드 §5.1 |
| `rhwp-python/src/version.rs` | `version()` → `CARGO_PKG_VERSION`, `rhwp_core_version()` → `rhwp::version()` | 가이드 §5.4 |
| `rhwp-python/python/rhwp/__init__.py` | `from ._rhwp import version, rhwp_core_version`, `__all__` | 가이드 §6.1 |
| `rhwp-python/python/rhwp/__init__.pyi` | `version` / `rhwp_core_version` 스텁 + docstring | 가이드 §6.2 |
| `rhwp-python/python/rhwp/py.typed` | 빈 파일 (PEP 561) | — |
| `rhwp-python/tests/test_smoke.py` | `rhwp.version()` SemVer 정규식 검증, `rhwp_core_version()` 반환값 존재 확인 | sandbox `test_sandbox.py::TestVersions` |
| `rhwp-python/README.md` | 한 줄 요약 + 설치법만. 사용자용 완성은 Stage 7 | — |
| `rhwp-python/LICENSE` | MIT (루트 `LICENSE` 내용과 동일. 복사 아닌 새 파일 작성) | — |

### 5.3 핵심 명령 (작업지시자 실행)

```bash
# 가상환경 준비 (작업지시자가 이미 갖고 있으면 생략)
cd rhwp-python
uv venv .venv
source .venv/bin/activate
uv pip install maturin pytest pyright ruff

# 빌드 + 설치
maturin develop

# 검증
python -c "import rhwp; print(rhwp.version(), rhwp.rhwp_core_version())"
# 기대: 0.1.0 0.7.3 (또는 현재 rhwp 코어 버전)

pytest tests/test_smoke.py -v
pyright python/ tests/
```

### 5.4 완료 기준

- [ ] `maturin develop` 성공 (루트 `[workspace]` 충돌 없음 확인)
- [ ] `import rhwp` 성공
- [ ] `rhwp.version()` → `"0.1.0"`
- [ ] `rhwp.rhwp_core_version()` → rhwp 코어 버전 문자열
- [ ] `pytest tests/test_smoke.py` 전부 그린
- [ ] `pyright python/ tests/` 0 errors
- [ ] ruff format/check 0 경고
- [ ] `code-reviewer` 서브에이전트 독립 리뷰 (diff + 가이드 §3~§4 준수 확인)

### 5.5 위험 대응

- **루트 `Cargo.toml`이 `[workspace]` 선언 존재** → 본 crate가 자동 편입되어 `publish = false`가 안 먹힐 수 있음. `rhwp-python/Cargo.toml`에 `[workspace]` 빈 섹션 선언으로 자기 자신을 독립 workspace root로 만들어 해결 (sandbox가 이 패턴을 썼을 가능성 높음 — 빌드 실패 시 `pyo3-sandbox/Cargo.toml` 구조 대조)
- **wasm-bindgen top-level import** → 가이드 §12.1. 네이티브 타겟에서는 영향 없음. 추가 작업 불필요

## 6. Stage 2 — 파싱 + 텍스트 API

### 6.1 목적

`parse(path) → Document`, `Document.__init__`, getters(`section_count`, `paragraph_count`, `page_count`), `extract_text`, `paragraphs`, `__repr__` 동작.

### 6.2 변경 파일

| 경로 | 변경 | 참조 |
|---|---|---|
| `src/lib.rs` | `mod document; mod errors;` 추가, `parse` 함수 + `PyDocument` 클래스 등록 | 가이드 §5.1 |
| `src/document.rs` | `#[pyclass(name="Document", module="rhwp")] PyDocument`, `#[new]`, getters, `extract_text`, `paragraphs`, `__repr__`. `parse()` 자유 함수 | 가이드 §5.2 (단 SVG/PDF 메서드는 Stage 3까지 제외) |
| `src/errors.rs` | `enum ParseError { Io, Parse }`, `parse_error_to_py` | 가이드 §5.3 |
| `python/rhwp/__init__.py` | `Document`, `parse` 재노출 | — |
| `python/rhwp/__init__.pyi` | `Document` 클래스 스텁 (SVG/PDF 메서드 제외), `parse` 함수 | 가이드 §6.2 (부분) |
| `tests/conftest.py` | `samples_dir` fixture, 각 샘플 파일 fixture | sandbox `conftest.py` 참조 |
| `tests/test_parse.py` | HWP5/HWPX 파싱, `parse()` vs `Document()` 동일성 | sandbox `TestParsing`, `TestDocument` |
| `tests/test_text_extraction.py` | `extract_text` 내용/길이, `paragraphs` 길이 == `paragraph_count` | sandbox `TestDocument` |
| `tests/test_errors.py` | 파일 없음 → `OSError`, 쓰레기 바이트 → `ValueError`, 빈 파일 → `ValueError` | sandbox `TestErrors` |
| `tests/test_types.py` | pyright 정상 샘플 (0 errors) + 의도된 오류 샘플 (4 errors 검출 확인) | sandbox `type_check_samples.py`/`type_check_errors.py` |

### 6.3 Stage 2 전 작업지시자 확인 사항

- `rhwp-python/tests/samples/`에 둘 HWP/HWPX fixture 파일 (소용량 위주)
  - 후보: 프로젝트 `samples/` 중 작은 파일 또는 작업지시자 별도 제공
  - 최소 필요: HWP5 1개 + HWPX 1개

### 6.4 핵심 구현 포인트

- `load_document(path: String)` — `std::fs::read` + `DocumentCore::from_bytes` (가이드 §5.2 그대로)
- `#[new]` 생성자는 **`py.detach` 없이** Stage 2에서 동기 구현 (Stage 4에서 GIL 해제 리팩터)
- 에러 매핑: `std::io::Error` → `PyIOError`, 파싱 에러 → `PyValueError("parse failed: ...")`

### 6.5 완료 기준

- [ ] `rhwp.parse("sample.hwp")` → `Document` 반환
- [ ] `doc.section_count`, `paragraph_count`, `page_count` 정상값
- [ ] `doc.extract_text()` 한글 포함 문자열
- [ ] `doc.paragraphs()` 길이 == `paragraph_count`
- [ ] 파일 없음 → `OSError`
- [ ] 쓰레기 파일 → `ValueError(match="parse failed")`
- [ ] pytest `tests/test_parse.py tests/test_text_extraction.py tests/test_errors.py tests/test_types.py` 전부 그린
- [ ] pyright 0 errors (정상), 의도된 오류 4건 전부 검출
- [ ] `code-reviewer` 독립 리뷰

## 7. Stage 3 — SVG / PDF 렌더링

### 7.1 변경 파일

| 경로 | 변경 | 참조 |
|---|---|---|
| `src/document.rs` | `render_svg(page)`, `render_all_svg()`, `export_svg(dir, prefix=None)`, `render_pdf() -> PyBytes`, `export_pdf(path) -> usize` 추가. `render_all_svg_internal` 헬퍼 추가 | 가이드 §5.2 |
| `src/lib.rs` | 추가 변경 없음 (`PyDocument` 메서드 추가) | — |
| `python/rhwp/__init__.pyi` | 렌더링 메서드 5개 스텁 추가 | 가이드 §6.2 (나머지) |
| `tests/test_svg_rendering.py` | 단일/전체 페이지, export_svg 파일 생성, 범위 초과 → ValueError | sandbox `TestSvgRendering` |
| `tests/test_pdf_rendering.py` | `@pytest.mark.slow`, `render_pdf` → bytes + `%PDF-` 시그니처, `export_pdf` 파일 크기/헤더 | sandbox `TestPdfRendering` |

### 7.2 핵심 구현 포인트

- `render_pdf` 반환 타입: `PyResult<Bound<'py, PyBytes>>` — **반드시 `PyBytes::new(py, &bytes)`** (가이드 §12.4). `Vec<u8>` 직접 반환 금지 (list[int] 노출)
- `export_svg` 파일명 규칙: 1페이지 → `{prefix}.svg`, 다중 → `{prefix}_{NNN}.svg` (001부터)
- `export_svg` 기본 prefix `"page"`
- Stage 3에서는 GIL 해제 미적용 (Stage 4 담당)

### 7.3 완료 기준

- [ ] `render_svg(0)` → `"<svg ... </svg>"` 문자열
- [ ] 범위 초과 페이지 → `ValueError`
- [ ] `render_all_svg()` 길이 == `page_count`
- [ ] `export_svg("/tmp", "x")` → `.svg` 파일 생성, 경로 리스트 반환
- [ ] `render_pdf()` → `bytes` 타입, `b"%PDF-"` 프리픽스
- [ ] `export_pdf("out.pdf")` → 파일 생성, 헤더 `%PDF-`, 반환값 == 파일 크기
- [ ] pytest `-m "slow or not slow"` 전부 그린
- [ ] pyright 0 errors
- [ ] `code-reviewer` 독립 리뷰

## 8. Stage 4 — GIL 해제 + 성능 벤치

### 8.1 변경 파일

| 경로 | 변경 | 참조 |
|---|---|---|
| `src/document.rs` | `PyDocument::new` 에 `py.detach(move \|\| load_document(path))` 적용. `render_pdf` / `export_pdf`의 PDF 변환 단계에 `py.detach` 적용 | 가이드 §5.2, §12.3 |
| `src/errors.rs` | `ParseError`가 `Send` 만족하도록 확인 (문자열 `String` + `io::Error` 는 기본 `Send`) | — |
| `benches/bench_gil.py` | `ThreadPoolExecutor(max_workers={1,2,4,8})` 로 다수 파일 parse 병렬 처리 시간 측정. 기존 sandbox `bench_gil.py` 로직 재작성 | sandbox `bench_gil.py` |
| `mydocs/working/task_m101_227_stage4.md` | 측정 결과 표 + 분석 | sandbox `docs/gil_release.md` 형식 |

### 8.2 핵심 구현 포인트

- `parse()` 는 클로저 내부에서 새 `DocumentCore` 생성만 하므로 `&self.inner` 캡처 없음 → `detach` OK (가이드 §12.3)
- `render_pdf()`의 SVG 렌더링 단계는 `&self.inner`(RefCell 내부) 접근이라 GIL 유지. **PDF 변환(`svgs_to_pdf(&svgs)`)만** GIL 해제 (가이드 §12.3 sandbox 검증분 그대로)
- 다른 메서드(`extract_text`, `render_svg` 등)는 GIL 유지 (Phase 1 범위에서는 적용 불가 — 가이드 §12.3)
- **PyO3 버전**: Stage 2 내에서 PyO3 0.22 → **0.28.3** 마이그레이션 완료 (Cargo.toml, lib.rs, document.rs 반영). Stage 4 는 처음부터 `py.detach(move || ...)` 로 작성 (가이드 §5.2 업데이트분 참조). sandbox 는 0.22 를 유지하므로 참조 시 이름 번역 필요

### 8.3 완료 기준

- [ ] Stage 3 완료 기준 전부 유지 (회귀 없음)
- [ ] pytest 전부 그린 (회귀 검증)
- [ ] `python benches/bench_gil.py` 실행 성공
- [ ] 1 vs 4 워커 parse 가속 **≥ 1.5x** (sandbox는 1.65x, 8워커 2.78x 달성)
- [ ] `code-reviewer` 독립 리뷰 — 특히 `Send` 경계, RefCell 캡처 없음 확인

## 9. Stage 5 — LangChain 통합 (`rhwp[langchain]`)

### 9.1 목적

`pip install rhwp[langchain]` → `from rhwp.integrations.langchain import HwpLoader` 로 LangChain RAG 파이프라인 표준 컴포넌트 제공. sandbox의 `langchain_loader.py`를 정식 패키지 서브모듈로 편입.

### 9.2 변경 파일

| 경로 | 변경 | 참조 |
|---|---|---|
| `pyproject.toml` | `[project.optional-dependencies] langchain = ["langchain-core>=0.2"]` 추가. `[dependency-groups] testing` 에 `langchain-core`, `langchain-text-splitters` 추가 (테스트 시 사용) | 가이드 §4 |
| `python/rhwp/integrations/__init__.py` | 빈 파일 또는 docstring만 | — |
| `python/rhwp/integrations/langchain.py` | `HwpLoader(BaseLoader)` — `mode: Literal["single", "paragraph"]`, `load() -> list[Document]`, `lazy_load() -> Iterator[Document]`. `langchain_core` import는 top-level, 미설치 시 `ModuleNotFoundError` 발생 (extras 설치 안내 메시지 포함) | sandbox `langchain_loader.py` 로직 기반 **새로 작성** |
| `python/rhwp/integrations/langchain.pyi` | `HwpLoader` 타입 스텁 | — |
| `tests/test_langchain_loader.py` | `@pytest.mark.langchain` 마커. sandbox 29건 케이스 이식: `TestConstruction`(5), `TestSingleMode`(6), `TestParagraphMode`(7), `TestHwpxFormat`(2), `TestLazyLoad`(3), `TestErrors`(2), `TestTextSplitterIntegration`(4) | sandbox `test_langchain_loader.py` |
| `pyproject.toml` (pytest) | `markers = ["slow: ...", "langchain: LangChain 통합 테스트"]` + `langchain-core` 미설치 환경에서 자동 skip | pytest conftest `collect_ignore_glob` 패턴 |
| `tests/conftest.py` | `langchain-core` 미설치 시 `test_langchain_loader.py` 자동 스킵 (`pytest.importorskip`) | — |
| `README.md` | LangChain 사용 예제 섹션 추가 (Stage 7에서 전체 다듬기, 여기서는 초안) | — |

### 9.3 핵심 구현 포인트

- `HwpLoader.__init__(path, *, mode="single")` — 키워드 전용 `mode` 인자 (가독성)
- 메타데이터 6종: `source`, `section_count`, `paragraph_count`, `page_count`, `rhwp_version`(`rhwp.rhwp_core_version()` 호출), `paragraph_index`(paragraph 모드만)
- paragraph 모드는 **`para.strip()` 빈 문단 제외** (sandbox 동일 규약)
- `lazy_load()`는 `yield from self.load()` 단순 구현 (메모리 효율이 필요하면 Phase 2+에서 generator 기반으로)
- `langchain-core` top-level import. 없으면 `ModuleNotFoundError: install with pip install rhwp[langchain]` 명확한 메시지
- pytest 마커 `@pytest.mark.langchain` + `importorskip` 조합으로 extras 미설치 환경에서 자동 스킵

### 9.4 완료 기준

- [ ] `pip install rhwp[langchain]` 성공 (또는 `uv pip install -e ".[langchain]"`)
- [ ] `from rhwp.integrations.langchain import HwpLoader` 성공
- [ ] `HwpLoader(path).load()` → `list[Document]` 길이 1 (single 모드)
- [ ] `HwpLoader(path, mode="paragraph").load()` → `paragraph_count` 근사값 길이 (빈 문단 제외)
- [ ] 메타데이터 6종 전부 존재
- [ ] `RecursiveCharacterTextSplitter`로 청크 분할 시 메타데이터 전파 확인
- [ ] pytest `-m langchain` 29건 그린 (extras 설치된 환경)
- [ ] pytest (extras 미설치) 환경에서 langchain 테스트 자동 스킵 확인
- [ ] pyright 0 errors
- [ ] `code-reviewer` 독립 리뷰

## 10. Stage 6 — CI/CD + TestPyPI

### 10.1 변경 파일

| 경로 | 변경 | 참조 |
|---|---|---|
| `.github/workflows/rhwp-python-release.yml` | `on.push.tags: "python-v*"`, `on.pull_request.paths: ["rhwp-python/**", ".github/workflows/rhwp-python-release.yml"]`. Jobs: `test` (OS × Python 매트릭스), `build-linux` (x86_64, aarch64, manylinux auto), `build-macos` (x86_64, aarch64), `build-windows`, `sdist`, `release` (tag only, TestPyPI only). `working-directory: rhwp-python` 일관 적용. **`release` job의 publish target은 TestPyPI로 고정** | 가이드 §8.1 |
| `.github/workflows/rhwp-python-release.yml` `release` job | `environment: testpypi` + `maturin-action upload` 의 `--repository-url https://test.pypi.org/legacy/` 명시 | — |
| `rhwp-python/tests/samples/` | CI에서 실제 HWP/HWPX 파싱 테스트 가능하도록 소용량 fixture 포함 (Stage 2에서 준비된 것 그대로) | — |
| `mydocs/working/task_m101_227_stage6.md` | CI 실행 로그 요약, TestPyPI 업로드 성공 스크린샷/링크, 클린 환경 설치 검증 기록 | — |

### 10.2 TestPyPI 설정 (작업지시자 수동 작업)

| 단계 | 담당 |
|---|---|
| TestPyPI 계정 준비 (test.pypi.org) | 작업지시자 |
| TestPyPI Trusted Publisher 등록 (리포 `DanMeon/rhwp-python`, workflow `release.yml`, environment `testpypi`) | 작업지시자 |
| 첫 tag `python-v0.1.0-rc0` 생성 | 작업지시자 |

**주의 — 절대 금지 사항**:
- `pypi.org` (실제 PyPI) 에 어떠한 형태로도 업로드 금지 (원칙 1-5)
- API 토큰 방식 지양 — OIDC만 사용
- `release` job에 `pypi` environment 선언 금지

### 10.3 완료 기준

- [ ] GitHub Actions 매트릭스: Linux/macOS/Windows × Python 3.9/3.12 녹색
- [ ] Linux 휠: x86_64 + aarch64 둘 다 manylinux 태그로 생성
- [ ] macOS 휠: x86_64 + aarch64 (universal 아님) 둘 다 생성
- [ ] Windows 휠: 1개 생성
- [ ] sdist 생성
- [ ] TestPyPI에 `rhwp-0.1.0-cp39-abi3-*.whl` + `rhwp-0.1.0.tar.gz` 업로드 완료
- [ ] 클린 venv:
  - [ ] `pip install -i https://test.pypi.org/simple/ rhwp` 성공
  - [ ] `python -c "import rhwp; print(rhwp.parse('sample.hwp').extract_text()[:100])"` 성공
  - [ ] `pip install -i https://test.pypi.org/simple/ "rhwp[langchain]"` 성공
  - [ ] `from rhwp.integrations.langchain import HwpLoader; HwpLoader('sample.hwp').load()` 성공
- [ ] 정식 PyPI 업로드 이력 0건 (원칙 1-5 준수 재확인)
- [ ] `code-reviewer` 리뷰 (workflow 파일)

## 11. Stage 7 — 문서 + 최종 보고서

### 11.1 변경 파일

| 경로 | 변경 |
|---|---|
| `rhwp-python/README.md` | 설치, 기본 사용 (parse/Document), SVG/PDF, LangChain 통합, 제한사항, 라이선스 |
| `rhwp-python/CHANGELOG.md` | `## [0.1.0] - YYYY-MM-DD` + Added/Known Limitations. Keep a Changelog 포맷 |
| `mydocs/report/task_m101_227_report.md` | Phase 1 전체 최종 보고서. 가이드 §11 체크리스트 15항목 전부 체크 + 근거 링크. 각 Stage 보고서 링크. 후속 과제(Phase 2+) |
| `mydocs/orders/YYYYMMDD.md` | 해당 날짜 오늘할일에 본 타스크 `#227 완료` 기입 |

### 11.2 완료 기준 (Phase 1 최종 = 가이드 §11 전항)

가이드 §11 체크리스트 15항목 전부 체크:

- [ ] rhwp 코어(`/src/`, 루트 `Cargo.toml`, 루트 `pyproject.toml`) 수정 이력 없음 (`git log --name-only` 확인)
- [ ] `cd rhwp-python && maturin develop --release` 성공
- [ ] `python -c "import rhwp"` 성공
- [ ] pytest 전체 통과 (core + langchain extras 미설치/설치 양쪽)
- [ ] pyright 0 errors on 정상 케이스
- [ ] pyright 의도된 오류 케이스 전부 검출
- [ ] `maturin build --release` 성공, wheel 생성
- [ ] 새 venv에서 `pip install <wheel>` + import + parse 성공
- [ ] CI: Linux/macOS/Windows 3개 플랫폼 녹색
- [ ] TestPyPI에 업로드 + 클린 환경 설치 성공
- [ ] README.md 사용자 기준 실행 가능한 예제 포함
- [ ] samples의 HWP 파일 파싱 → 텍스트 추출 → SVG 렌더 → PDF 내보내기 전체 동작
- [ ] 각 Stage 완료 보고서 (`mydocs/working/`) 존재 (stage1~7)
- [ ] 최종 보고서 (`mydocs/report/`) 작성 완료
- [ ] PyPI 정식 업로드 이력 0건 확인

## 12. 각 Stage 공통 완료 절차

1. 구현 + 로컬 검증 통과 확인
2. `code-reviewer` 또는 `test-automator` 서브에이전트로 독립 검증 (메인 컨텍스트 분리)
3. `mydocs/working/task_m101_227_stage{N}.md` 단계 보고서 작성
   - 요약, 변경 파일 목록, 검증 결과 (명령어 출력 일부), 이슈/트레이드오프
4. 작업지시자에게 ✋ 보고 (형식: `✅ [단계명] 완료 / 요약 3~5줄 / 다음 단계 / 진행 확인 요청`)
5. 승인 응답 대기 ("진행"/"다음"/"ok"/"proceed")
6. 다음 Stage 착수

## 13. 위험 및 롤백

| 위험 | 감지 시점 | 대응 |
|---|---|---|
| 루트 Cargo.toml workspace 충돌 | Stage 1 `maturin develop` 실패 | `rhwp-python/Cargo.toml`에 빈 `[workspace]` 선언으로 서브 workspace 독립화 |
| `RefCell !Sync` 컴파일 에러 | Stage 4 GIL 해제 시 | 가이드 §12.3 — `parse`는 새 생성, `render_pdf`는 소유권 있는 `Vec<String>` 전달로 회피 |
| `render_pdf` `list[int]` 노출 | Stage 3 테스트 | `PyBytes::new` 명시, 테스트 `isinstance(bytes)` |
| abi3-py39 휠 3.9에서 거부 | Stage 6 CI | CI 매트릭스 3.9 포함, `abi3-py39` feature 고정 |
| TestPyPI OIDC 권한 오류 | Stage 6 release job | Trusted Publisher 등록 상태 점검. environment 이름 정확히 `testpypi` |
| 실수로 PyPI 정식 업로드 트리거 | Stage 6 | `release.yml`에 `pypi` environment 절대 선언하지 않기. tag 트리거도 TestPyPI 전용 `python-v*-rc*` 패턴 검토 |
| CI LangChain 테스트가 extras 미설치 환경에서 실패 | Stage 6 | Stage 5에서 `importorskip` 확인. CI의 test job은 `langchain-core` 포함 조건 + 미포함 조건 양쪽 매트릭스 |

## 14. 서브에이전트 활용 지점

| 시점 | 에이전트 | 용도 |
|---|---|---|
| Stage 1 시작 전 | `Explore` (quick) | 루트 `Cargo.toml`의 `[workspace]` 선언 여부 확인 |
| 각 Stage 완료 시 | `code-reviewer` | 변경 diff 독립 리뷰 (회귀, 규약 준수, 가이드 절 대조) |
| PyO3 컴파일 에러 디버깅 | `debugger` | `RefCell !Sync`, `Send` 경계, lifetime 에러 |
| Stage 6 CI 설정 검증 | `Explore` (medium) | `pydantic-core` 등 참조 리포의 `release.yml` 패턴 대조 |
| Stage 7 최종 보고서 작성 전 | `test-automator` | 가이드 §11 체크리스트 15항목 독립 검증 |

## 15. 참고 자료

- 수행계획서: `mydocs/plans/task_m101_227.md`
- 기술 가이드: `mydocs/tech/pyo3_binding_implementation_guide.md`
- sandbox 검증 결과: `pyo3-sandbox/docs/` (5개)
- sandbox 참조 코드: `pyo3-sandbox/{src/lib.rs,pyproject.toml,Cargo.toml,python/rhwp_sandbox/__init__.pyi,langchain_loader.py,tests/}`
- PyO3 공식: https://pyo3.rs/
- maturin: https://www.maturin.rs/
- PEP 561 (py.typed): https://peps.python.org/pep-0561/
- PEP 735 (dependency-groups): https://peps.python.org/pep-0735/
- PyPI Trusted Publishing: https://docs.pypi.org/trusted-publishers/
