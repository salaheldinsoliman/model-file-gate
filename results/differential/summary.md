# Verified validator against the reference checker

- Crafted files compared: 80
- Real headers compared: 199
- Files that break only a meaning rule, not compared: 7
- Verdicts that differ: 0

## Time to check one real header

Time inside the verified `validate` function, for the accepted real files. Reading the header from disk is not included.

| | Verified validator | Reference checker |
|---|---|---|
| Median | 2.544 ms | 176 ms |
| Slowest | 6.702 ms | 438 ms |

The largest accepted header is 28,152,647 bytes (Jmica/Drama-3-GGUF/drama-3-backbone-8bit-experts-Q2_K.gguf). It took 0.032 ms.
