// Loads one GGUF file with llama.cpp's own parser (ggml/src/gguf.cpp), the way
// llama.cpp's model loader does, and prints what it understood as one JSON line.
// Build with sanitizers so that a memory error ends the process loudly.

#include <cinttypes>
#include <cstdio>

#include "ggml.h"
#include "gguf.h"

int main(int argc, char ** argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s FILE\n", argv[0]);
        return 2;
    }
    struct ggml_context * meta = nullptr;
    struct gguf_init_params params = { /*no_alloc=*/ true, /*ctx=*/ &meta };
    struct gguf_context * ctx = gguf_init_from_file(argv[1], params);
    if (!ctx) {
        printf("{\"accepted\": false}\n");
        return 0;
    }
    printf("{\"accepted\": true, \"version\": %u, \"kv_count\": %" PRId64 ", \"tensor_count\": %" PRId64
           ", \"alignment\": %zu, \"data_start\": %zu, \"tensors\": [",
           gguf_get_version(ctx), gguf_get_n_kv(ctx), gguf_get_n_tensors(ctx),
           gguf_get_alignment(ctx), gguf_get_data_offset(ctx));
    for (int64_t i = 0; i < gguf_get_n_tensors(ctx); i++) {
        printf("%s[%zu, %zu]", i ? ", " : "", gguf_get_tensor_offset(ctx, i), gguf_get_tensor_size(ctx, i));
    }
    printf("]}\n");
    gguf_free(ctx);
    if (meta) ggml_free(meta);
    return 0;
}
