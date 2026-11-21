#!/bin/sh
# Builds the parser harnesses into build/. Expects llama.cpp and ollama to be
# cloned into third_party/ (see docs/cross-parser.md).
set -eu
cd "$(dirname "$0")/../.."
L=third_party/llama.cpp
mkdir -p build

# llama.cpp: its GGUF parser with AddressSanitizer and UBSan.
cmake -S $L -B $L/build-asan -DCMAKE_BUILD_TYPE=Debug -DLLAMA_SANITIZE_ADDRESS=ON \
  -DLLAMA_SANITIZE_UNDEFINED=ON -DBUILD_SHARED_LIBS=OFF -DLLAMA_CURL=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DGGML_METAL=OFF -DGGML_ACCELERATE=OFF -DGGML_OPENMP=OFF >/dev/null
cmake --build $L/build-asan --target ggml-base -j 8 >/dev/null
clang++ -std=c++17 -g -fsanitize=address,undefined -I $L/ggml/include \
  tools/harness/llama_gguf.cpp $L/build-asan/ggml/src/libggml-base.a -o build/llama_gguf

# Ollama: built inside its own module, in a Go container, for this machine.
mkdir -p third_party/ollama/zz_gguf_gate
cp tools/harness/ollama_gguf/main.go third_party/ollama/zz_gguf_gate/
docker run --rm -v "$PWD/third_party/ollama:/src" -v "$PWD/build:/out" -w /src \
  -e CGO_ENABLED=0 -e GOOS="$(uname -s | tr A-Z a-z)" -e GOARCH="$(uname -m | sed 's/x86_64/amd64/;s/aarch64/arm64/')" \
  golang:1.26 go build -o /out/ollama_gguf ./zz_gguf_gate

# gguf-py: the reference Python reader, in its own environment.
uv venv -q --python 3.12 build/venv-gguf
uv pip install -q --python build/venv-gguf/bin/python gguf
