# rhwp_sandbox — PyO3 바인딩 실험장

[rhwp](https://github.com/edwardkim/rhwp)(HWP / HWPX 뷰어·에디터)를 Python 패키지로 노출하기 위한 PyO3 바인딩 PoC.

**목적**: 이슈 [#227 PyO3 Python 바인딩 + PyPI 배포 제안](https://github.com/edwardkim/rhwp/issues/227)의 기술 검증 — rhwp 코어를 수정하지 않고 PyO3 래퍼만 얹어서 `pip install` 가능한 Python 패키지를 제공할 수 있는지 확인.

> **주의**: 공식 Phase 1 구현이 아닌 **sandbox 단계의 실증 코드**. 정식 패키지가 아니다.

## 1. 빠른 시작

### 빌드

```bash
# 프로젝트 루트(rhwp-python/)에서
uv venv .venv-pyo3
uv pip install --python .venv-pyo3 maturin pytest pyright

cd pyo3-sandbox
VIRTUAL_ENV=$(pwd)/../.venv-pyo3 ../.venv-pyo3/bin/maturin develop --release
```

빌드 시간: 첫 릴리즈 빌드 약 5분, 증분 빌드 10~30초.

### 사용

```python
import rhwp_sandbox

doc = rhwp_sandbox.parse("sample.hwp")   # HWP5 / HWPX 모두 지원

# 메타 정보
doc.section_count     # 섹션 수
doc.paragraph_count   # 총 문단 수
doc.page_count        # 페이지 수

# 텍스트
doc.extract_text()    # 전체 텍스트 (\n 조인)
doc.paragraphs()      # 문단별 리스트

# SVG 렌더링
doc.render_svg(page=0)       # 단일 페이지 → str
doc.render_all_svg()         # 전체 → list[str]
doc.export_svg("output/")    # 파일로 저장

# PDF 렌더링
doc.render_pdf()             # → bytes
doc.export_pdf("out.pdf")    # 파일로 저장
```

## 2. 기능 범위

| 기능 | 지원 | 비고 |
|-----|-----|-----|
| HWP5 파싱 | ✓ | CFB 바이너리 |
| HWPX 파싱 | ✓ | ZIP + XML |
| 한글 인코딩 | ✓ | UTF-8 |
| 텍스트 추출 | ✓ | 문단·전체 |
| SVG 렌더링 | ✓ | 페이지별·일괄 |
| PDF 변환 | ✓ | 네이티브 `usvg` + `pdf-writer` |
| 타입 스텁 (`.pyi`) | ✓ | PEP 561, mypy·pyright 호환 |
| GIL 해제 | 부분 | `parse` + PDF 변환 단계 |
| 편집·저장 API | ✗ | 범위 외 |
| 이미지·수식 구조화 접근 | ✗ | 범위 외 |

## 3. 테스트

### pytest (52건)

```bash
cd pyo3-sandbox
../.venv-pyo3/bin/python -m pytest              # 전체
../.venv-pyo3/bin/python -m pytest -v           # 상세
../.venv-pyo3/bin/python -m pytest -m "not slow"  # PDF 제외
```

### pyright (타입 스텁 검증)

```bash
../.venv-pyo3/bin/pyright tests/type_check_samples.py   # 0 errors 기대
../.venv-pyo3/bin/pyright tests/type_check_errors.py    # 4 errors 기대
```

### 벤치마크

```bash
../.venv-pyo3/bin/python bench.py release               # 릴리즈 빌드 성능
../.venv-pyo3/bin/python bench_compare.py               # pyhwp 비교
../.venv-pyo3/bin/python bench_gil.py                   # GIL 해제 효과
```

## 4. 관련 문서

| 문서 | 주제 |
|------|------|
| [docs/benchmark.md](docs/benchmark.md) | 디버그 vs 릴리즈 빌드 성능 (약 20배 차이) |
| [docs/test_results.md](docs/test_results.md) | pytest 52/52 + pyright 결과 |
| [docs/pyhwp_comparison.md](docs/pyhwp_comparison.md) | pyhwp 대비 62배 성능 + HWPX 커버 |
| [docs/langchain_loader.md](docs/langchain_loader.md) | LangChain DocumentLoader 통합 30줄 구현 |
| [docs/gil_release.md](docs/gil_release.md) | `py.allow_threads`로 2.78배 병렬 가속 |

## 5. 파일 구조

```
pyo3-sandbox/
├── README.md                  # 현재 문서
├── Cargo.toml                 # rhwp(path=..) + pyo3 의존
├── pyproject.toml             # maturin + pytest + pyright 설정
├── src/
│   └── lib.rs                 # PyO3 바인딩 본체
├── python/rhwp_sandbox/
│   ├── __init__.py            # .so 재노출 shim
│   ├── __init__.pyi           # 타입 스텁
│   └── py.typed               # PEP 561 마커
├── tests/
│   ├── test_sandbox.py             # 코어 23건
│   ├── test_langchain_loader.py    # LangChain 29건
│   ├── type_check_samples.py       # pyright 정상 케이스
│   └── type_check_errors.py        # pyright 오류 검출 검증
├── docs/                      # 상세 문서 5종 (위 참고)
├── bench.py                   # 릴리즈 빌드 성능 측정
├── bench_compare.py           # pyhwp 비교
├── bench_gil.py               # GIL 해제 효과
├── langchain_loader.py        # HwpLoader 클래스
└── demo_rag.py                # LangChain RAG 파이프라인 데모
```

## 6. 설계 결정

### rhwp 소스 무수정

모든 바인딩이 `pyo3-sandbox/` 디렉토리 안에서만 이루어지며, rhwp 본체(`/src/`)는 한 줄도 건드리지 않았다. rhwp는 경로 의존성(`rhwp = { path = ".." }`)으로 참조된다.

`DocumentCore`가 이미 rhwp 저자에 의해 **WASM/PyO3/MCP 등 어떤 어댑터에서도 독립적으로 사용할 수 있다**고 설계돼 있어서 (주석에 명시), PyO3 래퍼 추가만으로 Python 바인딩이 성립한다.

### abi3 휠

`pyo3 = { features = ["extension-module", "abi3-py39"] }` 로 Python 3.9+ 공통 ABI 휠을 생성한다. 버전별 빌드 불필요.

### 타입 스텁 수동 작성

PyO3는 런타임 모듈만 만들고 `.pyi` 스텁은 자동 생성하지 않는다. 현재 API 표면이 작아 수동 작성이 간단 (총 70줄). Phase 1 구현 시에는 `pyo3-stubgen` 같은 자동화 도구 고려 가능.

## 7. 제한 및 향후

이 sandbox는 **기술 검증이 목적**이므로 실사용 패키지 수준의 완성도는 갖추고 있지 않다.

- 멀티 플랫폼 휠 CI(Linux·macOS·Windows) 미설정
- 배포 단위가 `rhwp_sandbox`(샌드박스 명칭) — 정식 패키지는 `rhwp`로 명명 예정
- 편집·저장·이미지·표 구조화 접근 등 고급 기능 미노출
- 공식 Phase 1 구현에서는 모듈 위치(`src/python/` vs 별도 크레이트) · 의존성 정책 · 배포 채널 등을 메인테이너와 합의 후 재설계

상세 검증 데이터는 위 문서 5종 참고.
