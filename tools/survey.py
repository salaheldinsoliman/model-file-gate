"""Corpus survey: run the reference checker over the headers of popular GGUF files.

Only headers are downloaded, with HTTP range requests. One file is taken from
each of the most downloaded GGUF repositories on the Hugging Face hub.

    python tools/survey.py --repos 200 --out results/survey
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gguf_gate import NeedMoreData, check  # noqa: E402
from gguf_gate.profile import TENSOR_TYPES, VALUE_TYPE_NAME  # noqa: E402

HUB = "https://huggingface.co"
AGENT = {"User-Agent": "gguf-header-survey/0.1"}
FIRST_CHUNK = 4 << 20
CACHE = Path(__file__).resolve().parent.parent / "corpus"
MAX_HEADER = 256 << 20  # stop fetching here; the profile cap is checked separately


def get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers={**AGENT, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def top_repos(n):
    url = f"{HUB}/api/models?filter=gguf&sort=downloads&direction=-1&limit=100"
    repos = []
    while url and len(repos) < n:
        with get(url) as r:
            repos += [(m["id"], m.get("downloads", 0)) for m in json.load(r)]
            nxt = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link", ""))
            url = nxt.group(1) if nxt else None
    return repos[:n]


def pick_file(repo):
    """The smallest model file in the repo; for split files, the first part."""
    with get(f"{HUB}/api/models/{repo}/tree/main?recursive=true") as r:
        files = [f for f in json.load(r) if f["type"] == "file" and f["path"].lower().endswith(".gguf")]
    files = [f for f in files if not re.search(r"-(?!00001)\d{5}-of-\d{5}\.gguf$", f["path"])]
    main = [f for f in files if "mmproj" not in f["path"].lower()] or files
    if not main:
        return None
    best = min(main, key=lambda f: f["size"])
    return best["path"], best["size"]


def fetch(repo, path, upto):
    """The first upto bytes of a file, kept in corpus/ so that reruns are offline."""
    cached = CACHE / (re.sub(r"[^A-Za-z0-9._-]", "_", f"{repo}__{path}") + ".head")
    if cached.exists() and cached.stat().st_size >= upto:
        with open(cached, "rb") as f:
            return f.read(upto)
    url = f"{HUB}/{repo}/resolve/main/{urllib.parse.quote(path)}"
    with get(url, {"Range": f"bytes=0-{upto - 1}"}, timeout=300) as r:
        data = r.read()
    CACHE.mkdir(exist_ok=True)
    cached.write_bytes(data)
    return data


def survey_one(repo, downloads):
    row = {"repo": repo, "downloads": downloads}
    try:
        picked = pick_file(repo)
        if not picked:
            return {**row, "error": "no gguf file"}
        path, size = picked
        row.update(path=path, size=size)
        want = min(FIRST_CHUNK, size)
        while True:
            buf = fetch(repo, path, want)
            try:
                report = check(buf, size)
                break
            except NeedMoreData as e:
                if want >= min(size, MAX_HEADER):
                    return {**row, "error": f"header larger than {MAX_HEADER} bytes"}
                want = min(size, MAX_HEADER, max(e.needed, want * 2))
        stats = {k: sorted(v) if isinstance(v, set) else v for k, v in asdict(report.stats).items()}
        return {**row, "fetched": len(buf), "accepted": report.accepted, "complete": report.complete,
                "violations": [asdict(v) for v in report.violations[:20]],
                "violation_count": len(report.violations), "rules": report.rules, "stats": stats}
    except urllib.error.HTTPError as e:
        return {**row, "error": f"HTTP {e.code}"}
    except Exception as e:  # keep the survey going; the row records what happened
        return {**row, "error": f"{type(e).__name__}: {e}"}


def summarise(rows):
    ok = [r for r in rows if "error" not in r]
    acc = [r for r in ok if r["accepted"]]
    rej = [r for r in ok if not r["accepted"]]
    full = [r for r in ok if r["complete"]]
    out = ["# Corpus survey", "",
           f"- Repositories asked for: {len(rows)}",
           f"- Headers checked: {len(ok)}",
           f"- Could not be fetched: {len(rows) - len(ok)}",
           f"- Accepted by the strict profile: {len(acc)}",
           f"- Rejected: {len(rej)}", ""]

    out += ["## Rejections by rule", "", "| Rule | Files |", "|---|---|"]
    by_rule = {}
    for r in rej:
        for rule in r["rules"]:
            by_rule.setdefault(rule, []).append(r)
    for rule, rs in sorted(by_rule.items(), key=lambda kv: -len(kv[1])):
        out.append(f"| {rule} | {len(rs)} |")
    if not by_rule:
        out.append("| (none) | 0 |")
    out += ["", "## Rejected files", "", "| Repository | File | Rules | First message |", "|---|---|---|---|"]
    for r in rej:
        out.append(f"| {r['repo']} | {r['path']} | {', '.join(r['rules'])} | {r['violations'][0]['message']} |")

    def mx(key):
        vals = [(r["stats"][key], r["repo"]) for r in full if r["stats"][key] is not None]
        return max(vals) if vals else (None, "")

    out += ["", "## Largest values seen", "", "Only files whose header was walked to the end.", "",
            "| Quantity | Largest | Where |", "|---|---|---|"]
    for key, label in (("header_bytes", "Header bytes"), ("kv_count", "Key-value pairs"),
                       ("tensor_count", "Tensors"), ("max_array_len", "Array length"),
                       ("max_string_bytes", "String value bytes"), ("max_key_bytes", "Key bytes"),
                       ("max_tensor_name_bytes", "Tensor name bytes"), ("max_rank", "Tensor dimensions"),
                       ("alignment", "Alignment"), ("trailing_bytes", "Bytes after the last tensor")):
        value, where = mx(key)
        out.append(f"| {label} | {value:,} | {where} |" if value is not None else f"| {label} | n/a | |")

    def count(pred):
        return sum(1 for r in full if pred(r["stats"]))

    def used(key, names):
        seen = sorted({t for r in full for t in r["stats"][key]})
        return ", ".join(names(t) for t in seen)

    out += ["", "## Other observations", "",
            f"- Files with a non-default alignment: {count(lambda s: s['alignment'] != 32)}",
            f"- Files with keys outside the spec's naming style: {count(lambda s: s['keys_not_spec_style'])}",
            f"- Files with string values that are not UTF-8: {count(lambda s: s['strings_not_utf8'])}",
            f"- Files with bytes after the last tensor: {count(lambda s: s['trailing_bytes'])}",
            f"- Value types used: {used('value_types', lambda t: VALUE_TYPE_NAME.get(t, str(t)))}",
            f"- Array element types used: {used('array_types', lambda t: VALUE_TYPE_NAME.get(t, str(t)))}",
            f"- Tensor types used: {used('tensor_types', lambda t: TENSOR_TYPES[t][0] if t in TENSOR_TYPES else str(t))}",
            f"- Versions seen (all fetched files): {sorted({r['stats']['version'] for r in ok if r['stats']['version'] is not None})}",
            f"- Architectures seen: {len({r['stats']['architecture'] for r in full})}"]

    errs = [r for r in rows if "error" in r]
    if errs:
        out += ["", "## Not fetched", "", "| Repository | Reason |", "|---|---|"]
        out += [f"| {r['repo']} | {r['error']} |" for r in errs]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", type=int, default=200)
    ap.add_argument("--out", default="results/survey")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--same-repos", action="store_true", help="reuse the repository list of the last run")
    ap.add_argument("--resummarise", action="store_true", help="rebuild summary.md from files.jsonl")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.resummarise:
        rows = [json.loads(l) for l in (out / "files.jsonl").read_text().splitlines()]
    else:
        listing = out / "repos.json"  # kept so that a rerun checks the same repositories
        if args.same_repos and listing.exists():
            repos = [tuple(r) for r in json.loads(listing.read_text())]
        else:
            repos = top_repos(args.repos)
            listing.write_text(json.dumps(repos))
        with ThreadPoolExecutor(args.jobs) as pool:
            rows = []
            for row in pool.map(lambda r: survey_one(*r), repos):
                rows.append(row)
                state = row.get("error") or ("accept" if row["accepted"] else "REJECT " + ",".join(row["rules"]))
                print(f"{len(rows):4d}/{len(repos)}  {row['repo']}: {state}", flush=True)
        (out / "files.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (out / "summary.md").write_text(summarise(rows))
    print(f"wrote {out}/summary.md")


if __name__ == "__main__":
    main()
