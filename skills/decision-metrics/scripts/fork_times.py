#!/usr/bin/env python3
"""Check if the copied entries of a forked session keep their old time.

Usage: python3 -I fork_times.py <sessions-dir>

The extract removes copied user messages by the key (entry ID, time). This
removal works for forked sessions only if the copied entries keep their
old time. This script checks that.

The script keeps only the type, id, timestamp, and parentSession fields of
each entry, and it prints counts only. It never prints message content.
It finds the parent file of each forked top-level session by the path or by
the session ID in the header. Then it compares the times of the entries
that have the same entry ID in the two files.
"""
import collections, json, os, sys

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import norm_ts  # noqa: E402

COUNTS = ["forked sessions", "parent found by path", "parent found by session id",
          "parent not found", "forks with shared entry ids", "shared entries",
          "shared entries, same time", "shared entries, other time",
          "shared entries, time missing", "shared entries, time before fork start"]


def load(path):
    """Return (header fields, {entry ID: time}) of a session file."""
    header, entry_times = None, {}
    with open(path, errors="replace") as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except Exception:
                continue
            if not isinstance(e, dict):
                continue
            if e.get("type") == "session" and header is None:
                header = {"id": e.get("id"), "timestamp": e.get("timestamp"),
                          "parentSession": e.get("parentSession")}
            elif e.get("id"):
                entry_times[e.get("id")] = e.get("timestamp")
    return header, entry_times


def main():
    src = sys.argv[1]
    files = []
    for folder in sorted(os.listdir(src)):
        fp = os.path.join(src, folder)
        if os.path.isdir(fp):
            files.extend(os.path.join(fp, n) for n in sorted(os.listdir(fp)) if n.endswith(".jsonl"))
    sessions = {p: load(p) for p in files}
    path_of_sid = {h["id"]: p for p, (h, _) in sessions.items() if h and h.get("id")}
    c = collections.Counter({k: 0 for k in COUNTS})
    for header, entry_times in sessions.values():
        if not header or not header.get("parentSession"):
            continue
        c["forked sessions"] += 1
        ref = header["parentSession"]
        if isinstance(ref, str) and os.path.isfile(ref):
            parent = ref
            c["parent found by path"] += 1
        elif ref in path_of_sid:
            parent = path_of_sid[ref]
            c["parent found by session id"] += 1
        else:
            c["parent not found"] += 1
            continue
        parent_times = (sessions.get(parent) or load(parent))[1]
        shared = set(entry_times) & set(parent_times)
        c["forks with shared entry ids"] += 1 if shared else 0
        c["shared entries"] += len(shared)
        start = norm_ts(header.get("timestamp"))
        for i in shared:
            if not entry_times[i] or not parent_times[i]:
                c["shared entries, time missing"] += 1
                continue
            same = norm_ts(entry_times[i]) == norm_ts(parent_times[i])
            c["shared entries, same time" if same else "shared entries, other time"] += 1
            c["shared entries, time before fork start"] += norm_ts(entry_times[i]) < start
    for k in COUNTS:
        print(f"{k}\t{c[k]}")


if __name__ == "__main__":
    main()
