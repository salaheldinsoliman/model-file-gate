"""Reference checker for the strict GGUF profile.

Slow, plain and unproved on purpose: it is the executable form of the profile
and the oracle that faster validators are compared against. It reads only the
header. Python integers do not overflow, so every size here is the true
mathematical value.
"""

import re
import struct
from dataclasses import dataclass, field

from . import profile as P

_SPEC_KEY = re.compile(rb"[a-z0-9_]+(\.[a-z0-9_]+)*")


class NeedMoreData(Exception):
    """The buffer is a prefix of the file and the header continues past it."""

    def __init__(self, needed):
        super().__init__(f"need at least {needed} bytes")
        self.needed = needed


class _Stop(Exception):
    pass


@dataclass
class Violation:
    rule: str
    offset: int
    message: str


@dataclass
class Stats:
    version: int | None = None
    kv_count: int | None = None
    tensor_count: int | None = None
    header_bytes: int | None = None  # end of the last tensor record
    data_start: int | None = None
    alignment: int | None = None
    max_key_bytes: int = 0
    max_string_bytes: int = 0
    max_array_len: int = 0
    max_tensor_name_bytes: int = 0
    max_rank: int = 0
    keys_not_spec_style: int = 0
    strings_not_utf8: int = 0
    value_types: set = field(default_factory=set)
    array_types: set = field(default_factory=set)
    tensor_types: set = field(default_factory=set)
    tensors_sequential: bool | None = None  # llama.cpp's stricter layout rule
    trailing_bytes: int | None = None
    architecture: str | None = None


@dataclass
class Report:
    violations: list
    stats: Stats
    complete: bool  # False when a fatal violation stopped the walk early

    @property
    def accepted(self):
        return not self.violations

    @property
    def rules(self):
        return sorted({v.rule for v in self.violations})


class _Checker:
    def __init__(self, buf, file_size, limits):
        self.buf = buf
        self.size = file_size
        self.lim = limits
        self.pos = 0
        self.violations = []
        self.stats = Stats()

    # --- reporting

    def soft(self, rule, message, offset=None):
        assert rule in P.RULES, rule
        self.violations.append(Violation(rule, self.pos if offset is None else offset, message))

    def fatal(self, rule, message, offset=None):
        self.soft(rule, message, offset)
        raise _Stop

    # --- reading

    def skip(self, n):
        """Advance over n bytes without looking at them."""
        end = self.pos + n
        if end > self.size:
            self.fatal("bounds", f"field of {n} bytes ends at {end}, file is {self.size} bytes")
        if end > self.lim.max_header_bytes:
            self.fatal("header-size", f"header reaches byte {end}, cap is {self.lim.max_header_bytes}")
        self.pos = end

    def take(self, n):
        start = self.pos
        self.skip(n)
        if self.pos > len(self.buf):
            self.pos = start
            raise NeedMoreData(start + n)
        return self.buf[start:self.pos]

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.take(8))[0]

    def string(self, rule, cap):
        at = self.pos
        n = self.u64()
        if n > cap:
            self.fatal(rule, f"length {n} is over the cap of {cap}", at)
        return bytes(self.take(n))

    # --- header

    def run(self):
        if bytes(self.take(4)) != P.MAGIC:
            self.fatal("magic", "file does not start with GGUF", 0)
        version = self.u32()
        self.stats.version = version
        if version != P.VERSION:
            self.fatal("version", f"version is {version}, expected {P.VERSION}", 4)
        tensor_count = self.u64()
        kv_count = self.u64()
        self.stats.tensor_count, self.stats.kv_count = tensor_count, kv_count
        if tensor_count > self.lim.max_tensor_count:
            self.fatal("tensor-count", f"{tensor_count} tensors, cap is {self.lim.max_tensor_count}", 8)
        if kv_count > self.lim.max_kv_count:
            self.fatal("kv-count", f"{kv_count} key-value pairs, cap is {self.lim.max_kv_count}", 16)

        kvs = self.metadata(kv_count)
        alignment = self.alignment(kvs)
        self.tokenizer(kvs)
        self.tensors(tensor_count, alignment)

    # --- metadata

    def metadata(self, kv_count):
        kvs = {}  # key -> (value type, python value or (element type, length))
        for _ in range(kv_count):
            at = self.pos
            key = self.string("key-length", P.MAX_KEY_BYTES)
            self.stats.max_key_bytes = max(self.stats.max_key_bytes, len(key))
            if not key:
                self.soft("key-length", "empty key", at)
            if any(b < 0x20 or b > 0x7E for b in key):
                self.soft("key-ascii", f"key {key!r} is not printable ASCII", at)
            elif not _SPEC_KEY.fullmatch(key):
                self.stats.keys_not_spec_style += 1
            if key in kvs:
                self.soft("key-unique", f"key {key!r} appears twice", at)
            vtype = self.u32()
            value = self.value(vtype)
            kvs.setdefault(key, (vtype, value))
        return kvs

    def value(self, vtype):
        at = self.pos - 4
        self.stats.value_types.add(vtype)
        if vtype in P.SCALAR_SIZE:
            raw = self.take(P.SCALAR_SIZE[vtype])
            if vtype == P.T_BOOL and raw[0] > 1:
                self.soft("bool", f"boolean byte is {raw[0]}", at + 4)
            return int.from_bytes(raw, "little")
        if vtype == P.T_STRING:
            return self.string_value()
        if vtype == P.T_ARRAY:
            return self.array()
        self.fatal("value-type", f"unknown value type {vtype}", at)

    def string_value(self):
        s = self.string("string-length", self.lim.max_string_bytes)
        self.stats.max_string_bytes = max(self.stats.max_string_bytes, len(s))
        try:
            s.decode("utf-8")
        except UnicodeDecodeError:
            self.stats.strings_not_utf8 += 1
        return s

    def array(self):
        at = self.pos
        etype = self.u32()
        if etype == P.T_ARRAY:
            self.fatal("nested-array", "array of arrays", at)
        if etype != P.T_STRING and etype not in P.SCALAR_SIZE:
            self.fatal("value-type", f"unknown array element type {etype}", at)
        n = self.u64()
        self.stats.array_types.add(etype)
        if n > self.lim.max_array_len:
            self.fatal("array-length", f"array of {n} elements, cap is {self.lim.max_array_len}", at + 4)
        self.stats.max_array_len = max(self.stats.max_array_len, n)
        if etype == P.T_STRING:
            for _ in range(n):
                self.string_value()
        elif etype == P.T_BOOL:
            body_at = self.pos
            body = bytes(self.take(n))
            if any(b > 1 for b in body):
                self.soft("bool", "boolean array holds a byte other than 0 or 1", body_at)
        else:
            self.skip(n * P.SCALAR_SIZE[etype])
        return (etype, n)

    def alignment(self, kvs):
        alignment = P.DEFAULT_ALIGNMENT
        if b"general.alignment" in kvs:
            vtype, value = kvs[b"general.alignment"]
            ok = (
                vtype == P.T_UINT32
                and 8 <= value <= self.lim.max_alignment
                and value & (value - 1) == 0
            )
            if not ok:
                shown = value if vtype in P.SCALAR_SIZE else P.VALUE_TYPE_NAME[vtype]
                self.fatal("alignment", f"general.alignment is {shown} ({P.VALUE_TYPE_NAME[vtype]})")
            alignment = value
        self.stats.alignment = alignment
        arch = kvs.get(b"general.architecture")
        if arch and arch[0] == P.T_STRING:
            self.stats.architecture = arch[1].decode("utf-8", "replace")
        return alignment

    def tokenizer(self, kvs):
        tokens = kvs.get(b"tokenizer.ggml.tokens")
        if tokens is None:
            return
        if tokens[0] != P.T_ARRAY or tokens[1][0] != P.T_STRING:
            self.soft("tokenizer", "tokenizer.ggml.tokens is not an array of strings")
            return
        n = tokens[1][1]
        for key in (b"tokenizer.ggml.scores", b"tokenizer.ggml.token_type"):
            other = kvs.get(key)
            if other is None:
                continue
            if other[0] != P.T_ARRAY:
                self.soft("tokenizer", f"{key.decode()} is not an array")
            elif other[1][1] != n:
                self.soft("tokenizer", f"{key.decode()} has {other[1][1]} entries, tokens has {n}")

    # --- tensors

    def tensors(self, tensor_count, alignment):
        names = set()
        spans = []  # (offset, byte size, name, record offset), only for tensors with a known size
        for _ in range(tensor_count):
            at = self.pos
            name = self.string("tensor-name-length", P.MAX_TENSOR_NAME_BYTES)
            self.stats.max_tensor_name_bytes = max(self.stats.max_tensor_name_bytes, len(name))
            if name in names:
                self.soft("tensor-name-unique", f"tensor name {name!r} appears twice", at)
            names.add(name)
            rank = self.u32()
            if rank > P.MAX_TENSOR_DIMS:
                self.fatal("tensor-rank", f"tensor {name!r} has {rank} dimensions", at)
            if rank == 0:
                self.soft("tensor-rank", f"tensor {name!r} has no dimensions", at)
            self.stats.max_rank = max(self.stats.max_rank, rank)
            dims = [self.u64() for _ in range(rank)]
            ttype = self.u32()
            offset = self.u64()
            self.stats.tensor_types.add(ttype)

            if offset % alignment:
                self.soft("tensor-offset-alignment", f"tensor {name!r} offset {offset} is not a multiple of {alignment}", at)
            size = self.tensor_size(name, dims, ttype, at)
            if size is not None:
                spans.append((offset, size, name, at))

        self.stats.header_bytes = self.pos
        if tensor_count == 0:
            self.stats.trailing_bytes = self.size - self.pos
            return
        data_start = -(-self.pos // alignment) * alignment
        self.stats.data_start = data_start
        if data_start > self.size:
            self.fatal("bounds", f"tensor data would start at {data_start}, file is {self.size} bytes")
        self.layout(spans, self.size - data_start, alignment)

    def tensor_size(self, name, dims, ttype, at):
        """Byte size of a tensor's data, or None when it cannot be trusted."""
        ok = True
        if 0 in dims:
            self.soft("tensor-dim-zero", f"tensor {name!r} has a zero dimension", at)
            ok = False
        if ttype not in P.TENSOR_TYPES:
            self.soft("tensor-type", f"tensor {name!r} has unknown type {ttype}", at)
            return None
        _, block, block_bytes = P.TENSOR_TYPES[ttype]
        elements = 1
        for d in dims:
            elements *= d
        if elements > P.MAX_ELEMENTS:
            self.soft("tensor-size", f"tensor {name!r} has {elements} elements", at)
            return None
        if (dims[0] if dims else 1) % block:
            self.soft("tensor-block", f"tensor {name!r} first dimension is not a multiple of {block}", at)
            return None
        size = elements // block * block_bytes
        if size > 2**64 - 1:
            self.soft("tensor-size", f"tensor {name!r} needs {size} bytes", at)
            return None
        return size if ok else None

    def layout(self, spans, data_len, alignment):
        expected, sequential, last_end = 0, True, 0
        for offset, size, name, at in spans:
            if offset + size > data_len:
                self.soft("tensor-bounds", f"tensor {name!r} ends at {offset + size}, data section is {data_len} bytes", at)
            if offset != expected:
                sequential = False
            expected = -(-(offset + size) // alignment) * alignment
            last_end = max(last_end, offset + size)
        self.stats.tensors_sequential = sequential
        self.stats.trailing_bytes = data_len - last_end

        prev_end, prev_name = 0, None
        for offset, size, name, at in sorted((s for s in spans if s[1]), key=lambda s: s[0]):
            if offset < prev_end:
                self.soft("tensor-overlap", f"tensor {name!r} overlaps {prev_name!r}", at)
            if offset + size > prev_end:
                prev_end, prev_name = offset + size, name


def check(buf, file_size=None, limits=P.Limits()):
    """Check a GGUF header against the strict profile.

    buf is the file, or a prefix of it with file_size set to the full size.
    Raises NeedMoreData when the prefix ends before the header does.
    """
    view = memoryview(buf)
    c = _Checker(view, len(view) if file_size is None else file_size, limits)
    complete = True
    try:
        c.run()
    except _Stop:
        complete = False
    return Report(c.violations, c.stats, complete)


def check_path(path, limits=P.Limits(), first_read=1 << 20):
    """Check a file on disk, reading only as much of it as the header needs."""
    import os

    size = os.path.getsize(path)
    want = min(first_read, size)
    with open(path, "rb") as f:
        while True:
            f.seek(0)
            buf = f.read(want)
            try:
                return check(buf, size, limits)
            except NeedMoreData as e:
                want = min(size, max(e.needed, want * 2))
