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

    def test_parse_hwpx(self, hwpx_sample):
        doc = rhwp_sandbox.parse(str(hwpx_sample))
        assert doc.section_count == 1
        assert doc.paragraph_count == 35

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


# * Document 클래스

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

    def test_paragraphs_contains_text(self, parsed_hwp):
        paragraphs = parsed_hwp.paragraphs()
        non_empty = [p for p in paragraphs if p.strip()]
        assert len(non_empty) > 0
        assert len(non_empty) < len(paragraphs), "빈 문단이 있어야 정상 (HWP 특성)"

    def test_repr_format(self, parsed_hwp):
        r = repr(parsed_hwp)
        assert r.startswith("Document(")
        assert f"sections={parsed_hwp.section_count}" in r
        assert f"paragraphs={parsed_hwp.paragraph_count}" in r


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
