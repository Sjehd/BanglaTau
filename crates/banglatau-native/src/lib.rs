pub mod core;

#[cfg(feature = "pyo3")]
mod pyo3_bindings {
    use pyo3::prelude::*;
    use pyo3::types::{PyDict, PyList, PyString};

    use crate::core::{
        canonical_sha256_lines, compute_cmi, merkle_root_hex, normalize_banglish_token,
        normalize_unicode_nfc, segment_bengali_latin,
    };

    #[pyfunction]
    fn py_normalize_unicode_nfc(text: &str) -> String {
        normalize_unicode_nfc(text)
    }

    #[pyfunction]
    fn py_segment_bengali_latin(py: Python<'_>, text: &str) -> PyResult<Py<PyList>> {
        let tokens = segment_bengali_latin(text);
        let items: Vec<(String, &str)> = tokens;
        Ok(PyList::new(py, items)?.into())
    }

    #[pyfunction]
    fn py_compute_cmi(py: Python<'_>, text: &str) -> PyResult<Py<PyDict>> {
        let result = compute_cmi(text);
        let dict = PyDict::new(py);
        dict.set_item("cmi", result.cmi)?;
        dict.set_item("bn_ratio", result.bn_ratio)?;
        dict.set_item("la_ratio", result.la_ratio)?;
        Ok(dict.into())
    }

    #[pyfunction]
    fn py_normalize_banglish_token(token: &str) -> String {
        normalize_banglish_token(token)
    }

    #[pyfunction]
    fn py_canonical_sha256_lines(py: Python<'_>, lines: Vec<String>) -> PyResult<Py<PyList>> {
        let hashes = canonical_sha256_lines(&lines);
        Ok(PyList::new(py, hashes)?.into())
    }

    #[pyfunction]
    fn py_merkle_root_hex(py: Python<'_>, hashes: Vec<String>) -> Py<PyString> {
        let root = merkle_root_hex(&hashes);
        PyString::new(py, &root).into()
    }

    #[pyfunction]
    fn active_backend() -> &'static str {
        "rust"
    }

    #[pyfunction]
    fn version() -> &'static str {
        env!("CARGO_PKG_VERSION")
    }

    #[pymodule]
    fn banglatau_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(py_normalize_unicode_nfc, m)?)?;
        m.add_function(wrap_pyfunction!(py_segment_bengali_latin, m)?)?;
        m.add_function(wrap_pyfunction!(py_compute_cmi, m)?)?;
        m.add_function(wrap_pyfunction!(py_normalize_banglish_token, m)?)?;
        m.add_function(wrap_pyfunction!(py_canonical_sha256_lines, m)?)?;
        m.add_function(wrap_pyfunction!(py_merkle_root_hex, m)?)?;
        m.add_function(wrap_pyfunction!(active_backend, m)?)?;
        m.add_function(wrap_pyfunction!(version, m)?)?;
        Ok(())
    }
}
