use std::fs;
use std::io;
use std::path::Path;

use crate::util::Res;

const FRAMES: &[(&str, &[u8; 4])] = &[
    ("title", b"TIT2"),
    ("artist", b"TPE1"),
    ("album_artist", b"TPE2"),
    ("performer", b"TPE3"),
    ("album", b"TALB"),
    ("composer", b"TCOM"),
    ("genre", b"TCON"),
    ("track", b"TRCK"),
    ("disc", b"TPOS"),
    ("publisher", b"TPUB"),
    ("copyright", b"TCOP"),
    ("language", b"TLAN"),
    ("date", b"TYER"),
];
const MAX_TAG: usize = 1 << 28;

fn utf16(text: &str) -> Vec<u8> {
    [0xff, 0xfe].into_iter().chain(text.encode_utf16().flat_map(u16::to_le_bytes)).collect()
}

fn described(head: &[u8], name: &str, text: &str) -> Vec<u8> {
    [head, &utf16(name), &[0, 0], &utf16(text)].concat()
}

fn frame(key: &str, value: &str) -> Vec<u8> {
    let key = key.to_lowercase();
    let year = value.get(..4).filter(|y| y.bytes().all(|b| b.is_ascii_digit()));
    let known = FRAMES.iter().find(|(k, _)| *k == key).map(|(_, id)| *id);
    let (id, body) = match (key.as_str(), known, year) {
        ("comment", _, _) => (b"COMM", described(b"\x01eng", "", value)),
        ("date", Some(id), Some(y)) => (id, [&[1], utf16(y).as_slice()].concat()),
        ("date", _, None) | (_, None, _) => (b"TXXX", described(&[1], &key, value)),
        (_, Some(id), _) => (id, [&[1], utf16(value).as_slice()].concat()),
    };
    [id.as_slice(), &(body.len() as u32).to_be_bytes(), &[0, 0], &body].concat()
}

pub fn write(file: &Path, tags: &[(String, String)]) -> Res<()> {
    let body: Vec<u8> = tags.iter().filter(|(_, v)| !v.is_empty()).flat_map(|(k, v)| frame(k, v)).collect();
    if body.is_empty() {
        return Ok(());
    }
    if body.len() >= MAX_TAG {
        return Err("the metadata is too long for an MP3 file".into());
    }
    let n = body.len() as u32;
    let size = [21, 14, 7, 0].map(|shift| (n >> shift & 0x7f) as u8);
    let tagged = file.with_extension("id3");
    let made = (|| -> io::Result<()> {
        let mut out = fs::File::create(&tagged)?;
        io::Write::write_all(&mut out, &[b"ID3\x03\x00\x00".as_slice(), &size, &body].concat())?;
        io::copy(&mut fs::File::open(file)?, &mut out)?;
        fs::rename(&tagged, file)
    })();
    made.map_err(|e| {
        let _ = fs::remove_file(&tagged);
        format!("could not write the metadata into {}: {e}", file.display())
    })
}
