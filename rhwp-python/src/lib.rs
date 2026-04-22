use pyo3::prelude::*;

mod version;

#[pymodule]
fn _rhwp(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(version::version, m)?)?;
    m.add_function(wrap_pyfunction!(version::rhwp_core_version, m)?)?;
    Ok(())
}
