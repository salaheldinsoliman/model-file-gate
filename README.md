# model-file-gate

Proof of concept for a gate that checks a GGUF model file before any loader touches it.

This repository is the evidence-gathering stage. It holds a strict profile of the GGUF format, a slow reference checker for that profile, and two experiments that test the profile against real files and real parsers. It also holds a first proved validator: the structural rules in Rust, checked by the Verus verifier.

- Project description: [docs/model-file-gate.md](docs/model-file-gate.md)
- Scope and plan: [docs/scope-and-poc-plan.md](docs/scope-and-poc-plan.md)
- Where the proof of concept stands: [docs/poc-status.md](docs/poc-status.md)

## What is here

| Path | What it is |
|---|---|
| `gguf_gate/profile.py` | The strict profile: limits, type tables and the list of rules |
| `gguf_gate/checker.py` | Reference checker. Plain Python, reads only the header |
| `gguf_gate/crafted.py` | 80 small hand-made files: valid ones, and ones that break one rule each |
| `verified/gguf_validator.rs` | The structural rules in Rust, with machine-checked proofs |
| `tools/differential.py` | Compares the verified validator with the reference checker |
| `tools/survey.py` | Runs the checker over the headers of popular files on the Hugging Face hub |
| `tools/crossparse.py` | Runs the crafted files through llama.cpp, Ollama and gguf-py |
| `results/` | Output of the experiments |

## Use

Check a file. No dependencies beyond Python 3.10:

```sh
python -m gguf_gate model.gguf
```

Run the tests:

```sh
uv run --no-project --with pytest python -m pytest
```

Rerun the survey. It downloads about 2 GB of headers on the first run and keeps them in `corpus/`:

```sh
python tools/survey.py --repos 200
```

Rerun the cross-parser comparison. It needs cmake, clang, Docker and uv:

```sh
git clone --depth 1 https://github.com/ggml-org/llama.cpp third_party/llama.cpp
git clone --depth 1 https://github.com/ollama/ollama third_party/ollama
tools/harness/build.sh
python tools/crossparse.py
```

Check the proofs and build the verified validator. It needs a [Verus release](https://github.com/verus-lang/verus/releases) and the Rust toolchain that release names:

```sh
verus verified/gguf_validator.rs
(cd build && verus ../verified/gguf_validator.rs --compile -C opt-level=3)
build/gguf_validator model.gguf
python tools/differential.py
```
