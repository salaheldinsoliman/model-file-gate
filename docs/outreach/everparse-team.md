# Draft message: EverParse team

*Not sent. Suggested channel: a GitHub discussion or issue on project-everest/everparse.*

**Subject: Can 3D describe a format with count-prefixed lists of variable-size records (GGUF)?**

Hello,

I am evaluating EverParse 3D for a validator of GGUF, the model file format used by llama.cpp and Ollama. The goal is a small verified checker that runs before the existing C++ and Go parsers, which have had a series of integer-overflow bugs in this code.

The header is simple apart from one pattern. I could not find that pattern in the 3D reference, so I would like to check before investing in a workaround.

1. **Lists by element count.** The header gives a 64-bit count `n`, followed by `n` records of variable size. Each record holds a length-prefixed string and a tagged value. The reference says array sizes are always given in bytes. Is there a way to express "exactly `n` records" in 3D?
2. **A running product.** Each tensor record has up to four 64-bit dimensions. The validator must check that their product, times a per-type block size, fits in the file. Can a 3D action or constraint express this with overflow checking?
3. **A value used later.** One metadata key (`general.alignment`) sets the alignment that later offsets must respect. Is the right approach an action that writes to a mutable parameter?
4. **Prior work.** Do you know of any existing 3D or LowParse description of GGUF, safetensors or a similar model format?

If 3D is the wrong layer, I would be glad to hear whether you would use LowParse or Pulse directly.

For scale: in 199 popular files the largest header was 28.2 MB and no file had more than 4,444 tensor records, so a 32-bit buffer length is enough.

Thank you.
