# Stage 6 완료 보고서: CI 설계 제안 문서 작성 (workflow 는 Phase 2+ 로 이관)

- **타스크**: [#227](https://github.com/edwardkim/rhwp/issues/227) — PyO3 Python 바인딩 Phase 1
- **마일스톤**: M101
- **브랜치**: `test/pyo3-sandbox`
- **작성일**: 2026-04-22
- **선행**: [수행계획서](../plans/task_m101_227.md), [Stage 5 보고서](task_m101_227_stage5.md)

## 1. 개요

**CI workflow 는 Phase 1 범위에서 제외**. 설계는 완성했으나 실제 `.github/workflows/` 파일로 배포하지는 않고, 향후 상류(`edwardkim/rhwp`) 합류 후 메인테이너 논의 영역으로 이관. 대신 **CI 설계 제안 문서** 로 보관하여 상류 합류 시 참조 자료로 활용.

## 2. Phase 1 에서 workflow 를 배포하지 않는 이유

- CI workflow 는 상류 합류 시 메인테이너와 별도 합의가 필요한 영역 — 바인딩 본체와 분리
- 외부 저장소 publish 는 이름·브랜드·관리 권한 결정이 선행 필요 — Phase 2+ 로 이관

## 3. 변경 파일

### 3.1 신규 (1개)

| 경로 | 내용 |
|---|---|
| `mydocs/tech/ci_proposal_pyo3_bindings.md` | CI workflow 설계 제안 문서. 8 job 전체 YAML + 적용 시점 안내 + 외부 저장소 publish 확장 예시. 상류 합류 후 메인테이너 참조용 |

### 3.2 제거 (1개, 이전 작성본)

| 경로 | 이유 |
|---|---|
| `.github/workflows/rhwp-python-release.yml` | 외부 배포 설정 포함 여부 논의 전에는 fork 리포에도 배포하지 않는 게 안전. 내용은 3.1 문서에 그대로 보존 |

## 4. CI 제안 문서 구성

`mydocs/tech/ci_proposal_pyo3_bindings.md` 에 포함된 8 job:

| Job | 내용 |
|---|---|
| `test` | 3 OS × 2 Python 매트릭스 (`maturin develop --release` + pytest + pyright 정상/의도된 오류 검증) |
| `test-slow` | Linux + Python 3.12 — `pytest -m slow` (PDF 렌더링) |
| `test-core-only` | langchain extras 미설치 환경에서 `pytest.importorskip` 자동 스킵 실제 검증 |
| `build-linux` | x86_64 + aarch64 (manylinux auto) |
| `build-macos` | x86_64 + aarch64 |
| `build-windows` | wheel artifact |
| `sdist` | sdist + clean venv 설치 검증 |
| `verify-wheel` | 3 OS 에서 wheel artifact 다운로드 + clean venv 설치 + import + parse + extras 검증 |

## 5. Phase 1 CI 대체 — 로컬 검증

Phase 1 에서는 CI workflow 실행 대신 **작성자 로컬 환경에서 동등 검증** 수행:

| CI job 에 대응하는 로컬 검증 | Phase 1 수행 Stage |
|---|---|
| `test` | Stage 1~5 각 완료 시 pytest + pyright + ruff + clippy 실행 |
| `test-slow` | Stage 3 PDF 렌더링 테스트 `pytest -m slow` 실행 |
| `test-core-only` | Stage 5 에서 `pytest.importorskip` 검증 (Python 수준 확인) |
| `build-linux/macos/windows` | Stage 8 로컬 `maturin build --release` (macOS arm64 wheel 빌드 검증) |
| `sdist` | Stage 8 로컬 `maturin sdist` + clean venv install 검증 (1.3 MB 원천 해결) |
| `verify-wheel` | Stage 8 로컬 wheel clean venv 설치 + import + parse + extras 검증 |

로컬 매트릭스는 **macOS arm64 한 플랫폼** 만 커버. Linux/Windows wheel 검증은 Phase 2+ 에서 실제 CI 활성화 시 확인.

## 6. Stage 6 완료 기준

- [x] CI 설계 문서 `ci_proposal_pyo3_bindings.md` 작성 완료
- [x] Phase 1 에서는 workflow 배포 안 함 (리포에 `.github/workflows/rhwp-python-*.yml` 없음 확인)
- [x] Phase 1 대체 로컬 검증 (Stage 8) 전부 통과

## 7. 이슈 / 후속 과제

### 7.1 상류 합류 프로세스 예시

1. `rhwp-python/` 서브디렉토리를 상류(`edwardkim/rhwp`) 에 PR 제안 (바인딩 본체만)
2. 메인테이너가 바인딩 수용 검토
3. 수용 확정 시 `ci_proposal_pyo3_bindings.md` 를 메인테이너에게 공유 — CI 설계 참고 자료로 활용
4. 메인테이너가 자체 스타일로 `.github/workflows/` 작성 (또는 제안 기반 조정)
5. 이 시점 이후 외부 저장소 publish 전략 (이름·권한) 논의

### 7.2 별도 리포 분리 시

상류가 "별도 리포로 분리" 를 선호할 경우 (`edwardkim/rhwp-python` 또는 다른 이름):
- 새 리포에서 `ci_proposal` 문서의 YAML 을 바로 `.github/workflows/` 에 배포 가능
- 이 경우 publish job 추가 + PyPI Trusted Publisher 등록까지 한 번에 진행

## 8. 다음 단계 (Stage 7)

- `README.md`, `CHANGELOG.md`, 최종 보고서 완성 — Phase 1 마무리
- Stage 8 에서 수행된 로컬 wheel + sdist 검증 결과를 최종 보고서에 반영

## 9. 관련 파일

- 신규: `mydocs/tech/ci_proposal_pyo3_bindings.md`
- 이슈: [#227](https://github.com/edwardkim/rhwp/issues/227)
- 수행계획서: [`task_m101_227.md`](../plans/task_m101_227.md)
- 구현계획서: [`task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
