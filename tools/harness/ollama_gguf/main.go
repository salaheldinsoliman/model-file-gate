// Loads one GGUF file with Ollama's own parser (fs/gguf), the way Ollama does
// when it loads a model, and prints the verdict as one JSON line.
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"github.com/ollama/ollama/fs/gguf"
)

func main() {
	out := map[string]any{"accepted": false}
	defer func() {
		if r := recover(); r != nil {
			out["panic"] = fmt.Sprint(r)
		}
		b, _ := json.Marshal(out)
		fmt.Println(string(b))
	}()
	if _, err := gguf.ReadModel(os.Args[1], -1); err != nil {
		out["error"] = err.Error()
		return
	}
	out["accepted"] = true
}
