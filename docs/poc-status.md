# Proof of concept: status

*2026-11-22. Measured against the six questions in [scope-and-poc-plan.md](scope-and-poc-plan.md).*

## Summary

| # | Question | Status | Result |
|---|---|---|---|
| Q1 | Do real files pass the strict profile? | Pass | 187 of 199 pass; each of the 12 rejections traces to one rule |
| Q2 | Does the profile stop the known bugs? | Not done | No published crash file was reproduced |
| Q3 | Can a proof tool express the validator? | Pass, with limits | Rust with Verus: 59 proof obligations, 0 errors |
| Q4 | Is it fast? | Likely, not fully measured | Median 2.5 ms, slowest 6.7 ms per header |
| Q5 | Do parsers disagree? | Pass | 3 parsers disagree on 22 of 80 crafted files |
| Q6 | Will anyone use it? | Not started | Three messages drafted, none sent |

## Q1. Real files

The survey took one file from each of the 200 most downloaded GGUF repositories on the Hugging Face hub and fetched only its header. One repository needed a login. Results are in [results/survey/summary.md](../results/survey/summary.md).

| Rejected for | Files | What they are |
|---|---|---|
| Tensor name over 64 bytes | 5 | Image and video models |
| Five dimensions | 3 | Video models |
| Unknown tensor type 143 | 2 | Models from a fork of llama.cpp |
| A dimension of zero | 1 | Image model |
| Big-endian | 1 | A llama.cpp test file |

None of the 12 is a language model that current llama.cpp loads. llama.cpp itself rejects names over 64 bytes, five dimensions and unknown types.

**Changes the survey led to:**

- **Sequential layout.** Every real file stores its tensors back to back in the listed order. The profile now requires this. It matches llama.cpp, and it lets the validator rule out overlap in one pass with no sorting.
- **File end.** No real file has more than 31 bytes after its last tensor. The profile now rejects a file with a full alignment unit or more of trailing bytes.
- **Caps.** The string cap (16 MiB) and array cap (64 million elements) now equal Ollama's. The largest values seen were 542 KB and 27.9 million.

**Open decision:** whether the gate should also serve image and video models. That would mean a second, looser set of limits (longer names, five dimensions).

## Q2. Known bugs

Not done. The plan was to rebuild affected llama.cpp versions and confirm that the profile rejects each published crash file. This step was stopped in the session that produced the rest of this work, and nothing was built for it.

What exists instead: the 63 invalid crafted files cover the general shapes behind the advisories, such as counts of 2^64-1, element counts that wrap to zero, and offsets that wrap. The reference checker and the verified validator reject all of them. That is weaker evidence than a reproduced crash.

## Q3. Proof

The structural validator is in [verified/gguf_validator.rs](../verified/gguf_validator.rs): about 500 lines of Rust checked by Verus.

This is option 3 from the plan. Plain EverParse 3D (option 1) was not tried; the question to the EverParse team is drafted but not sent.

**What Verus proves, for every possible input:**

- The validator never reads outside its buffer.
- No integer operation overflows.
- Every loop terminates.
- The element count of a tensor is the exact product of its dimensions, and is at most 2^63-1.
- The byte size of a tensor is exactly (elements / block size) × block bytes.
- For an accepted file, the tensor data section lies inside the file.

**Checks on the proof itself:**

- Three bugs planted on purpose (a missing array cap, a missing overflow check on offset plus size, a missing bounds check) each made verification fail.
- The compiled validator agrees with the reference checker on all 80 crafted files and all 199 real headers. See [results/differential/summary.md](../results/differential/summary.md).

**What is not proved:**

- **Agreement with a written spec.** There is no formal statement of the profile yet, so "accepts exactly the files that match the profile" is tested, not proved.
- **Each tensor separately.** The guarantee is stated for the data section as a whole, not as "tensor i occupies these bytes".
- **Meaning rules.** Key uniqueness, tensor name uniqueness and tokenizer lengths are only in the reference checker.
- **The command-line wrapper.** File reading in `main` is ordinary unverified Rust.
- **The tools.** Verus, the Z3 solver and the Rust compiler are trusted.

**What this changes in the project description:** the deliverable would be a Rust library with a C interface, not generated C. llama.cpp's no-dependency rule makes vendoring that upstream unlikely, so the standalone gate and the hub upload check become the main routes.

## Q4. Speed

Time inside `validate`, for the 187 accepted real files:

| | Verified validator | Python reference |
|---|---|---|
| Median | 2.5 ms | 176 ms |
| Slowest | 6.7 ms | 438 ms |

The largest header (28.2 MB, mostly one array of numbers) took 0.03 ms, because arrays of numbers are skipped without being read. Time goes into vocabularies, where every string is walked.

Not measured: the time to read the header from disk, and the comparison with full load time that the pass mark asks for. No complete model was downloaded.

## Q5. Parser disagreement

80 crafted files went through llama.cpp (built with AddressSanitizer and UBSan), Ollama's Go parser and the gguf-py reader. The full matrix is in [results/crossparse/matrix.md](../results/crossparse/matrix.md).

- **22 files** get different verdicts from different parsers.
- **13 files** are rejected by the profile but accepted by all three parsers. Examples: mismatched tokenizer array lengths, a boolean of 2, version 2.
- **0 files** are accepted by the profile but rejected by a parser.
- **2 files** make gguf-py run for over 60 seconds: arrays that claim 2^64-1 and 2^61 elements.
- **No sanitizer report** from llama.cpp on any file.

Some of the disagreements:

| File | llama.cpp | Ollama | gguf-py |
|---|---|---|---|
| Two tensors that overlap | Reject | Accept | Accept |
| Same key twice | Reject | Accept | Reject |
| Alignment of 24 | Reject | Accept | Reject |
| Tensor larger than the file | Accept | Reject | Reject |
| A dimension of zero | Accept | Reject | Accept |
| String longer than the file | Reject | Reject | Accept |
| Version 4 | Reject | Accept | Reject |

llama.cpp accepts the oversized tensor at this layer because its GGUF parser was called without loading data; its model loader checks file bounds later.

Not compared yet: modelvet, the Hugging Face JavaScript parser, and Rust parsers. Building modelvet was blocked by a permission check in the session.

## Q6. Adoption

Three messages are drafted in [docs/outreach/](outreach/): to the EverParse team, to the modelvet maintainers, and to one downstream project. None has been sent.

## Next steps

1. Send the three messages.
2. Reproduce the published crash files against old llama.cpp builds (Q2).
3. Write the profile as a formal Verus specification and prove the validator accepts exactly those files.
4. Add a C interface to the validator and time a full `llama.cpp` load with and without it.
5. Add modelvet and the JavaScript parser to the comparison.
6. Decide on image and video models.
