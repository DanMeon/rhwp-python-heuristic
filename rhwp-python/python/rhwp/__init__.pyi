"""rhwp — HWP/HWPX parser and renderer (Korean word processor format)."""

__all__ = [
    "Document",
    "parse",
    "rhwp_core_version",
    "version",
]

def version() -> str:
    """rhwp Python 패키지 버전 (예: "0.1.0")."""
    ...

def rhwp_core_version() -> str:
    """rhwp Rust 코어 버전 (예: "0.7.3")."""
    ...

def parse(path: str) -> Document:
    """HWP5 또는 HWPX 파일을 파싱하여 Document 반환.

    Args:
        path: HWP 또는 HWPX 파일 경로.

    Returns:
        파싱된 Document.

    Raises:
        OSError: 파일을 열 수 없을 때.
        ValueError: 파일 포맷이 유효하지 않을 때.
    """
    ...

class Document:
    """파싱된 HWP/HWPX 문서.

    직접 생성자를 호출하거나 :func:`parse` 를 사용할 수 있다.
    """

    section_count: int
    """섹션 수."""

    paragraph_count: int
    """전체 섹션에 걸친 총 문단 수."""

    page_count: int
    """페이지네이션 후 총 페이지 수."""

    def __init__(self, path: str) -> None:
        """HWP/HWPX 파일 경로로부터 파싱.

        Raises:
            OSError: 파일을 열 수 없을 때.
            ValueError: 파일 포맷이 유효하지 않을 때.
        """
        ...

    def extract_text(self) -> str:
        """전체 문서의 텍스트를 개행으로 연결해 반환 (빈 문단 제외)."""
        ...

    def paragraphs(self) -> list[str]:
        """모든 문단의 텍스트 리스트 (빈 문단 포함, len == paragraph_count)."""
        ...

    def __repr__(self) -> str: ...
