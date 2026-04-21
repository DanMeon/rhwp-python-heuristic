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

    def __repr__(self) -> str: ...
