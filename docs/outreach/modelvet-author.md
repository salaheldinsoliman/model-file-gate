# Draft message: modelvet maintainers

*Not sent. Suggested channel: an issue on tetsuo-ai/modelvet.*

**Subject: Shared strict GGUF profile and conformance files?**

Hello,

I am working on a strict profile of GGUF: a written list of rules for what a safe file is, with a set of small test files that any checker or parser can run. modelvet is the closest existing work, so I would like to compare notes before going further.

What I have so far:

- A list of 26 rules, each marked as coming from the spec or added by the profile.
- 80 crafted files, each valid or breaking exactly one rule.
- A survey of the headers of 199 popular files on the Hugging Face hub. 187 pass. The other 12 are image and video models with long tensor names or five dimensions, files from a fork with its own tensor type, and one big-endian test file.
- A comparison of llama.cpp, Ollama and gguf-py on the crafted files. They disagree on 22 of the 80.

Three questions:

1. Would you be interested in a shared set of conformance files that modelvet also runs?
2. Where do modelvet's rules differ from the list above? I have not run modelvet on the crafted files yet and would like to add it to the comparison.
3. My longer-term aim is a machine-checked proof for the structural part of such a validator. Is that something you have looked at?

Thank you.
