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

## Usage (Stage 1 scope)

```python
import rhwp

print(rhwp.version())              # 0.1.0 — this Python package
print(rhwp.rhwp_core_version())    # Rust core version (e.g. 0.7.3)
```

Parsing / rendering / LangChain integration APIs land in subsequent stages.

## License

MIT. See [LICENSE](LICENSE).
