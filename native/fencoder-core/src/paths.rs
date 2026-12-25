use std::env;
use std::fs;
use std::path::{Path, PathBuf};

pub struct Frames {
    pub folder: PathBuf,
    pub head: String,
    pub digits: usize,
    pub tail: String,
}

pub fn frames(p: &str) -> Option<Frames> {
    let path = Path::new(p);
    let name = path.file_name()?.to_string_lossy().into_owned();
    let (at, end, digits) = name.match_indices("%0").find_map(|(i, _)| {
        let end = i + 2 + name[i + 2..].bytes().take_while(u8::is_ascii_digit).count();
        let digits: usize = name[i + 2..end].parse().ok()?;
        (digits > 0 && name[end..].starts_with('d')).then_some((i, end + 1, digits))
    })?;
    Some(Frames { folder: path.parent().map(Path::to_path_buf).unwrap_or_default(), head: name[..at].to_string(), digits, tail: name[end..].to_string() })
}

impl Frames {
    pub fn on_disk(&self) -> impl Iterator<Item = PathBuf> {
        let (head, tail) = (self.head.to_lowercase(), self.tail.to_lowercase());
        let folder = if self.folder.as_os_str().is_empty() { Path::new(".") } else { &self.folder };
        fs::read_dir(folder).into_iter().flatten().flatten().filter_map(move |e| {
            let name = e.file_name().to_string_lossy().to_lowercase();
            let number = name.strip_prefix(head.as_str())?.strip_suffix(tail.as_str())?;
            let fits = number.len() == self.digits || (number.len() > self.digits && !number.starts_with('0'));
            if !fits || !number.bytes().all(|b| b.is_ascii_digit()) {
                return None;
            }
            let path = self.folder.join(format!("{}{number}{}", self.head, self.tail));
            (path.file_name() == Some(e.file_name().as_os_str()) || path.exists()).then_some(path)
        })
    }

    pub fn numbered(&self, i: usize) -> PathBuf {
        let stem = self.head.trim_end_matches(['_', '.', '-', ' ']);
        let gap = if stem.len() < self.head.len() { &self.head[stem.len()..] } else { "_" };
        self.folder.join(format!("{stem}_{i}{gap}%0{}d{}", self.digits, self.tail))
    }
}

pub fn home() -> PathBuf {
    env::var_os("HOME").or_else(|| env::var_os("USERPROFILE")).map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."))
}

pub fn data_dir() -> PathBuf {
    let root = match env::var("FORMENCODER_DATA_DIR") {
        Ok(v) if !v.trim().is_empty() => PathBuf::from(expand(v.trim())),
        _ => home().join("Formencoder"),
    };
    let _ = fs::create_dir_all(&root);
    root
}

pub const CUSTOM_CACHE: &str = "Formencoder Cache";

pub fn cache_dir() -> PathBuf {
    let custom = crate::prefs::load()["cacheFolder"].as_str().map(|s| s.trim().to_string()).unwrap_or_default();
    let p = match PathBuf::from(expand(&custom)) {
        _ if custom.is_empty() => data_dir().join("cache"),
        chosen if chosen.file_name().is_some_and(|n| n == CUSTOM_CACHE) => chosen,
        chosen => chosen.join(CUSTOM_CACHE),
    };
    let _ = fs::create_dir_all(&p);
    p
}

pub fn sub(name: &str) -> PathBuf {
    if name == "cache" {
        return cache_dir();
    }
    let p = data_dir().join(name);
    let _ = fs::create_dir_all(&p);
    p
}

fn walk(dir: &std::path::Path, out: &mut Vec<(PathBuf, u64, std::time::SystemTime)>) {
    if let Ok(rd) = fs::read_dir(dir) {
        for e in rd.flatten() {
            let p = e.path();
            if let Ok(md) = e.metadata() {
                if md.is_dir() {
                    walk(&p, out);
                } else {
                    out.push((p, md.len(), md.modified().unwrap_or(std::time::UNIX_EPOCH)));
                }
            }
        }
    }
}

pub fn cache_usage() -> (u64, usize) {
    let mut files = Vec::new();
    walk(&cache_dir(), &mut files);
    (files.iter().map(|f| f.1).sum(), files.len())
}

pub fn trim_cache(limit_bytes: u64, keep: &[String]) -> (u64, usize) {
    let mut files = Vec::new();
    walk(&cache_dir(), &mut files);
    files.retain(|(p, _, _)| !keep.iter().any(|k| p.to_string_lossy().contains(k.as_str())));
    let mut total: u64 = files.iter().map(|f| f.1).sum();
    files.sort_by_key(|f| f.2);
    let (mut freed, mut removed) = (0u64, 0usize);
    for (p, size, _) in files {
        if total <= limit_bytes {
            break;
        }
        if fs::remove_file(&p).is_ok() {
            total -= size;
            freed += size;
            removed += 1;
        }
    }
    (freed, removed)
}

pub fn expand(p: &str) -> String {
    if let Some(rest) = p.strip_prefix("~/") {
        return home().join(rest).to_string_lossy().into_owned();
    }
    if p == "~" {
        return home().to_string_lossy().into_owned();
    }
    p.to_string()
}

pub fn has_scheme(p: &str) -> bool {
    let b = p.as_bytes();
    let n = b.iter().take_while(|c| c.is_ascii_alphanumeric() || matches!(c, b'+' | b'-' | b'.')).count();
    n >= 2 && b[0].is_ascii_alphabetic() && b.get(n) == Some(&b':')
}

pub fn local_input(p: &str, what: &str) -> Result<(), String> {
    if has_scheme(p) {
        return Err(format!("{what} {p} is not a file on this computer; formencoder reads local files only (start a relative path with ./ if the name really has a colon)"));
    }
    Ok(())
}

pub fn absolute_or_same(p: &str) -> String {
    if has_scheme(p) {
        return p.to_string();
    }
    std::path::absolute(p).map(|a| a.to_string_lossy().into_owned()).unwrap_or_else(|_| p.to_string())
}

pub fn local_output(p: &str, what: &str) -> Result<String, String> {
    let e = expand(p);
    if e.is_empty() || e.contains('\0') {
        return Err(format!("{what} is not a usable file path"));
    }
    if has_scheme(&e) {
        return Err(format!("{what} {e} is not a file path on this computer; formencoder writes local files only (start a relative path with ./ if the name really has a colon)"));
    }
    std::path::absolute(&e).map(|a| a.to_string_lossy().into_owned()).map_err(|x| format!("{what} {e}: {x}"))
}

pub fn platform_data(app: &str) -> PathBuf {
    if cfg!(target_os = "macos") {
        home().join("Library").join("Application Support").join(app)
    } else if cfg!(windows) {
        env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(|| home().join("AppData").join("Local")).join(app)
    } else {
        env::var_os("XDG_DATA_HOME").map(PathBuf::from).unwrap_or_else(|| home().join(".local").join("share")).join(app)
    }
}
