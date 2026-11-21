"""Cross-parser comparison: run every crafted file through several GGUF parsers.

    tools/harness/build.sh
    python tools/crossparse.py --out results/crossparse

Verdicts: A accept, R reject, CRASH (sanitizer report, signal or panic),
HANG (no answer within the time limit).
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gguf_gate import check  # noqa: E402
from gguf_gate.crafted import all_cases  # noqa: E402

PARSERS = {
    "llama.cpp": [str(ROOT / "build/llama_gguf")],
    "Ollama": [str(ROOT / "build/ollama_gguf")],
    "gguf-py": [str(ROOT / "build/venv-gguf/bin/python"), str(ROOT / "tools/harness/gguf_py.py")],
}
TIMEOUT = 60


def run(cmd, path):
    try:
        p = subprocess.run(cmd + [str(path)], capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "HANG", {}
    try:
        info = json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        info = None
    sanitizer = "Sanitizer" in p.stderr or "runtime error:" in p.stderr
    if sanitizer or info is None or p.returncode != 0 or "panic" in info:
        detail = next((l for l in p.stderr.splitlines() if "ERROR" in l or "runtime error" in l), "")
        return "CRASH", {"returncode": p.returncode, "detail": (detail or (info or {}).get("panic", ""))[:300]}
    return ("A" if info["accepted"] else "R"), info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/crossparse")
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    parsers = {n: c for n, c in PARSERS.items() if Path(c[0]).exists()}
    missing = sorted(set(PARSERS) - set(parsers))

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, data, rule, note in all_cases():
            path = Path(tmp) / f"{name}.gguf"
            path.write_bytes(data)
            row = {"case": name, "note": note, "rule": rule, "profile": "A" if check(data).accepted else "R", "parsers": {}, "info": {}}
            for pname, cmd in parsers.items():
                row["parsers"][pname], row["info"][pname] = run(cmd, path)
            rows.append(row)
            print(name, row["profile"], row["parsers"], flush=True)
    (out / "matrix.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    names = list(parsers)
    md = ["# Cross-parser comparison", "",
          f"{len(rows)} crafted files, each run through the strict profile's reference checker and {len(names)} parsers.",
          "A is accept, R is reject. CRASH is a sanitizer report, a signal or a panic. HANG is no answer in "
          f"{TIMEOUT} seconds.", ""]
    if missing:
        md += [f"Not built, so not compared: {', '.join(missing)}.", ""]

    def table(selected):
        t = ["| File | What it is | Profile | " + " | ".join(names) + " |", "|---|---|---|" + "---|" * len(names)]
        for r in selected:
            t.append(f"| {r['case']} | {r['note']} | {r['profile']} | " + " | ".join(r["parsers"][n] for n in names) + " |")
        return t if selected else ["None."]

    verdicts = lambda r: set(r["parsers"].values())
    crashes = [r for r in rows if verdicts(r) & {"CRASH", "HANG"}]
    looser = [r for r in rows if r["profile"] == "A" and "R" in verdicts(r)]
    split = [r for r in rows if {"A", "R"} <= verdicts(r)]
    extra = [r for r in rows if r["profile"] == "R" and verdicts(r) == {"A"}]
    md += ["## Summary", "",
           f"- Files where a parser crashed or hung: {len(crashes)}",
           f"- Files where the parsers disagree with each other: {len(split)}",
           f"- Files the profile accepts but some parser rejects: {len(looser)}",
           f"- Files the profile rejects but every parser accepts: {len(extra)}", "",
           "## Crashes and hangs", ""] + table(crashes)
    for r in crashes:
        for n, v in r["parsers"].items():
            if v in ("CRASH", "HANG"):
                md.append(f"\n- `{r['case']}` in {n}: {r['info'][n].get('detail', v)}")
    md += ["", "## Parsers disagree with each other", ""] + table(split)
    md += ["", "## Profile accepts, a parser rejects", "",
           "These matter most for a gate: a file it passes should load.", ""] + table(looser)
    md += ["", "## Profile rejects, every parser accepts", "",
           "Rules where the profile is stricter than all current parsers.", ""] + table(extra)
    md += ["", "## Full matrix", ""] + table(rows)
    (out / "matrix.md").write_text("\n".join(md) + "\n")
    print(f"wrote {out}/matrix.md")


if __name__ == "__main__":
    main()
