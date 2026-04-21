"""PyO3 sandbox pytest 스위트."""
from pathlib import Path

import pytest
import rhwp_sandbox

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SAMPLES = REPO_ROOT / "samples"


@pytest.fixture(scope="session")
def hwp_sample() -> Path:
    return SAMPLES / "aift.hwp"


@pytest.fixture(scope="session")
def hwpx_sample() -> Path:
    return SAMPLES / "table-vpos-01.hwpx"


@pytest.fixture(scope="session")
def parsed_hwp(hwp_sample):
    return rhwp_sandbox.parse(str(hwp_sample))


# * 버전 확인

class TestVersions:
    def test_sandbox_version(self):
        assert rhwp_sandbox.version() == "0.0.1"

    def test_rhwp_version_semver(self):
        v = rhwp_sandbox.rhwp_version()
        parts = v.split(".")
        assert len(parts) == 3
        assert all(p.isdigit() for p in parts), f"non-numeric component: {v}"


# * 파싱 — HWP5 / HWPX / 다중 샘플

class TestParsing:
    def test_parse_hwp5(self, hwp_sample):
        doc = rhwp_sandbox.parse(str(hwp_sample))
        assert doc.section_count == 3
        assert doc.paragraph_count == 921
        assert doc.page_count > 0

    def test_parse_hwpx(self, hwpx_sample):
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        assert doc.section_count == 1
        assert doc.paragraph_count == 35
        assert doc.page_count > 0

    @pytest.mark.parametrize(
        "filename,min_paragraphs",
        [
            ("aift.hwp", 100),
            ("table-vpos-01.hwpx", 10),
            ("tac-img-02.hwpx", 100),
        ],
    )
    def test_parse_samples(self, filename, min_paragraphs):
        doc = rhwp_sandbox.parse(str(SAMPLES / filename))
        assert doc.paragraph_count >= min_paragraphs


# * Document 클래스 — 텍스트 기능

class TestDocument:
    def test_constructor_creates_document(self, hwp_sample):
        doc = rhwp_sandbox.Document(str(hwp_sample))
        assert isinstance(doc, rhwp_sandbox.Document)

    def test_parse_is_alias_of_constructor(self, hwp_sample):
        a = rhwp_sandbox.parse(str(hwp_sample))
        b = rhwp_sandbox.Document(str(hwp_sample))
        assert a.section_count == b.section_count
        assert a.paragraph_count == b.paragraph_count

    def test_extract_text_korean(self, parsed_hwp):
        text = parsed_hwp.extract_text()
        assert len(text) > 10000
        assert "사업계획서" in text

    def test_paragraphs_matches_count(self, parsed_hwp):
        paragraphs = parsed_hwp.paragraphs()
        assert isinstance(paragraphs, list)
        assert len(paragraphs) == parsed_hwp.paragraph_count

    def test_repr_contains_pages(self, parsed_hwp):
        r = repr(parsed_hwp)
        assert r.startswith("Document(")
        assert f"pages={parsed_hwp.page_count}" in r


# * Document 클래스 — SVG 렌더링

class TestSvgRendering:
    def test_render_svg_single_page(self, parsed_hwp):
        svg = parsed_hwp.render_svg(page=0)
        assert isinstance(svg, str)
        assert svg.startswith("<svg")
        assert "</svg>" in svg
        assert len(svg) > 1000

    def test_render_svg_out_of_range(self, parsed_hwp):
        with pytest.raises(ValueError):
            parsed_hwp.render_svg(page=parsed_hwp.page_count + 100)

    def test_render_all_svg_count(self, hwpx_sample):
        # 작은 샘플 사용 (74페이지 aift는 너무 오래걸림)
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        svgs = doc.render_all_svg()
        assert len(svgs) == doc.page_count
        assert all(s.startswith("<svg") for s in svgs)

    def test_export_svg_writes_files(self, hwpx_sample, tmp_path):
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        paths = doc.export_svg(str(tmp_path), prefix="test")
        assert len(paths) == doc.page_count
        for path_str in paths:
            p = Path(path_str)
            assert p.exists()
            assert p.stat().st_size > 100
            assert p.suffix == ".svg"

    def test_export_svg_default_prefix(self, hwpx_sample, tmp_path):
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        paths = doc.export_svg(str(tmp_path))
        for p in paths:
            assert "page" in Path(p).stem


# * Document 클래스 — PDF 렌더링 (느림, mark로 명시)

class TestPdfRendering:
    @pytest.mark.slow
    def test_render_pdf_bytes(self, hwpx_sample):
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        pdf = doc.render_pdf()
        assert isinstance(pdf, bytes)
        assert pdf.startswith(b"%PDF-")
        assert len(pdf) > 1000

    @pytest.mark.slow
    def test_export_pdf_writes_file(self, hwpx_sample, tmp_path):
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        output = tmp_path / "out.pdf"
        size = doc.export_pdf(str(output))
        assert output.exists()
        assert output.stat().st_size == size
        with open(output, "rb") as f:
            assert f.read(5) == b"%PDF-"


# * 에러 전파

class TestErrors:
    def test_file_not_found_raises_oserror(self):
        with pytest.raises(OSError, match="No such file"):
            rhwp_sandbox.parse("/nonexistent/path.hwp")

    def test_invalid_format_raises_valueerror(self, tmp_path):
        garbage = tmp_path / "garbage.hwp"
        garbage.write_bytes(b"NOT A REAL HWP FILE" * 100)
        with pytest.raises(ValueError, match="parse failed"):
            rhwp_sandbox.parse(str(garbage))

    def test_empty_file_raises_valueerror(self, tmp_path):
        empty = tmp_path / "empty.hwp"
        empty.write_bytes(b"")
        with pytest.raises(ValueError):
            rhwp_sandbox.parse(str(empty))


# * 성능 기준선 (릴리즈 빌드 기대치 아님, 디버그 빌드도 통과해야 함)

class TestPerformance:
    def test_parse_reasonable_time(self, hwp_sample):
        import time
        start = time.perf_counter()
        rhwp_sandbox.parse(str(hwp_sample))
        elapsed = time.perf_counter() - start
        assert elapsed < 10.0, f"파싱이 10초 넘음: {elapsed:.2f}s"
