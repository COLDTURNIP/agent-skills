#!/usr/bin/env python3
"""Apply extract.redact() in place to every string of JSONL files.

Usage: python3 -I redact_files.py <file.jsonl> [...]
Used after a change of the redaction patterns, so that the batch files
keep their item lists. Prints the number of changed strings for each file.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import redact  # noqa: E402


def walk(o, n):
    if isinstance(o, str):
        r = redact(o)
        if r != o:
            n[0] += 1
        return r
    if isinstance(o, dict):
        return {k: walk(v, n) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, n) for v in o]
    return o


for p in sys.argv[1:]:
    n = [0]
    rows = [walk(json.loads(l), n) for l in open(p)]
    with open(p, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
    print(p, n[0])
