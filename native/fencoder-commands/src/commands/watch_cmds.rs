use super::*;

pub(super) fn watch_list(e: &mut Engine, _: &Value) -> Res {
    Ok(json!({"watch": e.ui_state()["watch"], "autoEncode": prefs::load()["autoEncodeWatch"]}))
}

fn real(p: &Path) -> PathBuf {
    fs::canonicalize(p).or_else(|_| std::path::absolute(p)).unwrap_or_else(|_| p.to_path_buf())
}

fn feeds(list: &[Value], w: &Value) -> Vec<usize> {
    let given = |v: &Value| v.as_str().filter(|x| !x.is_empty()).map(|x| PathBuf::from(paths::expand(x)));
    let folder_of = |x: &Value| real(Path::new(x["folder"].as_str().unwrap_or("")));
    let usual = list.iter().find(|x| x["id"] == w["chainTo"]).map(folder_of).unwrap_or_else(|| real(&folder_of(w).join("Output")));
    let mut targets = Vec::new();
    for o in w["outputs"].as_array().into_iter().flatten().filter(|o| o["kind"] != "analysis") {
        targets.push(given(&o["path"]).and_then(|x| x.parent().map(real)).or_else(|| given(&o["folder"]).map(|x| real(&x))).unwrap_or_else(|| usual.clone()));
        let published = o["settings"]["publish"].as_array().into_iter().flatten().filter(|d| d["type"] == "folder" && d["enabled"].as_bool().unwrap_or(true));
        targets.extend(published.filter_map(|d| given(&d["path"])).map(|x| real(&x)));
    }
    (0..list.len()).filter(|i| targets.contains(&folder_of(&list[*i]))).collect()
}

fn refuse_loop(list: &[Value], w: &Value) -> Res<()> {
    let mut seen = Vec::new();
    let mut next = feeds(list, w);
    while let Some(i) = next.pop() {
        if list[i]["id"] == w["id"] {
            return Err(format!("those outputs would come back into the watch folder {} and be encoded again without end; choose another folder (Output inside the watch folder is safe)", w["folder"].as_str().unwrap_or("")));
        }
        if !seen.contains(&i) {
            seen.push(i);
            next.extend(feeds(list, &list[i]));
        }
    }
    Ok(())
}

pub(super) fn watch_add(e: &mut Engine, p: &Value) -> Res {
    let root = PathBuf::from(paths::expand(s(p, "folder").ok_or("pass folder")?));
    fs::create_dir_all(&root).map_err(|x| x.to_string())?;
    if e.doc["watch"].as_array().unwrap().iter().any(|w| Path::new(w["folder"].as_str().unwrap_or("")) == root) {
        return Err(format!("{} is already watched", root.display()));
    }
    let kind = s(p, "kind").unwrap_or("encode");
    let outs = if kind == "analysis" { vec![e.make_output(None, None, Some("h264"), None, None, "analysis")?] } else { outputs_spec(e, p, None)? };
    let w = json!({"id": new_id("w"), "folder": root.to_string_lossy(), "active": true, "outputs": outs, "kind": kind, "frameRate": p["frameRate"].as_f64().unwrap_or(25.0), "moveSources": bv(p, "moveSources", true)});
    let res = json!({"watch": w["id"], "folder": w["folder"], "outputs": w["outputs"].as_array().unwrap().iter().map(|o| o["id"].clone()).collect::<Vec<_>>()});
    let mut list = e.doc["watch"].as_array().unwrap().clone();
    list.push(w.clone());
    refuse_loop(&list, &w)?;
    e.watch_mut().push(w);
    Ok(res)
}

pub(super) fn watch_remove(e: &mut Engine, p: &Value) -> Res {
    let i = e.watch_index(s(p, "watch").unwrap_or(""))?;
    let w = e.watch_mut().remove(i);
    Ok(json!({"removed": w["id"]}))
}

pub(super) fn watch_active(e: &mut Engine, p: &Value) -> Res {
    let i = e.watch_index(s(p, "watch").unwrap_or(""))?;
    let on = bv(p, "active", true);
    e.watch_mut()[i]["active"] = json!(on);
    Ok(json!({"watch": e.doc["watch"][i]["id"], "active": on}))
}

pub(super) fn watch_chain(e: &mut Engine, p: &Value) -> Res {
    let i = e.watch_index(s(p, "watch").unwrap_or(""))?;
    let from = e.doc["watch"][i]["id"].clone();
    let to = match s(p, "to").filter(|x| !x.is_empty()) {
        None => Value::Null,
        Some(t) => {
            let j = e.watch_index(t)?;
            let target = e.doc["watch"][j]["id"].clone();
            if target == from {
                return Err("a watch folder cannot feed itself".into());
            }
            let mut cur = target.clone();
            for _ in 0..64 {
                let next = e.doc["watch"].as_array().unwrap().iter().find(|w| w["id"] == cur).map(|w| w["chainTo"].clone()).unwrap_or(Value::Null);
                if next.is_null() {
                    break;
                }
                if next == from {
                    return Err("that chain would loop back to this watch folder".into());
                }
                cur = next;
            }
            let mut w = e.doc["watch"][i].clone();
            w["chainTo"] = target.clone();
            refuse_loop(e.doc["watch"].as_array().unwrap(), &w)?;
            target
        }
    };
    e.watch_mut()[i]["chainTo"] = to.clone();
    let folder = e.chain_folder(&e.doc["watch"][i].clone()).map(|p| p.to_string_lossy().into_owned());
    Ok(json!({"watch": from, "chainTo": to, "outputsGoTo": folder}))
}

pub(super) fn watch_add_output(e: &mut Engine, p: &Value) -> Res {
    let i = e.watch_index(s(p, "watch").unwrap_or(""))?;
    let preset = if s(p, "preset").is_none() && s(p, "format").is_none() && !p["settings"].is_object() { Some("system/match-source-high") } else { s(p, "preset") };
    let o = e.make_output(p.get("settings"), preset, s(p, "format"), s(p, "folder"), None, "encode")?;
    let oid = o["id"].clone();
    let mut w = e.doc["watch"][i].clone();
    w["outputs"] = json!([o]);
    refuse_loop(e.doc["watch"].as_array().unwrap(), &w)?;
    e.watch_mut()[i]["outputs"].as_array_mut().unwrap().push(o);
    Ok(json!({"watch": e.doc["watch"][i]["id"], "output": oid}))
}

pub(super) fn watch_set_output(e: &mut Engine, p: &Value) -> Res {
    let oid = s(p, "output").unwrap_or("").to_string();
    let i = e.watch_index(&oid)?;
    let mut w = e.doc["watch"][i].clone();
    let j = w["outputs"].as_array().unwrap().iter().position(|x| x["id"] == json!(oid)).ok_or("no such watch folder output")?;
    let mut o = w["outputs"][j].clone();
    if let Some(pr) = s(p, "preset") {
        o["settings"] = presets::settings_for(pr)?;
    }
    if p["settings"].is_object() {
        o["settings"] = settings::apply_patch(&o["settings"], &p["settings"])?;
    }
    if let Some(f) = p.get("folder") {
        o["folder"] = if f.as_str().map(|x| x.is_empty()).unwrap_or(true) { Value::Null } else { json!(paths::expand(f.as_str().unwrap())) };
    }
    let summary = settings::summary(&o["settings"], &Value::Null);
    w["outputs"] = json!([o]);
    refuse_loop(e.doc["watch"].as_array().unwrap(), &w)?;
    e.watch_mut()[i]["outputs"][j] = o;
    Ok(json!({"output": oid, "summary": summary}))
}

pub(super) fn watch_remove_output(e: &mut Engine, p: &Value) -> Res {
    let oid = s(p, "output").unwrap_or("").to_string();
    let i = e.watch_index(&oid)?;
    e.watch_mut()[i]["outputs"].as_array_mut().unwrap().retain(|o| o["id"] != json!(oid));
    Ok(json!({"watch": e.doc["watch"][i]["id"], "outputs": e.doc["watch"][i]["outputs"].as_array().map(|o| o.len())}))
}

pub(super) fn watch_scan(e: &mut Engine, _: &Value) -> Res {
    let p = prefs::load();
    let ids_w: Vec<String> = e.doc["watch"].as_array().unwrap().iter().filter(|w| w["active"].as_bool().unwrap_or(true)).map(|w| w["id"].as_str().unwrap_or("").to_string()).collect();
    let mut n = 0;
    for w in ids_w {
        n += e.scan_watch(&w, &p, true);
    }
    Ok(json!({"added": n}))
}
