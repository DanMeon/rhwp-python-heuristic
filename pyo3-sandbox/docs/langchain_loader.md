# LangChain DocumentLoader 통합 데모

`rhwp_sandbox`를 LangChain RAG 파이프라인에 연결하는 실제 구현과 실행 결과.

**배경**: 이슈 #227에서 언급한 "LangChain / LlamaIndex HWP 로더 부재" 문제를 직접 메꾸는 **실증 코드**.

---

## 1. 배경

### 현재 LangChain 생태계의 HWP 공백

| 포맷 | LangChain Loader | 상태 |
|------|-----------------|------|
| PDF | `PyPDFLoader`, `PDFMinerLoader`, `PyMuPDFLoader` | ✓ 다수 |
| DOCX | `Docx2txtLoader`, `UnstructuredWordDocumentLoader` | ✓ |
| HTML | `BSHTMLLoader`, `UnstructuredHTMLLoader` | ✓ |
| CSV | `CSVLoader` | ✓ |
| **HWP / HWPX** | **없음** | ✗ |

공공기관·대학·법률·의료 등 한국어 비즈니스 문서의 상당수가 HWP 포맷이지만, LangChain·LlamaIndex·Unstructured·LlamaParse 모두 미지원. 실무에서 한국어 RAG를 구축할 때 가장 자주 막히는 지점이 바로 이 HWP 로더 부재.

### rhwp_sandbox로 메울 수 있는 이유

- `BaseLoader` 인터페이스 구현이 30줄 남짓
- 파싱 속도(100ms대)가 OpenAI 임베딩·벡터DB 색인 속도 대비 무시 가능
- HWPX까지 커버 → 현재 한컴 오피스의 기본 저장 포맷 대응

## 2. 구현

전체 코드: [langchain_loader.py](../langchain_loader.py)

```python
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
import rhwp_sandbox

class HwpLoader(BaseLoader):
    """HWP / HWPX 파일을 LangChain Document 리스트로 로딩."""

    def __init__(self, path: str, *, mode: Literal["single", "paragraph"] = "single"):
        if mode not in ("single", "paragraph"):
            raise ValueError(f"invalid mode: {mode!r}")
        self.path = path
        self.mode = mode

    def load(self) -> list[Document]:
        doc = rhwp_sandbox.parse(self.path)
        base = {
            "source": self.path,
            "section_count": doc.section_count,
            "paragraph_count": doc.paragraph_count,
            "page_count": doc.page_count,
            "rhwp_version": rhwp_sandbox.rhwp_version(),
        }

        if self.mode == "single":
            return [Document(page_content=doc.extract_text(), metadata=base)]

        return [
            Document(
                page_content=para,
                metadata={**base, "paragraph_index": i},
            )
            for i, para in enumerate(doc.paragraphs())
            if para.strip()
        ]

    def lazy_load(self) -> Iterator[Document]:
        yield from self.load()
```

**총 30줄.** `BaseLoader` 상속 + `load()` + `lazy_load()` 구현이 전부.

## 3. 사용법

### 3.1 기본 로드 (single 모드)

전체 문서를 하나의 `Document`로 반환. 제일 간단한 패턴.

```python
from langchain_loader import HwpLoader

loader = HwpLoader("report.hwp")
docs = loader.load()

print(len(docs))            # 1
print(len(docs[0].page_content))  # 문서 전체 길이
print(docs[0].metadata)
# {
#   'source': 'report.hwp',
#   'section_count': 3,
#   'paragraph_count': 921,
#   'page_count': 74,
#   'rhwp_version': '0.7.3',
# }
```

### 3.2 문단별 로드 (paragraph 모드)

각 문단을 독립 `Document`로 반환. **RAG 청킹 전략으로 의미 단위 분할이 필요할 때** 유용.

```python
loader = HwpLoader("report.hwp", mode="paragraph")
docs = loader.load()

print(len(docs))  # 571 (aift.hwp 기준, 빈 문단 제외)
print(docs[0].metadata["paragraph_index"])  # 0
```

### 3.3 실제 RAG 파이프라인

LangChain 표준 청킹 → 임베딩 → 벡터DB 흐름.

```python
from langchain_loader import HwpLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 1. 로드
loader = HwpLoader("report.hwp")
docs = loader.load()

# 2. 청킹
splitter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=50,
    separators=["\n\n", "\n", ". ", " ", ""],
)
chunks = splitter.split_documents(docs)

# 3. 임베딩 + 벡터DB (예: FAISS + OpenAI)
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS

embeddings = OpenAIEmbeddings()
vectorstore = FAISS.from_documents(chunks, embeddings)

# 4. 검색 + QA
retriever = vectorstore.as_retriever()
# → RetrievalQA 체인 구성
```

## 4. 실행 결과 — demo_rag.py

[demo_rag.py](../demo_rag.py) 실행 결과 (aift.hwp, 5.5MB, 921문단, 74페이지):

### 시나리오 A: single 모드

```
Document 개수: 1
page_content 길이: 27,666자
metadata: {
    'source': '.../aift.hwp',
    'section_count': 3,
    'paragraph_count': 921,
    'page_count': 74,
    'rhwp_version': '0.7.3',
}
처음 200자:   * 사업계획서 제출 시 상기 문구 삭제
목  차
1. 과제의 필요성
  ...
```

### 시나리오 B: paragraph 모드

```
Document 개수: 571          # 빈 문단 제외 (전체 921 중)
첫 Document metadata: {
    ...,
    'paragraph_index': 0,
}
```

### 시나리오 C: RAG 청킹

```
1. 로드: 1개 Document
2. 청킹: 64개 chunk (chunk_size=500, overlap=50)
   chunk 길이 통계: min=217, max=497, avg=450
3. 메타데이터 전파 확인 (첫 chunk): { 원본 metadata 유지 }
```

- `RecursiveCharacterTextSplitter`가 **메타데이터를 자동으로 청크에 전파**
- 청크 평균 길이 450자로 chunk_size=500에 근접 (청킹 전략이 잘 작동)

### 시나리오 D: lazy_load

`BaseLoader.lazy_load()` 표준 인터페이스 동작 확인. 메모리 효율적인 스트리밍 패턴에 사용 가능.

## 5. 메타데이터 설계 의도

| 키 | 용도 |
|----|------|
| `source` | 원본 파일 경로 — LangChain 표준 (검색 결과에서 출처 추적) |
| `section_count` | 문서 규모 파악 |
| `paragraph_count` | 문서 규모 파악 |
| `page_count` | 인쇄/페이지별 참조 시 유용 |
| `rhwp_version` | 파서 버전 추적 — 재파싱 필요 시점 판단 |
| `paragraph_index` | paragraph 모드에서만, 원문 순서 복원용 |

**설계 원칙**: 검색 결과의 **출처 추적 가능성**이 RAG 시스템의 신뢰성을 좌우하므로, 메타데이터는 최소한이지만 추적 가능한 정보를 보장.

## 6. 의의

### 6.1 실증된 사실

- `BaseLoader` 구현 30줄로 HWP → LangChain 파이프라인 연결 가능
- HWP5 + HWPX 둘 다 동일 인터페이스로 지원
- 메타데이터가 청킹 단계까지 올바르게 전파됨
- 한글 인코딩 문제 없음

### 6.2 기존 대안 대비

| 방법 | 한계 |
|------|------|
| pyhwp + LangChain 직접 래핑 | HWP5만, 파싱 6초/문서, HWPX 미지원 |
| pyhwpx + LangChain | Windows + 한컴오피스 필수 → Linux 서버 불가 |
| Unstructured / LlamaParse | HWP 자체 미지원 |
| **rhwp_sandbox + HwpLoader** | **HWP5 + HWPX, 100ms, 크로스플랫폼** |

### 6.3 Phase 1 공식 구현 시 고려사항

이 데모는 Phase 1 공식 패키지에서 다음과 같이 통합될 수 있음:

```python
# 옵션 1: 선택적 의존성으로 서브모듈 제공
pip install rhwp[langchain]
# → from rhwp.integrations.langchain import HwpLoader

# 옵션 2: 별도 패키지
pip install langchain-rhwp
# → from langchain_rhwp import HwpLoader

# 옵션 3: 문서·예제로만 제공 (본 sandbox 방식)
# → 사용자가 복사해서 커스터마이징
```

메인테이너 결정사항. 의존성 무게를 고려하면 옵션 1 또는 3이 현실적.

## 7. 자동화된 검증 (pytest)

로더 동작을 pytest 29건으로 검증. 실행: `pytest tests/test_langchain_loader.py -v`

| 클래스 | 건수 | 검증 내용 |
|-------|-----|---------|
| `TestConstruction` | 5 | 모드 기본값, 유효/무효 mode 값 |
| `TestSingleMode` | 6 | 반환 타입·개수·page_content·메타데이터 키·값 |
| `TestParagraphMode` | 7 | Document 개수·paragraph_index·원본과의 일치·오름차순·빈 문단 제외 |
| `TestHwpxFormat` | 2 | HWPX 포맷 single/paragraph 모드 |
| `TestLazyLoad` | 3 | iterator 프로토콜, load()와 동일 결과 |
| `TestErrors` | 2 | 파일 없음 → OSError / 잘못된 포맷 → ValueError |
| `TestTextSplitterIntegration` | 4 | 청크 분할, 크기 상한, 메타데이터 전파, paragraph_index 보존 |

모두 실제 `samples/aift.hwp` + `samples/table-vpos-01.hwpx`에 대해 assertion 기반으로 검증.

## 8. 제한사항

1. **단일 파일 로드만** — `DirectoryLoader` 스타일의 다중 파일 일괄 로드는 미구현 (LangChain 기본 `DirectoryLoader` + `HwpLoader` 조합으로 가능)
2. **SVG/PDF → 멀티모달 Document** 미지원 — 이미지가 있는 HWP의 경우 이미지 정보는 로스됨 (텍스트만)
3. **표 구조 보존 안 됨** — 현재 `extract_text()` / `paragraphs()`가 플레인 텍스트 반환. 표를 tabular 형태로 보존하려면 추가 API 필요
4. **실제 임베딩·벡터DB 호출은 미포함** — API 키 의존성 없이 데모 진행을 위해 "다음 단계는 이렇게" 정도로만 표시

## 참고

- LangChain 로더 구현: [langchain_loader.py](../langchain_loader.py)
- pytest 스위트: [tests/test_langchain_loader.py](../tests/test_langchain_loader.py)
- 데모 스크립트: [demo_rag.py](../demo_rag.py)
- PyO3 sandbox 구현: [src/lib.rs](../src/lib.rs)
- pyhwp 비교: [pyhwp_comparison.md](pyhwp_comparison.md)
- GitHub Issue: [#227 PyO3 Python 바인딩 + PyPI 배포 제안](https://github.com/edwardkim/rhwp/issues/227)
