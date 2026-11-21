"""Low-level GGUF byte builders, for making test files that are deliberately odd.

Nothing here validates anything: every count and length can be set to a lie.
"""

import struct

from . import profile as P


def u8(v): return struct.pack("<B", v)
def u32(v): return struct.pack("<I", v)
def u64(v): return struct.pack("<Q", v)
def f32(v): return struct.pack("<f", v)


def string(data, length=None):
    if isinstance(data, str):
        data = data.encode()
    return u64(len(data) if length is None else length) + data


def kv(key, vtype, payload):
    return string(key) + u32(vtype) + payload


def kv_u32(key, value): return kv(key, P.T_UINT32, u32(value))
def kv_str(key, value): return kv(key, P.T_STRING, string(value))


def array(etype, items, count=None):
    """items is a list of already-encoded elements."""
    return u32(etype) + u64(len(items) if count is None else count) + b"".join(items)


def kv_array(key, etype, items, count=None):
    return kv(key, P.T_ARRAY, array(etype, items, count))


def tensor_info(name, dims, ttype, offset, rank=None):
    out = string(name) + u32(len(dims) if rank is None else rank)
    out += b"".join(u64(d) for d in dims)
    return out + u32(ttype) + u64(offset)


def assemble(kvs=(), tensors=(), data=b"", *, magic=P.MAGIC, version=P.VERSION,
             kv_count=None, tensor_count=None, alignment=P.DEFAULT_ALIGNMENT, pad=True):
    """Join the parts into a file. Counts default to the true counts."""
    out = magic + u32(version)
    out += u64(len(tensors) if tensor_count is None else tensor_count)
    out += u64(len(kvs) if kv_count is None else kv_count)
    out += b"".join(kvs) + b"".join(tensors)
    if pad and (tensors or data):
        out += b"\0" * (-len(out) % alignment)
    return out + data
