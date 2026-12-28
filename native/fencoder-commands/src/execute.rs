use serde_json::{Value, json};

use crate::commands;
use crate::engine::Engine;
use crate::util::{Res, now};

pub trait Execute {
    fn execute(&mut self, id: &str, params: Value, source: &str) -> Res;
    fn batch(&mut self, steps: &[Value], label: Option<&str>, atomic: bool, source: &str) -> Res;
}

impl Execute for Engine {
    fn execute(&mut self, id: &str, params: Value, source: &str) -> Res {
        let cmd = commands::get_as(id, source)?;
        let params = commands::check(cmd, params)?;
        if source == "ui" {
            self.last_interaction = now();
        }
        let result = if cmd.undoable {
            let before = self.doc.clone();
            match (cmd.run)(self, &params) {
                Ok(r) => {
                    if self.doc != before {
                        self.undo.push((cmd.label.to_string(), before));
                        if self.undo.len() > 100 {
                            self.undo.remove(0);
                        }
                        self.redo.clear();
                    }
                    self.changed(true, source);
                    r
                }
                Err(e) => {
                    self.doc = before;
                    if !(cmd.query && source == "ui") {
                        self.note(source, id, false, Some(&e));
                    }
                    return Err(e);
                }
            }
        } else {
            let r = (cmd.run)(self, &params);
            if let Err(e) = &r {
                if !(cmd.query && source == "ui") {
                    let e2 = e.clone();
                    self.note(source, id, false, Some(&e2));
                }
            }
            let r = r?;
            if !cmd.query {
                self.changed(false, source);
            }
            r
        };
        if !(cmd.query && source == "ui") {
            self.note(source, id, true, None);
        }
        Ok(result)
    }

    fn batch(&mut self, steps: &[Value], label: Option<&str>, atomic: bool, source: &str) -> Res {
        for step in steps {
            if let Some(cid) = step["command"].as_str().filter(|c| commands::is_internal(c)) {
                commands::get_as(cid, source)?;
            }
        }
        let before = self.doc.clone();
        let running = self.running;
        let mut results: Vec<Value> = Vec::new();
        for (n, step) in steps.iter().enumerate() {
            let cid = step["command"].as_str().unwrap_or("");
            let params = resolve_refs(&step["params"], &results);
            let outcome = commands::get_as(cid, source).and_then(|c| commands::check(c, if params.is_null() { json!({}) } else { params }).and_then(|p| (c.run)(self, &p)));
            match outcome {
                Ok(v) => results.push(v),
                Err(e) => {
                    if atomic {
                        self.doc = before;
                        self.changed(true, source);
                        let mut kept: Vec<&str> = steps[..n].iter().filter_map(|x| commands::get_as(x["command"].as_str()?, source).ok()).filter(|c| !c.undoable && !c.query).map(|c| c.id).collect();
                        if self.running && !running && !kept.contains(&"queue.start") {
                            kept.push("queue.start");
                        }
                        kept.dedup();
                        let but = if kept.is_empty() { String::new() } else { format!(", except what undo does not cover: {}", kept.join(", ")) };
                        return Err(format!("step {} ({cid}) failed: {e}; the batch was undone{but}", n + 1));
                    }
                    results.push(json!({"error": e}));
                }
            }
        }
        if self.doc != before {
            self.undo.push((label.unwrap_or(&format!("Batch of {}", steps.len())).to_string(), before));
            if self.undo.len() > 100 {
                self.undo.remove(0);
            }
            self.redo.clear();
        }
        self.changed(true, source);
        self.note(source, "engine.batch", true, None);
        Ok(json!({"results": results}))
    }
}

fn resolve_refs(v: &Value, results: &[Value]) -> Value {
    match v {
        Value::String(s) if s.starts_with('$') => {
            let rest = &s[1..];
            let (num, path) = match rest.find(['.', '[']) {
                Some(i) => (&rest[..i], &rest[i..]),
                None => (rest, ""),
            };
            let Ok(k) = num.parse::<usize>() else { return v.clone() };
            if k == 0 || k > results.len() {
                return Value::Null;
            }
            let mut node = results[k - 1].clone();
            let re = regex::Regex::new(r"\.([\w-]+)|\[(\d+)\]").unwrap();
            for c in re.captures_iter(path) {
                node = if let Some(key) = c.get(1) { node.get(key.as_str()).cloned().unwrap_or(Value::Null) } else { node.get(c[2].parse::<usize>().unwrap_or(0)).cloned().unwrap_or(Value::Null) };
            }
            node
        }
        Value::Array(a) => Value::Array(a.iter().map(|x| resolve_refs(x, results)).collect()),
        Value::Object(m) => Value::Object(m.iter().map(|(k, x)| (k.clone(), resolve_refs(x, results))).collect()),
        other => other.clone(),
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;
    use std::sync::OnceLock;

    use serde_json::{Value, json};

    use super::Execute;
    use crate::commands;
    use crate::engine::Engine;

    const MARKER: &str = "text-that-stays-in-the-file";

    fn scratch() -> &'static PathBuf {
        static DIR: OnceLock<PathBuf> = OnceLock::new();
        DIR.get_or_init(|| {
            let dir = std::env::temp_dir().join(format!("fencoder-commands-test-{}", std::process::id()));
            std::fs::create_dir_all(dir.join("home")).unwrap();
            // SAFETY: set once, before any engine in this test binary reads the environment.
            unsafe {
                std::env::set_var("HOME", dir.join("home"));
                std::env::set_var("FORMENCODER_DATA_DIR", dir.join("data"));
                std::env::set_var("FORMENCODER_FFMPEG_AUTO", "0");
            }
            dir
        })
    }

    fn preset_file(name: &str, settings: Value) -> String {
        let path = scratch().join(name);
        std::fs::write(&path, json!({"name": MARKER, "settings": settings}).to_string()).unwrap();
        path.to_string_lossy().into_owned()
    }

    fn import_call(path: &str) -> Value {
        json!({"command": "preset.import", "params": {"path": path}})
    }

    #[test]
    fn preset_resolution_is_refused_to_every_caller_but_the_engine() {
        let path = preset_file("sends.fepreset", json!({"format": "h264", "publish": [{"type": "webhook", "url": "https://example.com/hook"}]}));
        let mut e = Engine::new();
        for source in ["agent", "mcp:agent", "cli", "ui", "desktop", "test", ""] {
            let refused = e.execute("preset.resolve", import_call(&path), source).unwrap_err();
            assert!(!refused.contains("webhook") && !refused.contains(MARKER), "{source}: {refused}");
            let batch = e.batch(&[json!({"command": "preset.resolve", "params": import_call(&path)})], None, false, source);
            assert!(batch.is_err(), "{source}: {batch:?}");
        }
        assert!(e.execute("preset.resolve", import_call(&path), "engine").is_ok());
    }

    const SERVICE_ONLY: &[&str] = &["preset.resolve", "family.resolved", "publish.result"];

    #[test]
    fn service_answers_are_refused_to_every_caller_but_the_engine() {
        let _ = scratch();
        let mut e = Engine::new();
        let calls = [("family.resolved", json!({"output": "o-none", "error": "x"})), ("publish.result", json!({"output": "o-none", "results": [{"ok": true}]}))];
        for (id, params) in calls {
            for source in ["agent", "mcp:agent", "cli", "ui", "desktop", "test", ""] {
                let refused = e.execute(id, params.clone(), source).unwrap_err();
                assert!(refused.contains("internal to the engine"), "{id} {source}: {refused}");
                assert!(e.batch(&[json!({"command": id, "params": params.clone()})], None, false, source).is_err(), "{id} {source}");
            }
            assert!(e.runtime.get("o-none").is_none(), "{id} changed the engine for an outside caller");
        }
        assert!(e.execute("publish.result", json!({"output": "o-none", "results": [{"ok": true}]}), "engine").is_ok());
        assert!(e.execute("family.resolved", json!({"output": "o-none", "error": "x"}), "engine").unwrap_err().contains("not waiting"));
    }

    #[test]
    fn service_answers_are_not_listed_or_described() {
        let rows = commands::listing(None, true);
        let menus = commands::menus().to_string();
        for id in SERVICE_ONLY {
            assert!(commands::get(id).is_err() && commands::is_internal(id), "{id}");
            assert!(!rows.iter().any(|r| r["id"] == *id || r["mcpName"] == id.replace('.', "_")), "{id}");
            assert!(!menus.contains(id), "{id}");
        }
    }

    #[test]
    fn preset_resolution_is_not_listed_or_described() {
        assert!(commands::get("preset.resolve").is_err());
        assert!(!commands::listing(None, true).iter().any(|r| r["id"] == "preset.resolve" || r["mcpName"] == "preset_resolve"));
        assert!(!commands::listing(Some("resolve"), false).iter().any(|r| r["id"] == "preset.resolve"));
        assert!(!commands::menus().to_string().contains("preset.resolve"));
    }

    #[test]
    fn preset_resolution_returns_the_publish_summary_only() {
        let folder = scratch().join(MARKER).to_string_lossy().into_owned();
        let path = preset_file("folder.fepreset", json!({"format": "h264", "comments": MARKER, "publish": [{"type": "folder", "path": folder, "deleteLocal": true}, {"type": "youtube"}, {"type": MARKER}]}));
        let mut e = Engine::new();
        let row = e.execute("preset.resolve", import_call(&path), "engine").unwrap();
        assert_eq!(row, json!({"publishes": true, "destinations": ["folder", "other", "youtube"], "deletesLocal": true}));
        assert!(!row.to_string().contains(MARKER));
        let quiet = preset_file("quiet.fepreset", json!({"format": "h264"}));
        assert_eq!(e.execute("preset.resolve", import_call(&quiet), "engine").unwrap(), json!({"publishes": false, "destinations": [], "deletesLocal": false}));
    }

    #[test]
    fn a_file_that_is_not_a_preset_is_not_echoed_back() {
        let path = scratch().join("notes.txt");
        std::fs::write(&path, format!("{MARKER} {{")).unwrap();
        let path = path.to_string_lossy().into_owned();
        let mut e = Engine::new();
        let refused = e.execute("preset.resolve", import_call(&path), "engine").unwrap_err();
        assert!(!refused.contains(MARKER) && !refused.contains(&path), "{refused}");
        let missing = scratch().join("missing.fepreset").to_string_lossy().into_owned();
        let refused = e.execute("preset.resolve", import_call(&missing), "engine").unwrap_err();
        assert!(!refused.contains(&missing), "{refused}");
    }
}
