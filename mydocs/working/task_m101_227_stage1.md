# Stage 1 완료 보고서: 프로젝트 구조 + 최소 빌드 + 스모크

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [구현계획서](../plans/task_m101_227_impl.md) §5

## 1. 개요

가이드 §3~§6 템플릿 기반으로 `rhwp-python/` 서브디렉토리에 프로젝트 뼈대를 수립. `rhwp.version()` / `rhwp.rhwp_core_version()` 2개 함수만 노출하는 최소 빌드. 이후 Stage에서 API를 덧붙이면 되도록 빌드·테스트·린트·타입체크 인프라를 한꺼번에 완비.

## 2. 생성 파일

| 경로 | 내용 |
|---|---|
| `rhwp-python/Cargo.toml` | crate manifest: `[lib] crate-type=["cdylib","rlib"]`, pyo3 0.22 `abi3-py39` (Stage 2에서 0.28.3으로 마이그레이션), `rhwp = { path = ".." }`, release profile (lto=fat, codegen-units=1, strip=true), 빈 `[workspace]` 격리 |
| `rhwp-python/pyproject.toml` | maturin build, `python-source = "python"`, `module-name = "rhwp._rhwp"`, dynamic version, classifiers, PEP 735 `[dependency-groups]`, pytest/ruff/pyright 설정 |
| `rhwp-python/src/lib.rs` | `#[pymodule] fn _rhwp` — `version`, `rhwp_core_version` 등록만 |
| `rhwp-python/src/version.rs` | `version()` → `CARGO_PKG_VERSION`, `rhwp_core_version()` → `rhwp::version()` |
| `rhwp-python/python/rhwp/__init__.py` | `from ._rhwp import ...` 재노출 |
| `rhwp-python/python/rhwp/__init__.pyi` | 타입 스텁 |
| `rhwp-python/python/rhwp/py.typed` | PEP 561 마커 (빈 파일) |
| `rhwp-python/tests/test_smoke.py` | 8 테스트 (버전/SemVer/모듈 경로/`__all__` 동기화) |
| `rhwp-python/README.md` | 한 줄 요약 + 설치 · Stage 1 범위 사용 예 |
| `rhwp-python/LICENSE` | MIT (루트와 동일 내용, 독립 패키지 번들용) |

## 3. 핵심 결정 사항

### 3.1 `[workspace]` 빈 선언 (가이드 외 추가 안전장치)

루트 `Cargo.toml`에는 현재 `[workspace]` 섹션이 없지만, 추후 추가돼도 `rhwp-python`이 자동 편입되지 않도록 자기 자신을 독립 workspace root로 선언. 가이드에는 없는 조치이나 위험 완화(수행계획서 §6-1) 목적.

### 3.2 LangChain 관련 일체 미포함 (Stage 5로 미뤘음)

`pyproject.toml`에 `optional-dependencies.langchain` 미선언, `integrations/` 디렉토리 미생성. 수행계획서 §11-4 결정(C 옵션)대로 Stage 5에서 일괄 편입.

### 3.3 `from __future__ import annotations` 미사용

가이드 §6.1 템플릿에는 있지만 글로벌 CLAUDE.md(Pydantic 프로젝트 규칙)에 따라 제외. 본 Stage는 단순 str 반환만이라 영향 없음.

## 4. 검증 결과

### 4.1 빌드

```bash
$ cd rhwp-python && uv run maturin develop
   Compiling rhwp v0.7.3 (/Users/kevin/Desktop/Projects/rhwp-python)
   Compiling rhwp-python v0.1.0 (/Users/kevin/Desktop/Projects/rhwp-python/rhwp-python)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 30.84s
📦 Built wheel for abi3 Python ≥ 3.9 to ...rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl
✏️ Setting installed package as editable
🛠 Installed rhwp-0.1.0
```

릴리즈 빌드 (cargo 경고 0, unused manifest key 없음):

```
$ uv run maturin build --release
Finished `release` profile [optimized] target(s) in 47.44s
📦 Including files matching "python/rhwp/py.typed"
📦 Including files matching "python/rhwp/*.pyi"
📦 Built wheel: dist/rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl
```

### 4.2 wheel 내용물

```
rhwp/__init__.py         178 B
rhwp/__init__.pyi        308 B
rhwp/_rhwp.abi3.so       321,840 B
rhwp/py.typed            0 B
```

`py.typed` / `*.pyi` / 네이티브 `.abi3.so` 모두 번들됨.

### 4.3 런타임 검증

```
$ uv run python -c "import rhwp; print(rhwp.version(), rhwp.rhwp_core_version())"
0.1.0 0.7.3
```

### 4.4 pytest (8 / 8)

```
tests/test_smoke.py::test_version_returns_string PASSED
tests/test_smoke.py::test_version_matches_semver PASSED
tests/test_smoke.py::test_version_is_package_version PASSED
tests/test_smoke.py::test_rhwp_core_version_returns_string PASSED
tests/test_smoke.py::test_rhwp_core_version_matches_semver PASSED
tests/test_smoke.py::test_all_exports_available PASSED
tests/test_smoke.py::test_native_module_path PASSED
tests/test_smoke.py::test_pyi_and_py_all_match PASSED
============================== 8 passed in 0.01s ===============================
```

### 4.5 pyright

```
0 errors, 0 warnings, 0 informations
```

### 4.6 ruff

```
$ uv run ruff format --check python/ tests/
3 files already formatted
$ uv run ruff check python/ tests/
All checks passed!
```

## 5. code-reviewer 독립 검증 및 반영

[`code-reviewer` 서브에이전트](https://docs.anthropic.com/...) 독립 검토 결과:

| 우선순위 | ID | 내용 | 처리 |
|---|---|---|---|
| High | H1 | `Cargo.toml`의 `include = [...]`이 `[workspace]` 선언 뒤에 있어 `workspace.include`로 잘못 파싱 (`cargo build` warning 발생) | **수정**: `include`를 `[package]` 바로 뒤로 이동, `[workspace]`는 그 다음 |
| Medium | M1 | wheel 내용물 검증 미수행 | **수행**: `unzip -l`로 `py.typed`/`.pyi`/`.abi3.so` 모두 포함 확인 |
| Low | L1 | 네이티브 모듈 경로(`rhwp._rhwp`) 검증 테스트 부재 | **추가**: `test_native_module_path` (importlib 우회 — `_rhwp.pyi`는 Stage 2 신설 시) |
| Low | L2 | `.py`/`.pyi`의 `__all__` 동기화 검증 부재 | **추가**: `test_pyi_and_py_all_match` (AST 파싱) |
| Nit | N1 | `from __future__ import annotations` 미사용 | 의도 — 글로벌 CLAUDE.md 준수. 유지 |
| Nit | N2 | `rhwp-python/.gitignore` 부재 | 상위 `.gitignore`로 충분. 유지 |

## 6. rhwp 코어 무수정 확인

```
$ git status --short -- src/ Cargo.toml
(empty)
```

루트 `/src/`, `/Cargo.toml`은 수정되지 않음. 원칙 0.1 준수.

## 7. Stage 1 완료 기준 체크

- [x] `maturin develop --release` 성공
- [x] `import rhwp` 성공
- [x] `rhwp.version()` → `"0.1.0"`
- [x] `rhwp.rhwp_core_version()` → `"0.7.3"`
- [x] `pytest tests/test_smoke.py` 전부 그린 (8/8)
- [x] `pyright python/ tests/` 0 errors
- [x] `ruff format/check` 0 경고
- [x] cargo 경고 0 (manifest 포함)
- [x] wheel에 `py.typed` + `.pyi` + `.abi3.so` 번들됨
- [x] rhwp 코어(`/src/`, 루트 `Cargo.toml`) 수정 0건
- [x] `code-reviewer` 독립 리뷰 + 지적사항 전부 반영

## 8. 이슈 / 트레이드오프

- **pyright warning (sandbox venv)**: `VIRTUAL_ENV=/Users/kevin/.../.venv-pyo3` 환경변수가 현 셸에 설정되어 있어 uv가 경고 출력. 본 프로젝트 기능에는 영향 없음. 새 셸 시작 시 자동 해소
- **`_rhwp.pyi` 미작성**: Stage 1에서는 네이티브 모듈 스텁을 별도 파일로 분리하지 않음. L1 테스트는 `importlib.import_module`로 우회. Stage 2에서 `Document`/`parse` 스텁이 늘어나면 `_rhwp.pyi`를 신설하여 `from . import _rhwp` 직접 import도 가능하도록 정비 예정
- **`dist/` 산출물 남음**: `uv run maturin build --release`로 생성한 wheel이 `rhwp-python/dist/`에 존재. `.gitignore`에 추가 필요 여부는 Stage 6 CI 설정 시 점검

## 9. 다음 단계 (Stage 2)

- 파싱 + 텍스트 API: `parse`, `Document` 클래스, `extract_text`, `paragraphs`, getters, `__repr__`
- `src/document.rs`, `src/errors.rs` 신설 + `src/lib.rs` 확장
- `__init__.py`, `__init__.pyi` 재노출 추가
- `tests/conftest.py` + `test_parse.py` + `test_text_extraction.py` + `test_errors.py` + `test_types.py`
- **Stage 2 시작 전 확인 필요**: `rhwp-python/tests/samples/`에 넣을 HWP/HWPX fixture (작업지시자 제공 또는 프로젝트 `samples/` 제공분 활용 — 수행계획서 §11-5)

## 10. 관련 파일

- 구현: `rhwp-python/` 전체 (10 파일)
- 빌드 산출물: `rhwp-python/dist/rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl`
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 가이드: [`mydocs/tech/pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md)
- 구현계획서 §5: [`mydocs/plans/task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
