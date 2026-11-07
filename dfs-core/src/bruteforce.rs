use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rayon::iter::ParallelBridge;
use rayon::prelude::*;
use ring::digest;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::path::Path;

fn pow10(len: u32) -> Option<u64> {
    let mut acc: u64 = 1;
    for _ in 0..len {
        acc = acc.checked_mul(10)?;
    }
    Some(acc)
}

const DEFAULT_MAX_WORDLIST_BYTES: u64 = 2 * 1024 * 1024 * 1024; // 2 GB default

fn max_wordlist_bytes() -> u64 {
    std::env::var("DFS_MAX_WORDLIST_BYTES")
        .ok()
        .and_then(|s| s.trim().parse::<u64>().ok())
        .unwrap_or(DEFAULT_MAX_WORDLIST_BYTES)
}

fn digest_for_algo(algo: &str, data: &[u8]) -> Result<Vec<u8>, String> {
    match algo {
        "sha1" => Ok(digest::digest(&digest::SHA1_FOR_LEGACY_USE_ONLY, data)
            .as_ref()
            .to_vec()),
        "sha256" => Ok(digest::digest(&digest::SHA256, data).as_ref().to_vec()),
        "sha512" => Ok(digest::digest(&digest::SHA512, data).as_ref().to_vec()),
        _ => Err(format!("Unsupported algorithm: {algo}")),
    }
}

/// Refuse a wordlist the configured root does not contain.
///
/// *root* is ``DFS_WORDLIST_ROOT`` when it is set. A root that is set but
/// cannot be resolved is a refusal, not a skipped check: the old
/// ``if let (Ok(abs), Ok(root_abs))`` fell through on either failure, so a
/// typo, an unmounted path or a permission error silently disabled the
/// confinement the variable exists to provide — the misconfigured case looked
/// exactly like the secure one. ``dfs/core/path_safety.py`` treats an
/// unresolvable base the same way.
fn validate_wordlist_in(path: &str, root: Option<&str>) -> PyResult<File> {
    let p = Path::new(path);
    if let Some(root) = root {
        let root_abs = Path::new(root)
            .canonicalize()
            .map_err(|e| PyValueError::new_err(format!("wordlist root cannot be resolved: {e}")))?;
        let abs = p
            .canonicalize()
            .map_err(|e| PyValueError::new_err(format!("wordlist path cannot be resolved: {e}")))?;
        if !abs.starts_with(&root_abs) {
            return Err(PyValueError::new_err("wordlist path outside allowed root"));
        }
    }
    let meta = p
        .metadata()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    if !meta.is_file() {
        return Err(PyValueError::new_err("wordlist must be a regular file"));
    }
    if meta.len() > max_wordlist_bytes() {
        return Err(PyValueError::new_err("wordlist exceeds size limit"));
    }
    File::open(p).map_err(|e| PyValueError::new_err(e.to_string()))
}

fn validate_wordlist(path: &str) -> PyResult<File> {
    let root = std::env::var("DFS_WORDLIST_ROOT").ok();
    validate_wordlist_in(path, root.as_deref())
}

#[pyfunction]
pub fn bruteforce_numeric_pin(
    py: Python<'_>,
    target_hash_hex: &str,
    algo: &str,
    length: u32,
) -> PyResult<Option<String>> {
    if length == 0 || length > 12 {
        return Err(PyValueError::new_err("length must be between 1 and 12"));
    }

    let target = hex::decode(target_hash_hex).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let max = pow10(length).ok_or_else(|| PyValueError::new_err("length too large"))?;
    let width = length as usize;
    let algo = algo.to_string();

    py.detach(move || {
        let found = (0u64..max).into_par_iter().find_any(|candidate| {
            let pin = format!("{:0width$}", candidate, width = width);
            match digest_for_algo(&algo, pin.as_bytes()) {
                Ok(d) => d == target,
                Err(_) => false,
            }
        });

        match found {
            None => Ok(None),
            Some(n) => Ok(Some(format!("{:0width$}", n, width = width))),
        }
    })
}

#[pyfunction]
pub fn dictionary_attack(
    py: Python<'_>,
    target_hash_hex: &str,
    algo: &str,
    wordlist_path: &str,
) -> PyResult<Option<String>> {
    let target = hex::decode(target_hash_hex).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let file = validate_wordlist(wordlist_path)?;
    let algo = algo.to_string();

    py.detach(move || {
        let reader = BufReader::new(file);
        let found = reader.lines().par_bridge().find_any(|line| {
            let Ok(word) = line else { return false };
            let w = word.trim_end_matches(&['\r', '\n'][..]);
            if w.is_empty() {
                return false;
            }
            match digest_for_algo(&algo, w.as_bytes()) {
                Ok(d) => d == target,
                Err(_) => false,
            }
        });

        match found {
            None => Ok(None),
            Some(Ok(line)) => Ok(Some(line.trim().to_string())),
            Some(Err(_)) => Ok(None),
        }
    })
}

fn leetify(s: &str) -> String {
    s.chars()
        .map(|c| match c {
            'a' | 'A' => '@',
            'e' | 'E' => '3',
            'i' | 'I' => '1',
            'o' | 'O' => '0',
            's' | 'S' => '$',
            't' | 'T' => '7',
            _ => c,
        })
        .collect()
}

fn capitalize(s: &str) -> String {
    let mut it = s.chars();
    let Some(first) = it.next() else {
        return String::new();
    };
    let mut out = String::new();
    out.extend(first.to_uppercase());
    out.push_str(&it.as_str().to_lowercase());
    out
}

fn variants(word: &str) -> Vec<String> {
    let w = word.trim();
    if w.is_empty() {
        return vec![];
    }
    let mut out = vec![
        w.to_string(),
        w.to_lowercase(),
        w.to_uppercase(),
        capitalize(w),
        leetify(w),
        leetify(&w.to_lowercase()),
    ];
    out.sort();
    out.dedup();
    out
}

#[pyfunction]
pub fn dictionary_attack_rules(
    py: Python<'_>,
    target_hash_hex: &str,
    algo: &str,
    wordlist_path: &str,
    max_suffix: u32,
) -> PyResult<Option<String>> {
    let target = hex::decode(target_hash_hex).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let file = validate_wordlist(wordlist_path)?;
    let algo = algo.to_string();

    py.detach(move || {
        let reader = BufReader::new(file);
        let found = reader.lines().par_bridge().find_map_any(|line| {
            let Ok(word) = line else { return None };
            let w = word.trim_end_matches(&['\r', '\n'][..]);
            if w.is_empty() {
                return None;
            }
            let vars = variants(w);
            for v in vars {
                if let Ok(d) = digest_for_algo(&algo, v.as_bytes()) {
                    if d == target {
                        return Some(v);
                    }
                }
                for n in 0..=max_suffix {
                    let cand = format!("{v}{n}");
                    if let Ok(d) = digest_for_algo(&algo, cand.as_bytes()) {
                        if d == target {
                            return Some(cand);
                        }
                    }
                }
            }
            None
        });

        Ok(found)
    })
}

fn android_password_to_hash_input(salt: i64, secret: &str) -> Vec<u8> {
    format!("{salt}{secret}").into_bytes()
}

#[pyfunction]
pub fn bruteforce_android_pin_sha1(
    py: Python<'_>,
    target_sha1_hex: &str,
    salt: i64,
    length: u32,
) -> PyResult<Option<String>> {
    if length == 0 || length > 12 {
        return Err(PyValueError::new_err("length must be between 1 and 12"));
    }
    let target = hex::decode(target_sha1_hex).map_err(|e| PyValueError::new_err(e.to_string()))?;
    if target.len() != 20 {
        return Err(PyValueError::new_err(
            "target_sha1_hex must be 20 bytes (40 hex chars)",
        ));
    }
    let max = pow10(length).ok_or_else(|| PyValueError::new_err("length too large"))?;
    let width = length as usize;

    py.detach(move || {
        let found = (0u64..max).into_par_iter().find_any(|candidate| {
            let pin = format!("{:0width$}", candidate, width = width);
            let input = android_password_to_hash_input(salt, &pin);
            let d = digest::digest(&digest::SHA1_FOR_LEGACY_USE_ONLY, &input);
            d.as_ref() == target.as_slice()
        });

        match found {
            None => Ok(None),
            Some(n) => Ok(Some(format!("{:0width$}", n, width = width))),
        }
    })
}

#[cfg(test)]
mod tests {
    use super::{
        bruteforce_android_pin_sha1, bruteforce_numeric_pin, dictionary_attack,
        dictionary_attack_rules, max_wordlist_bytes, validate_wordlist_in,
        DEFAULT_MAX_WORDLIST_BYTES,
    };
    use ring::digest;
    use std::fs;
    use std::path::PathBuf;
    use std::sync::Once;

    fn temp_wordlist(contents: &str) -> PathBuf {
        let mut path = std::env::temp_dir();
        let unique = format!(
            "dfs_wordlist_{}.txt",
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        );
        path.push(unique);
        fs::write(&path, contents).unwrap();
        path
    }

    static INIT: Once = Once::new();

    fn init_python() {
        INIT.call_once(|| {
            pyo3::Python::initialize();
        });
    }

    #[test]
    fn test_bruteforce_numeric_pin_finds_match() {
        init_python();
        let pin = "1234";
        let digest = digest::digest(&digest::SHA256, pin.as_bytes());
        let out = pyo3::Python::attach(|py| {
            bruteforce_numeric_pin(py, &hex::encode(digest.as_ref()), "sha256", 4).unwrap()
        });
        assert_eq!(out, Some(pin.to_string()));
    }

    #[test]
    fn test_dictionary_attack_finds_word() {
        init_python();
        let word = "secret";
        let digest = digest::digest(&digest::SHA1_FOR_LEGACY_USE_ONLY, word.as_bytes());
        let path = temp_wordlist("alpha\nsecret\nbeta\n");
        let out = pyo3::Python::attach(|py| {
            dictionary_attack(
                py,
                &hex::encode(digest.as_ref()),
                "sha1",
                path.to_str().unwrap(),
            )
            .unwrap()
        });
        assert_eq!(out, Some(word.to_string()));
        fs::remove_file(path).ok();
    }

    #[test]
    fn test_dictionary_attack_rules_suffix() {
        init_python();
        let word = "pass2";
        let digest = digest::digest(&digest::SHA256, word.as_bytes());
        let path = temp_wordlist("pass\n");
        let out = pyo3::Python::attach(|py| {
            dictionary_attack_rules(
                py,
                &hex::encode(digest.as_ref()),
                "sha256",
                path.to_str().unwrap(),
                3,
            )
            .unwrap()
        });
        assert_eq!(out, Some(word.to_string()));
        fs::remove_file(path).ok();
    }

    #[test]
    fn test_bruteforce_android_pin_sha1() {
        init_python();
        let pin = "1234";
        let salt = 123;
        let input = format!("{salt}{pin}");
        let digest = digest::digest(&digest::SHA1_FOR_LEGACY_USE_ONLY, input.as_bytes());
        let out = pyo3::Python::attach(|py| {
            bruteforce_android_pin_sha1(py, &hex::encode(digest.as_ref()), salt, 4).unwrap()
        });
        assert_eq!(out, Some(pin.to_string()));
    }

    #[test]
    fn test_bruteforce_invalid_length() {
        init_python();
        let err =
            pyo3::Python::attach(|py| bruteforce_numeric_pin(py, "00", "sha1", 0).unwrap_err());
        assert!(format!("{err}").contains("length"));
    }

    #[test]
    fn test_bruteforce_length_bounds() {
        init_python();
        let digest = digest::digest(&digest::SHA256, b"000000000000");
        let out = pyo3::Python::attach(|py| {
            bruteforce_numeric_pin(py, &hex::encode(digest.as_ref()), "sha256", 12).unwrap()
        });
        assert_eq!(out, Some("000000000000".to_string()));

        let err =
            pyo3::Python::attach(|py| bruteforce_numeric_pin(py, "00", "sha1", 13).unwrap_err());
        assert!(format!("{err}").contains("length"));
    }

    #[test]
    fn test_wordlist_root_is_enforced_and_a_broken_root_refuses() {
        // The containment check used to be ``if let (Ok(abs), Ok(root_abs))``,
        // so a root that failed to canonicalise — a typo, an unmounted path, a
        // permission error — skipped the check entirely and accepted any file.
        // The secure case and the misconfigured case must not look alike.
        let path = temp_wordlist("alpha\n");
        let path_text = path.to_str().unwrap().to_string();
        let parent = path.parent().unwrap().to_str().unwrap().to_string();

        assert!(
            validate_wordlist_in(&path_text, Some(&parent)).is_ok(),
            "a file inside the configured root must be accepted"
        );

        let other = std::env::temp_dir().join("dfs_wordlist_other_root");
        fs::create_dir_all(&other).unwrap();
        let outside = validate_wordlist_in(&path_text, Some(other.to_str().unwrap())).unwrap_err();
        assert!(
            format!("{outside}").contains("outside allowed root"),
            "{outside}"
        );

        let missing = other.join("not-mounted");
        let unresolvable =
            validate_wordlist_in(&path_text, Some(missing.to_str().unwrap())).unwrap_err();
        assert!(
            format!("{unresolvable}").contains("wordlist root"),
            "a set-but-unresolvable root must refuse, not disable the check: {unresolvable}"
        );

        fs::remove_file(path).ok();
        fs::remove_dir_all(other).ok();
    }

    #[test]
    fn test_max_wordlist_bytes_config() {
        assert_eq!(DEFAULT_MAX_WORDLIST_BYTES, 2 * 1024 * 1024 * 1024);
        assert!(max_wordlist_bytes() >= DEFAULT_MAX_WORDLIST_BYTES);
    }
}
