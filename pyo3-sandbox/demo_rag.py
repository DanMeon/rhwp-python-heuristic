"""LangChain 통합 데모 — HwpLoader + RecursiveCharacterTextSplitter 조합.

실행:
    .venv-pyo3/bin/python pyo3-sandbox/demo_rag.py
"""
from pathlib import Path

from langchain_loader import HwpLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE = REPO_ROOT / "samples" / "aift.hwp"


def demo_single_mode() -> None:
    print("=" * 60)
    print("시나리오 A: single 모드 (전체 문서 → 1개 Document)")
    print("=" * 60)

    loader = HwpLoader(str(SAMPLE))
    docs = loader.load()

    assert len(docs) == 1
    doc = docs[0]
    print(f"Document 개수: {len(docs)}")
    print(f"page_content 길이: {len(doc.page_content):,}자")
    print(f"metadata: {doc.metadata}")
    print(f"처음 200자: {doc.page_content[:200]}")
    print()


def demo_paragraph_mode() -> None:
    print("=" * 60)
    print("시나리오 B: paragraph 모드 (문단별 → N개 Document)")
    print("=" * 60)

    loader = HwpLoader(str(SAMPLE), mode="paragraph")
    docs = loader.load()

    print(f"Document 개수: {len(docs)}")
    print(f"첫 Document metadata: {docs[0].metadata}")
    print(f"첫 3개 문단 샘플:")
    for i, d in enumerate(docs[:3]):
        content = d.page_content
        if len(content) > 60:
            content = content[:60] + "..."
        print(f"  [{i}] {content}")
    print()


def demo_rag_chunking() -> None:
    print("=" * 60)
    print("시나리오 C: 실제 RAG 파이프라인 (로드 → 청킹 → 임베딩 준비)")
    print("=" * 60)

    loader = HwpLoader(str(SAMPLE))
    docs = loader.load()
    print(f"1. 로드: {len(docs)}개 Document")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    print(f"2. 청킹: {len(chunks)}개 chunk (chunk_size=500, overlap=50)")

    lens = [len(c.page_content) for c in chunks]
    print(f"   chunk 길이 통계: min={min(lens)}, max={max(lens)}, avg={sum(lens) // len(lens)}")

    print(f"3. 메타데이터 전파 확인 (첫 chunk): {chunks[0].metadata}")
    print()
    print("4. 다음 단계 (실제 구현 시):")
    print("   → embeddings = OpenAIEmbeddings().embed_documents([c.page_content for c in chunks])")
    print("   → vectorstore = FAISS.from_documents(chunks, embeddings)")
    print("   → retriever = vectorstore.as_retriever()")
    print("   → qa = RetrievalQA.from_chain_type(llm, retriever=retriever)")
    print()


def demo_lazy_load() -> None:
    print("=" * 60)
    print("시나리오 D: lazy_load (BaseLoader 표준)")
    print("=" * 60)

    loader = HwpLoader(str(SAMPLE), mode="paragraph")
    count = 0
    for doc in loader.lazy_load():
        count += 1
        if count >= 3:
            break
    print(f"lazy_load로 첫 3개 추출: OK (총 문단 중)")
    print()


def main() -> None:
    print(f"샘플 파일: {SAMPLE}")
    print(f"파일 크기: {SAMPLE.stat().st_size:,} 바이트")
    print()

    demo_single_mode()
    demo_paragraph_mode()
    demo_rag_chunking()
    demo_lazy_load()


if __name__ == "__main__":
    main()
