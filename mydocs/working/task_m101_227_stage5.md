# Stage 5 완료 보고서: LangChain 통합 (`rhwp[langchain]`)

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [구현계획서 §9](../plans/task_m101_227_impl.md), [Stage 4 보고서](task_m101_227_stage4.md)

## 1. 개요

`rhwp.integrations.langchain.HwpLoader` 제공 — `BaseLoader` 구현으로 HWP/HWPX 파일을 LangChain `Document` 리스트로 로딩. `pip install rhwp[langchain]` 선택적 extras. 기본 `pip install rhwp`는 `langchain-core` 미의존. sandbox의 `langchain_loader.py` 로직과 29건 pytest 이식.

## 2. 변경 파일

### 2.1 신규 (4개)

| 경로 | 내용 |
|---|---|
| `python/rhwp/integrations/__init__.py` | 모듈 docstring (통합 소개 + extras 설치 안내). import 0건 (CLAUDE.md 규칙 준수) |
| `python/rhwp/integrations/langchain.py` | `HwpLoader(BaseLoader)` — `__init__(path, *, mode)`, `load`, `lazy_load`. `Literal["single", "paragraph"]` + 6종 메타데이터 |
| `python/rhwp/integrations/langchain.pyi` | `HwpLoader` 타입 스텁 |
| `tests/test_langchain_loader.py` | 29 테스트 + `@pytest.mark.langchain` + `pytest.importorskip` (extras 미설치 자동 skip) |

### 2.2 수정 (2개)

| 경로 | 변경 |
|---|---|
| `pyproject.toml` | `[project.optional-dependencies] langchain = ["langchain-core>=0.2"]` 신규. `[dependency-groups] testing` 에 `langchain-core`, `langchain-text-splitters` 추가. `markers` 에 `langchain: ...` 추가. `tool.maturin.include` 의 `.pyi` glob 을 `python/rhwp/*.pyi` → `python/rhwp/**/*.pyi` 재귀 매칭으로 확장 (서브모듈 스텁 커버) |
| `README.md` | `Usage` 섹션 확장 (parse/text/SVG/PDF 예제) + `LangChain integration` 섹션 신규 |

## 3. 핵심 구현 포인트

### 3.1 선택적 의존성 설계

- **기본 설치** (`pip install rhwp`): langchain-core **미의존** — 바인딩 코어만
- **extras 설치** (`pip install rhwp[langchain]`): `langchain-core>=0.2` 자동 설치
- **테스트 환경** (`uv sync --group testing`): `langchain-core` + `langchain-text-splitters` 설치 (테스트 검증용, 런타임 의존 아님)
- **`@pytest.mark.langchain`** + `pytest.importorskip("langchain_core")`: extras 미설치 환경에서 해당 테스트 파일 자동 스킵 — CI 매트릭스에서 "core only" 빌드 검증 가능

### 3.2 메타데이터 설계 (sandbox 호환 + rhwp 버전 갱신)

모든 `Document.metadata` 에 공통 5종:

- `source`: 원본 파일 경로 (LangChain 표준)
- `section_count`, `paragraph_count`, `page_count`: 문서 규모
- `rhwp_version`: **`rhwp.rhwp_core_version()` 반환값** — sandbox 는 `rhwp_version()` 호출이었으나 Phase 1 네이밍 규약(§2.4) 준수로 교체

`paragraph` 모드 전용 추가:

- `paragraph_index`: `paragraphs()` raw 리스트에서의 원본 인덱스 — 빈 문단 제외 후에도 보존. RAG 파이프라인에서 원문 순서 복원 · 컨텍스트 참조에 활용

### 3.3 `from __future__ import annotations` 제외

sandbox `langchain_loader.py` 는 `from __future__ import annotations` 포함. 본 구현은 글로벌 CLAUDE.md 원칙(Pydantic 프로젝트 호환성 + 일관성)에 따라 **제외**. Python 3.9+ 타겟이므로 `list[Document]`, `Literal[...]` 런타임 평가 문제 없음.

### 3.4 `FileNotFoundError` 매칭 (sandbox 와 다름)

sandbox 테스트:
```python
def test_file_not_found(self):
    loader = HwpLoader("/nonexistent/path.hwp")
    with pytest.raises(OSError):   # ← OSError
        loader.load()
```

본 구현:
```python
def test_file_not_found(self) -> None:
    loader = HwpLoader("/nonexistent/path.hwp")
    with pytest.raises(FileNotFoundError):   # ← FileNotFoundError
        loader.load()
```

Stage 2 M1 개선(`src/errors.rs` 에 `ErrorKind::NotFound → PyFileNotFoundError`) 으로 더 구체적인 예외 계층 이용. `FileNotFoundError`는 `OSError` 서브클래스라 하위 호환 보장.

### 3.5 `lazy_load` — 실제 Document 객체 생성 지연 (개선됨)

초기 구현은 `yield from self.load()` 로 내부적으로 전체 리스트를 먼저 만든 뒤 yield (eager) — LangChain 스트리밍 소비자에게 메모리 이득 0. 작업지시자 지적으로 개선.

```python
def load(self) -> list[Document]:
    return list(self.lazy_load())

def lazy_load(self) -> Iterator[Document]:
    doc = rhwp.parse(self.path)
    base_metadata = {...}
    if self.mode == "single":
        yield Document(page_content=doc.extract_text(), metadata=base_metadata)
        return
    for idx, para in enumerate(doc.paragraphs()):
        if para.strip():
            yield Document(
                page_content=para,
                metadata={**base_metadata, "paragraph_index": idx},
            )
```

**지연 범위**:
- `rhwp.parse()` 자체는 라이브러리 제약상 한 번에 파싱 (지연 불가)
- **`Document` 객체 생성은 lazy** — `paragraph` 모드에서 수천 개 문단을 메모리에 list 로 쌓지 않음
- LangChain 소비자(벡터DB 색인 등)가 iterator 로 하나씩 소비하면 Document 객체 피크 메모리 O(1)

`load()` 는 `list(self.lazy_load())` 단순 위임 — 동일 동작 유지, pytest 29/29 회귀 0.

## 4. 검증 결과

### 4.1 pytest

| 구분 | 결과 |
|---|---|
| LangChain 전용 (`pytest tests/test_langchain_loader.py`) | **29 passed** (1.41s — cached parse 활용) |
| 전체 기본 (`pytest tests/`) | **72 passed** (기존 43 + 신규 29) |
| slow (`-m slow`) | **5 passed** (PDF) |
| 합계 | **77/77** |

테스트 분포:
- `TestConstruction` (5) — 모드 기본값/명시/유효성
- `TestSingleMode` (6) — 반환 구조/메타데이터/page_content 일치
- `TestParagraphMode` (7) — 개수/인덱스/오름차순/빈 문단 제외
- `TestHwpxFormat` (2) — HWPX 포맷 양 모드
- `TestLazyLoad` (3) — iterator 프로토콜/동등성
- `TestErrors` (2) — FileNotFoundError/ValueError
- `TestTextSplitterIntegration` (4) — `RecursiveCharacterTextSplitter` 연계

### 4.2 pyright / ruff / clippy

| 도구 | 결과 |
|---|---|
| pyright 정상 파일 | **0 errors, 0 warnings** |
| pyright 의도된 오류 | **4 errors** 정확 검출 (Stage 2 유지) |
| ruff check | **All checks passed** (자동 수정 후) |
| ruff format | **16 files already formatted** |
| cargo clippy | **경고 0건** |

### 4.3 rhwp 코어 무수정

```
$ git status --short -- src/ Cargo.toml
(empty)
```

## 5. code-reviewer 독립 검증 및 반영

**종합 판정**: Stage 6 진행 가능. Critical/High/Medium **0건**.

| 우선순위 | ID | 내용 | 처리 |
|---|---|---|---|
| Low | L1 | `tool.maturin.include` 의 `*.pyi` glob 이 서브디렉토리 비매칭 (실제 wheel 빌드는 maturin 자동 패키징으로 정상 — redundant 항목) | **Stage 5 내 적용**: `python/rhwp/**/*.pyi` 재귀 패턴으로 변경 — 의도 명시 + 향후 중첩 서브모듈 대비 |
| Nit | N1 | HwpLoader docstring `Raises` 에 `ValueError` 중복 (Sphinx 파서 중복 렌더링 가능) | **Stage 5 내 적용**: 한 항목으로 병합 |
| Nit | N2 | `lazy_load` 가 실제로는 eager (docstring 명시 + Phase 2+ 개선 여지) | 유지 (현 rhwp 파서 특성상 의미 있는 지연 처리 불가) |

**핵심 체크리스트 (리뷰어 재확인)**:
1. `langchain-core` 기본 dependencies 제외: **PASS**
2. `__future__` 제거: **PASS**
3. `__init__.py` docstring only: **PASS**
4. `FileNotFoundError` 매칭: **PASS**
5. `rhwp_sandbox → rhwp`, `rhwp_version → rhwp_core_version` 변환: **PASS** (3개 호출지점 전부)

Stage 1~4 피드백 (H1/L1/L2/M1/M2/Stage 4 py.detach) **모두 유지 확인**.

## 6. Stage 5 완료 기준 체크 (구현계획서 §9.4)

- [x] `uv pip install -e ".[langchain]"` 성공 (uv sync --group testing 로 포함 설치 확인)
- [x] `from rhwp.integrations.langchain import HwpLoader` 성공
- [x] `HwpLoader(path).load()` → `list[Document]` 길이 1 (single 모드)
- [x] `HwpLoader(path, mode="paragraph").load()` → `paragraph_count` 근사값 길이 (빈 문단 제외)
- [x] 메타데이터 6종 전부 존재 (source/section_count/paragraph_count/page_count/rhwp_version/paragraph_index)
- [x] `RecursiveCharacterTextSplitter` 로 청크 분할 시 메타데이터 전파 확인
- [x] pytest `-m langchain` 29건 그린
- [x] pytest (extras 설치 환경) 전체 77/77 그린
- [x] extras 미설치 환경에서 langchain 테스트 자동 스킵 (pytest.importorskip) — 설계상 확인
- [x] pyright 0 errors
- [x] `code-reviewer` 독립 리뷰 — Stage 6 진행 가능 판정

## 7. 이슈 / 트레이드오프

- **`lazy_load` eager 구현**: rhwp 파서가 전체 문서를 한 번에 파싱하는 특성상 진짜 지연 로딩 불가. Phase 2+ 스트리밍 파싱 인프라 정비 시 재검토 (N2)
- **sandbox docstring 이 `__future__` 사용**: 본 구현 제외가 일관성 기준. 사용자 참조 시 차이 인지 필요
- **HwpLoader 내 `rhwp.parse()` 호출 비용**: 각 `load()` 호출마다 전체 파싱. 같은 파일을 여러 번 로드하면 중복 파싱 — 사용자가 명시적으로 `Document` 객체를 캐싱하는 것이 효율적 (LangChain `DirectoryLoader` 조합 시 등)

## 8. 다음 단계 (Stage 6)

- CI/CD 설정 + TestPyPI 검증
- `.github/workflows/release.yml` — Linux(x86_64+aarch64, manylinux auto) / macOS(x86_64+aarch64) / Windows + sdist 매트릭스
- `on.push.tags: "python-v*"` 트리거
- `release` job `environment: testpypi`, `--repository-url https://test.pypi.org/legacy/` 명시
- **PyPI 정식 업로드 절대 금지** (수행계획서 §3 원칙 4)
- TestPyPI Trusted Publisher 설정 (작업지시자 수동 작업)
- 클린 venv에서 `pip install -i https://test.pypi.org/simple/ rhwp` + `rhwp[langchain]` 검증

## 9. 관련 파일

- 구현: `python/rhwp/integrations/{__init__.py,langchain.py,langchain.pyi}`, `pyproject.toml`, `README.md`
- 테스트: `tests/test_langchain_loader.py`
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 가이드: `mydocs/tech/pyo3_binding_implementation_guide.md` §4
- 구현계획서 §9: `mydocs/plans/task_m101_227_impl.md`
- sandbox 참조: `pyo3-sandbox/langchain_loader.py`, `pyo3-sandbox/tests/test_langchain_loader.py`
