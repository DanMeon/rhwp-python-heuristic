# PyO3 바인딩 CI 제안 (상류 합류 후 적용 참조)

## 목적

`rhwp-python` Phase 1 구현 과정에서 설계한 GitHub Actions CI workflow 안. **Phase 1 범위에서는 사용하지 않고** 상류(`edwardkim/rhwp`) 합류 시점에 메인테이너 참고용으로 보관.

## 적용 범위

본 workflow 는 상류 합류 시 메인테이너 합의가 필요한 설정. 배포 job 은 패키지 이름·배포 주체·Trusted Publisher 등록 결정 이후 추가한다.

## 어떤 시점에 이 제안을 쓰나

- 상류에 `rhwp-python/` 바인딩이 merge 된 직후
- 메인테이너가 CI 를 직접 작성하거나, 컨트리뷰터에게 "CI 초안을 제안해달라" 요청할 때
- 별도 리포(예: `edwardkim/rhwp-python`) 로 분리 결정된 경우

## 주의 사항

- **외부 저장소 publish job 포함 안 됨** — PyPI / TestPyPI 업로드는 이름 선점·브랜드·관리 권한 문제로 Phase 1 범위 외. 상류 메인테이너 합의 후 별도 `release-*` job 을 추가해야 한다.
- **Trusted Publisher (OIDC) 설정 필요** — 만약 publish job 을 추가한다면 API 토큰이 아닌 OIDC 기반을 권장 (GitHub `Settings > Environments` + PyPI `Publishing > Pending Publisher` 등록).
- **secrets 요구 없음** — 본 제안은 read-only workflow. `contents: read` 외 권한 불필요.

## Job 구조 개요

| Job | 트리거 | 내용 |
|---|---|---|
| `test` | PR / tag / dispatch | 3 OS × 2 Python 매트릭스 — `maturin develop --release` + pytest (`not slow`) + pyright 정상 + pyright 의도된 오류 4건 검증 |
| `test-slow` | 동일 | Linux + Python 3.12 — `pytest -m slow` (PDF 렌더링) |
| `test-core-only` | 동일 | Linux + Python 3.12 — langchain extras 미설치 환경에서 `test_langchain_loader.py` 의 `pytest.importorskip` 자동 스킵 검증 |
| `build-linux` | tag / dispatch | x86_64 + aarch64 (manylinux auto) wheel artifact |
| `build-macos` | tag / dispatch | x86_64 + aarch64 wheel artifact |
| `build-windows` | tag / dispatch | wheel artifact |
| `sdist` | tag / dispatch | sdist + clean venv 설치 검증 |
| `verify-wheel` | tag / dispatch | 3 OS 에서 각각 wheel artifact 다운로드 + 클린 venv 설치 + import + parse + `rhwp[langchain]` extras 검증 |

## 사전 요건 (이 workflow 를 실제 적용할 때)

- rhwp 코어 `Cargo.toml` 에 `[package.include]` 선언 — sdist 가 루트 전체를 vendoring 하지 않게 (Phase 1 에서 이미 적용됨)
- Linux aarch64 빌드를 위해 GitHub-hosted runner 의 QEMU 에뮬레이션 또는 네이티브 ARM runner 필요 (maturin-action 이 manylinux Docker 로 처리)
- `pytest-cov`, `langchain-core`, `langchain-text-splitters` 는 test dep 로 설치 (extras 미의존 테스트는 별도 job)

## 전체 workflow 초안

아래 YAML 은 Phase 1 구현 과정에서 검증된 구성입니다. 상류 합류 후 그대로 활용하거나, 메인테이너 스타일에 맞춰 조정 가능:

```yaml
name: rhwp-python CI (test + wheel build)

# 트리거:
#   - PR 중 rhwp-python 관련 변경 → test 계열만
#   - workflow_dispatch 수동 → test + build + sdist + verify (로컬 검증 대용)
#   - tag push → build/sdist artifact 업로드 (외부 배포 job 없음)

on:
  push:
    tags: ["python-v*"]
  pull_request:
    paths:
      - "rhwp-python/**"
      - "src/**"
      - "Cargo.toml"
      - "samples/**"
      - ".github/workflows/rhwp-python-release.yml"
  workflow_dispatch: {}

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  test:
    name: Test (${{ matrix.os }} / py${{ matrix.python }})
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
        python: ["3.9", "3.12"]
    defaults:
      run:
        shell: bash
        working-directory: rhwp-python
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
      - uses: dtolnay/rust-toolchain@stable
      - uses: PyO3/maturin-action@v1
        with:
          command: develop
          args: --release
          working-directory: rhwp-python
      - name: Install test dependencies
        run: |
          pip install pytest pytest-cov pyright \
            langchain-core langchain-text-splitters
      - name: Run pytest (not slow) with coverage
        run: pytest tests/ -m "not slow" --cov=rhwp --cov-report=term-missing -v
      - name: Run pyright (normal)
        run: |
          pyright python/ \
            tests/test_smoke.py tests/test_parse.py tests/test_text_extraction.py \
            tests/test_errors.py tests/test_svg_rendering.py tests/test_pdf_rendering.py \
            tests/test_langchain_loader.py tests/conftest.py tests/type_check_samples.py
      - name: Run pyright (intentional errors — expect 4)
        run: |
          set +e
          pyright --outputjson tests/type_check_errors.py > pyright-errors.json
          count=$(python -c "import json; print(json.load(open('pyright-errors.json'))['summary']['errorCount'])")
          echo "intentional error count: $count"
          if [ "$count" != "4" ]; then
            echo "::error::expected 4 intentional errors, got $count"
            exit 1
          fi

  test-slow:
    name: Test slow (Linux / py3.12 — PDF)
    runs-on: ubuntu-latest
    defaults:
      run:
        shell: bash
        working-directory: rhwp-python
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: dtolnay/rust-toolchain@stable
      - uses: PyO3/maturin-action@v1
        with:
          command: develop
          args: --release
          working-directory: rhwp-python
      - name: Install test dependencies
        run: pip install pytest langchain-core langchain-text-splitters
      - name: Run pytest slow (PDF rendering)
        run: pytest tests/ -m slow -v

  test-core-only:
    name: Test without extras (importorskip auto-skip)
    runs-on: ubuntu-latest
    defaults:
      run:
        shell: bash
        working-directory: rhwp-python
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: dtolnay/rust-toolchain@stable
      - uses: PyO3/maturin-action@v1
        with:
          command: develop
          args: --release
          working-directory: rhwp-python
      - name: Install test dependencies (no langchain extras — intentional)
        run: pip install pytest
      - name: Run pytest — langchain tests must auto-skip via importorskip
        run: |
          pytest tests/ -m "not slow" -v | tee pytest-output.txt
          if ! grep -qE "29 skipped" pytest-output.txt; then
            echo "::error::expected 29 langchain tests to skip via importorskip"
            exit 1
          fi

  build-linux:
    name: Build Linux wheel (${{ matrix.target }})
    needs: [test]
    if: startsWith(github.ref, 'refs/tags/') || github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-latest
    strategy:
      matrix:
        target: [x86_64, aarch64]
    steps:
      - uses: actions/checkout@v4
      - uses: PyO3/maturin-action@v1
        with:
          target: ${{ matrix.target }}
          manylinux: auto
          command: build
          args: --release --out dist
          working-directory: rhwp-python
      - uses: actions/upload-artifact@v4
        with:
          name: wheels-linux-${{ matrix.target }}
          path: rhwp-python/dist/*.whl

  build-macos:
    name: Build macOS wheel (${{ matrix.target }})
    needs: [test]
    if: startsWith(github.ref, 'refs/tags/') || github.event_name == 'workflow_dispatch'
    runs-on: macos-latest
    strategy:
      matrix:
        target: [x86_64, aarch64]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: PyO3/maturin-action@v1
        with:
          target: ${{ matrix.target }}
          command: build
          args: --release --out dist
          working-directory: rhwp-python
      - uses: actions/upload-artifact@v4
        with:
          name: wheels-macos-${{ matrix.target }}
          path: rhwp-python/dist/*.whl

  build-windows:
    name: Build Windows wheel
    needs: [test]
    if: startsWith(github.ref, 'refs/tags/') || github.event_name == 'workflow_dispatch'
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: PyO3/maturin-action@v1
        with:
          command: build
          args: --release --out dist
          working-directory: rhwp-python
      - uses: actions/upload-artifact@v4
        with:
          name: wheels-windows
          path: rhwp-python/dist/*.whl

  sdist:
    name: Build sdist + verify clean install
    needs: [test]
    if: startsWith(github.ref, 'refs/tags/') || github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: dtolnay/rust-toolchain@stable
      - uses: PyO3/maturin-action@v1
        with:
          command: sdist
          args: --out dist
          working-directory: rhwp-python
      - name: Verify sdist installs in clean venv + parses HWP
        shell: bash
        run: |
          python -m venv /tmp/sdist-verify
          /tmp/sdist-verify/bin/pip install rhwp-python/dist/*.tar.gz
          /tmp/sdist-verify/bin/python -c "
          import rhwp
          doc = rhwp.parse('samples/aift.hwp')
          assert doc.paragraph_count == 921
          print('sdist install OK, paragraphs:', doc.paragraph_count)
          "
      - uses: actions/upload-artifact@v4
        with:
          name: sdist
          path: rhwp-python/dist/*.tar.gz

  verify-wheel:
    name: Verify wheel install (${{ matrix.os }})
    needs: [build-linux, build-macos, build-windows]
    permissions:
      contents: read
    if: startsWith(github.ref, 'refs/tags/') || github.event_name == 'workflow_dispatch'
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        include:
          - os: ubuntu-latest
            artifact: wheels-linux-x86_64
          - os: macos-latest
            artifact: wheels-macos-aarch64
          - os: windows-latest
            artifact: wheels-windows
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: actions/download-artifact@v4
        with:
          name: ${{ matrix.artifact }}
          path: dist
      - name: Install wheel in clean venv + import + parse
        shell: bash
        run: |
          python -m venv .venv-verify
          if [ "$RUNNER_OS" = "Windows" ]; then
            PY=.venv-verify/Scripts/python
          else
            PY=.venv-verify/bin/python
          fi
          $PY -m pip install --find-links dist rhwp
          $PY -c "import rhwp; print('version:', rhwp.version())"
          $PY -c "import rhwp; doc = rhwp.parse('samples/aift.hwp'); assert doc.paragraph_count == 921; print('parse ok, paragraphs:', doc.paragraph_count)"
      - name: Install extras + HwpLoader smoke
        shell: bash
        run: |
          if [ "$RUNNER_OS" = "Windows" ]; then
            PY=.venv-verify/Scripts/python
          else
            PY=.venv-verify/bin/python
          fi
          $PY -m pip install --find-links dist "rhwp[langchain]"
          $PY -c "from rhwp.integrations.langchain import HwpLoader; docs = HwpLoader('samples/aift.hwp').load(); assert len(docs) == 1; print('langchain ok')"
```

## 향후 배포 job 확장 (메인테이너 결정 후)

메인테이너가 PyPI 배포를 승인하면 위 workflow 에 다음 형태의 job 을 추가할 수 있다:

```yaml
  release:
    name: Publish to PyPI
    if: startsWith(github.ref, 'refs/tags/')
    needs: [test, test-slow, test-core-only, build-linux, build-macos, build-windows, sdist, verify-wheel]
    runs-on: ubuntu-latest
    environment:
      name: pypi
      url: https://pypi.org/project/<package-name>/
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: actions/download-artifact@v4
        with:
          path: dist
          merge-multiple: true
      - name: Publish (OIDC Trusted Publisher)
        uses: PyO3/maturin-action@v1
        with:
          command: upload
          args: --non-interactive --skip-existing dist/*
```

필수 사전 조건:
- 패키지 이름 결정 (`rhwp`, `rhwp-python`, 기타 중 상류 합의)
- PyPI Trusted Publisher 등록 (owner/repo/workflow/environment 4쌍 일치)
- GitHub `Settings > Environments` 에 해당 environment 생성
- release protection rule (Required reviewers 등) 설정 권장

## 관련 문서

- 수행계획서: [`mydocs/plans/task_m101_227.md`](../plans/task_m101_227.md)
- 구현계획서: [`mydocs/plans/task_m101_227_impl.md`](../plans/task_m101_227_impl.md)
- 기술 가이드 §8: [`pyo3_binding_implementation_guide.md`](pyo3_binding_implementation_guide.md)
- Stage 6 보고서: [`mydocs/working/task_m101_227_stage6.md`](../working/task_m101_227_stage6.md)
