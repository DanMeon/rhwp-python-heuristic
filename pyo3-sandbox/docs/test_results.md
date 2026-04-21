# PyO3 sandbox 테스트 결과

PyO3 바인딩의 기능 검증 현황. 파싱·텍스트 추출·SVG 렌더링·PDF 내보내기·타입 스텁 전 범위 대상.

---

## 1. 테스트 환경

| 항목 | 값 |
|------|-----|
| OS | macOS 26.3 (25D125) |
| CPU | Apple M2 |
| Python | 3.13.2 |
| 빌드 | `maturin develop --release` |
| 테스트 프레임워크 | pytest 9.0.3 |
| 타입 체커 | pyright 1.1.408 |

## 2. 테스트 구성

pytest 23건 + pyright 샘플 2건.

### 2.1 pytest 스위트 구조

[tests/test_sandbox.py](../tests/test_sandbox.py)

| 클래스 | 건수 | 대상 |
|-------|-----|------|
| `TestVersions` | 2 | `version()`, `rhwp_version()` — semver 검증 |
| `TestParsing` | 2 + parametrize 3 | HWP5 / HWPX / 다중 샘플 파싱 |
| `TestDocument` | 5 | 생성자, `extract_text`, `paragraphs`, `__repr__` |
| `TestSvgRendering` | 5 | `render_svg`, `render_all_svg`, `export_svg`, 범위 오류 |
| `TestPdfRendering` | 2 (`@pytest.mark.slow`) | `render_pdf`, `export_pdf` |
| `TestErrors` | 3 | 파일 없음 / 잘못된 포맷 / 빈 파일 |
| `TestPerformance` | 1 | 파싱 시간 상한 10초 |

### 2.2 pyright 검증 샘플

- [tests/type_check_samples.py](../tests/type_check_samples.py) — 정상 사용, 0 errors 기대
- [tests/type_check_errors.py](../tests/type_check_errors.py) — 의도된 오류 4건, 전부 검출 기대

## 3. 실행 결과

### 3.1 pytest

```
============================== 23 passed in 3.11s ==============================
```

개별 결과:

```
tests/test_sandbox.py::TestVersions::test_sandbox_version PASSED
tests/test_sandbox.py::TestVersions::test_rhwp_version_semver PASSED
tests/test_sandbox.py::TestParsing::test_parse_hwp5 PASSED
tests/test_sandbox.py::TestParsing::test_parse_hwpx PASSED
tests/test_sandbox.py::TestParsing::test_parse_samples[aift.hwp-100] PASSED
tests/test_sandbox.py::TestParsing::test_parse_samples[table-vpos-01.hwpx-10] PASSED
tests/test_sandbox.py::TestParsing::test_parse_samples[tac-img-02.hwpx-100] PASSED
tests/test_sandbox.py::TestDocument::test_constructor_creates_document PASSED
tests/test_sandbox.py::TestDocument::test_parse_is_alias_of_constructor PASSED
tests/test_sandbox.py::TestDocument::test_extract_text_korean PASSED
tests/test_sandbox.py::TestDocument::test_paragraphs_matches_count PASSED
tests/test_sandbox.py::TestDocument::test_repr_contains_pages PASSED
tests/test_sandbox.py::TestSvgRendering::test_render_svg_single_page PASSED
tests/test_sandbox.py::TestSvgRendering::test_render_svg_out_of_range PASSED
tests/test_sandbox.py::TestSvgRendering::test_render_all_svg_count PASSED
tests/test_sandbox.py::TestSvgRendering::test_export_svg_writes_files PASSED
tests/test_sandbox.py::TestSvgRendering::test_export_svg_default_prefix PASSED
tests/test_sandbox.py::TestPdfRendering::test_render_pdf_bytes PASSED
tests/test_sandbox.py::TestPdfRendering::test_export_pdf_writes_file PASSED
tests/test_sandbox.py::TestErrors::test_file_not_found_raises_oserror PASSED
tests/test_sandbox.py::TestErrors::test_invalid_format_raises_valueerror PASSED
tests/test_sandbox.py::TestErrors::test_empty_file_raises_valueerror PASSED
tests/test_sandbox.py::TestPerformance::test_parse_reasonable_time PASSED
```

### 3.2 pyright

| 파일 | 결과 |
|------|------|
| `type_check_samples.py` (정상) | `0 errors, 0 warnings, 0 informations` |
| `type_check_errors.py` (의도된 오류) | `4 errors, 0 warnings, 0 informations` |

검출된 4건 (의도된 오류):

1. `parse(123)` — `Literal[123]` → `str` 매개변수 타입 불일치 (`reportArgumentType`)
2. `n: int = doc.extract_text()` — `str` 반환값을 `int` 변수에 할당 (`reportAssignmentType`)
3. `s: str = doc.section_count` — `int` 속성을 `str` 변수에 할당 (`reportAssignmentType`)
4. `doc.nonexistent_method()` — `Document`에 존재하지 않는 메서드 (`reportAttributeAccessIssue`)

## 4. 기능 검증 커버리지

### 4.1 파싱

| 샘플 | 포맷 | 문단 | 페이지 | 검증 |
|------|------|-----|--------|------|
| `aift.hwp` | HWP5 | 921 | 74 | section/paragraph/page_count 일치 |
| `table-vpos-01.hwpx` | HWPX | 35 | — | section_count=1 확인 |
| `tac-img-02.hwpx` | HWPX | 1,041 | — | paragraph_count 검증 |

### 4.2 텍스트 추출

- `extract_text()` 결과에 한글 "사업계획서" 포함 확인 → 인코딩 정상
- `paragraphs()` 길이가 `paragraph_count`와 일치 → raw 리스트 API 일관성
- `parse()` vs `Document()` 결과 동일성 확인

### 4.3 SVG 렌더링

- 단일 페이지 `render_svg(page=0)`: `<svg`로 시작, `</svg>` 포함, 1KB 초과
- 범위 초과 페이지 → `ValueError`
- `render_all_svg()`: 리스트 길이 == `page_count`, 전부 `<svg`로 시작
- `export_svg(output_dir, prefix)`: 파일 생성 + 내용 100B 초과 + 확장자 `.svg`
- `export_svg()` 기본 prefix "page" 동작 확인

### 4.4 PDF 렌더링 (`@pytest.mark.slow`)

- `render_pdf()`: **Python `bytes` 타입** 반환 (PyO3 `PyBytes` 명시 바인딩), `%PDF-` 시그니처 확인
- `export_pdf(path)`: 파일 생성 + 크기 일치 + `%PDF-` 헤더 확인

### 4.5 에러 전파

| 상황 | 기대 예외 | 검증 |
|------|---------|------|
| 존재하지 않는 파일 | `OSError` | `match="No such file"` |
| 쓰레기 바이트 (19B×100) | `ValueError` | `match="parse failed"` |
| 빈 파일 (0B) | `ValueError` | — |

### 4.6 타입 안전성 (pyright)

- 모든 public API가 `.pyi`에 선언됨
- 정상 사용 코드에서 타입 불일치 0건
- 의도된 4가지 오류 유형 (arg type / assign type / attr access) 전부 검출

## 5. 실측 성능 (aift.hwp, 74페이지, 릴리즈 빌드)

```python
doc = rhwp_sandbox.parse("samples/aift.hwp")   # 157ms
doc.render_svg(page=0)                          # 1.4ms
doc.render_all_svg()                            # 276.5ms (74페이지, ~3.7ms/page)
doc.export_svg("/tmp", prefix="aift")           # 310.4ms (74 파일)
doc.render_pdf()                                # 34,051ms (usvg + pdf-writer 병목)
```

- SVG 단일/전체 모두 millisecond 단위 → API·RAG 파이프라인 실용 가능
- PDF는 페이지 수에 비례해 수십 초 → 배치 작업 전용 (실시간 요청 부적합)

상세 분석은 [benchmark.md](benchmark.md) 참고.

## 6. 재현 방법

### 전체 pytest 실행

```bash
cd pyo3-sandbox
../.venv-pyo3/bin/python -m pytest -v
```

### 느린 PDF 테스트만 제외

```bash
../.venv-pyo3/bin/python -m pytest -v -m "not slow"
```

### pyright 타입 검증

```bash
cd pyo3-sandbox
../.venv-pyo3/bin/pyright tests/type_check_samples.py   # 0 errors 기대
../.venv-pyo3/bin/pyright tests/type_check_errors.py    # 4 errors 기대
```

## 7. 미커버 영역

정직성을 위해 현재 테스트에서 **검증하지 않는** 것들 명시:

1. **폰트 임베딩 옵션** — `--font-style`, `--embed-fonts` CLI 옵션 대응 API 미노출
2. **디버그 오버레이** (`show_paragraph_marks`, `debug_overlay`) — 공개 setter 없어 미노출
3. **페이지네이션 디테일** — 페이지 크기, 여백 정보 조회 API 없음
4. **HWP/HWPX 역직렬화** — `export_hwp_native`, `export_hwpx_native` 미노출
5. **표/이미지/수식** — 구조화된 접근 API 없음 (텍스트만 추출)
6. **멀티스레딩 안전성** — GIL 해제 (`py.allow_threads`) 미도입, 동시 사용 시 성능 이득 제한
7. **대용량 스트레스 테스트** — 100MB+ 파일, 수천 페이지 문서 미측정
8. **타 플랫폼** — Linux / Windows 휠 빌드·설치 미검증

## 참고

- pytest 스위트: [tests/test_sandbox.py](../tests/test_sandbox.py)
- PyO3 sandbox 구현: [src/lib.rs](../src/lib.rs)
- 타입 스텁: [python/rhwp_sandbox/__init__.pyi](../python/rhwp_sandbox/__init__.pyi)
- 성능 벤치마크 상세: [benchmark.md](benchmark.md)
- GitHub Issue: [#227 PyO3 Python 바인딩 + PyPI 배포 제안](https://github.com/edwardkim/rhwp/issues/227)
