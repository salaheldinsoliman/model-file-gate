"""Small hand-made GGUF files: valid ones and ones that break exactly one rule.

Each case is (name, bytes, expected rule or None, note). The same set feeds the
unit tests and the cross-parser comparison.
"""

from . import profile as P
from .writer import (array, assemble, f32, kv, kv_array, kv_str, kv_u32, string,
                     tensor_info, u8, u32, u64)

F32, Q4_K = 0, 12
ARCH = kv_str("general.architecture", "llama")
U64_MAX = 2**64 - 1


def _f32_tensor(name="w", dims=(4, 2), offset=0):
    return tensor_info(name, dims, F32, offset)


def _one(kvs=(ARCH,), tensors=None, data=None, **kw):
    """A file with one 4x2 float tensor unless told otherwise."""
    if tensors is None:
        tensors = (_f32_tensor(),)
    if data is None:
        data = b"\0" * 32
    return assemble(kvs, tensors, data, **kw)


def _tokens(n):
    return kv_array("tokenizer.ggml.tokens", P.T_STRING, [string(f"t{i}") for i in range(n)])


def valid_cases():
    scalars = [
        kv("t.u8", P.T_UINT8, u8(1)), kv("t.i8", P.T_INT8, u8(255)),
        kv("t.u16", P.T_UINT16, b"\1\0"), kv("t.i16", P.T_INT16, b"\xff\xff"),
        kv("t.u32", P.T_UINT32, u32(7)), kv("t.i32", P.T_INT32, u32(7)),
        kv("t.f32", P.T_FLOAT32, f32(1.5)), kv("t.bool", P.T_BOOL, u8(1)),
        kv("t.str", P.T_STRING, string("hello")), kv("t.u64", P.T_UINT64, u64(7)),
        kv("t.i64", P.T_INT64, u64(7)), kv("t.f64", P.T_FLOAT64, u64(0)),
    ]
    arrays = [
        kv_array("a.u8", P.T_UINT8, [u8(1), u8(2)]),
        kv_array("a.i32", P.T_INT32, [u32(1), u32(2), u32(3)]),
        kv_array("a.f32", P.T_FLOAT32, [f32(0.5)]),
        kv_array("a.bool", P.T_BOOL, [u8(0), u8(1)]),
        kv_array("a.str", P.T_STRING, [string("a"), string(""), string("ccc")]),
        kv_array("a.u64", P.T_UINT64, [u64(1)]),
        kv_array("a.empty", P.T_INT32, []),
    ]
    tok = [
        _tokens(3),
        kv_array("tokenizer.ggml.scores", P.T_FLOAT32, [f32(0)] * 3),
        kv_array("tokenizer.ggml.token_type", P.T_INT32, [u32(1)] * 3),
    ]
    two = (_f32_tensor("a", (8,), 0), _f32_tensor("b", (8,), 32))
    return [
        ("ok-empty", assemble(), None, "no metadata, no tensors"),
        ("ok-metadata-only", assemble([ARCH]), None, "one key, no tensors"),
        ("ok-one-tensor", _one(), None, "one float tensor"),
        ("ok-two-tensors", assemble([ARCH], two, b"\0" * 64), None, "two tensors back to back"),
        ("ok-q4k", assemble([ARCH], [tensor_info("w", (256, 2), Q4_K, 0)], b"\0" * 288), None, "block-quantised tensor"),
        ("ok-rank4", assemble([ARCH], [_f32_tensor("w", (2, 2, 2, 1))], b"\0" * 32), None, "four dimensions"),
        ("ok-scalars", assemble([ARCH] + scalars), None, "every scalar type"),
        ("ok-arrays", assemble([ARCH] + arrays), None, "arrays of several types"),
        ("ok-tokenizer", assemble([ARCH] + tok), None, "matching tokenizer arrays"),
        ("ok-alignment-64", assemble([ARCH, kv_u32("general.alignment", 64)], (_f32_tensor("a", (8,), 0), _f32_tensor("b", (8,), 64)), b"\0" * 96, alignment=64), None, "explicit alignment of 64"),
        ("ok-alignment-8", assemble([ARCH, kv_u32("general.alignment", 8)], [_f32_tensor()], b"\0" * 32, alignment=8), None, "explicit alignment of 8"),
        ("ok-key-uppercase", assemble([ARCH, kv_u32("General.Thing", 1)]), None, "ASCII key outside the spec's naming style"),
        ("ok-string-not-utf8", assemble([ARCH, kv("t.s", P.T_STRING, string(b"\xff\xfe"))]), None, "string value that is not UTF-8"),
        ("ok-no-architecture", assemble([kv_u32("x.y", 1)]), None, "general.architecture missing"),
    ]


def invalid_cases():
    good = _one()
    c = []
    add = lambda name, data, rule, note: c.append((name, data, rule, note))

    # header
    add("bad-magic", b"GGUG" + good[4:], "magic", "wrong magic")
    add("bad-magic-ggml", b"ggml" + good[4:], "magic", "old ggml magic")
    add("bad-empty-file", b"", "bounds", "zero-byte file")
    add("bad-truncated-magic", b"GG", "bounds", "file ends inside the magic")
    add("bad-truncated-counts", good[:12], "bounds", "file ends inside the counts")
    add("bad-version-2", _one(version=2), "version", "version 2")
    add("bad-version-4", _one(version=4), "version", "version 4")
    add("bad-version-big-endian", _one(version=0x03000000), "version", "version 3 written big-endian")
    add("bad-kv-count-max", _one(kv_count=U64_MAX), "kv-count", "key-value count of 2^64-1")
    add("bad-kv-count-plus-one", assemble([ARCH], kv_count=2), "bounds", "one more pair claimed than present")
    add("bad-tensor-count-max", _one(tensor_count=U64_MAX), "tensor-count", "tensor count of 2^64-1")
    add("bad-tensor-count-plus-one", assemble([ARCH], [_f32_tensor()], tensor_count=2, pad=False), "bounds", "one more tensor claimed than present")

    # keys
    add("bad-key-length-max", assemble([string(b"k", U64_MAX) + u32(P.T_UINT32) + u32(1)]), "key-length", "key length of 2^64-1")
    add("bad-key-length-65536", assemble([kv("k" * 65536, P.T_UINT32, u32(1))]), "key-length", "key one byte over the limit")
    add("bad-key-empty", assemble([kv("", P.T_UINT32, u32(1))]), "key-length", "empty key")
    add("bad-key-non-ascii", assemble([kv("kéy".encode(), P.T_UINT32, u32(1))]), "key-ascii", "UTF-8 key")
    add("bad-key-nul", assemble([kv(b"a\0b", P.T_UINT32, u32(1))]), "key-ascii", "key with a NUL byte")
    add("bad-key-duplicate", assemble([kv_u32("a.b", 1), kv_u32("a.b", 2)]), "key-unique", "same key twice")
    add("bad-key-duplicate-alignment", assemble([kv_u32("general.alignment", 32), kv_u32("general.alignment", 64)], [_f32_tensor()], b"\0" * 64), "key-unique", "two different alignments")

    # values
    add("bad-value-type-13", assemble([kv("k", 13, u32(0))]), "value-type", "value type 13")
    add("bad-value-type-max", assemble([kv("k", 0xFFFFFFFF, u32(0))]), "value-type", "value type 2^32-1")
    add("bad-bool-2", assemble([kv("k", P.T_BOOL, u8(2))]), "bool", "boolean of 2")
    add("bad-bool-array", assemble([kv_array("k", P.T_BOOL, [u8(1), u8(7)])]), "bool", "boolean array holding 7")
    add("bad-string-length-past-end", assemble([kv("k", P.T_STRING, string(b"abc", 4000))]), "bounds", "string longer than the file")
    add("bad-string-length-max", assemble([kv("k", P.T_STRING, string(b"abc", U64_MAX))]), "string-length", "string length of 2^64-1")
    add("bad-array-type-13", assemble([kv_array("k", 13, [u32(0)])]), "value-type", "array element type 13")
    add("bad-array-nested", assemble([kv_array("k", P.T_ARRAY, [array(P.T_UINT8, [u8(1)])])]), "nested-array", "array of arrays (the spec allows it)")
    add("bad-array-count-max", assemble([kv_array("k", P.T_UINT8, [u8(1)], U64_MAX)]), "array-length", "array count of 2^64-1")
    add("bad-array-count-wraps", assemble([kv_array("k", P.T_UINT64, [u64(1)], 2**61)]), "array-length", "count times 8 wraps to zero in 64 bits")
    add("bad-array-count-past-end", assemble([kv_array("k", P.T_UINT32, [u32(1)], 1000)]), "bounds", "array longer than the file")
    add("bad-array-strings-past-end", assemble([kv_array("k", P.T_STRING, [string("a")], 5)]), "bounds", "string array longer than the file")

    # alignment
    for value, note in ((0, "zero"), (1, "one"), (12, "not a multiple of 8"), (24, "a multiple of 8 but not a power of two (the spec allows it)"), (2**31, "2^31")):
        add(f"bad-alignment-{value}", assemble([ARCH, kv_u32("general.alignment", value)], [_f32_tensor()], b"\0" * 64), "alignment", f"alignment of {note}")
    add("bad-alignment-type", assemble([ARCH, kv("general.alignment", P.T_UINT64, u64(32))], [_f32_tensor()], b"\0" * 64), "alignment", "alignment stored as uint64")

    # tokenizer
    add("bad-tokenizer-scores-short", assemble([_tokens(3), kv_array("tokenizer.ggml.scores", P.T_FLOAT32, [f32(0)] * 2)]), "tokenizer", "fewer scores than tokens")
    add("bad-tokenizer-types-long", assemble([_tokens(3), kv_array("tokenizer.ggml.token_type", P.T_INT32, [u32(1)] * 4)]), "tokenizer", "more token types than tokens")
    add("bad-tokenizer-tokens-not-strings", assemble([kv_array("tokenizer.ggml.tokens", P.T_INT32, [u32(1)])]), "tokenizer", "tokens are integers")
    add("bad-tokenizer-scores-not-array", assemble([_tokens(1), kv("tokenizer.ggml.scores", P.T_FLOAT32, f32(0))]), "tokenizer", "scores is a single number")

    # tensors
    add("bad-tensor-name-65", _one(tensors=[_f32_tensor("n" * 65)]), "tensor-name-length", "tensor name of 65 bytes")
    add("bad-tensor-name-length-max", _one(tensors=[string(b"w", U64_MAX) + u32(1) + u64(8) + u32(F32) + u64(0)]), "tensor-name-length", "tensor name length of 2^64-1")
    add("bad-tensor-name-duplicate", assemble([ARCH], (_f32_tensor("a", (8,), 0), _f32_tensor("a", (8,), 32)), b"\0" * 64), "tensor-name-unique", "same tensor name twice")
    add("bad-tensor-rank-0", _one(tensors=[tensor_info("w", (), F32, 0)]), "tensor-rank", "tensor with no dimensions")
    add("bad-tensor-rank-5", _one(tensors=[_f32_tensor("w", (2, 1, 1, 1, 1))]), "tensor-rank", "five dimensions")
    add("bad-tensor-rank-max", _one(tensors=[tensor_info("w", (8,), F32, 0, rank=0xFFFFFFFF)]), "tensor-rank", "dimension count of 2^32-1")
    add("bad-tensor-dim-zero", _one(tensors=[_f32_tensor("w", (0, 8))]), "tensor-dim-zero", "a dimension of zero")
    add("bad-tensor-type-removed", _one(tensors=[tensor_info("w", (8,), 4, 0)]), "tensor-type", "tensor type 4, removed from ggml")
    add("bad-tensor-type-count", _one(tensors=[tensor_info("w", (8,), 44, 0)]), "tensor-type", "tensor type 44, the enum's count value")
    add("bad-tensor-type-max", _one(tensors=[tensor_info("w", (8,), 0xFFFFFFFF, 0)]), "tensor-type", "tensor type 2^32-1")
    add("bad-tensor-elements-wrap-to-zero", _one(tensors=[_f32_tensor("w", (2**32, 2**32))]), "tensor-size", "element count of 2^64 wraps to 0")
    add("bad-tensor-elements-wrap-small", _one(tensors=[_f32_tensor("w", (2**32, 2**32 + 1, 1, 2))]), "tensor-size", "element count wraps to a small number")
    add("bad-tensor-elements-over-int64", _one(tensors=[_f32_tensor("w", (2**63,))]), "tensor-size", "element count of 2^63")
    add("bad-tensor-bytes-wrap", _one(tensors=[_f32_tensor("w", (2**62,))]), "tensor-size", "element count times 4 wraps to 0 in 64 bits")
    add("bad-tensor-block", _one(tensors=[tensor_info("w", (100, 2), Q4_K, 0)]), "tensor-block", "row length not a multiple of the block size")
    add("bad-tensor-offset-unaligned", _one(tensors=[_f32_tensor("w", (4,), 8)]), "tensor-layout", "offset of 8 with alignment 32")
    add("bad-tensor-offset-past-end", _one(tensors=[_f32_tensor("w", (4,), 1 << 20)]), "tensor-layout", "offset far past the end of the file")
    add("bad-tensor-offset-wraps", _one(tensors=[_f32_tensor("w", (16,), 2**64 - 32)]), "tensor-layout", "offset plus size wraps to 32")
    add("bad-tensor-size-past-end", _one(tensors=[_f32_tensor("w", (1000,))]), "tensor-bounds", "tensor larger than the data section")
    add("bad-tensor-no-data", assemble([ARCH], [_f32_tensor()], b"", pad=False), "bounds", "file ends right after the tensor records")
    add("bad-tensor-overlap", assemble([ARCH], (_f32_tensor("a", (16,), 0), _f32_tensor("b", (8,), 32)), b"\0" * 64), "tensor-layout", "second tensor starts inside the first")
    add("bad-tensor-same-offset", assemble([ARCH], (_f32_tensor("a", (8,), 0), _f32_tensor("b", (8,), 0)), b"\0" * 64), "tensor-layout", "two tensors at the same offset")
    add("bad-trailing-bytes", _one(data=b"\0" * 100), "file-end", "extra bytes after the last tensor")
    add("bad-gap-between-tensors", assemble([ARCH], (_f32_tensor("a", (8,), 0), _f32_tensor("b", (8,), 64)), b"\0" * 96), "tensor-layout", "unused aligned gap between tensors")
    add("bad-tensors-out-of-order", assemble([ARCH], (_f32_tensor("a", (8,), 32), _f32_tensor("b", (8,), 0)), b"\0" * 64), "tensor-layout", "second tensor stored first")
    return c


def all_cases():
    return valid_cases() + invalid_cases()
