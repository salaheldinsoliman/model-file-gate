# Corpus survey

- Repositories asked for: 200
- Headers checked: 199
- Could not be fetched: 1
- Accepted by the strict profile: 187
- Rejected: 12

## Rejections by rule

| Rule | Files |
|---|---|
| tensor-name-length | 5 |
| tensor-rank | 3 |
| tensor-type | 2 |
| tensor-dim-zero | 1 |
| version | 1 |

## Rejected files

| Repository | File | Rules | First message |
|---|---|---|---|
| unsloth/Qwen-Image-2.1-Turbo-GGUF | qwen-image-2.1-turbo-Q2_K.gguf | tensor-name-length | length 71 is over the cap of 64 |
| prism-ml/Ternary-Bonsai-2-2B-gguf | Ternary-Bonsai-2-2B-PTQ1_0.gguf | tensor-type | tensor b'token_embd.weight' has unknown type 143 |
| unsloth/Qwen-Image-2.1-GGUF | qwen-image-2.1-Q2_K.gguf | tensor-name-length | length 71 is over the cap of 64 |
| prism-ml/Ternary-Bonsai-2-27B-gguf | Ternary-Bonsai-2-27B-PTQ1_0.gguf | tensor-type | tensor b'output.weight' has unknown type 143 |
| QuantStack/Wan2.2-I2V-A14B-GGUF | HighNoise/Wan2.2-I2V-A14B-HighNoise-Q2_K.gguf | tensor-rank | tensor b'patch_embedding.weight' has 5 dimensions |
| unsloth/Qwen-Image-Edit-2511-GGUF | qwen-image-edit-2511-Q2_K.gguf | tensor-dim-zero | tensor b'__index_timestep_zero__' has a zero dimension |
| QuantStack/Wan2.2-T2V-A14B-GGUF | HighNoise/Wan2.2-T2V-A14B-HighNoise-Q2_K.gguf | tensor-rank | tensor b'patch_embedding.weight' has 5 dimensions |
| DeepBeepMeep/LTX-2 | ltx-2.3-22b-distilled-Q4_K_M_light.gguf | tensor-name-length | length 65 is over the cap of 64 |
| QuantStack/Wan2.2-TI2V-5B-GGUF | Wan2.2-TI2V-5B-Q2_K.gguf | tensor-rank | tensor b'patch_embedding.weight' has 5 dimensions |
| unsloth/LTX-2.3-GGUF | distilled-1.1/ltx-2.3-22b-distilled-1.1-Q2_K.gguf | tensor-name-length | length 70 is over the cap of 64 |
| ggml-org/models-moved | tinyllamas/stories260K-be.gguf | version | version is 50331648, expected 3 |
| unsloth/LTX-2.5-GGUF | distilled/ltx-2.5-22b-distilled-Q2_K.gguf | tensor-name-length | length 70 is over the cap of 64 |

## Largest values seen

Only files whose header was walked to the end.

| Quantity | Largest | Where |
|---|---|---|
| Header bytes | 28,152,647 | Jmica/Drama-3-GGUF |
| Key-value pairs | 113 | DeepBeepMeep/MiniMax-H3 |
| Tensors | 2,103 | handy-computer/cohere-transcribe-03-2026-gguf |
| Array length | 27,920,166 | Jmica/Drama-3-GGUF |
| String value bytes | 542,072 | nvidia/nemotron-3.5-asr-streaming-0.6b |
| Key bytes | 60 | DeepBeepMeep/MiniMax-H3 |
| Tensor name bytes | 63 | pnnbao-ump/VieNeu-TTS-v3-Turbo |
| Tensor dimensions | 4 | scragnog/MOSS-Music-8B-Instruct-GGUF |
| Alignment | 32 | z-lab/Qwen3.8-27B-DFlash2-GGUF |
| Bytes after the last tensor | 31 | ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF |

## Other observations

- Files with a non-default alignment: 0
- Files with keys outside the spec's naming style: 16
- Files with string values that are not UTF-8: 0
- Files with bytes after the last tensor: 29
- Value types used: uint16, uint32, int32, float32, bool, string, array, int64
- Array element types used: uint8, uint32, int32, float32, bool, string, uint64, int64
- Tensor types used: F32, F16, Q4_0, Q5_0, Q8_0, Q2_K, Q3_K, Q4_K, Q5_K, Q6_K, IQ2_XXS, IQ2_XS, IQ3_XXS, IQ1_S, IQ4_NL, IQ3_S, IQ2_S, IQ4_XS, I8, I32, I64, IQ1_M, BF16, MXFP4, NVFP4, Q2_0, 143
- Versions seen (all fetched files): [3, 50331648]
- Architectures seen: 52

## Not fetched

| Repository | Reason |
|---|---|
| orcarouter/Qwen3.8-Flash-Next-Uncensored-GGUF | HTTP 401 |
