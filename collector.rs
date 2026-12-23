// SPDX-License-Identifier: GPL-3.0-or-later
//! Task Meter Linux process sampler. No third-party crates or retained state.
use std::collections::HashMap;
use std::{
    fmt::Write,
    fs,
    io::Read,
    os::unix::{ffi::OsStrExt, fs::MetadataExt},
};

fn read<'a>(path: &str, buf: &'a mut [u8]) -> Option<&'a [u8]> {
    let n = fs::File::open(path).ok()?.read(buf).ok()?;
    Some(&buf[..n])
}

fn parse_stat(raw: &[u8]) -> Option<(&[u8], u8, [i64; 8])> {
    let begin = raw.iter().position(|&b| b == b'(')? + 1;
    let end = raw.iter().rposition(|&b| b == b')')?;
    let name = raw.get(begin..end)?;
    let mut fields = std::str::from_utf8(raw.get(end + 2..)?)
        .ok()?
        .split_ascii_whitespace();
    let state = fields.next()?.as_bytes().first().copied()?;
    // Field numbers from proc_pid_stat(5), after state (field 3).
    let mut values = [0; 8];
    let mut last = 3;
    for (slot, index) in values.iter_mut().zip([4, 14, 15, 19, 20, 22, 24, 41]) {
        *slot = fields.nth(index - last - 1)?.parse().ok()?;
        last = index;
    }
    Some((name, state, values))
}

fn disk(raw: &[u8]) -> Option<u64> {
    let mut read = None;
    let mut written = None;
    for line in std::str::from_utf8(raw).ok()?.lines() {
        if let Some(n) = line.strip_prefix("read_bytes: ") {
            read = n.parse::<u64>().ok();
        }
        if let Some(n) = line.strip_prefix("write_bytes: ") {
            written = n.parse::<u64>().ok();
        }
    }
    read?.checked_add(written?)
}

fn sockets(root: &mut String, pid: u32, owners: &mut HashMap<u32, u32>) {
    if owners.is_empty() {
        return;
    }
    let base = root.len();
    root.push_str("/fd");
    if let Ok(entries) = fs::read_dir(&*root) {
        for entry in entries.flatten() {
            let Ok(link) = fs::read_link(entry.path()) else {
                continue;
            };
            let Some(text) = link.to_str() else { continue };
            let Some(id) = text
                .strip_prefix("socket:[")
                .and_then(|s| s.strip_suffix(']'))
            else {
                continue;
            };
            let Ok(inode) = id.parse::<u32>() else {
                continue;
            };
            if let Some(owner) = owners.get_mut(&inode) {
                if *owner == 0 {
                    *owner = pid
                } else if *owner != pid {
                    *owner = u32::MAX
                }
            }
        }
    }
    root.truncate(base);
}

fn collect(input: &[u8], count: usize) -> Vec<u8> {
    let numbers = || {
        input
            .chunks_exact(4)
            .map(|b| u32::from_ne_bytes(b.try_into().unwrap()))
    };
    let mut owners: HashMap<_, _> = numbers().skip(count).map(|n| (n, 0)).collect();
    let mut result = Vec::with_capacity(4 + count * 128);
    result.extend(0u32.to_ne_bytes());
    let mut n = 0u32;
    let mut path = String::with_capacity(48);
    let mut buf = [0; 4096];
    let mut io = [0; 1024];
    for pid in numbers().take(count) {
        path.clear();
        let _ = write!(path, "/proc/{pid}");
        sockets(&mut path, pid, &mut owners);
        let Ok(meta) = fs::metadata(&path) else {
            continue;
        };
        let base = path.len();
        path.push_str("/stat");
        let Some((name, state, [ppid, user, sys, nice, threads, start, rss, policy])) =
            read(&path, &mut buf).and_then(parse_stat)
        else {
            continue;
        };
        path.truncate(base);
        path.push_str("/io");
        let bytes = read(&path, &mut io).and_then(disk).unwrap_or(u64::MAX);
        path.truncate(base);
        path.push_str("/exe");
        let exe = fs::read_link(&path).unwrap_or_default();
        let exe = exe.as_os_str().as_bytes();
        // Native byte order, no padding. The Python bridge owns rate history.
        for x in [pid, meta.uid(), ppid as u32, nice as u32, threads as u32] {
            result.extend(x.to_ne_bytes());
        }
        for x in [start as u64, (user + sys) as u64, rss.max(0) as u64, bytes] {
            result.extend(x.to_ne_bytes());
        }
        result.push(state);
        result.push((policy == 3) as u8);
        result.extend((name.len() as u16).to_ne_bytes());
        result.extend((exe.len() as u16).to_ne_bytes());
        result.extend(name);
        result.extend(exe);
        n += 1;
    }
    result[..4].copy_from_slice(&n.to_ne_bytes());
    for (inode, pid) in owners {
        if pid != 0 && pid != u32::MAX {
            result.extend(inode.to_ne_bytes());
            result.extend(pid.to_ne_bytes());
        }
    }
    result
}

/// # Safety
/// Caller supplies len readable input bytes (native u32 PIDs then inodes)
/// and cap writable output bytes in a separate buffer, valid for this call.
/// Returns required capacity without writing on overflow, or zero on failure.
#[no_mangle]
pub unsafe extern "C" fn taskmtr_scan_v1(
    input: *const u8,
    len: usize,
    count: usize,
    out: *mut u8,
    cap: usize,
) -> usize {
    if input.is_null() || out.is_null() || len % 4 != 0 || count > len / 4 {
        return 0;
    }
    std::panic::catch_unwind(|| {
        let data = collect(unsafe { std::slice::from_raw_parts(input, len) }, count);
        if data.len() <= cap {
            unsafe { std::ptr::copy_nonoverlapping(data.as_ptr(), out, data.len()) };
        }
        data.len()
    })
    .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn fields() {
        let raw = format!(
            "42 (test ) name) S {}",
            (4..=52)
                .map(|i| i.to_string())
                .collect::<Vec<_>>()
                .join(" ")
        );
        assert_eq!(
            parse_stat(raw.as_bytes()),
            Some((&b"test ) name"[..], b'S', [4, 14, 15, 19, 20, 22, 24, 41]))
        );
        assert!(parse_stat(b"partial").is_none());
        assert_eq!(
            disk(b"read_bytes: 123\nwrite_bytes: 12\ncancelled_write_bytes: 44"),
            Some(135)
        );
        assert_eq!(disk(b"read_bytes: 123"), None);
    }
}
