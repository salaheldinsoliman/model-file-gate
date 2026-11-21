"""Command line: python -m gguf_gate FILE..."""

import argparse
import json
import sys
from dataclasses import asdict

from .checker import check_path


def main():
    ap = argparse.ArgumentParser(prog="gguf_gate", description="Check GGUF files against the strict profile.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true", help="print one JSON object per file")
    args = ap.parse_args()

    failed = False
    for path in args.files:
        report = check_path(path)
        failed |= not report.accepted
        if args.json:
            stats = {k: sorted(v) if isinstance(v, set) else v for k, v in asdict(report.stats).items()}
            print(json.dumps({"file": path, "accepted": report.accepted,
                              "violations": [asdict(v) for v in report.violations], "stats": stats}))
            continue
        print(f"{'ACCEPT' if report.accepted else 'REJECT'}  {path}")
        for v in report.violations:
            print(f"    {v.rule} at byte {v.offset}: {v.message}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
