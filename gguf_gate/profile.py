"""Strict GGUF profile, version 0: constants, limits and rule names.

The limits are provisional. tools/survey.py measures real files so that each
cap can be set from evidence.
"""

from dataclasses import dataclass

MAGIC = b"GGUF"
VERSION = 3
DEFAULT_ALIGNMENT = 32
MAX_KEY_BYTES = 65535  # spec
MAX_TENSOR_NAME_BYTES = 64  # spec
MAX_TENSOR_DIMS = 4  # spec ("currently at most 4")
MAX_ELEMENTS = 2**63 - 1  # llama.cpp keeps element counts in int64

# Metadata value types (spec: gguf_metadata_value_type).
T_UINT8, T_INT8, T_UINT16, T_INT16, T_UINT32, T_INT32, T_FLOAT32 = range(7)
T_BOOL, T_STRING, T_ARRAY, T_UINT64, T_INT64, T_FLOAT64 = range(7, 13)

SCALAR_SIZE = {
    T_UINT8: 1, T_INT8: 1, T_UINT16: 2, T_INT16: 2, T_UINT32: 4, T_INT32: 4,
    T_FLOAT32: 4, T_BOOL: 1, T_UINT64: 8, T_INT64: 8, T_FLOAT64: 8,
}
VALUE_TYPE_NAME = {
    T_UINT8: "uint8", T_INT8: "int8", T_UINT16: "uint16", T_INT16: "int16",
    T_UINT32: "uint32", T_INT32: "int32", T_FLOAT32: "float32", T_BOOL: "bool",
    T_STRING: "string", T_ARRAY: "array", T_UINT64: "uint64", T_INT64: "int64",
    T_FLOAT64: "float64",
}

# Tensor types: id -> (name, elements per block, bytes per block).
# Copied from GGML_QUANT_SIZES in llama.cpp gguf-py/gguf/constants.py
# (master, 2026-11-22). tests/test_type_table.py compares it to the gguf package.
TENSOR_TYPES = {
    0: ("F32", 1, 4), 1: ("F16", 1, 2),
    2: ("Q4_0", 32, 18), 3: ("Q4_1", 32, 20),
    6: ("Q5_0", 32, 22), 7: ("Q5_1", 32, 24),
    8: ("Q8_0", 32, 34), 9: ("Q8_1", 32, 36),
    10: ("Q2_K", 256, 84), 11: ("Q3_K", 256, 110), 12: ("Q4_K", 256, 144),
    13: ("Q5_K", 256, 176), 14: ("Q6_K", 256, 210), 15: ("Q8_K", 256, 292),
    16: ("IQ2_XXS", 256, 66), 17: ("IQ2_XS", 256, 74), 18: ("IQ3_XXS", 256, 98),
    19: ("IQ1_S", 256, 50), 20: ("IQ4_NL", 32, 18), 21: ("IQ3_S", 256, 110),
    22: ("IQ2_S", 256, 82), 23: ("IQ4_XS", 256, 136),
    24: ("I8", 1, 1), 25: ("I16", 1, 2), 26: ("I32", 1, 4), 27: ("I64", 1, 8),
    28: ("F64", 1, 8), 29: ("IQ1_M", 256, 56), 30: ("BF16", 1, 2),
    34: ("TQ1_0", 256, 54), 35: ("TQ2_0", 256, 66),
    39: ("MXFP4", 32, 17), 40: ("NVFP4", 64, 36),
    41: ("Q1_0", 128, 18), 42: ("Q2_0", 64, 18), 43: ("F8_E4M3", 1, 1),
}


@dataclass(frozen=True)
class Limits:
    """Caps the spec does not set.

    Set from results/survey: the largest values in 199 popular files were a
    28.2 MB header, 113 keys, 4,444 tensors, a 27.9 million element array and
    a 542 KB string. The string and array caps equal Ollama's.
    """

    max_header_bytes: int = 1 << 30
    max_kv_count: int = 1 << 16
    max_tensor_count: int = 1 << 16
    max_string_bytes: int = 16 << 20
    max_array_len: int = 64 << 20
    max_alignment: int = 1 << 20


# Rule name -> one-line statement. "spec" rules restate the GGUF spec,
# "profile" rules are additions of the strict profile.
RULES = {
    "magic": ("spec", "The file starts with the bytes GGUF."),
    "version": ("profile", "The version is 3, little-endian."),
    "bounds": ("spec", "Every header field lies inside the file."),
    "header-size": ("profile", "The header is no larger than the header cap."),
    "kv-count": ("profile", "The key-value count is no larger than its cap."),
    "tensor-count": ("profile", "The tensor count is no larger than its cap."),
    "key-length": ("spec", "A key is 1 to 65,535 bytes long."),
    "key-ascii": ("spec", "A key is printable ASCII."),
    "key-unique": ("profile", "No key appears twice."),
    "value-type": ("spec", "A value type is one of the 13 known types."),
    "bool": ("spec", "A boolean is 0 or 1."),
    "string-length": ("profile", "A string value is no longer than its cap."),
    "array-length": ("profile", "An array has no more elements than its cap."),
    "nested-array": ("profile", "An array does not contain arrays."),
    "alignment": ("profile", "general.alignment is a uint32 power of two, at least 8 and at most its cap."),
    "tokenizer": ("spec", "Tokenizer scores and token types are arrays as long as the token array."),
    "tensor-name-length": ("spec", "A tensor name is at most 64 bytes."),
    "tensor-name-unique": ("profile", "No tensor name appears twice."),
    "tensor-rank": ("profile", "A tensor has 1 to 4 dimensions."),
    "tensor-dim-zero": ("profile", "No tensor dimension is zero."),
    "tensor-type": ("spec", "A tensor type is a known ggml type."),
    "tensor-size": ("profile", "A tensor's element count fits in int64 and its byte size fits in uint64."),
    "tensor-block": ("profile", "A tensor's first dimension is a multiple of its type's block size."),
    "tensor-layout": ("profile", "Tensors are stored back to back in the order listed: the first at offset 0, each next one at the following multiple of the alignment."),
    "tensor-bounds": ("spec", "A tensor's data lies inside the file's data section."),
    "file-end": ("profile", "The file ends less than one alignment unit after the last tensor, or after the header when there are no tensors."),
}
