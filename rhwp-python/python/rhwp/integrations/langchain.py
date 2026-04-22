"""LangChain DocumentLoader — HWP / HWPX 를 Document 리스트로 로딩.

설치:
    pip install rhwp[langchain]

사용:
    from rhwp.integrations.langchain import HwpLoader

    loader = HwpLoader("report.hwp", mode="paragraph")
    docs = loader.load()
"""

from collections.abc import Iterator
from typing import Literal

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

import rhwp

LoadMode = Literal["single", "paragraph"]


class HwpLoader(BaseLoader):
    """HWP / HWPX 파일을 LangChain Document 리스트로 로딩.

    Args:
        path: HWP5 또는 HWPX 파일 경로.
        mode: 로딩 전략.
            - ``"single"``    : 전체 문서를 단일 Document 로 (기본)
            - ``"paragraph"`` : 문단별 Document (RAG 청킹에 유용)

    Raises:
        ValueError: ``mode`` 값이 유효하지 않거나, 파일 포맷이 유효하지 않을 때
            (``.load()`` 호출 시).
        FileNotFoundError: 파일이 존재하지 않을 때 (``.load()`` 호출 시).
        OSError: 그 외 I/O 오류 (``.load()`` 호출 시).
    """

    def __init__(self, path: str, *, mode: LoadMode = "single") -> None:
        if mode not in ("single", "paragraph"):
            raise ValueError(f"mode 는 'single' 또는 'paragraph' 여야 합니다: {mode!r}")
        self.path = path
        self.mode: LoadMode = mode

    def load(self) -> list[Document]:
        doc = rhwp.parse(self.path)
        base_metadata = {
            "source": self.path,
            "section_count": doc.section_count,
            "paragraph_count": doc.paragraph_count,
            "page_count": doc.page_count,
            "rhwp_version": rhwp.rhwp_core_version(),
        }

        if self.mode == "single":
            return [
                Document(
                    page_content=doc.extract_text(),
                    metadata=base_metadata,
                )
            ]

        # * paragraph 모드 — 빈 문단 제외 + 원본 인덱스 보존
        return [
            Document(
                page_content=para,
                metadata={**base_metadata, "paragraph_index": idx},
            )
            for idx, para in enumerate(doc.paragraphs())
            if para.strip()
        ]

    def lazy_load(self) -> Iterator[Document]:
        """BaseLoader 표준 시그니처. rhwp 파싱은 빠르므로 즉시 yield."""
        yield from self.load()
