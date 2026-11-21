# Draft message: one downstream project

*Not sent. Send to one of: the Ollama maintainers, or the Hugging Face hub team. The second paragraph has a variant for each.*

**Subject: Would you run a strict GGUF header check before loading or serving a file?**

Hello,

I am building a small open-source checker that reads only the header of a GGUF file and rejects files whose counts, lengths, shapes and offsets are inconsistent or out of range. It runs before the parser. The aim is to add a machine-checked proof that the checker itself cannot overflow or read out of bounds.

*For Ollama:* the natural place for it is at `ollama pull` and `ollama create`, before the file reaches either your Go parser or llama.cpp.

*For the hub:* the natural place for it is at upload time, next to the existing pickle scan, so that a malformed GGUF file is flagged before anyone downloads it.

Early numbers from a prototype:

- 187 of 199 popular GGUF files pass the strict rules. The 12 that fail are image and video models, files from a fork, and one big-endian test file.
- On 80 crafted edge-case files, llama.cpp, Ollama and gguf-py disagree with each other on 22.
- The check reads the header only. The largest header seen was 28.2 MB.

I am applying for public funding for six months of work on this. One question matters most for the application:

**If this existed as a dependency-free library with a C interface, would you consider calling it, and what would it need for that?**

A short reply, including a no, would help a great deal.

Thank you.
