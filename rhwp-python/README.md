# rhwp — Python bindings

Python bindings for [rhwp](https://github.com/edwardkim/rhwp), a Rust-based parser and renderer for HWP/HWPX documents (Korean word processor format, 한컴오피스).

> **Status**: Phase 1 in progress. API surface is incrementally rolled out stage-by-stage.

## Requirements

- **Rust 1.83+** (PyO3 0.28 MSRV). The root `rhwp` crate follows upstream stable; CI builds with `dtolnay/rust-toolchain@stable`
- Python 3.9+ (abi3-py39 wheel covers all later 3.x versions)
- `maturin >= 1.13` (required by PyO3 0.28)

## Development install

```bash
cd rhwp-python
python -m venv .venv
source .venv/bin/activate
pip install maturin
maturin develop
```

## Usage

```python
import rhwp

print(rhwp.version())              # 0.1.0 — this Python package
print(rhwp.rhwp_core_version())    # Rust core version (e.g. 0.7.3)

# Parse HWP / HWPX
doc = rhwp.parse("report.hwp")
print(doc.section_count, doc.paragraph_count, doc.page_count)
print(doc.extract_text()[:500])
paragraphs: list[str] = doc.paragraphs()

# SVG / PDF rendering
svg_page0: str = doc.render_svg(page=0)
all_svgs: list[str] = doc.render_all_svg()
doc.export_svg("output/", prefix="page")        # writes page_001.svg, page_002.svg, ...
pdf_bytes: bytes = doc.render_pdf()
doc.export_pdf("output.pdf")
```

## LangChain integration

Optional extras installs `langchain-core` only:

```bash
pip install rhwp[langchain]
```

```python
from rhwp.integrations.langchain import HwpLoader

# Whole document as one Document (default)
docs = HwpLoader("report.hwp").load()

# One Document per paragraph (for RAG chunking)
docs = HwpLoader("report.hwp", mode="paragraph").load()

# Plugs into standard LangChain pipelines
from langchain_text_splitters import RecursiveCharacterTextSplitter
chunks = RecursiveCharacterTextSplitter(chunk_size=500).split_documents(docs)
```

Metadata preserved on every Document: `source`, `section_count`, `paragraph_count`,
`page_count`, `rhwp_version`, plus `paragraph_index` in paragraph mode.

## License

MIT. See [LICENSE](LICENSE).
