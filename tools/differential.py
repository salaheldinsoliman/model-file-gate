"""Compare the verified Rust validator with the reference checker.

The verified validator covers the structural rules only. So it must accept
every file the reference accepts, and reject every file that breaks a
structural rule. A file that breaks only a meaning rule (duplicate keys,
duplicate tensor names, tokenizer lengths) may go either way.

    python tools/differential.py --out results/differential
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gguf_gate import check  # noqa: E402
from gguf_gate.crafted import all_cases  # noqa: E402

BINARY = ROOT / "build/gguf_validator"
MEANING_ONLY = {"key-unique", "tensor-name-unique", "tokenizer"}


def expected(report):
    """A, R, or * when only meaning rules are broken."""
    if report.accepted:
        return "A"
    return "*" if set(report.rules) <= MEANING_ONLY else "R"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/differential")
    ap.add_argument("--survey", default="results/survey/files.jsonl")
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)

    items = []  # (label, path, file size, reference report, reference seconds)
    tmp = tempfile.TemporaryDirectory()
    for name, data, rule, note in all_cases():
        path = Path(tmp.name) / f"{name}.gguf"
        path.write_bytes(data)
        items.append((name, path, len(data), check(data), None))
    for line in (ROOT / args.survey).read_text().splitlines():
        row = json.loads(line)
        if "error" in row:
            continue
        cached = ROOT / "corpus" / (re.sub(r"[^A-Za-z0-9._-]", "_", f"{row['repo']}__{row['path']}") + ".head")
        if not cached.exists():
            continue
        buf = cached.read_bytes()
        t = time.perf_counter()
        report = check(buf, row["size"])
        items.append((f"{row['repo']}/{row['path']}", cached, row["size"], report, time.perf_counter() - t))

    listing = "".join(f"{size}\t{path}\n" for _, path, size, _, _ in items)
    lines = subprocess.run([str(BINARY)], input=listing, capture_output=True, text=True, check=True).stdout.splitlines()
    assert len(lines) == len(items)

    rows, mismatches = [], []
    for (label, path, size, report, ref_s), line in zip(items, lines):
        verdict, ns, _ = line.split("\t", 2)
        row = {"file": label, "real": ref_s is not None, "reference": expected(report), "reference_rules": report.rules,
               "verified": verdict, "verified_ns": int(ns), "reference_ns": None if ref_s is None else int(ref_s * 1e9),
               "header_bytes": report.stats.header_bytes}
        rows.append(row)
        if row["reference"] != "*" and verdict[0] != row["reference"]:
            mismatches.append(row)
    (out / "files.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    real = [r for r in rows if r["real"]]
    accepted = sorted((r for r in real if r["verified"] == "A"), key=lambda r: r["verified_ns"])
    md = ["# Verified validator against the reference checker", "",
          f"- Crafted files compared: {len(rows) - len(real)}",
          f"- Real headers compared: {len(real)}",
          f"- Files that break only a meaning rule, not compared: {sum(r['reference'] == '*' for r in rows)}",
          f"- Verdicts that differ: {len(mismatches)}", ""]
    if mismatches:
        md += ["| File | Reference | Verified |", "|---|---|---|"]
        md += [f"| {r['file']} | {r['reference']} {r['reference_rules']} | {r['verified']} |" for r in mismatches]
        md.append("")
    if accepted:
        pick = lambda q: accepted[min(len(accepted) - 1, int(q * len(accepted)))]
        biggest = max(accepted, key=lambda r: r["header_bytes"])
        md += ["## Time to check one real header", "",
               "Time inside the verified `validate` function, for the accepted real files. Reading the header from disk is not included.", "",
               "| | Verified validator | Reference checker |", "|---|---|---|"]
        for label, r in (("Median", pick(0.5)), ("Slowest", accepted[-1])):
            md.append(f"| {label} | {r['verified_ns'] / 1e6:.3f} ms | {r['reference_ns'] / 1e6:.0f} ms |")
        md += ["", f"The largest accepted header is {biggest['header_bytes']:,} bytes ({biggest['file']}). "
               f"It took {biggest['verified_ns'] / 1e6:.3f} ms."]
    (out / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
