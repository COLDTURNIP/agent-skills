#!/usr/bin/env python3
"""Check a label file against its batch (label guide v1, 6 fields).

Usage: python3 -I check_labels.py <batch.jsonl> <labels.tsv>
The script checks the 6 fields of each line against the lists of label
guide v1 (guide-full.md), and it prints the problems or OK. The exit
status is 1 when the script finds a problem. Change the lists only
together with a new version of the guide.
"""
import json, sys

LABELS = {"explain-background", "verify-existence", "request-experiment",
          "simplify-or-cut-scope", "correct-a-fact", "process-correction",
          "decision-answer", "ask-recommendation", "propose-alternative",
          "raise-risk", "revise-work", "provide-data", "new-task",
          "session-control", "agent-sender"}
OUTCOMES = {"agree", "partial", "override", "no-decision", "no-recommendation", "-"}
CLASSES = {"scope", "design-approach", "naming", "work-plan", "verification",
           "environment", "vcs-and-publish", "review-response", "test-policy",
           "process-policy", "doc-content", "other", "-"}

items = [json.loads(l) for l in open(sys.argv[1])]
want = set()
for x in items:
    if x["kind"] == "G":
        for q in x["questions"]:
            want.add(f"{x['id']}#Q{q['q']}")
    else:
        want.add(x["id"])
got, probs = {}, []
for n, line in enumerate(open(sys.argv[2], encoding="ascii", errors="strict"), 1):
    line = line.rstrip("\n")
    if not line.strip() or line.startswith("#"):
        continue
    f = line.split("\t")
    if len(f) != 6:
        probs.append(f"line {n}: {len(f)} fields, want 6")
        continue
    i, lab, lab2, out, cls, note = f
    if i in got:
        probs.append(f"line {n}: duplicate id {i}")
    got[i] = f
    for l in (lab, lab2):
        if l != "-" and l not in LABELS and not l.startswith("other:"):
            probs.append(f"line {n}: unknown label {l}")
    if lab == "-":
        probs.append(f"line {n}: label is empty")
    if out not in OUTCOMES:
        probs.append(f"line {n}: unknown outcome {out}")
    if cls not in CLASSES:
        probs.append(f"line {n}: unknown class {cls}")
    if out != "-" and cls == "-":
        probs.append(f"line {n}: outcome without class")
    if len(note.split()) > 20:
        probs.append(f"line {n}: note too long")
for i in sorted(want - set(got)):
    probs.append(f"missing id {i}")
for i in sorted(set(got) - want):
    probs.append(f"unknown id {i}")
print("\n".join(probs[:60]) if probs else "OK")
print(f"items {len(items)}, wanted lines {len(want)}, lines {len(got)}")
sys.exit(1 if probs else 0)
