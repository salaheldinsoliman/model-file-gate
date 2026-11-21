# Cross-parser comparison

80 crafted files, each run through the strict profile's reference checker and 3 parsers.
A is accept, R is reject. CRASH is a sanitizer report, a signal or a panic. HANG is no answer in 60 seconds.

## Summary

- Files where a parser crashed or hung: 2
- Files where the parsers disagree with each other: 22
- Files the profile accepts but some parser rejects: 0
- Files the profile rejects but every parser accepts: 13

## Crashes and hangs

| File | What it is | Profile | llama.cpp | Ollama | gguf-py |
|---|---|---|---|---|---|
| bad-array-count-max | array count of 2^64-1 | R | R | R | HANG |
| bad-array-count-wraps | count times 8 wraps to zero in 64 bits | R | R | R | HANG |

- `bad-array-count-max` in gguf-py: HANG

- `bad-array-count-wraps` in gguf-py: HANG

## Parsers disagree with each other

| File | What it is | Profile | llama.cpp | Ollama | gguf-py |
|---|---|---|---|---|---|
| bad-version-4 | version 4 | R | R | A | R |
| bad-version-big-endian | version 3 written big-endian | R | R | A | R |
| bad-key-empty | empty key | R | R | A | A |
| bad-key-duplicate | same key twice | R | R | A | R |
| bad-key-duplicate-alignment | two different alignments | R | R | A | R |
| bad-string-length-past-end | string longer than the file | R | R | R | A |
| bad-string-length-max | string length of 2^64-1 | R | R | R | A |
| bad-array-nested | array of arrays (the spec allows it) | R | R | R | A |
| bad-array-count-past-end | array longer than the file | R | R | R | A |
| bad-alignment-12 | alignment of not a multiple of 8 | R | R | A | R |
| bad-alignment-24 | alignment of a multiple of 8 but not a power of two (the spec allows it) | R | R | A | R |
| bad-alignment-type | alignment stored as uint64 | R | R | A | R |
| bad-tensor-name-65 | tensor name of 65 bytes | R | R | A | A |
| bad-tensor-rank-5 | five dimensions | R | R | R | A |
| bad-tensor-dim-zero | a dimension of zero | R | A | R | A |
| bad-tensor-offset-unaligned | offset of 8 with alignment 32 | R | R | A | A |
| bad-tensor-offset-wraps | offset plus size wraps to 32 | R | R | R | A |
| bad-tensor-size-past-end | tensor larger than the data section | R | A | R | R |
| bad-tensor-overlap | second tensor starts inside the first | R | R | A | A |
| bad-tensor-same-offset | two tensors at the same offset | R | R | A | A |
| bad-gap-between-tensors | unused aligned gap between tensors | R | R | A | A |
| bad-tensors-out-of-order | second tensor stored first | R | R | A | A |

## Profile accepts, a parser rejects

These matter most for a gate: a file it passes should load.

None.

## Profile rejects, every parser accepts

Rules where the profile is stricter than all current parsers.

| File | What it is | Profile | llama.cpp | Ollama | gguf-py |
|---|---|---|---|---|---|
| bad-version-2 | version 2 | R | A | A | A |
| bad-key-length-65536 | key one byte over the limit | R | A | A | A |
| bad-key-non-ascii | UTF-8 key | R | A | A | A |
| bad-key-nul | key with a NUL byte | R | A | A | A |
| bad-bool-2 | boolean of 2 | R | A | A | A |
| bad-bool-array | boolean array holding 7 | R | A | A | A |
| bad-alignment-1 | alignment of one | R | A | A | A |
| bad-tokenizer-scores-short | fewer scores than tokens | R | A | A | A |
| bad-tokenizer-types-long | more token types than tokens | R | A | A | A |
| bad-tokenizer-tokens-not-strings | tokens are integers | R | A | A | A |
| bad-tokenizer-scores-not-array | scores is a single number | R | A | A | A |
| bad-tensor-rank-0 | tensor with no dimensions | R | A | A | A |
| bad-trailing-bytes | extra bytes after the last tensor | R | A | A | A |

## Full matrix

| File | What it is | Profile | llama.cpp | Ollama | gguf-py |
|---|---|---|---|---|---|
| ok-empty | no metadata, no tensors | A | A | A | A |
| ok-metadata-only | one key, no tensors | A | A | A | A |
| ok-one-tensor | one float tensor | A | A | A | A |
| ok-two-tensors | two tensors back to back | A | A | A | A |
| ok-q4k | block-quantised tensor | A | A | A | A |
| ok-rank4 | four dimensions | A | A | A | A |
| ok-scalars | every scalar type | A | A | A | A |
| ok-arrays | arrays of several types | A | A | A | A |
| ok-tokenizer | matching tokenizer arrays | A | A | A | A |
| ok-alignment-64 | explicit alignment of 64 | A | A | A | A |
| ok-alignment-8 | explicit alignment of 8 | A | A | A | A |
| ok-key-uppercase | ASCII key outside the spec's naming style | A | A | A | A |
| ok-string-not-utf8 | string value that is not UTF-8 | A | A | A | A |
| ok-no-architecture | general.architecture missing | A | A | A | A |
| bad-magic | wrong magic | R | R | R | R |
| bad-magic-ggml | old ggml magic | R | R | R | R |
| bad-empty-file | zero-byte file | R | R | R | R |
| bad-truncated-magic | file ends inside the magic | R | R | R | R |
| bad-truncated-counts | file ends inside the counts | R | R | R | R |
| bad-version-2 | version 2 | R | A | A | A |
| bad-version-4 | version 4 | R | R | A | R |
| bad-version-big-endian | version 3 written big-endian | R | R | A | R |
| bad-kv-count-max | key-value count of 2^64-1 | R | R | R | R |
| bad-kv-count-plus-one | one more pair claimed than present | R | R | R | R |
| bad-tensor-count-max | tensor count of 2^64-1 | R | R | R | R |
| bad-tensor-count-plus-one | one more tensor claimed than present | R | R | R | R |
| bad-key-length-max | key length of 2^64-1 | R | R | R | R |
| bad-key-length-65536 | key one byte over the limit | R | A | A | A |
| bad-key-empty | empty key | R | R | A | A |
| bad-key-non-ascii | UTF-8 key | R | A | A | A |
| bad-key-nul | key with a NUL byte | R | A | A | A |
| bad-key-duplicate | same key twice | R | R | A | R |
| bad-key-duplicate-alignment | two different alignments | R | R | A | R |
| bad-value-type-13 | value type 13 | R | R | R | R |
| bad-value-type-max | value type 2^32-1 | R | R | R | R |
| bad-bool-2 | boolean of 2 | R | A | A | A |
| bad-bool-array | boolean array holding 7 | R | A | A | A |
| bad-string-length-past-end | string longer than the file | R | R | R | A |
| bad-string-length-max | string length of 2^64-1 | R | R | R | A |
| bad-array-type-13 | array element type 13 | R | R | R | R |
| bad-array-nested | array of arrays (the spec allows it) | R | R | R | A |
| bad-array-count-max | array count of 2^64-1 | R | R | R | HANG |
| bad-array-count-wraps | count times 8 wraps to zero in 64 bits | R | R | R | HANG |
| bad-array-count-past-end | array longer than the file | R | R | R | A |
| bad-array-strings-past-end | string array longer than the file | R | R | R | R |
| bad-alignment-0 | alignment of zero | R | R | R | R |
| bad-alignment-1 | alignment of one | R | A | A | A |
| bad-alignment-12 | alignment of not a multiple of 8 | R | R | A | R |
| bad-alignment-24 | alignment of a multiple of 8 but not a power of two (the spec allows it) | R | R | A | R |
| bad-alignment-2147483648 | alignment of 2^31 | R | R | R | R |
| bad-alignment-type | alignment stored as uint64 | R | R | A | R |
| bad-tokenizer-scores-short | fewer scores than tokens | R | A | A | A |
| bad-tokenizer-types-long | more token types than tokens | R | A | A | A |
| bad-tokenizer-tokens-not-strings | tokens are integers | R | A | A | A |
| bad-tokenizer-scores-not-array | scores is a single number | R | A | A | A |
| bad-tensor-name-65 | tensor name of 65 bytes | R | R | A | A |
| bad-tensor-name-length-max | tensor name length of 2^64-1 | R | R | R | R |
| bad-tensor-name-duplicate | same tensor name twice | R | R | R | R |
| bad-tensor-rank-0 | tensor with no dimensions | R | A | A | A |
| bad-tensor-rank-5 | five dimensions | R | R | R | A |
| bad-tensor-rank-max | dimension count of 2^32-1 | R | R | R | R |
| bad-tensor-dim-zero | a dimension of zero | R | A | R | A |
| bad-tensor-type-removed | tensor type 4, removed from ggml | R | R | R | R |
| bad-tensor-type-count | tensor type 44, the enum's count value | R | R | R | R |
| bad-tensor-type-max | tensor type 2^32-1 | R | R | R | R |
| bad-tensor-elements-wrap-to-zero | element count of 2^64 wraps to 0 | R | R | R | R |
| bad-tensor-elements-wrap-small | element count wraps to a small number | R | R | R | R |
| bad-tensor-elements-over-int64 | element count of 2^63 | R | R | R | R |
| bad-tensor-bytes-wrap | element count times 4 wraps to 0 in 64 bits | R | R | R | R |
| bad-tensor-block | row length not a multiple of the block size | R | R | R | R |
| bad-tensor-offset-unaligned | offset of 8 with alignment 32 | R | R | A | A |
| bad-tensor-offset-past-end | offset far past the end of the file | R | R | R | R |
| bad-tensor-offset-wraps | offset plus size wraps to 32 | R | R | R | A |
| bad-tensor-size-past-end | tensor larger than the data section | R | A | R | R |
| bad-tensor-no-data | file ends right after the tensor records | R | R | R | R |
| bad-tensor-overlap | second tensor starts inside the first | R | R | A | A |
| bad-tensor-same-offset | two tensors at the same offset | R | R | A | A |
| bad-trailing-bytes | extra bytes after the last tensor | R | A | A | A |
| bad-gap-between-tensors | unused aligned gap between tensors | R | R | A | A |
| bad-tensors-out-of-order | second tensor stored first | R | R | A | A |
