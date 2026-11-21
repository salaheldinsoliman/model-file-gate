"""Loads one GGUF file with gguf-py's GGUFReader and prints the verdict as JSON."""
import json
import sys

from gguf import GGUFReader

try:
    r = GGUFReader(sys.argv[1])
    print(json.dumps({"accepted": True, "kv_count": len(r.fields), "tensor_count": len(r.tensors),
                      "alignment": int(r.alignment), "data_start": int(r.data_offset)}))
except Exception as e:
    print(json.dumps({"accepted": False, "error": f"{type(e).__name__}: {e}"[:200]}))
