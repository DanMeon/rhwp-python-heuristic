use pyo3::exceptions::{PyIOError, PyValueError};
use pyo3::prelude::*;

#[pyfunction]
fn version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}

#[pyfunction]
fn rhwp_version() -> String {
    rhwp::version()
}

#[pyclass(name = "Document")]
struct PyDocument {
    inner: rhwp::model::document::Document,
}

#[pymethods]
impl PyDocument {
    #[new]
    fn new(path: &str) -> PyResult<Self> {
        let bytes = std::fs::read(path).map_err(|e| PyIOError::new_err(e.to_string()))?;
        let doc = rhwp::parse_document(&bytes)
            .map_err(|e| PyValueError::new_err(format!("parse failed: {e:?}")))?;
        Ok(PyDocument { inner: doc })
    }

    fn extract_text(&self) -> String {
        self.inner
            .sections
            .iter()
            .flat_map(|s| s.paragraphs.iter())
            .map(|p| p.text.as_str())
            .filter(|t| !t.is_empty())
            .collect::<Vec<_>>()
            .join("\n")
    }

    #[getter]
    fn section_count(&self) -> usize {
        self.inner.sections.len()
    }

    #[getter]
    fn paragraph_count(&self) -> usize {
        self.inner.sections.iter().map(|s| s.paragraphs.len()).sum()
    }

    fn paragraphs(&self) -> Vec<String> {
        self.inner
            .sections
            .iter()
            .flat_map(|s| s.paragraphs.iter())
            .map(|p| p.text.clone())
            .collect()
    }

    fn __repr__(&self) -> String {
        format!(
            "Document(sections={}, paragraphs={})",
            self.section_count(),
            self.paragraph_count()
        )
    }
}

#[pyfunction]
fn parse(path: &str) -> PyResult<PyDocument> {
    PyDocument::new(path)
}

#[pymodule]
fn rhwp_sandbox(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(version, m)?)?;
    m.add_function(wrap_pyfunction!(rhwp_version, m)?)?;
    m.add_function(wrap_pyfunction!(parse, m)?)?;
    m.add_class::<PyDocument>()?;
    Ok(())
}
