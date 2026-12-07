#![cfg_attr(feature = "pyo3", pyo3::export)]

use pyo3::prelude::*;

use crate::core::{compute_cmi, canonical_sha256_lines, merkle_root_hex, normalize_banglish_token, normalize_unicode_nfc, segment_bengali_latin, CmiResult};

#[pyo3::pylib]
mod pyo3_module {

    use super::*;

    #[pyfn]
    fn normalize_unicode_nfc(text: String) -> String {
        normalize_unicode_nfc(&text)
    }

    #[pyfn]
    fn segment_bengali_latin(text: String) -> PyObject {
        let tokens = segment_bengali_latin(&text);
        // Convert to Python list of tuples
        pyo3::types::PyList::new(py03, &tokens.iter().map(|(t, c)| (t.clone(), *c as i32)).collect::<Vec<_>>()).expect("failed to create PyList")
    }

    #[pyfn]
    fn compute_cmi(text: String) -> PyObject {
        let result = compute_cmi(&text);
        // Return as dict
        PyDict::new(
            py03,
            &[("cmi", result.cmi), ("bn_ratio", result.bn_ratio), ("la_ratio", result.la_ratio)]
        ).expect("failed to create PyDict")
    }

    #[pyfn]
    fn normalize_banglish_token(token: String) -> String {
        normalize_banglish_token(&token)
    }

    #[pyfn]
    fn canonical_sha256_lines(lines: PyObject) -> PyObject {
        let lines_list = py03.extract::<Vec<String>>(&lines).expect("failed to extract lines");
        let hashes = canonical_sha256_lines(&lines_list);
        PyList::new(py03, &hashes).expect("failed to create PyList")
    }

    #[pyfn]
    fn merkle_root_hex(hashes: PyObject) -> PyObject {
        let hash_list = py03.extract::<Vec<String>>(&hashes).expect("failed to extract hashes");
        let root = merkle_root_hex(&hash_list);
        PyString::new(py03, &root).expect("failed to create PyString")
    }

}

/// Expose backend status
#[pyo3::pylib]
fn active_backend() -> String {
    // In production, would check if Rust module loaded successfully
    "rust" // simplified: assume Rust available when this lib is imported
}

/// Expose version
#[pyo3::pylib]
fn version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}
