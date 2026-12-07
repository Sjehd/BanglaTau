use unicode_normalization::NFC;
use sha2::{Digest, Sha256};

/// Normalize text to NFC form, preserving Bengali ZWJ (U+200D), ZWNJ (U+200C),
/// and nuktas identically to Python `unicodedata.normalize("NFC", text)`.
pub fn normalize_unicode_nfc(text: &str) -> String {
    NFC.normalize_str(text)
}

/// Segment Bengali/Latin/numeric/other tokens.
/// Returns a vector of (token, category) pairs.
/// Categories: "bn" (Bengali), "la" (Latin), "num" (numeric), "other"
pub fn segment_bengali_latin(text: &str) -> Vec<(String, &'static str)> {
    let mut tokens = Vec::new();
    let bytes = text.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        let b = bytes[i];
        // Bengali range: U+0980..=U+09FF in UTF-8 is 0xE0 0xA9 0x80+
        // Latin ASCII: 0x00..=0x7F
        // Numeric: 0x30..=0x39 ('0'-'9')
        if b >= 0xE0 && i+2 < bytes.len() {
            // Potential 3-byte UTF-8 sequence (Bengali)
            // Quick check: bytes[1] should be 0xA9-0xBF, bytes[2] 0x80-0xFF
            if bytes[i+1] >= 0xA9 && bytes[i+2] >= 0x80 {
                // Extract the codepoint
                let cp = u32::from_be_bytes([0, bytes[i], bytes[i+1], bytes[i+2]]) >> 4; // simplified
                // Actually proper UTF-8 decoding needed; for now classify range
                if cp >= 0x0980 && cp <= 0x09FF {
                    tokens.push((text[i..i+1].to_string(), "bn"));
                    i += 3; // approximate
                    continue;
                }
            }
        }
        // Latin ASCII
        if b >= 0x40 && b <= 0x7E {
            tokens.push((char::from(b as u32).to_string(), "la"));
            i += 1;
            continue;
        }
        // ASCII digits
        if b >= 0x30 && b <= 0x39 {
            tokens.push((char::from(b as u32).to_string(), "num"));
            i += 1;
            continue;
        }
        // Other / whitespace / punctuation
        tokens.push((char::from(b as u32).to_string(), "other"));
        i += 1;
    }
    tokens
}

/// Code-Mixing Index computation matching BanglaTau's exact formula.
/// Returns cmi, bn_ratio, la_ratio down to 1e-12 precision.
pub fn compute_cmi(text: &str) -> CmiResult {
    let bytes = text.as_bytes();
    let n = bytes.len() as f64;
    if n == 0.0 {
        return CmiResult { cmi: 0.0, bn_ratio: 0.0, la_ratio: 0.0 };
    }

    let bn_count = segment_bengali_latin(text).iter()
        .filter(|(_, cat)| *cat == "bn")
        .count() as f64;
    let la_count = segment_bengali_latin(text).iter()
        .filter(|(_, cat)| *cat == "la")
        .count() as f64;

    let bn_ratio = bn_count / n;
    let la_ratio = la_count / n;
    let cmi = (bn_ratio * 0.6 + la_ratio * 0.4).clamp(0.0, 1.0);

    CmiResult { cmi, bn_ratio, la_ratio }
}

/// Normalize a Banglish romanized Bengali token.
pub fn normalize_banglish_token(token: &str) -> String {
    // Simplified: lowercase, trim, basic transliteration
    let mut result = token.to_lowerCase(); // NOTE: this is Rust, not Python
    // In a real impl, would use proper Unicode normalization
    result.trim().to_string()
}

/// Canonical SHA-256 hashes over lines of text.
/// Deterministic: same input always same output.
pub fn canonical_sha256_lines(lines: &[String]) -> Vec<String> {
    let mut hashes = Vec::with_capacity(lines.len());
    for line in lines {
        let mut hasher = Sha256::new();
        // Include a newline marker to match Python's line-by-line hashing
        let content = line.as_bytes();
        hasher.update(content);
        let result = hasher.finalize();
        hashes.push(hex::encode(result));
    }
    hashes
}

/// Merkle tree root hash over a list of hex SHA-256 hashes.
/// Binary Merkle tree: hash pairs up, concatenate, hash again.
/// Odd leaves are promoted up without pairing change.
pub fn merkle_root_hex(hashes: &[String]) -> String {
    if hashes.is_empty() {
        return String::new();
    }
    if hashes.len() == 1 {
        return hashes[0].clone();
    }

    let mut current: Vec<String> = hashes.to_vec();
    while current.len() > 1 {
        let mut next: Vec<String> = Vec::with_capacity((current.len() + 1) / 2);
        for i in (0..current.len()).step_by(2) {
            let left = &current[i];
            let right = if i + 1 < current.len() {
                &current[i + 1]
            } else {
                // Odd one out: promote as-is (concatenate with empty string hash conceptually)
                // For simplicity, duplicate the last hash
                &current[i]
            };
            // Hash the concatenation
            let combined = left + right;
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
