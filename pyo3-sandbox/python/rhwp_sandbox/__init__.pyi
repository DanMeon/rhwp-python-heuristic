"""PyO3 기반 rhwp HWP 파서 sandbox."""

__all__ = [
    "version",
    "rhwp_version",
    "parse",
    "Document",
]


def version() -> str:
    """sandbox 자체 버전 (예: "0.0.1")."""
    ...


def rhwp_version() -> str:
    """백엔드 rhwp 코어 버전 (예: "0.7.3")."""
    ...


def parse(path: str) -> Document:
    """HWP / HWPX 파일을 파싱하여 Document 반환.

    Raises:
        OSError: 파일을 열 수 없을 때
        ValueError: 파일 포맷이 유효하지 않을 때
    """
    ...


class Document:
    """파싱된 HWP/HWPX 문서."""

    section_count: int
    """섹션 수."""

    paragraph_count: int
    """전체 섹션에 걸친 총 문단 수."""

    page_count: int
    """페이지네이션 후 총 페이지 수."""

    def __init__(self, path: str) -> None:
        """HWP / HWPX 파일 경로로부터 문서를 파싱.

        Raises:
            OSError: 파일을 열 수 없을 때
            ValueError: 파일 포맷이 유효하지 않을 때
        """
        ...

    def extract_text(self) -> str:
        """모든 섹션·문단의 텍스트를 개행으로 이어붙인 문자열 반환.

        빈 문단은 제외한다.
        """
        ...

    def paragraphs(self) -> list[str]:
        """모든 섹션에 걸친 문단 텍스트 리스트.

        빈 문단도 포함한 raw 리스트 (len == paragraph_count).
        """
        ...

    def render_svg(self, page: int) -> str:
        """특정 페이지를 SVG 문자열로 렌더링.

        Args:
            page: 0-based 페이지 번호

        Raises:
            ValueError: 페이지 번호 범위를 벗어났거나 렌더링 실패
        """
        ...

    def render_all_svg(self) -> list[str]:
        """모든 페이지를 SVG 문자열 리스트로 렌더링 (길이 == page_count)."""
        ...

    def export_svg(self, output_dir: str, prefix: str | None = None) -> list[str]:
        """모든 페이지를 SVG 파일로 저장.

        출력 디렉토리는 자동 생성된다. 파일명은 `{prefix}_{NNN}.svg` 형식
        (단일 페이지 문서는 `{prefix}.svg`). prefix 기본값은 "page".

        Returns:
            저장된 파일 경로 리스트
        """
        ...

    def render_pdf(self) -> bytes:
        """전체 문서를 PDF 바이트로 렌더링.

        내부적으로 각 페이지를 SVG로 렌더링 후 usvg + pdf-writer로 결합한다.
        """
        ...

    def export_pdf(self, output_path: str) -> int:
        """render_pdf() 결과를 파일로 저장.

        Returns:
            저장된 PDF 바이트 수
        """
        ...

    def __repr__(self) -> str: ...
