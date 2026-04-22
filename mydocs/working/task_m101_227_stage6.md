# Stage 6 완료 보고서: CI/CD + TestPyPI 파이프라인

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [구현계획서 §10](../plans/task_m101_227_impl.md), [Stage 5 보고서](task_m101_227_stage5.md)

## 1. 개요

GitHub Actions workflow 작성 — Linux/macOS/Windows 매트릭스 테스트 + manylinux/ARM wheel 빌드 + sdist + TestPyPI OIDC 업로드. **정식 PyPI 업로드 설정 0건** (수행계획서 §3 원칙 4 엄격 준수). 실제 TestPyPI 업로드 검증은 작업지시자 수동 작업(GitHub Settings + Trusted Publisher 등록 + tag push) 후 수행.

## 2. 변경 파일

### 2.1 신규 (1개)

| 경로 | 내용 |
|---|---|
| `.github/workflows/rhwp-python-release.yml` | 8개 job: `test` (3 OS × 2 Python) / `test-slow` / `test-core-only` / `build-linux` (x86_64+aarch64 manylinux auto) / `build-macos` (x86_64+aarch64) / `build-windows` / `sdist` / `release-testpypi` (OIDC) |

### 2.2 수정 (1개)

| 경로 | 변경 |
|---|---|
| `mydocs/plans/task_m101_227_impl.md` | 참조 파일명 `release.yml` → `rhwp-python-release.yml` 로 통일 (기존 rhwp 코어 workflow 4개와 네임스페이스 분리) |

### 2.3 수정 없음 (중요)

- `.github/workflows/ci.yml`, `codeql.yml`, `deploy-pages.yml`, `npm-publish.yml` (rhwp 코어 workflow) — 수정 0건
- 루트 `/src/`, 루트 `Cargo.toml` — 수정 0건

## 3. Workflow 구조

### 3.1 트리거

| 이벤트 | 경로/패턴 | 실행 job |
|---|---|---|
| `push tags: python-v*` | — | 전체 (test → build → release-testpypi) |
| `pull_request` | `rhwp-python/**`, `src/**`, `Cargo.toml`, `samples/**`, 본 workflow | test 계열만 |
| `workflow_dispatch` | 수동 | test + build-* + sdist (release 제외, tag 아님) |

### 3.2 Job 의존성 그래프

```
test (3×2 매트릭스)  ─┬─→ build-linux (x86_64, aarch64)  ─┐
                     ├─→ build-macos (x86_64, aarch64)  ─┤
                     ├─→ build-windows                  ─┼─→ release-testpypi
                     └─→ sdist (+ install verify)       ─┘        (tag only)
test-slow            ─────────────────────────────────────┘
test-core-only       ─────────────────────────────────────┘
```

### 3.3 안전장치 (절대 제약 엄격 준수)

| 항목 | 위치 | 값 |
|---|---|---|
| `environment.name` | `release-testpypi:234` | **`testpypi`** (not `pypi`) |
| `environment.url` | `release-testpypi:235` | `https://test.pypi.org/project/rhwp/` |
| `--repository-url` | `release-testpypi:248` | `https://test.pypi.org/legacy/` |
| 정식 PyPI 식별자 (`upload.pypi.org`, `pypi.org/legacy`) | workflow 전체 | **0건** (grep 검증) |
| permissions (workflow-level) | `:22` | `contents: read` (최소) |
| permissions (release-testpypi job) | `:238-240` | `id-token: write` + `contents: read` 명시 |

### 3.4 code-reviewer 지적 반영 내역

| ID | 지적 | 반영 |
|---|---|---|
| H-1 | 주석에 금지 식별자 `upload.pypi.org` 문자열 포함 | **제거** — "정식 배포 설정(환경/URL/repository-url)을 의도적으로 포함하지 않음" 으로 표현 |
| H-2 | PR 트리거에서 wheel build 미검증 | **`workflow_dispatch` 추가** + build/sdist job `if` 조건에 `workflow_dispatch` 포함 — tag 전 수동 dry-run 가능 |
| H-3 | `rhwp = { path = ".." }` sdist 경로 의존성 검증 누락 | **`sdist` job 에 install verify step 추가** — 깨끗한 venv 에서 `pip install dist/*.tar.gz` + import 확인 → TestPyPI 업로드 전 조기 실패 |
| M-1 | `release-testpypi` job-level permissions 에 `contents: read` 누락 | **추가** (`id-token: write` + `contents: read` 둘 다) |
| M-2 | `pytest-cov` 설치만 하고 `--cov` 미사용 | **`--cov=rhwp --cov-report=term-missing` 추가** |
| M-5 | `test-core-only` 에서 `-m "not slow and not langchain"` 이 중복 — importorskip 미검증 | **`-m "not slow"` 만** + pytest 출력에서 "29 skipped" 검증 grep 추가 |
| L-1 | pyright 출력 파싱 취약성 | **`--outputjson` + Python json 파싱** 으로 전환 (jq 미설치 대응) |
| L-2 | `working-directory` 반복 | **`defaults.run.working-directory: rhwp-python`** 사용 (test/test-slow/test-core-only) |
| N-4 | concurrency 미설정 | **추가** — PR 에서 이전 실행 자동 취소 |

**유지 (개선 여지만 기록)**:
- M-3 (build-linux setup-python 없음) — 주석 추가 완료
- M-4 (maturin develop venv) — maturin-action@v1 자동 처리, 실패 시 대응
- L-3 (pyright 파일 명시 나열) — pyproject.toml `include`/`exclude` 활용은 Phase 2+

## 4. 검증 결과

### 4.1 YAML 파싱

```
jobs: [test, test-slow, test-core-only, build-linux, build-macos,
       build-windows, sdist, release-testpypi]
release-testpypi environment: {'name': 'testpypi',
                               'url': 'https://test.pypi.org/project/rhwp/'}
release-testpypi permissions: {'id-token': 'write', 'contents': 'read'}
release-testpypi needs: [test, test-slow, test-core-only, build-linux,
                         build-macos, build-windows, sdist]
concurrency: {'group': '...', 'cancel-in-progress': '...'}
workflow_dispatch: enabled
```

### 4.2 code-reviewer 독립 검증 결과

- Critical/High 초기 3건 → 전부 반영 (H-1, H-2, H-3)
- Medium 5건 → 본질 4건 반영 (M-1, M-2, M-5) + 문서적 1건 (M-3 주석)
- Low 3건 → 2건 반영 (L-1, L-2)
- Nit 4건 → 1건 반영 (N-4 concurrency)
- **종합 판정**: Stage 7 진행 가능

### 4.3 IDE 경고 (실제 버그 아님)

VS Code GitHub Actions 확장이 `environment.name: testpypi` 에 대해 `Value 'testpypi' is not valid` 에러 표시. 이는 **리포 Settings > Environments 에 `testpypi` environment 가 아직 생성되지 않아서** 발생하는 schema validator 경고. workflow 파일 자체는 문법 정상 + GitHub Actions 런타임에서 environment 가 생성되어 있기만 하면 정상 작동. 작업지시자 수동 작업(5.1절) 완료 시 자동 해소.

## 5. 작업지시자 수동 작업 (Stage 6 완료를 위해 필요)

GitHub Actions 는 OIDC 기반 Trusted Publishing 으로 API 토큰 없이 TestPyPI 업로드. 이를 위해 작업지시자가 수행해야 할 외부 설정:

### 5.1 GitHub 리포 Environment 생성

1. `https://github.com/DanMeon/rhwp-python/settings/environments` 접속
2. `New environment` → Name: **`testpypi`**
3. (선택) Deployment protection rules — Required reviewers 등
4. (선택) Deployment branch rules — 태그 트리거만 허용

### 5.2 TestPyPI Trusted Publisher 등록

1. `https://test.pypi.org/` 계정 로그인 (신규 생성 필요)
2. `Account settings > Publishing > Add a new pending publisher`
   - PyPI Project Name: `rhwp`
   - Owner: `DanMeon` (또는 조직)
   - Repository name: `rhwp-python` (또는 fork 이름)
   - Workflow name: `rhwp-python-release.yml`
   - Environment name: `testpypi`
3. 첫 업로드 시 pending → 활성화됨

### 5.3 검증 tag push

```bash
# 작업지시자 로컬에서
git tag -a python-v0.1.0-rc0 -m "Phase 1 first TestPyPI upload"
git push origin python-v0.1.0-rc0
```

Actions 탭에서 release-testpypi job 성공 확인 → TestPyPI 에 wheel/sdist 업로드됨.

### 5.4 클린 환경 설치 검증 (Stage 6 최종 완료 기준)

```bash
# 완전 새 venv 에서
python -m venv /tmp/rhwp-testpypi-verify
source /tmp/rhwp-testpypi-verify/bin/activate
pip install -i https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ rhwp
# ^ 의존성은 정식 PyPI 에서, rhwp 는 TestPyPI 에서

python -c "import rhwp; doc = rhwp.parse('samples/aift.hwp'); print(doc.extract_text()[:100])"

# extras 검증
pip install -i https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ "rhwp[langchain]"
python -c "from rhwp.integrations.langchain import HwpLoader; print(HwpLoader('samples/aift.hwp').load()[0].metadata)"
```

## 6. Stage 6 완료 기준 체크 (구현계획서 §10.3)

- [x] GitHub Actions 매트릭스: Linux/macOS/Windows × Python 3.9/3.12 정의 (workflow 파일) — **실제 실행은 작업지시자 tag push 후**
- [x] Linux 휠: x86_64 + aarch64 (manylinux auto) 빌드 job 존재
- [x] macOS 휠: x86_64 + aarch64 (universal 아님) 빌드 job 존재
- [x] Windows 휠: 빌드 job 존재
- [x] sdist 빌드 job + **install verify step 추가** (H-3 대응)
- [ ] TestPyPI 업로드 — **작업지시자 수동 작업 대기** (5.1~5.3 완료 후)
- [ ] 클린 venv 설치 검증 — **작업지시자 수동 작업 대기** (5.4)
- [x] **정식 PyPI 업로드 이력 0건** — workflow 파일에 환경/URL 식별자 0건 (원칙 1-5 준수)
- [x] `code-reviewer` 독립 리뷰 — Stage 7 진행 가능 판정

## 7. 이슈 / 트레이드오프

- **M-3 (build-linux setup-python)**: manylinux Docker 컨테이너가 자체 Python 포함. 주석만 추가
- **M-4 (maturin develop venv 감지)**: maturin-action@v1 자동 처리 신뢰. 실제 CI 실행 중 문제 시 `--interpreter` 명시로 대응
- **L-3 (pyright 파일 나열 중복)**: `pyproject.toml [tool.pyright] include = ["python", "tests"]` + `exclude = ["tests/type_check_errors.py"]` 로 단순화 가능. 현재는 명시적 호출로 유지 (Phase 2 정비)
- **Windows OSError 매칭 (Stage 2 M1 개선)**: `FileNotFoundError` 타입 검증이므로 OS 무관. Windows CI 에서도 통과 예상
- **실제 CI 실행 지연**: 본 Stage 6 범위는 "workflow 파일 작성 + 구조 검증"까지. 실제 녹색 매트릭스 확인은 작업지시자 tag push 또는 workflow_dispatch 후. Stage 7 최종 보고서에서 결과 누적 기록 예정

## 8. 다음 단계 (Stage 7)

- 문서 정비: `rhwp-python/README.md` 최종화 (사용자 관점 완성도), `rhwp-python/CHANGELOG.md` 첫 엔트리 (Keep a Changelog 포맷)
- 최종 보고서 `mydocs/report/task_m101_227_report.md` — 가이드 §11 체크리스트 15항목 전수 점검
- 오늘할일 `mydocs/orders/YYYYMMDD.md` 갱신
- Stage 6 의 작업지시자 수동 검증 결과 (5.1~5.4) 를 Stage 7 보고서 또는 Stage 6 후속으로 기록

## 9. 관련 파일

- 신규: `.github/workflows/rhwp-python-release.yml`
- 수정: `mydocs/plans/task_m101_227_impl.md` (파일명 참조)
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 가이드 §8: [`pyo3_binding_implementation_guide.md`](../tech/pyo3_binding_implementation_guide.md)
- 수행계획서 §3 원칙 4: [`task_m101_227.md`](../plans/task_m101_227.md)
- 구현계획서 §10: [`task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
- 참조: [pydantic-core release workflow](https://github.com/pydantic/pydantic-core/blob/main/.github/workflows/ci.yml), [maturin-action](https://github.com/PyO3/maturin-action), [PyPI Trusted Publishing 가이드](https://docs.pypi.org/trusted-publishers/)
