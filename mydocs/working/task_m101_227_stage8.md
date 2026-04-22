# Stage 8 완료 보고서: 로컬 wheel + sdist 빌드 + 클린 venv 설치 검증

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [Stage 7 보고서](task_m101_227_stage7.md)

## 1. 개요

Phase 1 기술적 완성을 **실제 배포물 수준** 에서 최종 검증. wheel + sdist 둘 다 로컬 빌드 → 완전 새 venv 에 설치 → import / parse / extract_text / SVG / PDF / HwpLoader end-to-end 동작 확인. CI workflow 는 Phase 2+ 이관 결정이므로 본 Stage 8 이 Phase 1 의 **최종 배포 가능성 확인 단계**.

## 2. 주요 성과

- **wheel 빌드 · clean venv 설치 · 전체 API 동작 검증 완료**
- **sdist 원천 해결** — 60 MB(초기 path dep vendoring 오염) → 1.3 MB (98% 감소) + clean venv 에서 컴파일·설치·import·parse 전부 정상

## 3. 수행 내용

### 3.1 릴리즈 wheel 빌드

```bash
$ cd rhwp-python && uv run maturin build --release --out dist
   Compiling rhwp-python v0.1.0
    Finished `release` profile [optimized] target(s) in 40.79s
📦 Including files matching "python/rhwp/py.typed"
📦 Including files matching "python/rhwp/**/*.pyi"
📦 Built wheel for abi3 Python ≥ 3.9 to dist/rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl
```

wheel 내용물 (14 파일, 3.0 MB):

```
rhwp/__init__.py, __init__.pyi
rhwp/integrations/__init__.py, langchain.py, langchain.pyi
rhwp/_rhwp.abi3.so       6.2 MB
rhwp/py.typed
rhwp-0.1.0.dist-info/METADATA, WHEEL, RECORD
rhwp-0.1.0.dist-info/sboms/rhwp-python.cyclonedx.json
```

`METADATA` 에 `License-Expression: MIT` SPDX 포함 (wheel 내 별도 LICENSE 파일은 없지만 메타데이터로 커버).

### 3.2 sdist 원천 해결

초기 sdist 는 path dep `rhwp = { path = ".." }` 로 인해 maturin 이 **루트 전체를 vendoring** — 60 MB+ 크기에 `.venv-pyo3/`, `rhwp-vscode/`, `assets/`, `.github/workflows/` 등 전부 포함.

**원인**: 상위 `rhwp` crate 의 `Cargo.toml` 에 `[package.include]` 선언이 없어서 `cargo package` 가 크레이트 루트 전체를 패키징 대상으로 삼음.

**해결** (작업지시자 승인, 무수정 원칙 A 예외 적용):

| 변경 | 위치 | 효과 |
|---|---|---|
| `[package.include]` 추가 | 루트 `/Cargo.toml` | `src/**/*`, `Cargo.toml`, `LICENSE`, `README.md`, `saved/blank2010.hwp` 만 sdist 에 vendoring |
| `saved/blank2010.hwp` 명시 | 루트 `/Cargo.toml` include | rhwp 코어 `src/document_core/commands/document.rs:438` 의 `include_bytes!` 빌드 타임 임베딩 파일 — 누락 시 sdist install 컴파일 실패 |
| `[tool.maturin] exclude` 추가 | `rhwp-python/pyproject.toml` | `**/.venv*`, `**/.git`, `**/__pycache__`, `**/target`, `**/node_modules` 를 sdist 단계에서 추가 방어 |
| `.venv-pyo3/` 제거 | 루트 | sandbox 시절 legacy venv. 현재는 `rhwp-python/.venv/` 가 주 venv |
| `LICENSE-BINDINGS` 제거 | `rhwp-python/` | 상위 LICENSE 에 의존 (동일 MIT) |
| `license-files` 제거 | `rhwp-python/pyproject.toml` | wheel METADATA 의 `License-Expression: MIT` 로 충분 |

**무수정 원칙 A 예외 적용 정당성**:
- `[package.include]` 는 `cargo publish` / `cargo package` 시 패키징 범위만 제어하는 메타데이터
- Rust 컴파일, 빌드 그래프, feature flag, dependency 해석에 영향 없음
- WASM 빌드 / 네이티브 빌드 / SVG 내보내기 / 모든 기존 워크플로우 **동작 완전 무변경**
- 원칙 취지(WASM · 기존 소비자 회귀 방지) 범위 밖. 작업지시자 승인 획득

### 3.3 sdist 빌드 결과

```bash
$ uv run maturin sdist --out dist
📦 Built source distribution to dist/rhwp-0.1.0.tar.gz  (1.3 MB)

$ tar -tzf dist/rhwp-0.1.0.tar.gz | wc -l
385  # rhwp 코어 src/ 하위 + 바인딩 파일들
```

### 3.4 wheel 클린 venv 설치

```bash
$ python3 -m venv /tmp/rhwp-wheel-verify
$ /tmp/rhwp-wheel-verify/bin/pip install dist/rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl
Successfully installed rhwp-0.1.0
```

API 전체 동작:

```
package: 0.1.0
core:    0.7.3

parse OK — sections=3, paragraphs=921, pages=74
repr: Document(sections=3, paragraphs=921, pages=74)
extract_text: 27,666 chars, 한글 "사업계획서" 포함: True
paragraphs list len: 921
render_svg(0): 40,135 chars, starts with <svg: True
```

sandbox 벤치 수치(sections=3 / paragraphs=921 / pages=74 / 27,666자)와 완전 일치.

### 3.5 `rhwp[langchain]` extras 설치 + HwpLoader

```bash
$ /tmp/rhwp-wheel-verify/bin/pip install 'rhwp[langchain] @ file:///.../rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl'
# langchain-core 만 자동 설치 (설계대로)
```

- **single 모드**: 1 Document, 메타데이터 5종(`source`/`section_count`/`paragraph_count`/`page_count`/`rhwp_version`) 정확
- **paragraph 모드 `lazy_load()`**: generator 반환 + **571 Documents** (빈 문단 제외)
- `langchain-text-splitters` 는 extras 외 별도 (올바른 경계)

### 3.6 sdist 클린 venv 설치 (컴파일 포함)

```bash
$ python3 -m venv /tmp/rhwp-sdist-verify
$ /tmp/rhwp-sdist-verify/bin/pip install dist/rhwp-0.1.0.tar.gz

# Rust crate 체인 전체 컴파일 → wheel 생성 → 설치
Compiling pyo3 v0.28.3, rhwp v0.7.3, rhwp-python v0.1.0
Successfully built rhwp
Successfully installed rhwp-0.1.0
```

API 동작:

```
version: 0.1.0 / core: 0.7.3
parse: sections=3, paragraphs=921, pages=74
extract_text: 27,666 chars, 한글 OK: True

OK — sdist 완전 원천 해결 (clean install → build → import → parse → extract_text)
```

## 4. Phase 1 완료 검증 체크 (로컬 기준)

| # | 항목 | 결과 |
|---|---|---|
| 1 | rhwp 코어 **로직** 수정 이력 없음 | **PASS**. `/src/**/*.rs` 수정 0건. 루트 `Cargo.toml` 은 `[package.include]` 메타데이터만 추가 (A 예외 승인) |
| 2 | `maturin develop --release` 성공 | **PASS** |
| 3 | `python -c "import rhwp"` 성공 | **PASS** |
| 4 | pytest 전체 통과 | **PASS** (77/77 — core 48 + langchain 29) |
| 5 | pyright 0 errors on 정상 | **PASS** |
| 6 | pyright 의도된 오류 4건 전부 검출 | **PASS** |
| 7 | `maturin build --release` wheel 생성 | **PASS** (3.0 MB `rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl`) |
| 8 | 새 venv `pip install <wheel>` + import + parse | **PASS (본 Stage)** |
| 9 | **sdist `maturin sdist` + clean venv install + parse** | **PASS (본 Stage — 원천 해결)** |
| 10 | `rhwp[langchain]` extras 동일 검증 | **PASS (본 Stage)** |
| 11 | README 실행 가능 예제 포함 | **PASS** (Stage 7) |
| 12 | samples end-to-end (parse → text → SVG → PDF) | **PASS** (pytest) |
| 13 | 각 Stage 보고서 존재 | **PASS** (Stage 1~8) |
| 14 | 최종 보고서 작성 | **PASS** (Stage 7 작성 + Stage 8 반영) |

**14/14 로컬 검증 항목 전부 충족**. Phase 1 기술 완성.

## 5. 이슈 / 후속 과제

| 항목 | Phase | 대응 |
|---|---|---|
| CI workflow 실제 활성화 | Phase 2+ | Stage 6 의 `ci_proposal_pyo3_bindings.md` 를 상류 메인테이너와 논의. 별도 리포 분리 시 그대로 배포 가능 |
| 외부 저장소 publish (PyPI/TestPyPI) | Phase 2+ | 상류 메인테이너 합의 + 패키지 이름 결정 + Trusted Publisher 등록 후 |
| CI 매트릭스 (Linux/Windows) wheel 검증 | Phase 2+ | 로컬은 macOS arm64 만 커버. Linux x86_64/aarch64 + Windows 는 실제 CI 활성화 후 |
| maturin path dep vendoring 남은 cruft | 운영 | sdist 에 여전히 `rhwp-chrome/README.md`, `rhwp-vscode/LICENSE` 같은 5개 파일 포함됨. maturin 내부 로직이 `**/README.md`, `**/LICENSE` 를 자동 수집하는 듯. 무해한 수준이라 유지 |

## 6. 관련 파일

- 신규 산출물: `rhwp-python/dist/rhwp-0.1.0-cp39-abi3-macosx_11_0_arm64.whl`, `rhwp-python/dist/rhwp-0.1.0.tar.gz`
- 수정: `/Cargo.toml` (메타데이터 `[package.include]`), `rhwp-python/pyproject.toml` (`[tool.maturin] exclude`)
- 제거: `rhwp-python/LICENSE-BINDINGS` (사용자 결정 "내 쪽 LICENSE 삭제"), 루트 `.venv-pyo3/` (legacy)
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 수행계획서: [`task_m101_227.md`](../plans/task_m101_227.md)
- 구현계획서: [`task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
- 최종 보고서: [`task_m101_227_report.md`](../report/task_m101_227_report.md)
