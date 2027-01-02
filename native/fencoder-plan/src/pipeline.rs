use std::fs;
use std::path::{Path, PathBuf};
use std::process::Stdio;

use regex::Regex;
use serde_json::{Value, json};

use crate::captions::{self, Cue};
use crate::formats::{self, acodec, vcodec};
use crate::settings::{self, loudness_standards};
use crate::text::{self, Rgba, Timecode};
use crate::util::{Res, child_output, rate_str};
use crate::{colour, encoders, ffmpeg, metadata, paths};

#[derive(Clone, Default)]
pub struct Source {
    pub path: String,
    pub info: Value,
    pub interpret: Value,
    pub range: Value,
    pub audio_path: Option<String>,
    pub stitch: Vec<(String, Value)>,
}

#[derive(Clone, Default)]
pub struct Measured {
    pub loudness: Vec<Option<Value>>,
    pub tuner_frames: Vec<i64>,
}

#[derive(Clone, Default)]
pub struct Plan {
    pub passes: Vec<Vec<String>>,
    pub output: String,
    pub extra_outputs: Vec<String>,
    pub duration: f64,
    pub frames: i64,
    pub fps: f64,
    pub width: u32,
    pub height: u32,
    pub encoder: Option<String>,
    pub audio_encoder: Option<String>,
    pub timecode: Option<Timecode>,
    pub notes: Vec<String>,
    pub sidecars: Vec<(String, String)>,
    pub loudness: Option<Value>,
    pub in_point: f64,
    pub tuner_factor: f64,
    pub external: Option<External>,
    pub post: Vec<Vec<String>>,
    pub id3: Vec<(String, String)>,
}

#[derive(Clone, Default)]
pub struct External {
    pub encoder: String,
    pub width: u32,
    pub height: u32,
    pub fps: f64,
    pub bitrate: u32,
    pub max_bitrate: u32,
    pub quality: Option<u32>,
    pub keyint: u32,
    pub profile: String,
    pub threads: u32,
    pub bt709: bool,
    pub stream: String,
}

impl External {
    pub fn args(&self, program: &str) -> Vec<String> {
        let mut a = vec![program.to_string(), "-i".into(), "-".into(), "--input-res".into(), format!("{}x{}", self.width, self.height), "--input-fps".into(), crate::util::fmt_g(self.fps)];
        let period = ((self.keyint as f64 / 16.0).round() as u32).max(1) * 16;
        a.extend(["--preset".into(), "medium".into(), "--gop".into(), "lp-g4d3t1".into(), "--period".into(), period.to_string()]);
        match self.quality {
            Some(q) => a.extend(["--qp".into(), q.to_string()]),
            None => a.extend(["--bitrate".into(), self.bitrate.to_string()]),
        }
        if self.threads > 0 {
            a.extend(["--threads".into(), self.threads.to_string()]);
        }
        if self.bt709 {
            a.extend(["--colorprim".into(), "bt709".into(), "--transfer".into(), "bt709".into(), "--colormatrix".into(), "bt709".into()]);
        }
        a.extend(["-o".into(), self.stream.clone()]);
        a
    }
}

impl Plan {
    pub fn command_line(&self) -> String {
        let mut lines: Vec<String> = self.passes.iter().map(|p| p.iter().map(|a| shell_quote(a)).collect::<Vec<_>>().join(" ")).collect();
        if let Some(x) = &self.external {
            let enc = if x.encoder == "kvazaar" { x.args("kvazaar").iter().map(|a| shell_quote(a)).collect::<Vec<_>>().join(" ") } else { format!("OpenH264 {} (Cisco) {}x{} -> {}", crate::openh264::VERSION, x.width, x.height, shell_quote(&x.stream)) };
            if let Some(first) = lines.first_mut() {
                *first = format!("{first} | {enc}");
            }
        }
        lines.extend(self.post.iter().map(|p| p.iter().map(|a| shell_quote(a)).collect::<Vec<_>>().join(" ")));
        lines.join("\n")
    }
}

fn shell_quote(a: &str) -> String {
    if a.chars().all(|c| c.is_ascii_alphanumeric() || "-_./:=+,@%".contains(c)) && !a.is_empty() { a.to_string() } else { format!("'{}'", a.replace('\'', "'\\''")) }
}

fn even(n: f64) -> u32 {
    (((n / 2.0).round() * 2.0) as i64).max(2) as u32
}

pub const CROP_PROPORTIONS: &[(&str, &str)] = &[("none", "None"), ("1:1", "Square 1:1"), ("4:3", "4:3"), ("16:9", "16:9"), ("9:16", "Vertical 9:16"), ("4:5", "Portrait 4:5"), ("1.85:1", "Flat 1.85:1"), ("2.39:1", "Scope 2.39:1")];

pub fn crop_ratio(p: &str) -> Option<f64> {
    if p == "none" || !CROP_PROPORTIONS.iter().any(|(k, _)| *k == p) {
        return None;
    }
    let (a, b) = p.split_once(':')?;
    let r = a.parse::<f64>().ok()? / b.parse::<f64>().ok().filter(|x| *x > 0.0)?;
    Some(r)
}

pub struct Geometry {
    pub w: u32,
    pub h: u32,
    pub crop_w: u32,
    pub crop_h: u32,
    pub crop: (u32, u32, u32, u32),
    pub sar: f64,
    pub fps: f64,
}

fn n(v: &Value) -> f64 {
    v.as_f64().unwrap_or(0.0)
}

pub fn geometry(info: &Value, s: &Value, interp: &Value) -> Geometry {
    let v = &info["video"];
    let (mut w, mut h) = (n(&v["width"]) as u32, n(&v["height"]) as u32);
    let rot = ((v["rotation"].as_i64().unwrap_or(0).abs() + interp["rotation"].as_i64().unwrap_or(0) + s["rotation"].as_i64().unwrap_or(0)) % 360 + 360) % 360;
    if rot == 90 || rot == 270 {
        std::mem::swap(&mut w, &mut h);
    }
    let c = &s["crop"];
    let (mut cl, mut ct, mut cr, mut cb) = (n(&c["left"]).max(0.0) as u32, n(&c["top"]).max(0.0) as u32, n(&c["right"]).max(0.0) as u32, n(&c["bottom"]).max(0.0) as u32);
    let mut crop_w = w.saturating_sub(cl + cr).max(16);
    let mut crop_h = h.saturating_sub(ct + cb).max(16);
    let sar_text = interp["pixelAspect"].as_str().or(v["sar"].as_str()).unwrap_or("1:1");
    let sar = sar_text.split_once(':').and_then(|(a, b)| Some(a.parse::<f64>().ok()? / b.parse::<f64>().ok().filter(|x| *x > 0.0)?)).unwrap_or(1.0);
    if let Some(target) = crop_ratio(c["proportion"].as_str().unwrap_or("none")) {
        let ax = c["anchorX"].as_f64().unwrap_or(0.5).clamp(0.0, 1.0);
        let ay = c["anchorY"].as_f64().unwrap_or(0.5).clamp(0.0, 1.0);
        let display = crop_w as f64 * sar / crop_h as f64;
        if display > target + 1e-6 {
            let new_w = (((crop_h as f64 * target / sar) / 2.0).floor() * 2.0).max(16.0) as u32;
            let extra = crop_w.saturating_sub(new_w);
            let left_extra = ((extra as f64 * ax) / 2.0).round() as u32 * 2;
            cl += left_extra.min(extra);
            cr += extra - left_extra.min(extra);
            crop_w = new_w;
        } else if display < target - 1e-6 {
            let new_h = (((crop_w as f64 * sar / target) / 2.0).floor() * 2.0).max(16.0) as u32;
            let extra = crop_h.saturating_sub(new_h);
            let top_extra = ((extra as f64 * ay) / 2.0).round() as u32 * 2;
            ct += top_extra.min(extra);
            cb += extra - top_extra.min(extra);
            crop_h = new_h;
        }
    }
    let fps = interp["frameRate"].as_f64().or(v["fps"].as_f64()).filter(|x| *x > 0.0).unwrap_or(25.0);
    Geometry { w, h, crop_w, crop_h, crop: (cl, ct, cr, cb), sar, fps }
}

pub const BLURAY_SIZES: &[(u32, u32)] = &[(1920, 1080), (1440, 1080), (1280, 720), (720, 576), (720, 480)];
pub const BLURAY_RATES: &[f64] = &[23.976, 24.0, 25.0, 29.97, 50.0, 59.94];

pub struct Raster {
    pub w: u32,
    pub h: u32,
    pub fps: f64,
    pub sar: (u32, u32),
    pub field: &'static str,
    pub pad_top: u32,
}

fn nearest(r: f64, allowed: &[f64]) -> f64 {
    allowed.iter().cloned().fold(f64::NAN, |best, x| if best.is_nan() || (x - r).abs() < (best - r).abs() { x } else { best })
}

pub const DCP_RATES: &[f64] = &[24.0, 25.0, 30.0, 48.0, 50.0, 60.0];

pub fn fixed_raster(s: &Value) -> Option<Raster> {
    let v = &s["video"];
    let flavor = v["flavor"].as_str().unwrap_or("");
    let want = v["frameRate"].as_f64().unwrap_or(25.0);
    let r = |w, h, fps, sar, field, pad_top| Some(Raster { w, h, fps, sar, field, pad_top });
    match v["codec"].as_str().unwrap_or("") {
        "imx" => {
            if flavor.ends_with("525") { r(720, 486, 29.97, (40, 33), "bff", 26) } else { r(720, 576, 25.0, (64, 45), "tff", 32) }
        }
        "dvcprohd" => match flavor {
            "1080i5994" => r(1280, 1080, 29.97, (3, 2), "tff", 0),
            "720p50" => r(960, 720, 50.0, (4, 3), "progressive", 0),
            "720p5994" => r(960, 720, 59.94, (4, 3), "progressive", 0),
            _ => r(1440, 1080, 25.0, (4, 3), "tff", 0),
        },
        "dcp_j2k" => {
            let k = if flavor == "4k" { 2 } else { 1 };
            let (w, h) = match s["package"]["aspect"].as_str().unwrap_or("flat") { "scope" => (2048, 858), "full" => (2048, 1080), _ => (1998, 1080) };
            let rates: &[f64] = if s["package"]["standard"] == "interop" { &[24.0, 48.0] } else if k == 2 { &[24.0, 25.0, 30.0] } else { DCP_RATES };
            r(w * k, h * k, nearest(want, rates), (1, 1), "progressive", 0)
        }
        "xdcam" if matches!(formats::package(s["format"].as_str().unwrap_or("")), Some("as10" | "as11op1a")) => {
            if v["height"].as_f64().unwrap_or(1080.0) < 900.0 {
                r(1280, 720, nearest(want, &[50.0, 59.94]), (1, 1), "progressive", 0)
            } else {
                r(1920, 1080, nearest(want, &[25.0, 29.97]), (1, 1), "tff", 0)
            }
        }
        _ => None,
    }
}

fn is_bluray(s: &Value) -> bool {
    formats::get(s["format"].as_str().unwrap_or("")).map(|f| f.get("bluray").is_some()).unwrap_or(false)
}

pub fn output_size(s: &Value, g: &Geometry) -> (u32, u32) {
    if let Some(r) = fixed_raster(s) {
        return (r.w, r.h);
    }
    let (w, h) = output_size_free(s, g);
    if !is_bluray(s) || BLURAY_SIZES.contains(&(w, h)) {
        return (w, h);
    }
    if h >= 1000 {
        (1920, 1080)
    } else if h >= 700 {
        (1280, 720)
    } else if h > 500 {
        (720, 576)
    } else {
        (720, 480)
    }
}

fn output_size_free(s: &Value, g: &Geometry) -> (u32, u32) {
    let v = &s["video"];
    if s["format"] == "mpeg2_dvd" {
        let pal = (v["frameRate"].as_f64().unwrap_or(g.fps) - 25.0).abs() < 0.5;
        return (720, if pal { 576 } else { 480 });
    }
    let display_w = g.crop_w as f64 * g.sar;
    let (wv, hv) = (v["width"].as_f64(), v["height"].as_f64());
    if v["matchSource"].as_bool().unwrap_or(true) || s["scaling"] == "matchWidth" || (wv.is_none() && hv.is_none()) {
        return (even(g.crop_w as f64), even(g.crop_h as f64));
    }
    match (wv, hv) {
        (Some(w), None) => (even(w), even(w * g.crop_h as f64 / display_w.max(1.0))),
        (None, Some(h)) => (even(h * display_w / g.crop_h as f64), even(h)),
        (Some(w), Some(h)) => (even(w), even(h)),
        _ => (even(g.crop_w as f64), even(g.crop_h as f64)),
    }
}

pub fn out_fps(s: &Value, g: &Geometry, info: &Value) -> f64 {
    let r = if let Some(r) = s["video"]["frameRate"].as_f64().filter(|r| *r > 0.0) {
        r
    } else if info["kind"] == "image" {
        25.0
    } else {
        g.fps
    };
    if let Some(fr) = fixed_raster(s) {
        return fr.fps;
    }
    if !is_bluray(s) {
        return r;
    }
    let (_, h) = output_size(s, g);
    let allowed: Vec<f64> = BLURAY_RATES.iter().cloned().filter(|x| if h == 720 { [23.976, 24.0, 50.0, 59.94].contains(x) } else if h >= 1080 { [23.976, 24.0, 25.0, 29.97].contains(x) } else { [25.0, 29.97].contains(x) }).collect();
    allowed.into_iter().fold(f64::NAN, |best, x| if best.is_nan() || (x - r).abs() < (best - r).abs() { x } else { best })
}

fn bluray_args(codec: &str, encoder: &str, s: &Value, fps: f64) -> Vec<String> {
    let v = &s["video"];
    let peak = v["maxBitrate"].as_f64().unwrap_or(v["targetBitrate"].as_f64().unwrap_or(25.0)).clamp(1.0, 40.0);
    let target = v["targetBitrate"].as_f64().unwrap_or(25.0).clamp(1.0, peak);
    let gop = if codec == "mpeg2" { if (fps - 25.0).abs() < 0.5 || (fps - 50.0).abs() < 0.5 { 12 } else { 15 } } else { fps.round().max(1.0) as i64 };
    let mut a = sv(&["-b:v", &bits(target), "-maxrate", &bits(peak), "-g", &gop.to_string()]);
    if codec == "mpeg2" {
        a.extend(sv(&["-bufsize", "9781k", "-bf", "2"]));
    } else {
        a.extend(sv(&["-bufsize", "30000k", "-profile:v", "high", "-level:v", "4.1"]));
        if !encoders::is_hardware(encoder) || encoder.ends_with("_nvenc") {
            a.extend(sv(&["-bf", "3"]));
        }
    }
    a
}

pub fn range_of(s: &Value, info: &Value, item_range: &Value) -> Res<(f64, f64)> {
    let total = n(&info["duration"]);
    let r = &s["range"];
    let mode = r["mode"].as_str().unwrap_or("entire");
    let custom = matches!(mode, "custom" | "inout" | "workArea");
    if mode == "entire" && item_range["in"].is_null() && item_range["out"].is_null() {
        return Ok((0.0, total));
    }
    let a = if custom && !r["in"].is_null() { r["in"].as_f64() } else { item_range["in"].as_f64() }.unwrap_or(0.0).max(0.0);
    let mut b = if custom && !r["out"].is_null() { r["out"].as_f64() } else { item_range["out"].as_f64() }.unwrap_or(total);
    if total > 0.0 {
        b = b.min(total);
    }
    if b <= a && total > 0.0 {
        return Err(format!("the source range ends ({b:.3}s) before it starts ({a:.3}s)"));
    }
    Ok((a, b))
}

fn quality_crf(q: f64, lo: f64, hi: f64) -> i64 {
    let q = q.clamp(0.0, 100.0);
    (lo + (hi - lo) * (1.0 - q / 100.0) * 0.62 + (hi - lo) * 0.05).round() as i64
}

fn bits(mbps: f64) -> String {
    format!("{:.0}k", mbps.max(0.05) * 1000.0)
}

pub fn pick_pix_fmt(codec: &str, encoder: &str, s: &Value) -> Option<String> {
    let v = &s["video"];
    let depth = v["bitDepth"].as_i64().unwrap_or(8);
    let alpha = v["alpha"].as_bool().unwrap_or(false) && !s["alphaOnly"].as_bool().unwrap_or(false);
    let chroma = v["chroma"].as_str().unwrap_or("420");
    let flavor = v["flavor"].as_str().unwrap_or("");
    let p = |x: &str| Some(x.to_string());
    match codec {
        "prores" => {
            if encoder == "prores_videotoolbox" {
                return p(if flavor.starts_with("4444") { "p416le" } else { "p210le" });
            }
            if flavor.starts_with("4444") { p(if alpha { "yuva444p10le" } else { "yuv444p10le" }) } else { p("yuv422p10le") }
        }
        "dnxhr" => p(match flavor { "dnxhr_444" => "yuv444p10le", "dnxhr_hqx" | "dnxhd_220x" => "yuv422p10le", _ => "yuv422p" }),
        "cineform" => p(if alpha { "gbrap12le" } else if flavor.starts_with("filmscan") { "gbrp12le" } else { "yuv422p10le" }),
        "xdcam" => p(if flavor == "35" { "yuv420p" } else { "yuv422p" }),
        "imx" | "dvcprohd" => p("yuv422p"),
        "mpeg2" => p(if v["profile"] == "422" { "yuv422p" } else { "yuv420p" }),
        "qtrle" => p(if alpha { "argb" } else { "rgb24" }),
        "uncompressed" => p(match flavor { "v210" => "yuv422p10le", "rgb24" => "rgb24", "rgba" => "rgba", _ => "uyvy422" }),
        "ffv1" => p(if alpha { "yuva444p10le" } else { match depth { 8 => "yuv422p", 12 => "yuv422p12le", 16 => "yuv444p16le", _ => "yuv422p10le" } }),
        "png" => p(if depth >= 16 { if alpha { "rgba64be" } else { "rgb48be" } } else if alpha { "rgba" } else { "rgb24" }),
        "tiff" => p(if depth >= 16 { if alpha { "rgba64le" } else { "rgb48le" } } else if alpha { "rgba" } else { "rgb24" }),
        "dpx" => p(if alpha { if depth >= 16 { "rgba64le" } else { "rgba" } } else { match depth { 8 => "rgb24", 12 => "gbrp12le", 16 => "rgb48le", _ => "gbrp10le" } }),
        "exr" => p(if alpha { "gbrapf32le" } else { "gbrpf32le" }),
        "targa" => p(if alpha { "bgra" } else { "bgr24" }),
        "bmp" => p("bgr24"),
        "jpeg" => p("yuvj444p"),
        "mjpeg" => p("yuvj422p"),
        "webp" => p(if alpha { "yuva420p" } else { "yuv420p" }),
        "jpeg2000" => p(match depth { 10 => "yuv422p10le", 12 => "rgb48le", _ => if alpha { "rgba" } else { "rgb24" } }),
        "gif" => None,
        "vp9" | "vp8" => p(if alpha { "yuva420p" } else if depth == 10 && codec == "vp9" { "yuv420p10le" } else { "yuv420p" }),
        "h264" | "hevc" | "av1" => {
            if encoders::is_hardware(encoder) {
                if encoder.ends_with("_vaapi") {
                    return None;
                }
                if depth == 10 {
                    if chroma == "422" && encoders::four_two_two(encoder) {
                        return p("p210le");
                    }
                    return p(encoders::ten_bit(encoder).unwrap_or("p010le"));
                }
                return p(if encoder.ends_with("_videotoolbox") || encoder.ends_with("_mf") { "yuv420p" } else { "nv12" });
            }
            if depth == 10 { p(if chroma == "422" { "yuv422p10le" } else { "yuv420p10le" }) } else { p(if chroma == "422" { "yuv422p" } else { "yuv420p" }) }
        }
        "mpeg4" => p("yuv420p"),
        _ => None,
    }
}

fn sv(list: &[&str]) -> Vec<String> {
    list.iter().map(|x| x.to_string()).collect()
}

fn video_codec_args(codec: &str, encoder: &str, s: &Value, fps: f64, w: u32, h: u32, pass_no: u8, passlog: &str, notes: &mut Vec<String>) -> Vec<String> {
    let v = &s["video"];
    let rc = v["rateControl"].as_str().unwrap_or("vbr1");
    let target = v["targetBitrate"].as_f64().unwrap_or(10.0);
    let peak = v["maxBitrate"].as_f64().unwrap_or(target).max(target);
    let q = v["quality"].as_f64().unwrap_or(75.0);
    let hq = s["maxRenderQuality"].as_bool().unwrap_or(false);
    let hard = encoders::is_hardware(encoder);
    let mut a: Vec<String> = sv(&["-c:v", encoder]);
    let mut push = |x: &[&str]| a.extend(x.iter().map(|y| y.to_string()));
    let (tb, pb, pb2, tb2) = (bits(target), bits(peak), bits(peak * 2.0), bits(target * 2.0));
    match codec {
        "h264" | "hevc" => {
            if encoder == "libx264" || encoder == "libx265" {
                push(&["-preset", if hq { "slow" } else { "medium" }]);
                if rc == "quality" {
                    push(&["-crf", &(quality_crf(q, 0.0, 51.0) + if encoder == "libx265" { 2 } else { 0 }).to_string()]);
                } else if rc == "cbr" {
                    push(&["-b:v", &tb, "-minrate", &tb, "-maxrate", &tb, "-bufsize", &tb2]);
                    if encoder == "libx264" {
                        push(&["-x264-params", "nal-hrd=cbr"]);
                    }
                } else {
                    push(&["-b:v", &tb, "-maxrate", &pb, "-bufsize", &pb2]);
                    if rc == "vbr2" && pass_no > 0 {
                        if encoder == "libx264" {
                            push(&["-pass", &pass_no.to_string(), "-passlogfile", passlog]);
                        } else {
                            push(&["-x265-params", &format!("pass={pass_no}:stats={}.log", passlog.replace('\\', "/").replace(':', "\\:"))]);
                        }
                    }
                }
                let prof = v["profile"].as_str().unwrap_or("");
                if encoder == "libx264" && ["baseline", "main", "high", "high10", "high422"].contains(&prof) {
                    push(&["-profile:v", prof]);
                }
                if encoder == "libx265" && ["main", "main10", "main422-10"].contains(&prof) {
                    push(&["-profile:v", prof]);
                }
            } else if encoder == "libopenh264" {
                push(&["-b:v", &tb, "-maxrate", &pb]);
            } else if encoder.ends_with("_videotoolbox") {
                match rc {
                    "quality" => push(&["-q:v", &(q.clamp(1.0, 100.0) as i64).to_string()]),
                    "cbr" => push(&["-b:v", &tb, "-constant_bit_rate", "1"]),
                    _ => push(&["-b:v", &tb, "-maxrate", &pb, "-bufsize", &pb2]),
                }
                push(&["-allow_sw", "1"]);
                let prof = v["profile"].as_str().unwrap_or("");
                if codec == "h264" && ["baseline", "main", "high"].contains(&prof) {
                    push(&["-profile:v", prof]);
                }
                if codec == "hevc" && v["bitDepth"].as_i64() == Some(10) {
                    push(&["-profile:v", "main10"]);
                }
            } else if encoder.ends_with("_nvenc") {
                push(&["-preset", if hq { "p6" } else { "p4" }]);
                match rc {
                    "quality" => push(&["-rc", "vbr", "-cq", &quality_crf(q, 0.0, 51.0).to_string(), "-b:v", "0"]),
                    "cbr" => push(&["-rc", "cbr", "-b:v", &tb]),
                    _ => {
                        push(&["-rc", "vbr", "-b:v", &tb, "-maxrate", &pb, "-bufsize", &pb2]);
                        if rc == "vbr2" {
                            push(&["-multipass", "fullres"]);
                        }
                    }
                }
            } else if encoder.ends_with("_qsv") {
                if rc == "quality" { push(&["-global_quality", &quality_crf(q, 0.0, 51.0).to_string()]) } else { push(&["-b:v", &tb, "-maxrate", if rc == "cbr" { &tb } else { &pb }]) }
            } else if encoder.ends_with("_amf") {
                match rc {
                    "quality" => {
                        let qp = quality_crf(q, 0.0, 51.0).to_string();
                        push(&["-rc", "cqp", "-qp_i", &qp, "-qp_p", &qp]);
                    }
                    "cbr" => push(&["-rc", "cbr", "-b:v", &tb]),
                    _ => push(&["-rc", "vbr_peak", "-b:v", &tb, "-maxrate", &pb]),
                }
            } else if encoder.ends_with("_vaapi") {
                match rc {
                    "quality" => push(&["-rc_mode", "CQP", "-qp", &quality_crf(q, 0.0, 51.0).to_string()]),
                    "cbr" => push(&["-rc_mode", "CBR", "-b:v", &tb]),
                    _ => push(&["-rc_mode", "VBR", "-b:v", &tb, "-maxrate", &pb]),
                }
            } else if encoder.ends_with("_mf") {
                match rc {
                    "quality" => push(&["-rate_control", "quality", "-quality", &(q as i64).to_string()]),
                    "cbr" => push(&["-rate_control", "cbr", "-b:v", &tb]),
                    _ => push(&["-rate_control", "pc_vbr", "-b:v", &tb]),
                }
            } else if encoder.ends_with("_mediacodec") {
                match rc {
                    "cbr" => push(&["-bitrate_mode", "cbr", "-b:v", &tb]),
                    _ => push(&["-bitrate_mode", "vbr", "-b:v", &tb, "-maxrate", &pb]),
                }
                if rc == "quality" {
                    notes.push(format!("{encoder} has no constant quality mode on this device; it encodes at the target bitrate"));
                }
            }
            if rc == "vbr2" && hard && !encoder.ends_with("_nvenc") {
                notes.push(format!("{encoder} encodes in one pass; VBR 2 pass asks for software encoding"));
            }
            let level = v["level"].as_str().unwrap_or("auto");
            if level != "auto" && (encoder == "libx264" || encoder == "libx265" || (hard && !encoder.ends_with("_videotoolbox") && !encoder.ends_with("_mediacodec"))) {
                push(&["-level:v", level]);
            }
        }
        "av1" => {
            if encoder == "libsvtav1" {
                push(&["-preset", if hq { "6" } else { "8" }]);
                if rc == "quality" { push(&["-crf", &quality_crf(q, 0.0, 63.0).to_string()]) } else { push(&["-b:v", &tb]) }
            } else if encoder == "libaom-av1" {
                push(&["-cpu-used", "4", "-row-mt", "1"]);
                if rc == "quality" { push(&["-crf", &quality_crf(q, 0.0, 63.0).to_string(), "-b:v", "0"]) } else { push(&["-b:v", &tb]) }
            } else if encoder.ends_with("_nvenc") {
                if rc == "quality" { push(&["-rc", "vbr", "-cq", &quality_crf(q, 0.0, 51.0).to_string(), "-b:v", "0"]) } else { push(&["-rc", "vbr", "-b:v", &tb, "-maxrate", &pb]) }
            } else if rc == "quality" {
                push(&["-global_quality", &quality_crf(q, 0.0, 51.0).to_string()]);
            } else {
                push(&["-b:v", &tb]);
            }
        }
        "vp9" | "vp8" => {
            if encoder.starts_with("libvpx") {
                push(&["-deadline", "good", "-cpu-used", if hq { "1" } else { "3" }, "-row-mt", "1"]);
                match rc {
                    "quality" => push(&["-crf", &quality_crf(q, 4.0, 63.0).to_string(), "-b:v", "0"]),
                    "cbr" => push(&["-b:v", &tb, "-minrate", &tb, "-maxrate", &tb]),
                    _ => {
                        push(&["-b:v", &tb, "-maxrate", &pb]);
                        if rc == "vbr2" && pass_no > 0 {
                            push(&["-pass", &pass_no.to_string(), "-passlogfile", passlog]);
                        }
                    }
                }
                if v["alpha"].as_bool().unwrap_or(false) {
                    push(&["-auto-alt-ref", "0"]);
                }
            } else {
                push(&["-b:v", &tb]);
            }
        }
        "prores" => {
            let flavor = v["flavor"].as_str().unwrap_or("hq");
            if encoder == "prores_videotoolbox" {
                push(&["-profile:v", match flavor { "proxy" => "proxy", "lt" => "lt", "422" => "standard", "4444" => "4444", "4444xq" => "xq", _ => "hq" }]);
            } else {
                let prof = match flavor { "proxy" => "0", "lt" => "1", "422" => "2", "4444" => "4", "4444xq" => "5", _ => "3" };
                push(&["-profile:v", prof, "-vendor", "apl0"]);
                if v["alpha"].as_bool().unwrap_or(false) && flavor.starts_with("4444") && encoder == "prores_ks" {
                    push(&["-alpha_bits", "16"]);
                }
            }
        }
        "dnxhr" => {
            let flavor = v["flavor"].as_str().unwrap_or("dnxhr_hq");
            if flavor.starts_with("dnxhr") {
                push(&["-profile:v", flavor]);
            } else {
                let base = match flavor { "dnxhd_36" => 36, "dnxhd_220" | "dnxhd_220x" => 220, _ => 145 };
                let pal = (fps - 25.0).abs() < 0.1 || (fps - 50.0).abs() < 0.1;
                let rate = if pal { match base { 145 => 120, 220 => 185, x => x } } else { base };
                push(&["-profile:v", "dnxhd", "-b:v", &format!("{rate}M")]);
                if w != 1920 || h != 1080 {
                    notes.push("DNxHD needs a 1920x1080 frame; set the frame size to 1920x1080".into());
                }
            }
        }
        "cineform" => {
            let qv = match v["flavor"].as_str().unwrap_or("high") { "low" => "low", "medium" => "medium", "filmscan1" => "film1", "filmscan2" => "film2", "filmscan3" => "film3+", _ => "high" };
            push(&["-quality", qv]);
        }
        "xdcam" => {
            let rate = if v["flavor"].as_str() == Some("35") { "35M" } else { "50M" };
            push(&["-b:v", rate, "-minrate", rate, "-maxrate", rate, "-bufsize", "17825792", "-rc_init_occupancy", "17825792", "-g", "12", "-bf", "2", "-intra_vlc", "1", "-non_linear_quant", "1", "-qmin", "1", "-qmax", "12", "-dc", "10", "-lmin", "QP2LAMBDA", "-ps", "1", "-sc_threshold", "1000000000"]);
        }
        "imx" => {
            let rate = format!("{}M", v["flavor"].as_str().unwrap_or("50_625").split('_').next().unwrap_or("50"));
            let top = if v["flavor"].as_str().unwrap_or("").ends_with("525") { "0" } else { "1" };
            push(&["-g", "1", "-flags", "+ildct+low_delay", "-top", top, "-dc", "10", "-non_linear_quant", "1", "-intra_vlc", "1", "-qmin", "1", "-qmax", "28", "-ps", "1",
                   "-rc_max_vbv_use", "1", "-rc_min_vbv_use", "1", "-b:v", &rate, "-minrate", &rate, "-maxrate", &rate, "-bufsize", "2000000", "-rc_init_occupancy", "2000000"]);
        }
        "dcp_j2k" => push(&["-pix_fmt", "gbrp12be"]),
        "mpeg2" => {
            if rc == "cbr" {
                push(&["-b:v", &tb, "-minrate", &tb, "-maxrate", &tb, "-bufsize", &tb]);
            } else {
                push(&["-b:v", &tb, "-maxrate", &pb, "-bufsize", if s["format"] == "mpeg2_dvd" { "1835k" } else { &pb }]);
                if rc == "vbr2" && pass_no > 0 {
                    push(&["-pass", &pass_no.to_string(), "-passlogfile", passlog]);
                }
            }
            if v["profile"] == "422" {
                push(&["-profile:v", "0", "-level:v", "2"]);
            }
        }
        "mpeg4" => {
            if rc == "quality" {
                push(&["-q:v", &((31.0 - q * 0.3).round().clamp(1.0, 31.0) as i64).to_string()]);
            } else {
                push(&["-b:v", &tb, "-maxrate", &pb]);
                if rc == "vbr2" && pass_no > 0 {
                    push(&["-pass", &pass_no.to_string(), "-passlogfile", passlog]);
                }
            }
        }
        "mjpeg" | "jpeg" => push(&["-q:v", &((31.0 - q * 0.29).round().clamp(1.0, 31.0) as i64).to_string()]),
        "jpeg2000" => {
            if encoder == "libopenjpeg" {
                push(&["-compression_level", &(((100.0 - q) / 4.0).round().clamp(0.0, 30.0) as i64).to_string()]);
            } else if q >= 100.0 {
                push(&["-pred", "dwt53"]);
            } else {
                push(&["-q:v", &((31.0 - q * 0.3).round().clamp(1.0, 31.0) as i64).to_string()]);
            }
        }
        "tiff" => push(&["-compression_algo", match v["flavor"].as_str().unwrap_or("lzw") { "none" => "raw", "deflate" => "deflate", "packbits" => "packbits", _ => "lzw" }]),
        "exr" => push(&["-compression", match v["flavor"].as_str().unwrap_or("zip1") { "none" => "0", "rle" => "1", "zip16" => "3", _ => "2" }, "-format", if v["bitDepth"].as_i64() == Some(32) { "2" } else { "1" }]),
        "ffv1" => push(&["-level", "3", "-g", "1", "-slicecrc", "1", "-slices", "16"]),
        "webp" => push(&["-quality", &(q as i64).to_string(), "-loop", "0"]),
        "uncompressed" => {
            if v["flavor"].as_str() == Some("v210") {
                a[1] = "v210".into();
            }
        }
        _ => {}
    }
    if let Some(kd) = v["keyframeDistance"].as_i64() {
        if ["h264", "hevc", "av1", "vp9", "vp8", "mpeg2", "mpeg4"].contains(&codec) {
            a.extend(sv(&["-g", &kd.to_string()]));
        }
    }
    a
}

fn audio_codec_args(s: &Value) -> Res<(Vec<String>, String)> {
    let a = &s["audio"];
    let codec = a["codec"].as_str().unwrap_or("aac");
    let depth = a["bitDepth"].as_i64().unwrap_or(16);
    if codec == "pcm" && s["multiplexer"]["container"] == "m2ts" {
        let enc = "pcm_bluray".to_string();
        return Ok((sv(&["-c:a", &enc, "-sample_fmt", if depth >= 24 { "s32" } else { "s16" }]), enc));
    }
    if codec == "pcm" {
        let big = s["format"] == "aiff";
        let enc = if a["float"].as_bool().unwrap_or(false) && depth == 32 {
            if big { "pcm_f32be".to_string() } else { "pcm_f32le".to_string() }
        } else {
            format!("{}{}", match depth { 24 => "pcm_s24", 32 => "pcm_s32", _ => "pcm_s16" }, if big { "be" } else { "le" })
        };
        return Ok((sv(&["-c:a", &enc]), enc));
    }
    let ac = acodec(codec);
    let family = ac["family"].as_str().unwrap_or(codec);
    let hint = if codec == "mp3" { "; for MP3 build LAME (./formencoder install-tools lame)" } else { "" };
    let enc = encoders::choose_audio(family).ok_or_else(|| {
        let label = ac["label"].as_str().unwrap_or(codec);
        if cfg!(target_os = "android") {
            return format!("this build of formencoder for Android has no {label} encoder; choose another audio codec");
        }
        format!("no {label} encoder in this ffmpeg; choose another audio codec or point Preferences > FFmpeg at a build that has one{hint}")
    })?;
    if encoders::is_external(&enc) {
        return Ok((sv(&["-c:a", "pcm_s16le"]), enc));
    }
    let mut out = sv(&["-c:a", &enc]);
    if ac.get("lossy").is_some() {
        out.extend(sv(&["-b:a", &format!("{}k", a["bitrate"].as_i64().unwrap_or(192))]));
    }
    if codec == "flac" {
        out.extend(sv(&["-sample_fmt", if depth > 16 { "s32" } else { "s16" }]));
        if depth == 24 {
            out.extend(sv(&["-bits_per_raw_sample", "24"]));
        }
    }
    if codec == "alac" {
        out.extend(sv(&["-sample_fmt", if depth > 16 { "s32p" } else { "s16p" }]));
    }
    if enc == "opus" || enc == "vorbis" {
        out.extend(sv(&["-strict", "-2"]));
    }
    Ok((out, enc))
}

struct Lame {
    capture: Vec<String>,
    post: Vec<Vec<String>>,
    mp3s: Vec<String>,
}

impl Lame {
    fn sound_inputs(&self) -> Vec<String> {
        let mut a: Vec<String> = self.mp3s.iter().flat_map(|m| ["-i".to_string(), m.clone()]).collect();
        a.extend(sv(&["-map", "0:v"]));
        a.extend((1..=self.mp3s.len()).flat_map(|i| ["-map".to_string(), format!("{i}:a")]));
        a
    }
}

fn lame_steps(s: &Value, work: &Path, tracks: usize, alone: Option<&str>) -> Res<Lame> {
    let lame = crate::tools::require("lame", "MP3")?.to_string_lossy().into_owned();
    let inside = |name: String| work.join(name).to_string_lossy().into_owned();
    let wavs: Vec<String> = (0..tracks).map(|i| inside(format!("lame_in{i}.wav"))).collect();
    let mp3s: Vec<String> = match alone {
        Some(path) => vec![path.to_string()],
        None => (0..tracks).map(|i| inside(format!("lame_out{i}.mp3"))).collect(),
    };
    let mut post = Vec::new();
    let capture = if tracks == 1 {
        sv(&["-c:a", "pcm_s16le", "-f", "wav", &wavs[0]])
    } else {
        let all = inside("lame_in.mka".into());
        let mut split = sv(&[&ffmpeg::ffmpeg(), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", &all]);
        for (i, wav) in wavs.iter().enumerate() {
            split.extend(sv(&["-map", &format!("0:a:{i}"), "-c", "copy", "-f", "wav", wav]));
        }
        post.push(split);
        sv(&["-c:a", "pcm_s16le", "-f", "matroska", &all])
    };
    let rate = s["audio"]["bitrate"].as_i64().unwrap_or(320).to_string();
    post.extend(wavs.iter().zip(&mp3s).map(|(wav, mp3)| sv(&[&lame, "--quiet", "-q", "2", "-b", &rate, "--cbr", wav, mp3])));
    Ok(Lame { capture, post, mp3s })
}

pub fn input_args(src_path: &str,info: &Value, interp: &Value, a: f64, dur: f64, fps_hint: f64) -> Vec<String> {
    let mut args = Vec::new();
    if info["kind"] == "sequence" {
        let seq = &info["sequence"];
        let rate = interp["frameRate"].as_f64().or(info["video"]["fps"].as_f64()).unwrap_or(25.0);
        args.extend(sv(&["-f", "image2", "-framerate", &rate_str(rate), "-start_number", &seq["first"].as_i64().unwrap_or(0).to_string()]));
        if a > 0.0 {
            args.extend(sv(&["-ss", &format!("{a:.6}")]));
        }
        if dur > 0.0 {
            args.extend(sv(&["-t", &format!("{dur:.6}")]));
        }
        args.extend(sv(&["-i", seq["pattern"].as_str().unwrap_or(src_path)]));
        return args;
    }
    if info["kind"] == "image" {
        return sv(&["-loop", "1", "-framerate", &rate_str(fps_hint), "-t", &format!("{dur:.6}"), "-i", src_path]);
    }
    if info["kind"] == "video" && crate::prefs::load()["hwDecode"] == "auto" && ffmpeg::hwaccels_available() {
        args.extend(sv(&["-hwaccel", "auto"]));
    }
    if a > 0.0 {
        args.extend(sv(&["-ss", &format!("{a:.6}")]));
    }
    args.extend(sv(&["-t", &format!("{dur:.6}"), "-i", src_path]));
    args
}

pub fn measure_loudness(inputs: &[String], filters: &[String]) -> Vec<Option<Value>> {
    let mut found: Vec<Option<Value>> = vec![None; filters.len()];
    let mut args = sv(&["-hide_banner", "-nostats"]);
    args.extend_from_slice(inputs);
    args.extend(sv(&["-filter_complex", &filters.iter().enumerate().map(|(i, f)| format!("{f}[aout{i}]")).collect::<Vec<_>>().join(";")]));
    for i in 0..filters.len() {
        args.extend(sv(&["-map", &format!("[aout{i}]")]));
    }
    args.extend(sv(&["-f", "null", "-"]));
    let Ok(out) = child_output(ffmpeg::ff().args(&args).stdin(Stdio::null())) else { return found };
    let text = String::from_utf8_lossy(&out.stderr);
    for c in Regex::new(r"\[loudnorm@t(\d+) @ [^\]]*\]\s*(\{[^{}]*\})").unwrap().captures_iter(&text) {
        let m = serde_json::from_str::<Value>(&c[2]).ok().filter(|m| m["input_i"].as_str().and_then(|x| x.parse::<f64>().ok()).is_some_and(|x| (-99.0..=0.0).contains(&x)));
        if let Some(slot) = c[1].parse::<usize>().ok().and_then(|i| found.get_mut(i)) {
            *slot = m;
        }
    }
    found
}

fn loudnorm(target: f64, tp: f64, lra: f64, measured: Option<&Value>) -> String {
    match measured {
        Some(m) => format!("loudnorm=I={target}:TP={tp}:LRA={lra}:measured_I={}:measured_TP={}:measured_LRA={}:measured_thresh={}:offset={}:linear=true", m["input_i"].as_str().unwrap_or("-23"), m["input_tp"].as_str().unwrap_or("-1"), m["input_lra"].as_str().unwrap_or("7"), m["input_thresh"].as_str().unwrap_or("-33"), m["target_offset"].as_str().unwrap_or("0")),
        None => format!("loudnorm=I={target}:TP={tp}:LRA={lra}"),
    }
}

pub fn measure_file(path: &str) -> Value {
    let Ok(out) = child_output(ffmpeg::ff().args(["-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"]).stdin(Stdio::null())) else { return json!({}) };
    let text = String::from_utf8_lossy(&out.stderr);
    let summary = text.rfind("Summary:").map(|i| &text[i..]).unwrap_or("");
    let mut m = serde_json::Map::new();
    for (k, pat) in [("integrated", r"I:\s+(-?[\d.]+) LUFS"), ("lra", r"LRA:\s+(-?[\d.]+) LU"), ("truePeak", r"Peak:\s+(-?[\d.]+) dBFS")] {
        if let Some(c) = Regex::new(pat).unwrap().captures(summary) {
            if let Ok(v) = c[1].parse::<f64>() {
                m.insert(k.into(), json!(v));
            }
        }
    }
    Value::Object(m)
}

pub fn tuner_frames(path: &str, start: f64, dur: f64, fps: f64, change: i64, skip: f64) -> Vec<i64> {
    // Each frame becomes a 64 bit perceptual hash of a 9x8 greyscale copy: every pixel is compared with its right neighbour. The score of a
    // pair of adjacent frames is the Hamming distance between their hashes.
    let vf = format!("fps={},scale=9:8:flags=area,format=gray", rate_str(fps));
    let Ok(out) = child_output(ffmpeg::ff().args(["-hide_banner", "-nostats", "-ss", &format!("{start:.6}"), "-i", path, "-t", &format!("{dur:.6}"), "-map", "0:v:0", "-vf", &vf, "-f", "rawvideo", "-pix_fmt", "gray", "-"]).stdin(Stdio::null())) else { return Vec::new() };
    let hashes: Vec<u64> = out
        .stdout
        .chunks_exact(72)
        .map(|f| {
            let mut h = 0u64;
            for y in 0..8 {
                for x in 0..8 {
                    h = (h << 1) | u64::from(f[y * 9 + x] > f[y * 9 + x + 1]);
                }
            }
            h
        })
        .collect();
    let values: Vec<u32> = hashes.windows(2).map(|w| (w[0] ^ w[1]).count_ones()).collect();
    if values.is_empty() || change <= 0 {
        return Vec::new();
    }
    let first = ((skip * fps) as usize).max(1);
    let mut ranked: Vec<usize> = (first..values.len()).collect();
    ranked.sort_by(|a, b| values[*a].cmp(&values[*b]).then(a.cmp(b)));
    let spacing = (values.len() / change.max(1) as usize / 3).max(2);
    let mut chosen: Vec<usize> = Vec::new();
    for &i in &ranked {
        if chosen.len() as i64 >= change {
            break;
        }
        if chosen.iter().all(|t| (*t as i64 - i as i64).unsigned_abs() as usize >= spacing) {
            chosen.push(i);
        }
    }
    for &i in &ranked {
        if chosen.len() as i64 >= change {
            break;
        }
        if !chosen.contains(&i) {
            chosen.push(i);
        }
    }
    chosen.sort();
    chosen.into_iter().map(|x| x as i64).collect()
}

fn sum_terms(idx: &[i64], f: &str, var: &str) -> String {
    if idx.is_empty() { "0".into() } else { idx.iter().map(|k| format!("{f}({var},{k})")).collect::<Vec<_>>().join("+") }
}

pub struct BuildOptions<'a> {
    pub preview_at: Option<f64>,
    pub preview_width: Option<u32>,
    pub still_duration: f64,
    pub threads: i64,
    pub measured: &'a Measured,
}

pub fn tuner_factor(s: &Value, dur: f64) -> f64 {
    let t = &s["effects"]["timeTuner"];
    if !t["enabled"].as_bool().unwrap_or(false) || dur <= 0.0 {
        return 1.0;
    }
    let f = if let Some(target) = t["targetDuration"].as_f64() { target / dur } else { 1.0 + t["percent"].as_f64().unwrap_or(0.0) / 100.0 };
    f.clamp(0.9, 1.1)
}

pub fn loudness_targets(s: &Value) -> (f64, f64, f64) {
    let l = &s["effects"]["loudness"];
    let std = l["standard"].as_str().unwrap_or("ebu-r128");
    let stds = loudness_standards();
    let sd = &stds[std];
    let target = sd["target"].as_f64().unwrap_or_else(|| l["target"].as_f64().unwrap_or(-23.0));
    let tp = sd["truePeak"].as_f64().unwrap_or_else(|| l["truePeak"].as_f64().unwrap_or(-1.0));
    (target, tp, l["lra"].as_f64().unwrap_or(11.0))
}

fn write_png(img: &Rgba, path: &Path) -> Res<PathBuf> {
    if let Some(p) = path.parent() {
        let _ = fs::create_dir_all(p);
    }
    fs::write(path, img.png()).map_err(|e| e.to_string())?;
    Ok(path.to_path_buf())
}

fn caption_frame(cues: &[Cue], at: f64, w: u32, h: u32, size: f64, color: &str, bg: f64, top: bool) -> Option<Rgba> {
    let cue = cues.iter().find(|c| c.start <= at && at < c.end)?;
    Some(caption_image(&cue.text, w, h, size, color, bg, top))
}

fn caption_image(text_value: &str, w: u32, h: u32, size: f64, color: &str, bg: f64, top: bool) -> Rgba {
    let mut frame = Rgba::new(w, h);
    let mut sz = size;
    let mut b = text::text_box(text_value, sz, color, 100.0, bg, false);
    while b.w as f64 > w as f64 * 0.94 && sz > 8.0 {
        sz *= 0.9;
        b = text::text_box(text_value, sz, color, 100.0, bg, false);
    }
    let x = ((w as i64 - b.w as i64) / 2).max(0);
    let y = if top { (h as f64 * 0.08) as i64 } else { (h as i64 - b.h as i64 - (h as f64 * 0.08) as i64).max(0) };
    frame.paste(&b, x, y);
    frame
}

fn caption_concat(cues: &[Cue], end: f64, folder: &Path, w: u32, h: u32, size: f64, color: &str, bg: f64, top: bool) -> Res<Option<PathBuf>> {
    fs::create_dir_all(folder).map_err(|e| e.to_string())?;
    let blank = write_png(&Rgba::new(w, h), &folder.join("blank.png"))?;
    let mut entries: Vec<(PathBuf, f64)> = Vec::new();
    let mut cursor = 0.0;
    for (i, c) in cues.iter().filter(|c| c.end > 0.0 && c.start < end).enumerate() {
        let (a, b) = (c.start.max(0.0), c.end.min(end));
        if a > cursor {
            entries.push((blank.clone(), a - cursor));
        }
        let path = write_png(&caption_image(&c.text, w, h, size, color, bg, top), &folder.join(format!("cue_{i:05}.png")))?;
        entries.push((path, b - a));
        cursor = b;
    }
    if entries.is_empty() {
        return Ok(None);
    }
    if end > cursor {
        entries.push((blank, end - cursor));
    }
    let mut lines = vec!["ffconcat version 1.0".to_string()];
    for (p, d) in &entries {
        lines.push(format!("file '{}'", p.to_string_lossy().replace('\\', "/").replace('\'', "'\\''")));
        lines.push(format!("duration {:.4}", d.max(0.001)));
    }
    lines.push(format!("file '{}'", entries.last().unwrap().0.to_string_lossy().replace('\\', "/").replace('\'', "'\\''")));
    let listing = folder.join("captions.ffconcat");
    fs::write(&listing, lines.join("\n") + "\n").map_err(|e| e.to_string())?;
    Ok(Some(listing))
}

pub fn missing_encoder(label: &str) -> String {
    format!("no {label} encoder works in this ffmpeg on this computer. The bundled LGPL ffmpeg encodes H.264 and HEVC only through the GPU's own encoder; for software encoding download OpenH264 from Cisco (Preferences > Delivery Tools, or ./formencoder install-tools openh264) or build Kvazaar for HEVC (./formencoder install-tools kvazaar), or point Preferences > FFmpeg at a build that has one (format.encoders lists what this machine has)")
}

pub fn build(src: &Source, s: &Value, output: &str, work: &Path, opt: &BuildOptions) -> Res<Plan> {
    let info = &src.info;
    let fmt = formats::get(s["format"].as_str().unwrap_or("h264"))?;
    let fmt_id = s["format"].as_str().unwrap_or("h264");
    if src.stitch.is_empty() {
        paths::local_input(&src.path, "the source")?;
    }
    for (p, _) in &src.stitch {
        paths::local_input(p, "a stitched source")?;
    }
    if let Some(a) = &src.audio_path {
        paths::local_input(a, "the audio source")?;
    }
    let kept;
    let output = if opt.preview_at.is_some() {
        output
    } else {
        kept = paths::local_output(output, "the output path")?;
        kept.as_str()
    };
    let work_abs = paths::absolute_or_same(&work.to_string_lossy());
    let work = Path::new(&work_abs);
    let mut plan = Plan { output: output.into(), ..Default::default() };
    let _ = fs::create_dir_all(work);
    let fmt_video = !fmt["video"].as_array().map(|a| a.is_empty()).unwrap_or(true);
    let fmt_audio = !fmt["audio"].as_array().map(|a| a.is_empty()).unwrap_or(true);
    let src_has_audio = !info["audio"].as_array().map(|a| a.is_empty()).unwrap_or(true) || src.audio_path.is_some() || src.stitch.iter().any(|(_, i)| !i["audio"].as_array().map(|a| a.is_empty()).unwrap_or(true));
    let preview = opt.preview_at.is_some();
    let has_video = !info["video"].is_null() && s["exportVideo"].as_bool().unwrap_or(true) && fmt_video;
    let silent_tracks = !src_has_audio && fmt.get("package").is_some() && s["audio"]["channels"] == "custom";
    let has_audio = (src_has_audio || silent_tracks) && s["exportAudio"].as_bool().unwrap_or(true) && fmt_audio && !preview;
    if formats::is_audio_only(fmt_id) && !src_has_audio {
        return Err(format!("{} has no audio for an audio-only format", info["name"].as_str().unwrap_or(&src.path)));
    }
    if !has_video && !has_audio && !preview {
        return Err("nothing to export: the source has no stream this format can carry, or Export Video and Export Audio are both off".into());
    }
    let mut g = geometry(info, s, &src.interpret);
    let (w, h) = if has_video || preview { output_size(s, &g) } else { (0, 0) };
    let fps = out_fps(s, &g, info);
    let (mut a, mut b) = range_of(s, info, &src.range)?;
    if !src.stitch.is_empty() {
        a = 0.0;
        b = src.stitch.iter().map(|(_, i)| n(&i["duration"])).sum();
    }
    if info["kind"] == "image" && b - a <= 0.0 {
        b = a + opt.still_duration;
    }
    let dur = (b - a).max(0.0);
    plan.in_point = a;
    let eff = &s["effects"];
    let factor = if preview { 1.0 } else { tuner_factor(s, dur) };
    let tuner = &opt.measured.tuner_frames;
    let tuner_mode = if tuner.is_empty() { "" } else if factor < 1.0 { "drop" } else { "add" };
    if (factor - 1.0).abs() > 1e-6 {
        plan.notes.push(format!("Fit Tuning: {dur:.3}s to {:.3}s, {} frames {} where the picture changes least", dur * factor, tuner.len(), if factor < 1.0 { "removed" } else { "added" }));
    }
    plan.tuner_factor = factor;
    let out_dur = dur * factor;
    plan.duration = out_dur;
    plan.fps = fps;
    plan.width = w;
    plan.height = h;
    plan.frames = if has_video { ((out_dur * fps).round() as i64).max(1) } else { 0 };
    let mut inputs: Vec<String> = Vec::new();
    let mut graph: Vec<String> = Vec::new();
    let mut n_in: usize;
    let mut vlabel = "[0:v:0]".to_string();
    let mut alabel = "[0:a:0]".to_string();
    let r = rate_str(fps);
    if !src.stitch.is_empty() {
        for (p, i) in &src.stitch {
            inputs.extend(input_args(p, i, &Value::Null, 0.0, n(&i["duration"]).max(0.04), fps));
        }
        n_in = src.stitch.len();
        let mut segs = String::new();
        for (k, (_, i)) in src.stitch.iter().enumerate() {
            let d = n(&i["duration"]).max(0.04);
            if !i["video"].is_null() {
                graph.push(format!("[{k}:v:0]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={r},format=yuv444p[sv{k}]"));
            } else {
                graph.push(format!("color=c=black:s={w}x{h}:r={r}:d={d:.3},format=yuv444p[sv{k}]"));
            }
            if !i["audio"].as_array().map(|x| x.is_empty()).unwrap_or(true) {
                graph.push(format!("[{k}:a:0]aresample=48000,aformat=channel_layouts=stereo:sample_fmts=fltp[sa{k}]"));
            } else {
                graph.push(format!("anullsrc=r=48000:cl=stereo,atrim=0:{d:.3}[sa{k}]"));
            }
            segs.push_str(&format!("[sv{k}][sa{k}]"));
        }
        graph.push(format!("{segs}concat=n={}:v=1:a=1[stv][sta]", src.stitch.len()));
        vlabel = "[stv]".into();
        alabel = "[sta]".into();
        g = Geometry { w, h, crop_w: w, crop_h: h, crop: (0, 0, 0, 0), sar: 1.0, fps };
    } else {
        if let Some(pt) = opt.preview_at {
            let t = a + pt.clamp(0.0, (dur - 1.0 / fps.max(1.0)).max(0.0));
            if info["kind"] == "sequence" {
                let seq = &info["sequence"];
                let rate = src.interpret["frameRate"].as_f64().or(info["video"]["fps"].as_f64()).unwrap_or(25.0);
                inputs.extend(sv(&["-f", "image2", "-framerate", &rate_str(rate), "-start_number", &(seq["first"].as_i64().unwrap_or(0) + (t * rate) as i64).to_string(), "-i", seq["pattern"].as_str().unwrap_or(&src.path)]));
            } else if info["kind"] == "image" {
                inputs.extend(sv(&["-i", &src.path]));
            } else {
                inputs.extend(sv(&["-ss", &format!("{t:.6}"), "-i", &src.path]));
            }
        } else {
            inputs.extend(input_args(&src.path, info, &src.interpret, a, dur, fps));
        }
        n_in = 1;
        if let Some(ap) = &src.audio_path {
            if !preview {
                inputs.extend(sv(&["-ss", &format!("{a:.6}"), "-t", &format!("{dur:.6}"), "-i", ap]));
                alabel = format!("[{n_in}:a:0]");
                n_in += 1;
            }
        }
    }
    let interp = &src.interpret;
    let mut label = vlabel.clone();
    if has_video || preview {
        let mut chain: Vec<String> = Vec::new();
        if src.stitch.is_empty() {
            if let Some(fr) = interp["frameRate"].as_f64() {
                if info["kind"] == "video" {
                    chain.push(format!("setpts=N/({}*TB)", rate_str(fr)));
                }
            }
            if let Some(fo) = interp["fieldOrder"].as_str().filter(|x| *x == "tff" || *x == "bff") {
                chain.push(format!("setfield={fo}"));
            }
            match ((interp["rotation"].as_i64().unwrap_or(0) + s["rotation"].as_i64().unwrap_or(0)) % 360 + 360) % 360 {
                90 => chain.push("transpose=1".into()),
                180 => chain.push("hflip,vflip".into()),
                270 => chain.push("transpose=2".into()),
                _ => {}
            }
            if crate::raw::is_bayer(info) {
                chain.extend(crate::raw::develop(interp));
            }
            match interp["alpha"].as_str() {
                Some("ignore") => chain.push("format=yuv444p".into()),
                Some("invert") => chain.push("format=rgba,lutrgb=a=negval".into()),
                _ => {}
            }
            let src_field = info["video"]["fieldOrder"].as_str().unwrap_or("progressive");
            if ["tt", "bb", "tb", "bt", "tff", "bff"].contains(&src_field) && s["video"]["fieldOrder"].as_str().unwrap_or("progressive") == "progressive" {
                chain.push(if ffmpeg::has_filter("bwdif") { "bwdif=mode=send_frame".into() } else { "yadif".into() });
            }
            let (cl, ct, cr, cb) = g.crop;
            if cl + ct + cr + cb > 0 {
                chain.push(format!("crop={}:{}:{cl}:{ct}", g.crop_w, g.crop_h));
            }
            let flags = if s["maxRenderQuality"].as_bool().unwrap_or(false) { "lanczos+accurate_rnd+full_chroma_int" } else { "bicubic" };
            let square = s["video"]["pixelAspect"].as_str() == Some("1:1");
            let anamorphic = (g.sar - 1.0).abs() > 0.001 && square;
            if anamorphic {
                chain.push(format!("scale=iw*sar:ih:flags={flags},setsar=1"));
            }
            let raster = fixed_raster(s);
            let (dw, dh) = match &raster {
                Some(r) if r.sar != (1, 1) => (even(w as f64 * r.sar.0 as f64 / r.sar.1 as f64), h),
                _ => (w, h),
            };
            if (w, h) != (g.crop_w, g.crop_h) || anamorphic || dw != w {
                chain.push(match s["scaling"].as_str().unwrap_or("fit") {
                    "stretch" => format!("scale={dw}:{dh}:flags={flags}"),
                    "fill" => format!("scale={dw}:{dh}:force_original_aspect_ratio=increase:flags={flags},crop={dw}:{dh}"),
                    "fitBlack" => format!("scale='min({dw},iw)':'min({dh},ih)':force_original_aspect_ratio=decrease:flags={flags},pad={dw}:{dh}:(ow-iw)/2:(oh-ih)/2:black"),
                    _ => format!("scale={dw}:{dh}:force_original_aspect_ratio=decrease:flags={flags},pad={dw}:{dh}:(ow-iw)/2:(oh-ih)/2:black"),
                });
                if dw != w {
                    chain.push(format!("scale={w}:{h}:flags={flags}"));
                }
            }
            if !preview && info["kind"] != "image" {
                if tuner_mode == "drop" {
                    chain.push(format!("fps={r}"));
                    chain.push(format!("select='not({})',setpts=N/({r}*TB)", sum_terms(tuner, "eq", "n")));
                } else if tuner_mode == "add" {
                    chain.push(format!("fps={r}"));
                    chain.push(format!("setpts='(N+{})/({r}*TB)'", sum_terms(tuner, "gte", "N")));
                    chain.push(format!("fps={r}"));
                } else if (fps - g.fps).abs() > 0.001 || interp["frameRate"].is_number() {
                    match s["timeInterpolation"].as_str().unwrap_or("sampling") {
                        "blending" if ffmpeg::has_filter("framerate") => chain.push(format!("framerate=fps={r}")),
                        "opticalFlow" if ffmpeg::has_filter("minterpolate") => chain.push(format!("minterpolate=fps={r}:mi_mode=mci:mc_mode=aobmc:vsbmc=1")),
                        _ => chain.push(format!("fps={r}")),
                    }
                }
            }
            if let Some(r) = &raster {
                chain.push(format!("setsar={}/{}", r.sar.0, r.sar.1));
                if r.pad_top > 0 {
                    chain.push(format!("pad={}:{}:0:{}:black", r.w, r.h + r.pad_top, r.pad_top));
                }
                if r.field != "progressive" {
                    chain.push(format!("setfield={}", r.field));
                }
            } else if let Some(px) = s["video"]["pixelAspect"].as_str().filter(|x| *x != "source") {
                chain.push(format!("setsar={}", px.replace(':', "/")));
            }
        }
        let lut_on = eff["lut"]["enabled"].as_bool().unwrap_or(false);
        let sdr_on = eff["sdrConform"]["enabled"].as_bool().unwrap_or(false);
        if s["maxDepth"].as_bool().unwrap_or(false) && (lut_on || sdr_on) {
            chain.push("format=gbrpf32le".into());
        }
        if sdr_on {
            let hdr = info["video"]["hdr"].as_str().unwrap_or("none");
            if hdr == "pq" || hdr == "hlg" {
                let sc = &eff["sdrConform"];
                let lut = colour::sdr_conform_lut(hdr, n(&sc["knee"]).max(1.0), n(&sc["peak"]).max(100.0), n(&sc["brightness"]), n(&sc["contrast"]))?;
                chain.push(format!("scale=in_color_matrix=bt2020:in_range=tv:out_range=pc,format=gbrpf32le,lut3d=file='{}':interp=tetrahedral", colour::esc(&lut)));
            } else {
                plan.notes.push("SDR Conform skipped: the source is not HDR (PQ or HLG)".into());
            }
        }
        if !chain.is_empty() {
            graph.push(format!("{vlabel}{}[vbase]", chain.join(",")));
            label = "[vbase]".into();
        }
        if lut_on {
            let lut = colour::resolve(eff["lut"]["path"].as_str().unwrap_or("")).ok_or_else(|| format!("the LUT {:?} was not found (lut.list shows the installed ones)", eff["lut"]["path"]))?;
            let intensity = n(&eff["lut"]["intensity"]).clamp(0.0, 100.0);
            if intensity >= 99.5 {
                graph.push(format!("{label}lut3d=file='{}':interp=tetrahedral[vlut]", colour::esc(&lut)));
            } else {
                let k = intensity / 100.0;
                graph.push(format!("{label}split[lutA][lutB];[lutB]lut3d=file='{}':interp=tetrahedral[lutC];[lutA][lutC]blend=all_expr='A*(1-{k:.4})+B*{k:.4}'[vlut]", colour::esc(&lut)));
            }
            label = "[vlut]".into();
        }
        let tspace = s["video"]["colorSpace"].as_str().unwrap_or("rec709");
        let sspace = colour::source_space(&info["video"]);
        let hdr_source = sspace == "rec2100pq" || sspace == "rec2100hlg";
        let mut pspace = if sdr_on && hdr_source { "rec709" } else { sspace };
        if let (Some(t), Some(sn)) = (colour::colorspace_name(tspace), colour::colorspace_name(sspace)) {
            if t != sn && !sdr_on && ffmpeg::has_filter("colorspace") {
                graph.push(format!("{label}format=yuv444p10le,colorspace=all={t}:iall={sn}[vcs]"));
                label = "[vcs]".into();
                pspace = tspace;
            }
        }
        let marked = if tspace == "source" { sspace } else { tspace };
        if marked != pspace {
            let name = |k: &str| formats::COLOR_SPACES.iter().find(|(id, _)| *id == k).map(|(_, l)| *l).unwrap_or(k).to_string();
            let hint = if lut_on { ", unless the LUT does it" } else if hdr_source && !sdr_on && marked == "rec709" { "; turn on Effects, SDR Conform to convert HDR to Rec. 709" } else { "" };
            plan.notes.push(format!("Colour: the output is marked {}, but the picture is {} and is not converted{hint}", name(marked), name(pspace)));
        }
        let lim = &eff["videoLimiter"];
        if lim["enabled"].as_bool().unwrap_or(false) {
            let lo = n(&lim["min"]).max(-7.5) / 100.0;
            let hi = n(&lim["max"]).min(120.0) / 100.0;
            let comp = n(&lim["compression"]).clamp(0.0, 30.0) / 100.0;
            let y = if comp > 0.0 {
                let knee = hi - comp;
                format!("clip(if(gt(val,minval+(maxval-minval)*{knee:.4}),minval+(maxval-minval)*({knee:.4}+{comp:.4}*(1-exp(-(val-(minval+(maxval-minval)*{knee:.4}))/((maxval-minval)*{comp:.4})))),val),minval+(maxval-minval)*{lo:.4},minval+(maxval-minval)*{hi:.4})")
            } else {
                format!("clip(val,minval+(maxval-minval)*{lo:.4},minval+(maxval-minval)*{hi:.4})")
            };
            graph.push(format!("{label}format=yuv444p10le,lutyuv=y='{y}':u='clip(val,minval,maxval)':v='clip(val,minval,maxval)'[vlim]"));
            label = "[vlim]".into();
        }
        let mut k = 0;
        let mut overlay = |inputs: &mut Vec<String>, graph: &mut Vec<String>, label: &mut String, n_in: &mut usize, png: &Path, scale: f64, position: &str, ox: f64, oy: f64, opacity: f64| {
            inputs.extend(sv(&["-loop", "1", "-i", &png.to_string_lossy()]));
            let idx = *n_in;
            *n_in += 1;
            let (x, y) = text::position_expr(position, ox, oy, w, h);
            let sc = if (scale - 1.0).abs() > 0.001 { format!("scale=iw*{scale:.4}:ih*{scale:.4},") } else { String::new() };
            let fade = if opacity < 100.0 { format!(",colorchannelmixer=aa={:.3}", (opacity / 100.0).clamp(0.0, 1.0)) } else { String::new() };
            graph.push(format!("[{idx}:v]{sc}format=rgba{fade}[ov{k}]"));
            graph.push(format!("{label}[ov{k}]overlay=x={x}:y={y}:shortest=1:format=auto[vo{k}]"));
            *label = format!("[vo{k}]");
            k += 1;
        };
        let io = &eff["imageOverlay"];
        if io["enabled"].as_bool().unwrap_or(false) {
            let p = PathBuf::from(crate::paths::expand(io["path"].as_str().unwrap_or("")));
            if !p.is_file() {
                return Err(format!("the overlay image {:?} was not found", io["path"]));
            }
            let size = n(&io["size"]).max(1.0);
            let scale = if io["absolute"].as_bool().unwrap_or(false) { size / 100.0 } else { size / 100.0 * h as f64 / 1080.0 };
            overlay(&mut inputs, &mut graph, &mut label, &mut n_in, &p, scale, io["position"].as_str().unwrap_or("bottomRight"), n(&io["offsetX"]), n(&io["offsetY"]), io["opacity"].as_f64().unwrap_or(100.0));
        }
        let no = &eff["nameOverlay"];
        if no["enabled"].as_bool().unwrap_or(false) {
            let src_name = Path::new(&src.path).file_name().map(|x| x.to_string_lossy().into_owned()).unwrap_or_default();
            let out_name = Path::new(output).file_name().map(|x| x.to_string_lossy().into_owned()).unwrap_or_default();
            let stem = |x: &str| Path::new(x).file_stem().map(|y| y.to_string_lossy().into_owned()).unwrap_or_default();
            let base = match no["source"].as_str().unwrap_or("fileName") {
                "fileNameNoExt" => stem(&src_name),
                "outputName" => out_name.clone(),
                "outputNameNoExt" => stem(&out_name),
                "none" => String::new(),
                _ => src_name.clone(),
            };
            let t = format!("{}{}{}", no["prefix"].as_str().unwrap_or(""), base, no["suffix"].as_str().unwrap_or(""));
            if !t.trim().is_empty() {
                let img = text::text_box(&t, n(&no["size"]).max(6.0) * h as f64 / 1080.0, no["color"].as_str().unwrap_or("#ffffff"), 100.0, n(&no["background"]), false);
                let p = write_png(&img, &work.join("name_overlay.png"))?;
                overlay(&mut inputs, &mut graph, &mut label, &mut n_in, &p, 1.0, no["position"].as_str().unwrap_or("bottomCenter"), n(&no["offsetX"]), n(&no["offsetY"]), no["opacity"].as_f64().unwrap_or(100.0));
            }
        }
        let to = &eff["textOverlay"];
        if to["enabled"].as_bool().unwrap_or(false) && !to["text"].as_str().unwrap_or("").trim().is_empty() {
            let img = text::text_box(to["text"].as_str().unwrap_or(""), n(&to["size"]).max(6.0) * h as f64 / 1080.0, to["color"].as_str().unwrap_or("#ffffff"), 100.0, n(&to["background"]), false);
            let p = write_png(&img, &work.join("text_overlay.png"))?;
            overlay(&mut inputs, &mut graph, &mut label, &mut n_in, &p, 1.0, to["position"].as_str().unwrap_or("topCenter"), n(&to["offsetX"]), n(&to["offsetY"]), to["opacity"].as_f64().unwrap_or(100.0));
        }
        let tc = &eff["timecodeOverlay"];
        if tc["enabled"].as_bool().unwrap_or(false) {
            let tc_fps = tc["frameRate"].as_f64().filter(|x| *x > 0.0).unwrap_or(fps);
            let mut start = if tc["source"] == "generate" {
                text::parse_timecode(tc["start"].as_str().unwrap_or("00:00:00:00"), tc_fps)
            } else {
                let media = info["timecode"].as_str().or(s["startTimecode"].as_str()).unwrap_or("00:00:00:00");
                let secs = text::parse_timecode(media, g.fps) as f64 / g.fps.max(1.0) + a;
                (secs * tc_fps).round() as i64
            };
            start += tc["offsetFrames"].as_i64().unwrap_or(0);
            let writer = Timecode::new(start, plan.frames, tc_fps, n(&tc["size"]).max(6.0) * h as f64 / 1080.0, tc["color"].as_str().unwrap_or("#ffffff"), tc["opacity"].as_f64().unwrap_or(100.0), n(&tc["background"]));
            let (x, y) = text::position_expr(tc["position"].as_str().unwrap_or("bottomLeft"), n(&tc["offsetX"]), n(&tc["offsetY"]), w, h);
            if let Some(pt) = opt.preview_at {
                let p = write_png(&writer.frame((pt * tc_fps).round() as i64), &work.join("timecode_preview.png"))?;
                overlay(&mut inputs, &mut graph, &mut label, &mut n_in, &p, 1.0, tc["position"].as_str().unwrap_or("bottomLeft"), n(&tc["offsetX"]), n(&tc["offsetY"]), 100.0);
            } else {
                inputs.extend(writer.input_args());
                let idx = n_in;
                n_in += 1;
                graph.push(format!("{label}[{idx}:v]overlay=x={x}:y={y}:eof_action=repeat:format=auto[vtc]"));
                label = "[vtc]".into();
                plan.timecode = Some(writer);
            }
        }
        let cap = &s["captions"];
        let mut cues: Vec<Cue> = Vec::new();
        if cap["mode"].as_str().unwrap_or("none") != "none" {
            let (raw, _) = captions::resolve(&src.path, info, cap["source"].as_str())?;
            cues = captions::shift(&raw, a, Some(b), factor);
            if cues.is_empty() {
                plan.notes.push("captions: no caption file or caption stream was found for this source".into());
            }
        }
        let csize = n(&cap["size"]).max(8.0) * h as f64 / 1080.0;
        let ccolor = cap["color"].as_str().unwrap_or("#ffffff").to_string();
        let cbg = cap["background"].as_f64().unwrap_or(60.0);
        let ctop = cap["position"] == "top";
        if cap["mode"] == "burnin" && !cues.is_empty() {
            if let Some(pt) = opt.preview_at {
                if let Some(img) = caption_frame(&cues, pt, w, h, csize, &ccolor, cbg, ctop) {
                    let p = write_png(&img, &work.join("caption_preview.png"))?;
                    overlay(&mut inputs, &mut graph, &mut label, &mut n_in, &p, 1.0, "topLeft", -text::margin(w, h), -text::margin(w, h), 100.0);
                }
            } else if let Some(listing) = caption_concat(&cues, out_dur, &work.join("captions"), w, h, csize, &ccolor, cbg, ctop)? {
                inputs.extend(sv(&["-f", "concat", "-safe", "0", "-i", &listing.to_string_lossy()]));
                let idx = n_in;
                n_in += 1;
                graph.push(format!("[{idx}:v]format=rgba,setpts=PTS-STARTPTS[capv]"));
                graph.push(format!("{label}[capv]overlay=0:0:eof_action=pass:format=auto[vcap]"));
                label = "[vcap]".into();
            }
        }
        if s["alphaOnly"].as_bool().unwrap_or(false) {
            graph.push(format!("{label}format=rgba,alphaextract[valpha]"));
            label = "[valpha]".into();
        }
        if !preview && cap["mode"] == "sidecar" && !cues.is_empty() {
            let f = cap["format"].as_str().unwrap_or("srt");
            plan.sidecars.push((sidecar_path(output, captions::sidecar_ext(f)), captions::write(&cues, f, cap["language"].as_str().unwrap_or("en"))));
        }
        if !preview && cap["mode"] == "embed" && !cues.is_empty() {
            let container = s["multiplexer"]["container"].as_str().unwrap_or("");
            if ["mp4", "mov", "mkv", "webm"].contains(&container) {
                let ext = if container == "webm" { "vtt" } else { "srt" };
                let sub = work.join(format!("embed.{ext}"));
                fs::write(&sub, captions::write(&cues, ext, "en")).map_err(|e| e.to_string())?;
                inputs.extend(sv(&["-i", &sub.to_string_lossy()]));
                plan.sidecars.push(("embed".into(), format!("{n_in}|{}", match container { "mkv" => "srt", "webm" => "webvtt", _ => "mov_text" })));
            } else {
                plan.notes.push(format!("captions cannot be embedded in {}; a sidecar file was written instead", if container.is_empty() { fmt_id } else { container }));
                let f = cap["format"].as_str().unwrap_or("srt");
                plan.sidecars.push((sidecar_path(output, captions::sidecar_ext(f)), captions::write(&cues, f, cap["language"].as_str().unwrap_or("en"))));
            }
        }
    }
    if preview {
        let pw = opt.preview_width.unwrap_or(w);
        let tail = if pw != w { format!("scale={pw}:-2") } else { "null".into() };
        graph.push(format!("{label}{tail},format=rgb24[vout]"));
        let mut cmd = sv(&[&ffmpeg::ffmpeg(), "-hide_banner", "-v", "error"]);
        cmd.extend(inputs);
        cmd.extend(sv(&["-filter_complex", &graph.join(";"), "-map", "[vout]", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"]));
        plan.passes = vec![cmd];
        return Ok(plan);
    }
    let vcodec_id = s["video"]["codec"].as_str().unwrap_or("").to_string();
    let mut hw_pre: Vec<String> = Vec::new();
    let mut encoder = String::new();
    if has_video {
        let vc = vcodec(&vcodec_id);
        if vcodec_id == "gif" {
            encoder = "gif".into();
        } else {
            let family = vc["family"].as_str().unwrap_or("");
            let hwpref = s["video"]["hardware"].as_str().unwrap_or("auto");
            let mut chosen = s["video"]["encoder"].as_str().filter(|e| !e.is_empty()).map(String::from).or_else(|| encoders::choose(family, hwpref));
            if s["video"]["rateControl"] == "vbr2" && hwpref != "on" {
                if let Some(c) = &chosen {
                    if encoders::is_hardware(c) && !c.ends_with("_nvenc") {
                        if let Some(soft) = encoders::choose(family, "off") {
                            chosen = Some(soft);
                        }
                    }
                }
            }
            encoder = chosen.ok_or_else(|| missing_encoder(vc["label"].as_str().unwrap_or(&vcodec_id)))?;
        }
        plan.encoder = Some(encoder.clone());
        let (pre, upload) = if encoders::is_hardware(&encoder) { encoders::hardware_io(&encoder) } else { (vec![], None) };
        hw_pre = pre;
        if vcodec_id == "gif" {
            let dither = s["video"]["dither"].as_str().unwrap_or("sierra2_4a");
            graph.push(format!("{label}split[g1][g2];[g1]palettegen=stats_mode=diff[gp];[g2][gp]paletteuse=dither={dither}[vout]"));
        } else {
            let mut tail: Vec<String> = Vec::new();
            if vcodec_id == "dcp_j2k" {
                let lut = colour::dcp_xyz_lut()?;
                tail.push(format!("format=gbrpf32le,lut3d=file='{}':interp=tetrahedral,format=gbrp12be,shuffleplanes=2:0:1", colour::esc(&lut)));
            }
            if let Some(px) = pick_pix_fmt(&vcodec_id, &encoder, s) {
                tail.push(format!("format={px}"));
            }
            if let Some(u) = upload {
                tail.push(u);
            }
            graph.push(format!("{label}{}[vout]", if tail.is_empty() { "null".to_string() } else { tail.join(",") }));
        }
    }
    let mut audio_maps: Vec<String> = Vec::new();
    let mut a_out_args: Vec<String> = Vec::new();
    if has_audio {
        let ach = s["audio"]["channels"].as_str().unwrap_or("stereo");
        let mut rate = s["audio"]["sampleRate"].as_i64();
        let src_audio = info["audio"].as_array().map(|x| x.len()).unwrap_or(0);
        let mut chain: Vec<String> = Vec::new();
        if (factor - 1.0).abs() > 1e-6 {
            chain.push(format!("atempo={:.6}", 1.0 / factor));
        }
        let layout = match ach { "mono" => Some("mono"), "stereo" => Some("stereo"), "5.1" => Some("5.1"), "7.1" => Some("7.1"), _ => None };
        if let Some(l) = layout {
            chain.push(format!("aformat=channel_layouts={l}"));
        }
        let loud = &eff["loudness"];
        if loud["enabled"].as_bool().unwrap_or(false) {
            let (target, tp, lra) = loudness_targets(s);
            let first = opt.measured.loudness.first().and_then(Option::as_ref);
            chain.push(loudnorm(target, tp, lra, first));
            let lim = &loud["limiter"];
            if lim["enabled"].as_bool().unwrap_or(false) {
                chain.push(format!("alimiter=limit={:.4}:attack={:.2}:release={:.1}:level=disabled", 10f64.powf(tp / 20.0), lim["lookahead"].as_f64().unwrap_or(5.0), lim["release"].as_f64().unwrap_or(50.0)));
            }
            plan.loudness = Some(json!({"standard": loud["standard"], "target": target, "truePeak": tp, "measured": first, "report": loud["report"].as_bool().unwrap_or(true), "reportFolder": loud["reportFolder"]}));
            if rate.is_none() {
                rate = Some(48000);
            }
        }
        if let Some(rv) = rate {
            chain.push(format!("aresample={rv}"));
        }
        let (args, enc) = audio_codec_args(s)?;
        if enc == "lame" {
            chain.push("aformat=sample_fmts=s16:channel_layouts=stereo|mono".into());
            if ach == "5.1" || ach == "7.1" {
                plan.notes.push(format!("MP3 holds mono or stereo; the {ach} sound is mixed down to stereo"));
            }
        }
        a_out_args = args;
        plan.audio_encoder = Some(enc);
        let plain =src.stitch.is_empty() && src.audio_path.is_none();
        let routing = s["audio"]["routing"].as_array().cloned().unwrap_or_default();
        if ach == "custom" && !routing.is_empty() {
            let pool_tracks: Vec<(String, usize)> = if silent_tracks {
                graph.push(format!("anullsrc=r=48000:cl=stereo,atrim=0:{out_dur:.6}[asil]"));
                vec![("[asil]".to_string(), 2)]
            } else if plain {
                (0..src_audio).map(|i| (format!("[0:a:{i}]"), info["audio"][i]["channels"].as_u64().unwrap_or(2).max(1) as usize)).collect()
            } else {
                vec![(alabel.clone(), info["audio"][0]["channels"].as_u64().unwrap_or(2).max(1) as usize)]
            };
            let mut offsets = Vec::new();
            let mut total = 0usize;
            for (_, c) in &pool_tracks {
                offsets.push(total);
                total += c;
            }
            let pool = if pool_tracks.len() == 1 {
                pool_tracks[0].0.clone()
            } else {
                let ins: String = pool_tracks.iter().map(|(l, _)| l.as_str()).collect();
                graph.push(format!("{ins}amerge=inputs={}[apool]", pool_tracks.len()));
                "[apool]".to_string()
            };
            let outs: Vec<String> = (0..routing.len()).map(|i| format!("[apr{i}]")).collect();
            if routing.len() == 1 {
                graph.push(format!("{pool}anull{}", outs[0]));
            } else {
                graph.push(format!("{pool}asplit={}{}", routing.len(), outs.concat()));
            }
            for (ti, t) in routing.iter().enumerate() {
                let layout = t["layout"].as_str().unwrap_or("stereo");
                let n = settings::layout_channels(layout);
                let terms: Vec<String> = (0..n)
                    .map(|c| {
                        let e = &t["channels"][c];
                        match (e["track"].as_u64(), e["channel"].as_u64()) {
                            (Some(tr), Some(ch)) if (tr as usize) < pool_tracks.len() && (ch as usize) < pool_tracks[tr as usize].1 => {
                                let g = 10f64.powf(e["gain"].as_f64().unwrap_or(0.0) / 20.0);
                                format!("c{c}={g:.6}*c{}", offsets[tr as usize] + ch as usize)
                            }
                            _ => format!("c{c}=0*c0"),
                        }
                    })
                    .collect();
                let mut tail = vec![format!("pan={}|{}", if layout == "quad" { "quad" } else { layout }, terms.join("|"))];
                tail.extend(chain.iter().filter(|x| !x.starts_with("aformat=channel_layouts=")).cloned());
                graph.push(format!("{}{}[aout{ti}]", outs[ti], tail.join(",")));
                audio_maps.extend(sv(&["-map", &format!("[aout{ti}]")]));
            }
            if vcodec_id == "imx" && routing.len() > 1 {
                let ins: String = (0..routing.len()).map(|i| format!("[aout{i}]")).collect();
                let joined = if routing.len() > 4 { "7.1" } else { "4.0" };
                graph.push(format!("{ins}join=inputs={}:channel_layout={joined}[aoutd]", routing.len()));
                audio_maps = sv(&["-map", "[aoutd]"]);
            }
        } else if ach == "tracks" && src_audio > 1 && plain {
            let (target, tp, lra) = loudness_targets(s);
            for i in 0..src_audio {
                audio_maps.extend(sv(&["-map", &format!("0:a:{i}")]));
                if !chain.is_empty() {
                    let measured = opt.measured.loudness.get(i).and_then(Option::as_ref);
                    let own: Vec<String> = chain.iter().map(|x| if x.starts_with("loudnorm=") { loudnorm(target, tp, lra, measured) } else { x.clone() }).collect();
                    audio_maps.extend(sv(&[&format!("-filter:a:{i}"), &own.join(",")]));
                }
            }
            if plan.loudness.is_some() {
                plan.notes.push(format!("Loudness: each of the {src_audio} audio tracks is brought to the target on its own; the loudness report covers the first track"));
            }
        } else if ach == "discrete" && src_audio > 1 && plain {
            let ins: String = (0..src_audio).map(|i| format!("[0:a:{i}]")).collect();
            graph.push(format!("{ins}amerge=inputs={src_audio}{}[aout]", if chain.is_empty() { String::new() } else { format!(",{}", chain.join(",")) }));
            audio_maps.extend(sv(&["-map", "[aout]"]));
        } else {
            graph.push(format!("{alabel}{}[aout]", if chain.is_empty() { "anull".to_string() } else { chain.join(",") }));
            audio_maps.extend(sv(&["-map", "[aout]"]));
        }
    }
    if !src.stitch.is_empty() && !has_audio {
        graph.push("[sta]anullsink".into());
    }
    if !src.stitch.is_empty() && !has_video {
        graph.push("[stv]nullsink".into());
    }
    let container = s["multiplexer"]["container"].as_str().unwrap_or("").to_string();
    let mut common: Vec<String> = Vec::new();
    let meta = &s["metadata"];
    if meta["mode"] == "clear" {
        common.extend(sv(&["-map_metadata", "-1"]));
    } else {
        common.extend(sv(&["-map_metadata:g", "-1"]));
    }
    for (k, val) in metadata::resolve(meta, &src.info["tags"], src.stitch.is_empty()) {
        common.extend(sv(&["-metadata", &format!("{k}={val}")]));
    }
    common.extend(sv(&["-metadata", "encoder=formencoder"]));
    let image = formats::is_image(fmt_id);
    if has_video && !image {
        if let Some(tcs) = s["startTimecode"].as_str().filter(|x| !x.is_empty()) {
            if ["mov", "mp4", "mxf", ""].contains(&container.as_str()) {
                common.extend(sv(&["-timecode", &text::format_timecode(text::parse_timecode(tcs, fps), fps)]));
            }
        } else if let Some(tcs) = info["timecode"].as_str() {
            if container == "mov" || container == "mxf" {
                let secs = text::parse_timecode(tcs, g.fps) as f64 / g.fps.max(1.0) + a;
                common.extend(sv(&["-timecode", &text::format_timecode((secs * fps).round() as i64, fps)]));
            }
        }
    }
    let mut x265_hdr: Option<String> = None;
    if has_video {
        common.extend(colour::tag_args(s["video"]["colorSpace"].as_str().unwrap_or("rec709"), &info["video"]));
        let fo = s["video"]["fieldOrder"].as_str().unwrap_or("progressive");
        if (fo == "tff" || fo == "bff") && ["h264", "hevc", "mpeg2", "xdcam", "prores", "dnxhr"].contains(&vcodec_id.as_str()) {
            common.extend(sv(&["-flags", "+ildct+ilme", "-top", if fo == "tff" { "1" } else { "0" }, "-field_order", if fo == "tff" { "tt" } else { "bb" }]));
        }
        if s["video"]["hdr10"].as_bool().unwrap_or(false) {
            if vcodec_id == "hevc" && s["video"]["colorSpace"] == "rec2100pq" && encoder == "libx265" {
                let cll = format!("{},{}", s["video"]["maxCLL"].as_i64().unwrap_or(1000), s["video"]["maxFALL"].as_i64().unwrap_or(400));
                x265_hdr = Some(format!("hdr10=1:repeat-headers=1:master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1):max-cll={cll}"));
            } else {
                plan.notes.push(format!("HDR10 mastering metadata is written by libx265; {encoder} gets the PQ and Rec. 2020 tags only"));
            }
        }
    }
    let mut mux: Vec<String> = Vec::new();
    if (container == "mp4" || container == "mov") && s["multiplexer"]["fastStart"].as_bool().unwrap_or(true) {
        mux.extend(sv(&["-movflags", "+faststart"]));
    }
    if (container == "mp4" || container == "mov") && vcodec_id == "hevc" && has_video {
        mux.extend(sv(&["-tag:v", "hvc1"]));
    }
    if fmt_id == "bwf" {
        mux.extend(sv(&["-write_bext", "1", "-rf64", "auto"]));
    }
    if container == "m2ts" {
        mux.extend(sv(&["-mpegts_m2ts_mode", "1"]));
    }
    if fmt_id == "wav" {
        mux.extend(sv(&["-rf64", "auto"]));
    }
    if fmt_id == "gif" {
        mux.extend(sv(&["-loop", if s["video"]["loop"].as_bool().unwrap_or(true) { "0" } else { "-1" }]));
    }
    if fmt_id == "mpeg2_dvd" {
        mux.extend(sv(&["-f", "dvd"]));
    } else if vcodec_id == "imx" && container == "mxf" {
        mux.extend(sv(&["-f", "mxf_d10"]));
    } else if !image {
        if let Some(m) = formats::muxer(&container) {
            mux.extend(sv(&["-f", m]));
        }
    }
    let mut sub_maps: Vec<String> = Vec::new();
    plan.sidecars.retain(|(p, v)| {
        if p == "embed" {
            if let Some((idx, codec)) = v.split_once('|') {
                sub_maps.extend(sv(&["-map", &format!("{idx}:s:0"), "-c:s", codec, "-metadata:s:s:0", "language=eng"]));
            }
            false
        } else {
            true
        }
    });
    let mut image_args: Vec<String> = Vec::new();
    if image {
        if s["video"]["sequence"].as_bool().unwrap_or(false) {
            image_args.extend(sv(&["-start_number", &s["video"]["startNumber"].as_i64().unwrap_or(0).to_string(), "-f", "image2"]));
        } else {
            image_args.extend(sv(&["-frames:v", "1", "-update", "1", "-f", "image2"]));
        }
    }
    let threads = if opt.threads > 0 { sv(&["-threads", &opt.threads.to_string()]) } else { vec![] };
    let mut base = sv(&[&ffmpeg::ffmpeg(), "-hide_banner"]);
    if plan.timecode.is_none() {
        base.push("-nostdin".into());
    }
    base.extend(sv(&["-y", "-progress", "pipe:1", "-nostats", "-loglevel", "warning"]));
    base.extend(hw_pre);
    base.extend(inputs.clone());
    let fc = if graph.is_empty() { vec![] } else { sv(&["-filter_complex", &graph.join(";")]) };
    let passlog = work.join("pass").to_string_lossy().into_owned();
    let maps_v = if has_video { sv(&["-map", "[vout]"]) } else { vec![] };
    let two = has_video && s["video"]["rateControl"] == "vbr2" && ["libx264", "libx265", "libvpx-vp9", "libvpx", "mpeg2video", "mpeg4"].contains(&encoder.as_str());
    let mut notes = Vec::new();
    let mut vargs1 = if has_video { video_codec_args(&vcodec_id, &encoder, s, fps, w, h, if two { 1 } else { 0 }, &passlog, &mut notes) } else { vec![] };
    if has_video && is_bluray(s) {
        vargs1.extend(bluray_args(&vcodec_id, &encoder, s, fps));
    }
    plan.notes.extend(notes);
    let mut rate_args = if has_video && !image && fmt_id != "gif" { sv(&["-r", &r]) } else { vec![] };
    if fmt_id == "mpeg2_dvd" && has_video {
        rate_args.extend(sv(&["-target", if (fps - 25.0).abs() < 0.5 { "pal-dvd" } else { "ntsc-dvd" }]));
    }
    let mut elementary_audio = None;
    if container == "none" && has_audio && has_video {
        let ext = match s["audio"]["codec"].as_str().unwrap_or("aac") { "ac3" => "ac3", "eac3" => "eac3", "mp3" => "mp3", "pcm" => "wav", _ => "aac" };
        let p = Path::new(output).with_extension(ext).to_string_lossy().into_owned();
        plan.extra_outputs.push(p.clone());
        elementary_audio = Some(p);
    }
    let lame = if plan.audio_encoder.as_deref() == Some("lame") {
        let tracks = audio_maps.iter().filter(|x| *x == "-map").count();
        let alone = if has_video { elementary_audio.as_deref() } else { Some(output) };
        if alone.is_some() && tracks > 1 {
            return Err(format!("an MP3 file holds one audio track and this output has {tracks}; choose Stereo or Mono under Channels"));
        }
        Some(lame_steps(s, work, tracks, alone)?)
    } else {
        None
    };
    if let Some(l) = lame.as_ref().filter(|_| !has_video) {
        let mut p1 = base;
        p1.extend(fc);
        p1.extend(audio_maps);
        p1.extend(l.capture.clone());
        plan.passes = vec![p1];
        plan.post = l.post.clone();
        plan.id3 = metadata::resolve(meta, &src.info["tags"], src.stitch.is_empty());
        return Ok(plan);
    }
    if has_video && encoders::is_external(&encoder) {
        let v = &s["video"];
        let ext_name = if encoder == "kvazaar" { "hevc" } else { "264" };
        let stream = work.join(format!("video.{ext_name}")).to_string_lossy().into_owned();
        let q = v["quality"].as_f64().unwrap_or(75.0);
        let mbps = |k: &str, d: f64| (v[k].as_f64().unwrap_or(d).max(0.05) * 1_000_000.0) as u32;
        let rc = v["rateControl"].as_str().unwrap_or("vbr1");
        let target = mbps("targetBitrate", 10.0);
        let peak = if rc == "cbr" { target } else { mbps("maxBitrate", 12.0).max(target) };
        let profile = v["profile"].as_str().unwrap_or("high");
        if v["bitDepth"].as_i64().unwrap_or(8) > 8 || v["chroma"] == "422" || profile == "high10" || profile == "high422" {
            plan.notes.push(format!("{encoder} encodes 8-bit 4:2:0; the output is 8-bit 4:2:0"));
        }
        if s["video"]["rateControl"] == "vbr2" {
            plan.notes.push(format!("{encoder} encodes in one pass; VBR 2 pass ran as VBR 1 pass"));
        }
        if encoder == "openh264" {
            plan.notes.push(crate::openh264::ATTRIBUTION.to_string());
        }
        plan.external = Some(External {
            encoder: encoder.clone(),
            width: w,
            height: h,
            fps,
            bitrate: target,
            max_bitrate: peak,
            quality: (rc == "quality").then(|| quality_crf(q, 16.0, 42.0).clamp(10, 51) as u32),
            keyint: v["keyframeDistance"].as_i64().map(|k| k.max(1) as u32).unwrap_or((fps * 2.0).round().max(1.0) as u32),
            profile: if profile == "baseline" || profile == "main" { profile.to_string() } else { "high".to_string() },
            threads: if opt.threads > 0 { opt.threads as u32 } else { std::thread::available_parallelism().map(|n| n.get() as u32).unwrap_or(4) },
            bt709: matches!(s["video"]["colorSpace"].as_str().unwrap_or("rec709"), "rec709" | "source"),
            stream: stream.clone(),
        });
        let mut p1: Vec<String> = Vec::new();
        let mut skip = false;
        for (i, a) in base.iter().enumerate() {
            if skip {
                skip = false;
                continue;
            }
            if a == "-progress" && base.get(i + 1).map(|x| x == "pipe:1").unwrap_or(false) {
                skip = true;
                continue;
            }
            p1.push(a.clone());
        }
        p1.extend(fc);
        p1.extend(maps_v);
        p1.extend(rate_args);
        p1.extend(sv(&["-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]));
        let audio_file = if let Some(l) = &lame {
            p1.extend(audio_maps);
            p1.extend(l.capture.clone());
            None
        } else if has_audio {
            let f =elementary_audio.clone().unwrap_or_else(|| work.join("audio.mka").to_string_lossy().into_owned());
            p1.extend(audio_maps.clone());
            p1.extend(a_out_args.clone());
            if elementary_audio.is_none() {
                p1.extend(sv(&["-f", "matroska"]));
            }
            p1.push(f.clone());
            Some(f)
        } else {
            None
        };
        let mut p2 = sv(&[&ffmpeg::ffmpeg(), "-hide_banner", "-nostdin", "-y", "-progress", "pipe:1", "-nostats", "-loglevel", "warning", "-framerate", &r, "-i", &stream]);
        let stamps = format!("setts=ts=N/(({r})*TB):duration=1/(({r})*TB)");
        if container == "none" {
            p2.extend(sv(&["-c", "copy", "-f", if encoder == "kvazaar" { "hevc" } else { "h264" }, output]));
        } else {
            if let (Some(af), None) = (&audio_file, &elementary_audio) {
                p2.extend(sv(&["-i", af, "-map", "0:v", "-map", "1:a"]));
            }
            if let Some(l) = &lame {
                p2.extend(l.sound_inputs());
            }
            if !sub_maps.is_empty() {
                plan.notes.push("captions are not embedded when an outside encoder makes the video; use a sidecar".into());
            }
            p2.extend(sv(&["-c", "copy", "-bsf:v", &stamps]));
            p2.extend(common);
            p2.extend(mux);
            p2.push(output.into());
        }
        match lame {
            Some(l) => {
                plan.passes = vec![p1];
                plan.post = l.post;
                plan.post.push(p2);
            }
            None => plan.passes = vec![p1, p2],
        }
        return Ok(plan);
    }
    let mut vargs = if two {
        let mut p1 = base.clone();
        p1.extend(fc.clone());
        p1.extend(maps_v.clone());
        p1.extend(vargs1.clone());
        p1.extend(rate_args.clone());
        p1.extend(audio_maps.clone());
        if !audio_maps.is_empty() {
            p1.extend(sv(&["-c:a", "pcm_s16le"]));
        }
        p1.extend(sv(&["-f", "null", "-"]));
        plan.passes.push(p1);
        let mut ignore = Vec::new();
        video_codec_args(&vcodec_id, &encoder, s, fps, w, h, 2, &passlog, &mut ignore)
    } else {
        vargs1
    };
    if let Some(hdr) = x265_hdr {
        match vargs.iter().position(|a| a == "-x265-params") {
            Some(i) if i + 1 < vargs.len() => vargs[i + 1] = format!("{}:{hdr}", vargs[i + 1]),
            _ => vargs.extend(["-x265-params".to_string(), hdr]),
        }
    }
    let mut fin = base;
    fin.extend(fc);
    fin.extend(maps_v);
    fin.extend(vargs);
    fin.extend(rate_args);
    if fmt_id == "dcp" {
        fin.extend(threads);
        fin.extend(sv(&["-f", "image2", output]));
        if has_audio {
            let wav = Path::new(output).with_file_name("audio.wav").to_string_lossy().into_owned();
            fin.extend(audio_maps);
            fin.extend(sv(&["-c:a", "pcm_s24le", "-ar", "48000", "-rf64", "auto", "-f", "wav", &wav]));
        }
    } else if container == "none" && has_video {
        let raw = match vcodec_id.as_str() { "h264" => "h264", "hevc" => "hevc", "mpeg2" => "mpeg2video", "av1" => "obu", _ => "rawvideo" };
        fin.extend(common);
        fin.extend(sv(&["-f", raw, output]));
        if let Some(l) = lame {
            fin.extend(audio_maps);
            fin.extend(l.capture);
            plan.post = l.post;
        } else if let Some(ea) = elementary_audio {
            fin.extend(audio_maps);
            fin.extend(a_out_args);
            fin.push(ea);
        }
    } else if let Some(l) = lame {
        let picture = work.join(format!("picture.{}", formats::container_ext(&container).unwrap_or("mkv"))).to_string_lossy().into_owned();
        fin.extend(sub_maps);
        fin.extend(threads);
        fin.extend(common.clone());
        fin.extend(mux.clone());
        fin.push(picture.clone());
        fin.extend(audio_maps);
        fin.extend(l.capture.clone());
        let mut join = sv(&[&ffmpeg::ffmpeg(), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", &picture]);
        join.extend(l.sound_inputs());
        join.extend(sv(&["-map", "0:s?", "-c", "copy"]));
        join.extend(common);
        join.extend(mux);
        join.push(output.into());
        plan.post = l.post;
        plan.post.push(join);
    } else {
        fin.extend(audio_maps);
        fin.extend(a_out_args);
        fin.extend(sub_maps);
        fin.extend(threads);
        fin.extend(common);
        fin.extend(mux);
        fin.extend(image_args);
        fin.push(output.into());
    }
    plan.passes.push(fin);
    Ok(plan)
}

pub fn loudness_measure_inputs(src: &Source, s: &Value) -> Option<(Vec<String>, Vec<String>)> {
    if !src.stitch.is_empty() {
        return None;
    }
    let info = &src.info;
    let (a, b) = range_of(s, info, &src.range).ok()?;
    let dur = (b - a).max(0.0);
    let factor = tuner_factor(s, dur);
    let g = geometry(info, s, &src.interpret);
    let fps = out_fps(s, &g, info);
    let mut inputs = input_args(&src.path, info, &src.interpret, a, dur, fps);
    let tracks = if s["audio"]["channels"] == "tracks" { info["audio"].as_array().map(|x| x.len()).unwrap_or(0).max(1) } else { 1 };
    let mut labels: Vec<String> = (0..tracks).map(|i| format!("[0:a:{i}]")).collect();
    if let Some(ap) = &src.audio_path {
        inputs.extend(sv(&["-ss", &format!("{a:.6}"), "-t", &format!("{dur:.6}"), "-i", ap]));
        labels = vec!["[1:a:0]".into()];
    }
    let mut chain = Vec::new();
    if (factor - 1.0).abs() > 1e-6 {
        chain.push(format!("atempo={:.6}", 1.0 / factor));
    }
    if let Some(l) = match s["audio"]["channels"].as_str().unwrap_or("stereo") { "mono" => Some("mono"), "stereo" => Some("stereo"), "5.1" => Some("5.1"), "7.1" => Some("7.1"), _ => None } {
        chain.push(format!("aformat=channel_layouts={l}"));
    }
    let (target, tp, lra) = loudness_targets(s);
    let filters = labels.iter().enumerate().map(|(i, l)| format!("{l}{}", chain.iter().cloned().chain([format!("loudnorm@t{i}=I={target}:TP={tp}:LRA={lra}:print_format=json")]).collect::<Vec<_>>().join(","))).collect();
    Some((inputs, filters))
}

pub fn sidecar_path(output: &str, ext: &str) -> String {
    let clean = output.replace("_%06d", "");
    Path::new(&clean).with_extension(ext).to_string_lossy().into_owned()
}

pub fn estimate(s: &Value, info: &Value, item_range: &Value) -> Value {
    let v = &s["video"];
    let g = geometry(info, s, &Value::Null);
    let (a, b) = range_of(s, info, item_range).unwrap_or((0.0, n(&info["duration"])));
    let mut dur = (b - a).max(0.0);
    if dur <= 0.0 && info["kind"] == "image" {
        dur = 5.0;
    }
    let (w, h) = if info["video"].is_null() { (0, 0) } else { output_size(s, &g) };
    let fps = out_fps(s, &g, info);
    let codec = v["codec"].as_str().unwrap_or("");
    let mut kv = 0.0;
    if s["exportVideo"].as_bool().unwrap_or(false) && !info["video"].is_null() {
        match v["rateControl"].as_str().unwrap_or("") {
            "cbr" | "vbr1" | "vbr2" => kv = n(&v["targetBitrate"]) * 1000.0,
            _ => {
                let px = (w as f64 * h as f64 * fps).max(1.0);
                let flavor = v["flavor"].as_str().unwrap_or("");
                let bpp = match codec {
                    "prores" => match flavor { "proxy" => 0.75, "lt" => 1.7, "422" => 2.45, "4444" => 5.5, "4444xq" => 8.3, _ => 3.7 },
                    "dnxhr" => match flavor { "dnxhr_lb" => 0.73, "dnxhr_sq" => 2.3, "dnxhr_444" => 7.0, _ => 3.5 },
                    "cineform" => 2.2,
                    "uncompressed" => 20.0,
                    "qtrle" => 6.0,
                    "ffv1" => 7.0,
                    "png" => 9.0,
                    "tiff" => 12.0,
                    "dpx" => 30.0,
                    "exr" => 24.0,
                    "targa" | "bmp" => 24.0,
                    "jpeg" => 1.2,
                    "mjpeg" => 1.6,
                    "jpeg2000" => 2.5,
                    "webp" => 0.6,
                    "gif" => 0.9,
                    "h264" | "hevc" | "av1" | "vp9" | "vp8" | "mpeg4" => {
                        let base = match codec { "h264" => 0.11, "hevc" => 0.075, "av1" => 0.08, "vp9" => 0.1, "vp8" => 0.13, _ => 0.18 };
                        base * (0.4 + n(&v["quality"]) / 60.0)
                    }
                    _ => 0.0,
                };
                kv = px * bpp / 1000.0;
                if codec == "xdcam" {
                    kv = if flavor == "35" { 35000.0 } else { 50000.0 };
                }
                if formats::is_image(s["format"].as_str().unwrap_or("")) && !v["sequence"].as_bool().unwrap_or(false) {
                    dur = 1.0 / fps.max(1.0);
                }
            }
        }
    }
    let mut ka = 0.0;
    if s["exportAudio"].as_bool().unwrap_or(false) && !info["audio"].as_array().map(|x| x.is_empty()).unwrap_or(true) {
        if let Some(ac_id) = s["audio"]["codec"].as_str() {
            let ac = acodec(ac_id);
            let ch = match s["audio"]["channels"].as_str().unwrap_or("stereo") { "mono" => 1.0, "stereo" => 2.0, "5.1" => 6.0, "7.1" => 8.0, _ => n(&info["audio"][0]["channels"]).max(2.0) };
            let rate = s["audio"]["sampleRate"].as_f64().unwrap_or_else(|| n(&info["audio"][0]["sampleRate"]).max(48000.0));
            ka = if ac.get("lossy").is_some() { n(&s["audio"]["bitrate"]).max(64.0) } else { rate * ch * n(&s["audio"]["bitDepth"]).max(16.0) / 1000.0 * if ac_id == "flac" || ac_id == "alac" { 0.6 } else { 1.0 } };
        }
    }
    let bytes = (kv + ka) * 1000.0 / 8.0 * dur;
    json!({"bytes": bytes as i64, "videoKbps": kv.round(), "audioKbps": ka.round(), "seconds": (dur * 1000.0).round() / 1000.0, "width": w, "height": h, "fps": fps})
}

pub fn cap_bitrate(s: &mut Value, info: &Value, item_range: &Value) -> Option<String> {
    let max_mb = s["maxFileSize"].as_f64().filter(|x| *x > 0.0)?;
    let ignored = |why: String| Some(format!("Max File Size was not applied: {why}"));
    if info["video"].is_null() || !s["exportVideo"].as_bool().unwrap_or(false) {
        return ignored("it lowers the video bitrate, and this output has no video".into());
    }
    let codec = vcodec(s["video"]["codec"].as_str().unwrap_or(""));
    let adjustable = formats::strs(&codec["rate"]).iter().any(|r| r.starts_with("vbr"));
    if !adjustable {
        return ignored(format!("{} has no bitrate setting that can be lowered", codec["label"].as_str().unwrap_or("this codec")));
    }
    if !["vbr1", "vbr2", "cbr"].contains(&s["video"]["rateControl"].as_str().unwrap_or("")) {
        return ignored("constant quality has no bitrate to lower; choose VBR or CBR to limit the file size".into());
    }
    let est = estimate(s, info, item_range);
    let secs = n(&est["seconds"]);
    if secs <= 0.0 {
        return ignored("the length of the source is not known".into());
    }
    let budget = max_mb * 8.0 * 1000.0 / secs - n(&est["audioKbps"]);
    if budget <= 0.0 {
        return ignored(format!("the audio alone is larger than {max_mb} MB"));
    }
    let cap = budget / 1000.0 * 0.97;
    let target = n(&s["video"]["targetBitrate"]);
    if target <= cap {
        return None;
    }
    s["video"]["targetBitrate"] = json!((cap * 1000.0).round() / 1000.0);
    let peak = n(&s["video"]["maxBitrate"]).min(cap * 1.2);
    s["video"]["maxBitrate"] = json!((peak.max(cap) * 1000.0).round() / 1000.0);
    Some(format!("Max File Size: the target bitrate was lowered from {target} to {} Mb/s", s["video"]["targetBitrate"]))
}
