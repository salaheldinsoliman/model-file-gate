# A proven-safe, fast gate for AI model files

*Draft, 2026-11-22. Background research: [model-loader-safety-research.md](../grants/model-loader-safety-research.md).*

## Summary

We build a small open-source checker that inspects an AI model file before any program loads it, and rejects files that could corrupt memory. It covers the two main formats: **GGUF** (used by llama.cpp and Ollama) and **safetensors** (used by Hugging Face, PyTorch and vLLM).

The checker comes with a machine-checked mathematical proof. The proof shows that the checker itself cannot crash or overflow on any input, and that every file it accepts has all sizes and offsets inside the file.

It reads only the file's header, never the gigabytes of weights, so loading time stays the same. No verified parser exists for either format today.

## The problem

Loading a model file from a stranger can corrupt the memory of the program that loads it. People download model files from public hubs every day, from unknown uploaders and without signatures.

A model file starts with a header: counts, string lengths, tensor shapes and offsets into the file. Loaders read these numbers and trust them. A crafted file sets them to huge or inconsistent values. The size arithmetic wraps around, too little memory is allocated, and the program reads or writes outside it.

The track record so far:

- **llama.cpp:** about 12 file-loading memory bugs with advisories since 2024. One of them, CVE-2026-27940, bypassed the fix for an earlier one, CVE-2025-53630.
- **Silent fixes:** since June 2026 llama.cpp no longer accepts private vulnerability reports. Further overflow fixes landed as ordinary pull requests, so apps built on it cannot tell when they need to update.
- **Ollama:** several crashes in its GGUF parser, and a remote memory leak (CVE-2026-7482) with about 175,000 exposed hosts.
- **safetensors:** the official Rust parser is careful, but C and C++ reimplementations are not. Researchers published proof-of-concept files in 2026 that trigger an integer overflow and an out-of-bounds read in safetensors-cpp. We have not confirmed whether those are fixed.
- **Other loaders:** koboldcpp, stable-diffusion.cpp and MLX have had the same class of bug.

Every app built on these loaders inherits the bugs: LM Studio, Jan, GPT4All, llama-cpp-python and others.

The risk is real but not yet exploited at scale. No malicious GGUF file that exploits parser memory corruption has been found in the wild, and remote code execution has only been shown in a test setup.

## Why current defences fall short

- **Hand-written checks.** Each fix patches one calculation, and the next one overflows. llama.cpp's GGUF parser is 1,755 lines of C++ with hand-written overflow checks.
- **Broken fuzzing.** Google's continuous fuzzing service (OSS-Fuzz) has failed to build llama.cpp since 22 August 2026. At the last good build it covered 51% of the GGUF parser and 0.2% of the vocabulary code.
- **A vague format.** The GGUF spec sets no size limits, does not require unique keys, and does not forbid overlapping tensors.
- **Parsers disagree.** Implementations differ on nested arrays, alignment and size limits (1 GiB in llama.cpp, 16 MiB in Ollama). A file one tool accepts as safe can be read differently by another.
- **No check at the source.** As far as we can tell, model hubs do not validate GGUF structure before serving a file.
- **Responsibility is on the user.** llama.cpp's security policy says running untrusted models is the user's own risk.

## The project

One checker with two front ends, one per format, and a shared set of tests around them.

1. **A verified GGUF validator.** We describe the GGUF layout in EverParse, Microsoft's tool that turns a format description into C code together with a proof of its safety. It is used in production in Windows Hyper-V.
2. **A verified safetensors validator.** A safetensors file is an 8-byte length, a JSON header and raw weights. The header uses a small, fixed subset of JSON, and we write and prove a parser for that subset. This is the harder half, and the more novel one.
3. **Meaning checks.** Rules the format layer cannot express: unique keys, non-overlapping tensors, and vocabulary rules such as "the scores array is as long as the tokens array". These are plain C with overflow-safe arithmetic, tested but not proved.
4. **Testing around it.** Fuzzing for both validators, plus cross-parser tests that feed the same files to every major implementation and publish each disagreement.
5. **A strict profile of each format.** A written spec of what a safe file is, with test files any implementation can run.

**Delivered as:** a dependency-free C library, a command-line tool, and small optional hooks for llama.cpp, Ollama and Python loaders. The existing parsers stay unchanged; the checker runs in front of them.

## How it works

```
model file ──► structural validator ──► meaning checks ──► existing loader
               (proved)                 (tested)           (unchanged)
                    │                        │
                    └──────── reject ────────┘
```

1. The loader, or the user, hands the file to the checker first.
2. The structural validator walks the header and checks every count, length, shape and offset against the file size, using arithmetic that is proved not to overflow.
3. The meaning checks run on the now-trusted structure.
4. If both pass, the normal loader runs. If either fails, the file is rejected with a reason.

**Speed.** The checker reads only the header and copies nothing. Header size grows with the number of tensors and vocabulary entries, not with model size. Our target is no measurable change in load time, including for fast loaders such as IBM's fastsafetensors, which reads weights straight into GPU memory.

**No runtime cost from the proof.** The proof is checked when the validator is built and then erased. What ships is ordinary C.

## What the proof guarantees, and what it does not

**Guaranteed:**

- The validator never reads outside its input, never overflows an integer, and always terminates, for every possible file.
- It accepts exactly the files that match our written description of the format.
- So an accepted file cannot trigger the structural overflow bugs behind most of the known CVEs.

**Not guaranteed:**

- **The spec can be wrong.** The proof is relative to our description. If the description allows something dangerous, the validator will too.
- **The loader behind the gate is not verified.** It could still read the same bytes differently from the validator. Cross-parser tests reduce this risk; they do not remove it.
- **Meaning checks are tested, not proved.**
- **The proof tools are trusted.** We rely on the prover and the code generator being correct.
- **Other attack routes are out of scope,** for example malicious chat templates, or a model whose weights are valid but harmful.

## What exists already, and what is new

| Existing work | What it does | Gap |
|---|---|---|
| modelvet | Hand-written C checker for GGUF and safetensors, with overflow-safe arithmetic | No proof; skips tokenizer and meaning checks; one author, early stage |
| Rust, Go, JS and Python GGUF parsers | Memory-safe languages, some with size caps | Can still crash or leak; cannot be dropped into llama.cpp |
| Kaitai GGUF description | A format description for tooling | Not a safety tool |
| EverParse | Generates proved parsers for binary formats | Nobody has described GGUF with it |
| OSS-Fuzz for llama.cpp | Continuous fuzzing | Broken since August 2026 |

**New in this project:**

- the first formally verified validator for GGUF;
- the first for safetensors;
- the first published cross-parser comparison for GGUF;
- a strict profile of both formats.

"First" rests on our searches finding nothing. We should confirm with the EverParse team before claiming it publicly.

## Who benefits

- **People who run models locally.** Files from public hubs get checked before they can do harm, with no change to how they work.
- **Projects built on llama.cpp** (Ollama, LM Studio, Jan, koboldcpp, llama-cpp-python). They get one gate to call, without waiting for each parser fix or tracking silent ones.
- **Model hubs and registries.** They can reject malformed files at upload time.
- **Organisations with sensitive data** (schools, clinics, public offices) that run local AI on machines that also hold private records.
- **Maintainers.** They get a precise description of the format, working fuzzing, and a list of where implementations disagree.

## Open questions

- **Scope order.** We assume GGUF is the core milestone and safetensors the second, so a slip in the harder half does not sink the project.
- **Proof tool for safetensors.** Hand-written in F* (the language behind EverParse), or Rust with a Rust verifier. Needs a short feasibility test.
- **Upstream route.** Will llama.cpp accept a small optional hook, or do we ship only as a standalone tool and library?
- **"Fast" as a number.** We need a measured target, for example header check time for a 70B model with a full vocabulary.
- **Prior art check.** Ask the EverParse team whether anyone has unpublished work on model formats.
- **Name.** The project has no name yet.
