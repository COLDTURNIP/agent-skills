#!/usr/bin/env python3
"""Token check: find text that looks like a secret in the corpus data.

Usage: python3 -I token_check.py <dir> [<dir> ...]
Decodes each JSON line and checks every string value; other files are
checked line by line. Prints the count for each pattern and the file and
line of each hit (never the hit text). Exit code 1 if a hit is found.
"""
import json, os, re, sys

PATTERNS = {
    "github-token": r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}",
    "openai-anthropic-key": r"sk-(?:ant-)?[A-Za-z0-9_\-]{20,}",
    "aws-key": r"AKIA[0-9A-Z]{16}|(?i:aws_secret_access_key)\s*[:=]",
    "slack-token": r"xox[abprs]-[A-Za-z0-9\-]{10,}",
    "private-key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "jwt": r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}",
    "google-key": r"AIza[0-9A-Za-z_\-]{30,}",
    "gitlab-token": r"glpat-[A-Za-z0-9_\-]{20,}",
    "tailscale-key": r"tskey-[A-Za-z0-9\-]{20,}",
    "assignment": r"(?i:password|passwd|secret|token|api[_-]?key|access[_-]?key)['\"]?\s*[:=]\s*['\"]?[^\s'\"\[]{8,}",
    "password": r"(?i:password|passwd|passphrase|pwd|\u5bc6\u78bc)['\"]?\s*(?:[:=\uff1a]|\u662f|\u70ba)\s*['\"]?[^\s'\",;\[]{6,}",
    "auth-header": r"(?i:authorization:\s*(?:bearer|basic))\s+[A-Za-z0-9._\-+/=]{8,}",
    "long-base64": r"\b(?=[A-Za-z0-9+/]{40})(?=[A-Za-z0-9+/]*[0-9])(?=[A-Za-z0-9+/]*[A-Z])(?=[A-Za-z0-9+/]*[a-z])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9+/=])",
    "long-hex": r"\b[0-9a-f]{48,}\b",
    "url-credentials": r"[a-z]+://[^/\s:@]+:[^/\s@]+@",
}
RES = {k: re.compile(v) for k, v in PATTERNS.items()}


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


hits = {k: 0 for k in PATTERNS}
where = []
for root in sys.argv[1:]:
    for dp, _, fs in os.walk(root):
        for fn in sorted(fs):
            p = os.path.join(dp, fn)
            for i, line in enumerate(open(p, errors="replace"), 1):
                texts = [line]
                if fn.endswith(".jsonl") or fn.endswith(".json"):
                    try:
                        texts = list(strings(json.loads(line)))
                    except Exception:
                        pass
                for t in texts:
                    for k, r in RES.items():
                        n = len(r.findall(t))
                        if n:
                            hits[k] += n
                            where.append((p, i, k))
for k, v in hits.items():
    print(f"{k}\t{v}")
for p, i, k in where[:50]:
    print(f"HIT {k} {p}:{i}")
print("TOTAL", sum(hits.values()))
sys.exit(1 if sum(hits.values()) else 0)
