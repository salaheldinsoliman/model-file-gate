# Model file gate: scope and proof-of-concept plan

*Draft, 2026-11-22. Narrows [model-file-gate.md](model-file-gate.md) to what one person can deliver in six months, and defines the proof of concept that has to succeed before applying for funding.*

## 1. What changed from the first draft

| First draft | Now | Why |
|---|---|---|
| GGUF and safetensors | GGUF only | Two verified validators do not fit six months. The official safetensors parser is already careful, so the gain there is smaller. |
| "We describe GGUF in EverParse" | The proof tool is an open question that the PoC answers | The EverParse 3D documentation suggests it cannot describe GGUF directly (section 3). |
| Proof first, tests around it | Strict profile and cross-parser tests first, proof on top | These are cheap, new, and useful even if the proof slips. |
| Hooks for llama.cpp, Ollama and Python | A library and a command-line tool, plus one integration | One real integration is worth more than three optional hooks. |
| Upstream route is an open question | One written expression of interest is a PoC exit criterion | A gate nobody calls protects nobody. |

## 2. Scope

### In scope for the six-month project

1. **A strict GGUF profile.** A written spec of what a safe GGUF file is, with a set of conformance test files that any implementation can run.
2. **A validator for that profile.** A small library with a C interface and a command-line tool. It reads only the header.
3. **A machine-checked proof for the structural part.** The proof covers memory safety, no integer overflow, and termination. How far it reaches is decided by the PoC.
4. **A cross-parser comparison.** The same files go through the major GGUF parsers, and every disagreement is published.
5. **Fuzzing** of the validator, running continuously.
6. **One integration** with a project that agreed to it during the PoC.

### Out of scope

- **safetensors.** It is the candidate for a second funding stage.
- **Changes to existing parsers.** The gate runs in front of them.
- **Content attacks,** such as malicious chat templates or harmful weights.
- **Big-endian files.** The spec gives no way to detect them.
- **GGUF versions 1 and 2.**

### Strict profile, version 0

These are starting rules. The corpus survey in the PoC confirms or loosens each one.

| Rule | Source |
|---|---|
| Magic is `GGUF`, version is 3, little-endian | Spec |
| Header size is capped, and the cap fits in 32 bits | Ours; the spec has no limit |
| Counts of key-value pairs and tensors are capped | Ours; both are unbounded 64-bit values in the spec |
| Keys are ASCII, at most 65,535 bytes, and unique | Spec for the first two; uniqueness is ours |
| Booleans are 0 or 1 | Spec |
| Value types and tensor types are known enum values | Spec, with the type list from `ggml.h` |
| No nested arrays | Ours; the spec allows them with no depth limit |
| Tensor names are at most 64 bytes, with at most 4 dimensions | Spec |
| `general.alignment` is a multiple of 8, default 32 | Spec |
| Each tensor offset is a multiple of the alignment | Spec |
| Each tensor's data lies inside the file, and its size does not overflow | Ours; the spec only says data "must be stored within" the data section |
| Tensors do not overlap | Ours |
| Tokenizer score and type arrays are as long as the token array | Spec |

### The claim we can make

The wording depends on the PoC outcome, so we do not fix it yet. The target is:

> The validator cannot read out of bounds, overflow or loop forever on any input, and every file it accepts follows the strict profile's structural rules.

The tensor size calculation (the product of the dimensions times the type's block size) is where most of the known bugs sit. It has to be inside the proved part for the claim to mean much. The PoC checks whether that is possible.

## 3. The main technical risk

The first draft assumes EverParse 3D can describe GGUF. The 3D language reference points the other way on four counts. We read the reference only in part, so the first step is to confirm each point with the EverParse team.

| GGUF needs | 3D documentation says |
|---|---|
| Lists given by element count, with variable-size elements (key-value pairs, string arrays, tensor records) | "The size of an array in 3d is always given in bytes." No count-based form is documented. |
| 64-bit lengths | An array size must fit in 32 bits. The strict profile's header cap deals with this. |
| Arrays that contain arrays | No recursive types are documented. The strict profile forbids nesting, which removes the need. |
| A running product over tensor dimensions | Actions cannot be attached to raw array elements, and no running accumulator is documented. |

The count-based list is the blocker. The options, in the order we try them:

1. **Plain 3D.** It works if the EverParse team knows a pattern we missed.
2. **3D per record, with a small driver loop.** 3D proves the validator for one string, one key-value pair and one tensor record. A short hand-written loop calls them the right number of times. The loop is then checked with a separate tool, or only tested. The claim gets weaker and has to say so.
3. **Rust with the Verus verifier.** The whole validator is written and proved in Rust and exported with a C interface. This keeps the full claim. What ships is a Rust library, not generated C.
4. **The lower-level EverParse libraries** (LowParse, Pulse). They have count-based lists and produce C, but they need deep F* experience.

If none of these works inside the time box, the project drops the word "proved". It becomes the strict profile, the cross-parser comparison and a fuzzed checker, possibly as a contribution to modelvet.

## 4. Proof of concept

**Goal:** answer six questions with evidence, in about twelve working days.

**Rule:** each question has a time box and a pass mark. When the box is used up, we record the result and move on.

### Questions and pass marks

| # | Question | Pass mark | Days |
|---|---|---|---|
| Q1 | Do real files pass the strict profile? | No false rejects on 200 popular GGUF files, or each reject traced to one rule we can loosen | 2 |
| Q2 | Does the profile stop the known bugs? | Every reproduced crash file is rejected | 2 |
| Q3 | Can a proof tool express the validator? | One of options 1 to 3 proves the header, the key-value list and the tensor list including the size calculation | 5 |
| Q4 | Is it fast? | Header check under 1% of load time for the largest vocabulary we can find | 0.5 |
| Q5 | Do parsers disagree? | At least three parsers compared on 50 crafted files, with the disagreements written up | 1.5 |
| Q6 | Will anyone use it? | One written reply showing interest from a downstream project or hub | Runs alongside |

### Steps

**Step 0. Send the three messages (day 1, then wait).**

- **EverParse team:** can 3D express count-prefixed lists of variable-size records, and does anyone have unpublished work on model formats?
- **modelvet author:** is there interest in a shared profile and test files?
- **One downstream project** (Ollama, or the Hugging Face hub team): would they run a header check at pull or upload time?

**Step 1. Reference checker in Python (days 1 to 2).**

- Write the strict profile as about 300 lines of plain Python. It is slow and unproved on purpose.
- It serves as the executable spec, and as the oracle for every later step.

**Step 2. Corpus survey (days 2 to 3). Answers Q1.**

- Fetch only the headers of the 200 most downloaded GGUF files, using HTTP range requests. No weights are downloaded.
- Run the reference checker over them.
- Record the largest header, key count, tensor count, array length and dimension count seen. These numbers set the profile's caps.
- Record whether any file uses nested arrays.

**Step 3. Known bugs (days 3 to 4). Answers Q2.**

- Pick three to five published GGUF loading bugs that have a public crash file or enough detail to build one.
- Build the affected llama.cpp versions with AddressSanitizer and confirm each crash.
- Run the reference checker on each file and note which rule rejects it.
- A crash file that passes the checker is a gap in the profile and gets a new rule.

**Step 4. Proof spike (days 5 to 9). Answers Q3.**

- Day 5: install EverParse and write the fixed header, one string and one key-value pair in 3D.
- Day 6: try the key-value list and the tensor list in 3D. If the EverParse team has replied, use their advice.
- Days 7 to 9: if plain 3D fails, try option 2 or 3, whichever looks closer. Prove the tensor size calculation first, because it decides the claim.
- Compare the proved validator with the reference checker on the corpus and the crash files. They must agree on every file.

**Step 5. Speed (day 10). Answers Q4.**

- Time the validator from step 4 on the largest headers in the corpus.
- Compare with the full load time of the same files in llama.cpp.

**Step 6. Cross-parser comparison (days 10 to 11). Answers Q5.**

- Generate 50 edge-case files from the reference checker's rules: duplicate keys, nested arrays, odd alignments, overlapping tensors, sizes at the caps.
- Feed them to llama.cpp, Ollama's Go parser and the `gguf` Python package.
- Record for each file who accepts it and whether the parsed values match.

**Step 7. Write-up and decision (day 12).**

- One page: the six answers, the chosen proof route, the exact claim we can make, and the revised six-month plan.

### Decision after the PoC

| Outcome | What we do |
|---|---|
| Q1 to Q3 pass | Apply with the full claim and the chosen proof tool |
| Q3 passes only with option 2 | Apply with the weaker claim, stated openly |
| Q3 fails | Apply without "proved": profile, comparison and fuzzed checker. Or stop. |
| Q1 or Q2 fails | Fix the profile first. Without a profile that passes real files and stops real bugs there is no project. |
| Q6 gets no reply | Apply anyway, but lead with the hub upload-check use case and name the adoption risk |

## 5. Six-month outline, if the PoC passes

| Month | Work | Result |
|---|---|---|
| 1 | Profile version 1, conformance files, reference checker cleaned up | Published spec and test files |
| 2 to 3 | Proved structural validator | Library with a C interface |
| 4 | Remaining profile rules, command-line tool, fuzzing set up | First release |
| 5 | Cross-parser comparison across all major parsers, findings reported upstream | Published report |
| 6 | The one integration, documentation, a security review by someone outside the project | Release 1.0 |

## 6. Still to verify

- **The 3D limits in section 3.** They come from a partial read of the language reference.
- **EverParse on Apple silicon.** Binary packages for macOS exist, but the architecture is not stated. The Docker images are Linux on Intel only.
- **Nested arrays in real files.** The first draft says parsers differ on them. The corpus survey settles it.
- **The facts in the first draft's track record.** The CVE numbers, the OSS-Fuzz dates and the host count need links before they go into an application.
- **Prototype Fund's 2026 call.** The dates and the rules on who can apply were not confirmed.
