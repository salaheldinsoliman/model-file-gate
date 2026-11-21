// Proof spike: the structural part of the strict GGUF profile, in Rust, checked
// by Verus (https://github.com/verus-lang/verus).
//
// Verus proves, for every possible input, that this code never indexes out of
// bounds, never overflows an integer, and that every loop terminates. On top
// of that, the `ensures` clauses state what an accepted file guarantees.
//
// Not in this file (checked by the reference checker only): key uniqueness,
// tensor name uniqueness and the tokenizer array lengths.
//
//   verus verified/gguf_validator.rs            # check the proofs
//   verus verified/gguf_validator.rs --compile  # also build the binary

use vstd::prelude::*;

verus! {

// Limits. Same values as gguf_gate/profile.py.
pub const MAX_HEADER: u64 = 0x4000_0000;
pub const MAX_KV: u64 = 0x1_0000;
pub const MAX_TENSORS: u64 = 0x1_0000;
pub const MAX_STRING: u64 = 0x100_0000;
pub const MAX_ARRAY: u64 = 0x400_0000;
pub const MAX_ALIGNMENT: u64 = 0x10_0000;
pub const MAX_KEY: u64 = 65535;
pub const MAX_TENSOR_NAME: u64 = 64;
pub const MAX_ELEMENTS: u64 = 0x7fff_ffff_ffff_ffff;

// Rule numbers, in the order of RULES in gguf_gate/profile.py.
pub const R_MAGIC: u32 = 1;
pub const R_VERSION: u32 = 2;
pub const R_BOUNDS: u32 = 3;
pub const R_KV_COUNT: u32 = 5;
pub const R_TENSOR_COUNT: u32 = 6;
pub const R_KEY_LENGTH: u32 = 7;
pub const R_KEY_ASCII: u32 = 8;
pub const R_KEY_UNIQUE: u32 = 9;
pub const R_VALUE_TYPE: u32 = 10;
pub const R_BOOL: u32 = 11;
pub const R_STRING_LENGTH: u32 = 12;
pub const R_ARRAY_LENGTH: u32 = 13;
pub const R_NESTED_ARRAY: u32 = 14;
pub const R_ALIGNMENT: u32 = 15;
pub const R_TENSOR_NAME_LENGTH: u32 = 17;
pub const R_TENSOR_RANK: u32 = 19;
pub const R_TENSOR_DIM_ZERO: u32 = 20;
pub const R_TENSOR_TYPE: u32 = 21;
pub const R_TENSOR_SIZE: u32 = 22;
pub const R_TENSOR_BLOCK: u32 = 23;
pub const R_TENSOR_LAYOUT: u32 = 24;
pub const R_TENSOR_BOUNDS: u32 = 25;
pub const R_FILE_END: u32 = 26;

pub enum Fail {
    /// The file breaks the numbered rule.
    Reject(u32),
    /// The buffer is a prefix of the file and the header continues past it.
    NeedMore,
}

/// Where the tensor data of an accepted file lies.
pub struct Layout {
    pub data_start: u64,
    pub data_end: u64,
}

// ---------------------------------------------------------------- arithmetic

/// a * b, or None when the product is over `cap`.
fn mul_capped(a: u64, b: u64, cap: u64) -> (r: Option<u64>)
    requires
        b > 0,
    ensures
        match r {
            Some(v) => v == a * b && v <= cap,
            None => a * b > cap,
        },
{
    if a > cap / b {
        assert(a * b > cap) by (nonlinear_arith)
            requires
                a > cap / b,
                b > 0,
        ;
        None
    } else {
        assert(a * b <= cap) by (nonlinear_arith)
            requires
                a <= cap / b,
                b > 0,
        ;
        Some(a * b)
    }
}

/// The number of elements of a tensor: the true product of its dimensions.
/// Unused dimensions are passed as 1.
fn element_count(d0: u64, d1: u64, d2: u64, d3: u64) -> (r: Result<u64, Fail>)
    ensures
        match r {
            Ok(n) => n == d0 * d1 * d2 * d3 && 1 <= n <= MAX_ELEMENTS
                && d0 >= 1 && d1 >= 1 && d2 >= 1 && d3 >= 1,
            Err(_) => true,
        },
{
    if d0 == 0 || d1 == 0 || d2 == 0 || d3 == 0 {
        return Err(Fail::Reject(R_TENSOR_DIM_ZERO));
    }
    if d0 > MAX_ELEMENTS {
        return Err(Fail::Reject(R_TENSOR_SIZE));
    }
    let p1 = match mul_capped(d0, d1, MAX_ELEMENTS) {
        Some(v) => v,
        None => return Err(Fail::Reject(R_TENSOR_SIZE)),
    };
    let p2 = match mul_capped(p1, d2, MAX_ELEMENTS) {
        Some(v) => v,
        None => return Err(Fail::Reject(R_TENSOR_SIZE)),
    };
    let p3 = match mul_capped(p2, d3, MAX_ELEMENTS) {
        Some(v) => v,
        None => return Err(Fail::Reject(R_TENSOR_SIZE)),
    };
    assert(p3 >= 1) by (nonlinear_arith)
        requires
            p3 == d0 * d1 * d2 * d3,
            d0 >= 1,
            d1 >= 1,
            d2 >= 1,
            d3 >= 1,
    ;
    Ok(p3)
}

/// The byte size of a tensor's data: (elements / block) * block_bytes, exactly.
fn tensor_bytes(elements: u64, block: u64, block_bytes: u64) -> (r: Result<u64, Fail>)
    requires
        block > 0,
        block_bytes > 0,
    ensures
        match r {
            Ok(n) => n == (elements / block) * block_bytes,
            Err(_) => true,
        },
{
    match mul_capped(elements / block, block_bytes, u64::MAX) {
        Some(v) => Ok(v),
        None => Err(Fail::Reject(R_TENSOR_SIZE)),
    }
}

/// x rounded up to a multiple of a, or None when that does not fit in 64 bits.
fn align_up(x: u64, a: u64) -> (r: Option<u64>)
    requires
        a > 0,
    ensures
        match r {
            Some(v) => x <= v && v - x < a,
            None => true,
        },
{
    let rem = x % a;
    if rem == 0 {
        Some(x)
    } else if x > u64::MAX - (a - rem) {
        None
    } else {
        Some(x + (a - rem))
    }
}

/// (elements per block, bytes per block) of a ggml tensor type.
fn tensor_type(t: u32) -> (r: Option<(u64, u64)>)
    ensures
        match r {
            Some((block, bytes)) => 1 <= block <= 256 && 1 <= bytes <= 292,
            None => true,
        },
{
    if t == 0 { Some((1, 4)) }
    else if t == 1 { Some((1, 2)) }
    else if t == 2 { Some((32, 18)) }
    else if t == 3 { Some((32, 20)) }
    else if t == 6 { Some((32, 22)) }
    else if t == 7 { Some((32, 24)) }
    else if t == 8 { Some((32, 34)) }
    else if t == 9 { Some((32, 36)) }
    else if t == 10 { Some((256, 84)) }
    else if t == 11 { Some((256, 110)) }
    else if t == 12 { Some((256, 144)) }
    else if t == 13 { Some((256, 176)) }
    else if t == 14 { Some((256, 210)) }
    else if t == 15 { Some((256, 292)) }
    else if t == 16 { Some((256, 66)) }
    else if t == 17 { Some((256, 74)) }
    else if t == 18 { Some((256, 98)) }
    else if t == 19 { Some((256, 50)) }
    else if t == 20 { Some((32, 18)) }
    else if t == 21 { Some((256, 110)) }
    else if t == 22 { Some((256, 82)) }
    else if t == 23 { Some((256, 136)) }
    else if t == 24 { Some((1, 1)) }
    else if t == 25 { Some((1, 2)) }
    else if t == 26 { Some((1, 4)) }
    else if t == 27 { Some((1, 8)) }
    else if t == 28 { Some((1, 8)) }
    else if t == 29 { Some((256, 56)) }
    else if t == 30 { Some((1, 2)) }
    else if t == 34 { Some((256, 54)) }
    else if t == 35 { Some((256, 66)) }
    else if t == 39 { Some((32, 17)) }
    else if t == 40 { Some((64, 36)) }
    else if t == 41 { Some((128, 18)) }
    else if t == 42 { Some((64, 18)) }
    else if t == 43 { Some((1, 1)) }
    else { None }
}

/// Byte size of a scalar metadata value type, or 0 for strings, arrays and unknown types.
fn scalar_size(t: u32) -> (r: u64)
    ensures
        r <= 8,
{
    if t == 0 || t == 1 || t == 7 { 1 }
    else if t == 2 || t == 3 { 2 }
    else if t == 4 || t == 5 || t == 6 { 4 }
    else if t == 10 || t == 11 || t == 12 { 8 }
    else { 0 }
}

// ------------------------------------------------------------------- reading
//
// `pos` is a position in the file and `limit` is the smaller of the file size
// and the header cap. A position may run past the end of `buf` only when an
// array of numbers is skipped without being read.

/// Succeeds when the n bytes at pos lie inside both the file and the buffer.
fn need(buf: &[u8], limit: u64, pos: u64, n: u64) -> (r: Result<(), Fail>)
    requires
        pos <= limit <= MAX_HEADER,
    ensures
        r.is_ok() ==> pos + n <= limit && pos + n <= buf.len(),
{
    if n > limit - pos {
        return Err(Fail::Reject(R_BOUNDS));
    }
    if pos + n > buf.len() as u64 {
        return Err(Fail::NeedMore);
    }
    Ok(())
}

fn u8_at(buf: &[u8], limit: u64, pos: u64) -> (r: Result<u8, Fail>)
    requires
        pos <= limit <= MAX_HEADER,
    ensures
        r.is_ok() ==> pos + 1 <= limit && pos + 1 <= buf.len(),
{
    need(buf, limit, pos, 1)?;
    Ok(buf[pos as usize])
}

fn u32_at(buf: &[u8], limit: u64, pos: u64) -> (r: Result<u32, Fail>)
    requires
        pos <= limit <= MAX_HEADER,
    ensures
        r.is_ok() ==> pos + 4 <= limit && pos + 4 <= buf.len(),
{
    need(buf, limit, pos, 4)?;
    let p = pos as usize;
    Ok((buf[p] as u32) | ((buf[p + 1] as u32) << 8) | ((buf[p + 2] as u32) << 16)
        | ((buf[p + 3] as u32) << 24))
}

fn u64_at(buf: &[u8], limit: u64, pos: u64) -> (r: Result<u64, Fail>)
    requires
        pos <= limit <= MAX_HEADER,
    ensures
        r.is_ok() ==> pos + 8 <= limit && pos + 8 <= buf.len(),
{
    need(buf, limit, pos, 8)?;
    let p = pos as usize;
    Ok((buf[p] as u64) | ((buf[p + 1] as u64) << 8) | ((buf[p + 2] as u64) << 16)
        | ((buf[p + 3] as u64) << 24) | ((buf[p + 4] as u64) << 32) | ((buf[p + 5] as u64) << 40)
        | ((buf[p + 6] as u64) << 48) | ((buf[p + 7] as u64) << 56))
}

/// A length-prefixed string at pos. Returns its length and the position after it.
fn string_at(buf: &[u8], limit: u64, pos: u64, cap: u64, rule: u32) -> (r: Result<(u64, u64), Fail>)
    requires
        pos <= limit <= MAX_HEADER,
    ensures
        match r {
            Ok((len, next)) => len <= cap && next == pos + 8 + len && next <= limit
                && next <= buf.len(),
            Err(_) => true,
        },
{
    let len = u64_at(buf, limit, pos)?;
    if len > cap {
        return Err(Fail::Reject(rule));
    }
    need(buf, limit, pos + 8, len)?;
    Ok((len, pos + 8 + len))
}

/// True when the len bytes at start are all 0 or 1.
fn all_bools(buf: &[u8], start: u64, len: u64) -> (r: bool)
    requires
        start + len <= buf.len(),
        start + len <= MAX_HEADER,
{
    let mut i: u64 = 0;
    while i < len
        invariant
            i <= len,
            start + len <= buf.len(),
            start + len <= MAX_HEADER,
        decreases len - i,
    {
        if buf[(start + i) as usize] > 1 {
            return false;
        }
        i += 1;
    }
    true
}

/// True when the len bytes at start are all printable ASCII.
fn all_printable(buf: &[u8], start: u64, len: u64) -> (r: bool)
    requires
        start + len <= buf.len(),
        start + len <= MAX_HEADER,
{
    let mut i: u64 = 0;
    while i < len
        invariant
            i <= len,
            start + len <= buf.len(),
            start + len <= MAX_HEADER,
        decreases len - i,
    {
        let b = buf[(start + i) as usize];
        if b < 0x20 || b > 0x7e {
            return false;
        }
        i += 1;
    }
    true
}

/// True when the len bytes at start spell "general.alignment".
fn is_alignment_key(buf: &[u8], start: u64, len: u64) -> (r: bool)
    requires
        start + len <= buf.len(),
        start + len <= MAX_HEADER,
{
    let key: [u8; 17] = [103, 101, 110, 101, 114, 97, 108, 46, 97, 108, 105, 103, 110, 109, 101, 110, 116];
    if len != 17 {
        return false;
    }
    let mut i: u64 = 0;
    while i < 17
        invariant
            i <= 17,
            len == 17,
            start + len <= buf.len(),
            start + len <= MAX_HEADER,
        decreases 17 - i,
    {
        if buf[(start + i) as usize] != key[i as usize] {
            return false;
        }
        i += 1;
    }
    true
}

// ------------------------------------------------------------------ metadata

/// Walks one metadata value of the given type. Returns the position after it.
fn value_at(buf: &[u8], limit: u64, pos: u64, vtype: u32) -> (r: Result<u64, Fail>)
    requires
        pos <= limit <= MAX_HEADER,
    ensures
        match r {
            Ok(next) => pos <= next <= limit,
            Err(_) => true,
        },
{
    let size = scalar_size(vtype);
    if size > 0 {
        need(buf, limit, pos, size)?;
        if vtype == 7 && buf[pos as usize] > 1 {
            return Err(Fail::Reject(R_BOOL));
        }
        return Ok(pos + size);
    }
    if vtype == 8 {
        let (_, next) = string_at(buf, limit, pos, MAX_STRING, R_STRING_LENGTH)?;
        return Ok(next);
    }
    if vtype != 9 {
        return Err(Fail::Reject(R_VALUE_TYPE));
    }
    // An array: element type, element count, elements.
    let etype = u32_at(buf, limit, pos)?;
    if etype == 9 {
        return Err(Fail::Reject(R_NESTED_ARRAY));
    }
    let esize = scalar_size(etype);
    if esize == 0 && etype != 8 {
        return Err(Fail::Reject(R_VALUE_TYPE));
    }
    let n = u64_at(buf, limit, pos + 4)?;
    if n > MAX_ARRAY {
        return Err(Fail::Reject(R_ARRAY_LENGTH));
    }
    let body = pos + 12;
    if etype == 8 {
        let mut p = body;
        let mut i: u64 = 0;
        while i < n
            invariant
                i <= n,
                body <= p <= limit <= MAX_HEADER,
            decreases n - i,
        {
            let (_, next) = string_at(buf, limit, p, MAX_STRING, R_STRING_LENGTH)?;
            p = next;
            i += 1;
        }
        return Ok(p);
    }
    if etype == 7 {
        need(buf, limit, body, n)?;
        if !all_bools(buf, body, n) {
            return Err(Fail::Reject(R_BOOL));
        }
        return Ok(body + n);
    }
    // Numbers are skipped without being read: n <= 2^26 and esize <= 8.
    let bytes = n * esize;
    if bytes > limit - body {
        return Err(Fail::Reject(R_BOUNDS));
    }
    Ok(body + bytes)
}

/// Walks the metadata. Returns the position after it and the alignment.
fn metadata(buf: &[u8], limit: u64, start: u64, kv_count: u64) -> (r: Result<(u64, u64), Fail>)
    requires
        start <= limit <= MAX_HEADER,
        kv_count <= MAX_KV,
    ensures
        match r {
            Ok((next, alignment)) => start <= next <= limit && 8 <= alignment <= MAX_ALIGNMENT,
            Err(_) => true,
        },
{
    let mut pos = start;
    let mut alignment: u64 = 32;
    let mut alignment_seen = false;
    let mut i: u64 = 0;
    while i < kv_count
        invariant
            i <= kv_count,
            start <= pos <= limit <= MAX_HEADER,
            8 <= alignment <= MAX_ALIGNMENT,
        decreases kv_count - i,
    {
        let (key_len, after_key) = string_at(buf, limit, pos, MAX_KEY, R_KEY_LENGTH)?;
        if key_len == 0 {
            return Err(Fail::Reject(R_KEY_LENGTH));
        }
        if !all_printable(buf, pos + 8, key_len) {
            return Err(Fail::Reject(R_KEY_ASCII));
        }
        let vtype = u32_at(buf, limit, after_key)?;
        let value_pos = after_key + 4;
        if is_alignment_key(buf, pos + 8, key_len) {
            if alignment_seen {
                return Err(Fail::Reject(R_KEY_UNIQUE));
            }
            if vtype != 4 {
                return Err(Fail::Reject(R_ALIGNMENT));
            }
            let a = u32_at(buf, limit, value_pos)? as u64;
            if a < 8 || a > MAX_ALIGNMENT || a & (a - 1) != 0 {
                return Err(Fail::Reject(R_ALIGNMENT));
            }
            alignment = a;
            alignment_seen = true;
        }
        pos = value_at(buf, limit, value_pos, vtype)?;
        i += 1;
    }
    Ok((pos, alignment))
}

// ------------------------------------------------------------------- tensors

/// Walks the tensor records. Returns the position after them and the end of
/// the last tensor's data, counted from the start of the data section.
fn tensors(buf: &[u8], limit: u64, start: u64, tensor_count: u64, alignment: u64) -> (r: Result<(u64, u64), Fail>)
    requires
        start <= limit <= MAX_HEADER,
        tensor_count <= MAX_TENSORS,
        8 <= alignment <= MAX_ALIGNMENT,
    ensures
        match r {
            Ok((next, _)) => start <= next <= limit,
            Err(_) => true,
        },
{
    let mut pos = start;
    let mut expected: u64 = 0;  // the offset the next tensor must have
    let mut end: u64 = 0;       // where the last tensor's data ends
    let mut i: u64 = 0;
    while i < tensor_count
        invariant
            i <= tensor_count,
            start <= pos <= limit <= MAX_HEADER,
            8 <= alignment <= MAX_ALIGNMENT,
            end <= expected,
        decreases tensor_count - i,
    {
        let (_, after_name) = string_at(buf, limit, pos, MAX_TENSOR_NAME, R_TENSOR_NAME_LENGTH)?;
        let rank = u32_at(buf, limit, after_name)?;
        if rank == 0 || rank > 4 {
            return Err(Fail::Reject(R_TENSOR_RANK));
        }
        let mut p = after_name + 4;
        let d0 = u64_at(buf, limit, p)?;
        p = p + 8;
        let mut d1: u64 = 1;
        let mut d2: u64 = 1;
        let mut d3: u64 = 1;
        if rank > 1 {
            d1 = u64_at(buf, limit, p)?;
            p = p + 8;
        }
        if rank > 2 {
            d2 = u64_at(buf, limit, p)?;
            p = p + 8;
        }
        if rank > 3 {
            d3 = u64_at(buf, limit, p)?;
            p = p + 8;
        }
        let ttype = u32_at(buf, limit, p)?;
        let offset = u64_at(buf, limit, p + 4)?;
        pos = p + 12;

        let elements = element_count(d0, d1, d2, d3)?;
        let (block, block_bytes) = match tensor_type(ttype) {
            Some(t) => t,
            None => return Err(Fail::Reject(R_TENSOR_TYPE)),
        };
        if d0 % block != 0 {
            return Err(Fail::Reject(R_TENSOR_BLOCK));
        }
        let size = tensor_bytes(elements, block, block_bytes)?;
        if offset != expected {
            return Err(Fail::Reject(R_TENSOR_LAYOUT));
        }
        if size > u64::MAX - offset {
            return Err(Fail::Reject(R_TENSOR_BOUNDS));
        }
        end = offset + size;
        expected = match align_up(end, alignment) {
            Some(v) => v,
            None => return Err(Fail::Reject(R_TENSOR_BOUNDS)),
        };
        i += 1;
    }
    Ok((pos, end))
}

// --------------------------------------------------------------- entry point

/// Checks the header of a GGUF file against the structural rules of the profile.
///
/// `buf` holds the first bytes of the file and `file_size` is the size of the
/// whole file. An accepted file has all of its tensor data inside the file.
pub fn validate(buf: &[u8], file_size: u64) -> (r: Result<Layout, Fail>)
    ensures
        match r {
            Ok(layout) => layout.data_start <= layout.data_end <= file_size,
            Err(_) => true,
        },
{
    let limit = if file_size < MAX_HEADER { file_size } else { MAX_HEADER };
    need(buf, limit, 0, 4)?;
    if buf[0] != 0x47 || buf[1] != 0x47 || buf[2] != 0x55 || buf[3] != 0x46 {
        return Err(Fail::Reject(R_MAGIC));
    }
    if u32_at(buf, limit, 4)? != 3 {
        return Err(Fail::Reject(R_VERSION));
    }
    let tensor_count = u64_at(buf, limit, 8)?;
    let kv_count = u64_at(buf, limit, 16)?;
    if tensor_count > MAX_TENSORS {
        return Err(Fail::Reject(R_TENSOR_COUNT));
    }
    if kv_count > MAX_KV {
        return Err(Fail::Reject(R_KV_COUNT));
    }
    let (after_metadata, alignment) = metadata(buf, limit, 24, kv_count)?;
    let (header_end, end) = tensors(buf, limit, after_metadata, tensor_count, alignment)?;

    if tensor_count == 0 {
        if file_size - header_end >= alignment {
            return Err(Fail::Reject(R_FILE_END));
        }
        return Ok(Layout { data_start: header_end, data_end: header_end });
    }
    let data_start = match align_up(header_end, alignment) {
        Some(v) => v,
        None => return Err(Fail::Reject(R_BOUNDS)),
    };
    if data_start > file_size {
        return Err(Fail::Reject(R_BOUNDS));
    }
    let data_len = file_size - data_start;
    if end > data_len {
        return Err(Fail::Reject(R_TENSOR_BOUNDS));
    }
    if data_len - end >= alignment {
        return Err(Fail::Reject(R_FILE_END));
    }
    Ok(Layout { data_start, data_end: data_start + end })
}

} // verus!

// Command line, not verified.
//
//   gguf_validator FILE...       check whole files, reading only as much as needed
//   gguf_validator < list        each line is "SIZE<TAB>PATH": PATH holds the first
//                                bytes of a file that is SIZE bytes long
//
// Prints one line per file: the verdict (A, R <rule number>, or MORE), the time
// spent in validate() in nanoseconds, and the path.
fn report(path: &str, buf: &[u8], size: u64) -> bool {
    let t = std::time::Instant::now();
    let r = validate(buf, size);
    let ns = t.elapsed().as_nanos();
    match r {
        Ok(_) => println!("A\t{}\t{}", ns, path),
        Err(Fail::Reject(rule)) => println!("R {}\t{}\t{}", rule, ns, path),
        Err(Fail::NeedMore) if (buf.len() as u64) < size => return false,
        Err(Fail::NeedMore) => println!("MORE\t{}\t{}", ns, path),
    }
    true
}

fn main() {
    use std::io::{BufRead, Read};
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() {
        for line in std::io::stdin().lock().lines() {
            let line = line.unwrap();
            let (size, path) = line.split_once('\t').expect("SIZE<TAB>PATH");
            let buf = std::fs::read(path).unwrap();
            if !report(path, &buf, size.parse().unwrap()) {
                println!("MORE\t0\t{}", path);
            }
        }
        return;
    }
    for path in args {
        let size = std::fs::metadata(&path).map(|m| m.len()).unwrap_or(0);
        let mut want: u64 = (1 << 20).min(size);
        loop {
            let mut buf = vec![0u8; want as usize];
            if std::fs::File::open(&path).and_then(|mut f| f.read_exact(&mut buf)).is_err() {
                println!("ERROR\t0\t{}", path);
                break;
            }
            if report(&path, &buf, size) {
                break;
            }
            want = (want * 2).min(size);
        }
    }
}
