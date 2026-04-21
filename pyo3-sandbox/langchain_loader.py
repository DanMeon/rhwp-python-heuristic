"""LangChain DocumentLoader 구현 — rhwp_sandbox 기반.

이 파일은 sandbox 데모용이다. 실제 Phase 1 패키지에서는
`rhwp.langchain` 같은 선택적 서브모듈로 통합될 수 있다.

사용 예:
    from langchain_loader import HwpLoader
    loader = HwpLoader("sample.hwp", mode="paragraph")
    docs = loader.load()
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Literal

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

import rhwp_sandbox

LoadMode = Literal["single", "paragraph"]


class HwpLoader(BaseLoader):
    """HWP / HWPX 파일을 LangChain Document 리스트로 로딩.

    Args:
        path: HWP5 또는 HWPX 파일 경로
        mode: 로딩 전략
            - "single"   : 전체 문서를 단일 Document로 (기본)
            - "paragraph": 문단별 Document (RAG 청킹에 유용)

    Raises:
        OSError: 파일을 열 수 없을 때
        ValueError: 파일 포맷이 유효하지 않을 때 / 잘못된 mode
    """

    def __init__(self, path: str, *, mode: LoadMode = "single") -> None:
        if mode not in ("single", "paragraph"):
            raise ValueError(
                f"mode는 'single' 또는 'paragraph'여야 합니다: {mode!r}"
            )
        self.path = path
        self.mode: LoadMode = mode

    def load(self) -> list[Document]:
        doc = rhwp_sandbox.parse(self.path)
        base_metadata = {
            "source": self.path,
            "section_count": doc.section_count,
            "paragraph_count": doc.paragraph_count,
            "page_count": doc.page_count,
            "rhwp_version": rhwp_sandbox.rhwp_version(),
        }

        if self.mode == "single":
            return [
                Document(
                    page_content=doc.extract_text(),
                    metadata=base_metadata,
                )
            ]

        # paragraph 모드
        return [
            Document(
                page_content=para,
                metadata={**base_metadata, "paragraph_index": idx},
            )
            for idx, para in enumerate(doc.paragraphs())
            if para.strip()
        ]

    def lazy_load(self) -> Iterator[Document]:
        """BaseLoader 요구 시그니처. rhwp_sandbox는 파싱이 빨라 즉시 yield."""
        yield from self.load()
