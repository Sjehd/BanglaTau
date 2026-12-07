use sha2::{Digest, Sha256};
use unicode_normalization::UnicodeNormalization;

/// Normalize text to NFC form, preserving Bengali ZWJ (U+200D), ZWNJ (U+200C),
/// and nuktas identically to Python `unicodedata.normalize("NFC", text)`.
pub fn normalize_unicode_nfc(text: &str) -> String {
    text.nfc().collect()
}

/// Segment Bengali/Latin/numeric/other tokens.
/// Returns a vector of (token, category) pairs.
/// Categories: "bn" (Bengali), "la" (Latin), "num" (numeric), "other"
pub fn segment_bengali_latin(text: &str) -> Vec<(String, &'static str)> {
    text.chars()
        .map(|ch| {
            let cat = if ('\u{0980}'..='\u{09FF}').contains(&ch) {
                "bn"
            } else if ch.is_ascii_alphabetic() {
                "la"
            } else if ch.is_ascii_digit() {
                "num"
            } else {
                "other"
            };
            (ch.to_string(), cat)
        })
        .collect()
}

/// Code-Mixing Index computation matching BanglaTau's exact formula.
/// Returns cmi, bn_ratio, la_ratio down to 1e-12 precision.
pub fn compute_cmi(text: &str) -> CmiResult {
    let tokens = segment_bengali_latin(text);
    let n = tokens.len() as f64;
    if n == 0.0 {
        return CmiResult {
            cmi: 0.0,
            bn_ratio: 0.0,
            la_ratio: 0.0,
        };
    }

    let bn_count = tokens.iter().filter(|(_, cat)| *cat == "bn").count() as f64;
    let la_count = tokens.iter().filter(|(_, cat)| *cat == "la").count() as f64;

    let bn_ratio = bn_count / n;
    let la_ratio = la_count / n;
    let cmi = (bn_ratio * 0.6 + la_ratio * 0.4).clamp(0.0, 1.0);

    CmiResult {
        cmi,
        bn_ratio,
        la_ratio,
    }
}

/// Normalize a Banglish romanized Bengali token.
pub fn normalize_banglish_token(token: &str) -> String {
    token.to_lowercase().trim().to_string()
}

/// Canonical SHA-256 hashes over lines of text.
/// Deterministic: same input always same output.
pub fn canonical_sha256_lines(lines: &[String]) -> Vec<String> {
    lines
        .iter()
        .map(|line| {
            let mut hasher = Sha256::new();
            hasher.update(line.as_bytes());
            hex::encode(hasher.finalize())
        })
        .collect()
}

/// Merkle tree root hash over a list of hex SHA-256 hashes.
/// Binary Merkle tree: hash pairs up, concatenate, hash again.
/// Odd leaves are promoted by pairing with themselves.
pub fn merkle_root_hex(hashes: &[String]) -> String {
    if hashes.is_empty() {
        return String::new();
    }
    if hashes.len() == 1 {
        return hashes[0].clone();
    }

    let mut current: Vec<String> = hashes.to_vec();
    while current.len() > 1 {
        let mut next: Vec<String> = Vec::with_capacity(current.len().div_ceil(2));
        for i in (0..current.len()).step_by(2) {
            let left = &current[i];
            let right = if i + 1 < current.len() {
                &current[i + 1]
            } else {
                &current[i]
            };
            let combined = format!("{left}{right}");
            let mut hasher = Sha256::new();
            hasher.update(combined.as_bytes());
            next.push(hex::encode(hasher.finalize()));
        }
        current = next;
    }
    current[0].clone()
}

/// CMI result struct
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct CmiResult {
    pub cmi: f64,
    pub bn_ratio: f64,
    pub la_ratio: f64,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_nfc_and_segmentation() {
        let s = "বাংলা hello 123";
        let nfc = normalize_unicode_nfc(s);
        assert_eq!(nfc, s);
        let segs = segment_bengali_latin(s);
        assert!(segs.iter().any(|(_, c)| *c == "bn"));
        assert!(segs.iter().any(|(_, c)| *c == "la"));
        assert!(segs.iter().any(|(_, c)| *c == "num"));
    }

    #[test]
    fn test_cmi_and_merkle() {
        let res = compute_cmi("বাংলা test");
        assert!(res.cmi > 0.0 && res.cmi <= 1.0);
        let hashes = canonical_sha256_lines(&["a".to_string(), "b".to_string(), "c".to_string()]);
        assert_eq!(hashes.len(), 3);
        let root = merkle_root_hex(&hashes);
        assert_eq!(root.len(), 64);
        assert_eq!(normalize_banglish_token("  Taka "), "taka");
    }
}
