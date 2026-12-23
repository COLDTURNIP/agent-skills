#!/usr/bin/env python3
"""Check a label file against its batch (label guide v1, 6 fields).

Usage: python3 -I check_labels.py <batch.jsonl> <labels.tsv>
The script checks the 6 fields of each line against the lists and the rules
of label guide v1 (guide-full.md), and it prints the problems or OK. The
rules depend on the item kind (R, G, or S). The exit status is 1 when the
script finds a problem. Change the lists and the rules only together with a
new version of the guide.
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
NOTE_WORDS = 15
# Outcomes of an S item with outcome_by_script "needs-classification".
CLASSIFIED = {"agree", "partial", "override", "no-decision"}


def kind_problems(kind, item, lab, lab2, out):
    """Return the problems of one line for the rules of its item kind."""
    probs = []
    if lab2 == "agent-sender":
        probs.append("agent-sender as label2: use it only as the label of an R item")
    if kind == "R":
        da = "decision-answer" in (lab, lab2)
        if lab == "agent-sender":
            if out != "-":
                probs.append("agent-sender with an outcome")
            # The guide gives no label2 rule for agent-sender, and the
            # aggregate skips agent-sender records: no decision-answer check.
        elif da and out == "-":
            probs.append("decision-answer without an outcome")
        elif not da and out != "-":
            probs.append("outcome without decision-answer")
    else:
        if lab != "decision-answer":
            probs.append(f"label {lab} of an item of kind {kind}: want decision-answer")
        if kind == "G" and out == "-":
            probs.append("G item without an outcome")
        if kind == "S":
            script = item.get("outcome_by_script")
            if script == "needs-classification":
                if out not in CLASSIFIED:
                    probs.append(f"outcome {out} for a custom answer, want one of "
                                 + ", ".join(sorted(CLASSIFIED)))
            elif out != script:
                probs.append(f"outcome {out}, want outcome_by_script {script}")
    return probs


items = [json.loads(l) for l in open(sys.argv[1])]
want = {}  # line ID -> (kind, item)
for x in items:
    if x["kind"] == "G":
        for q in x["questions"]:
            want[f"{x['id']}#Q{q['q']}"] = ("G", x)
    else:
        want[x["id"]] = (x["kind"], x)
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
    if out == "-" and cls != "-":
        probs.append(f"line {n}: class without outcome")
    if len(note.split()) > NOTE_WORDS:
        probs.append(f"line {n}: note has more than {NOTE_WORDS} words")
    if i in want:
        probs += [f"line {n}: {p}" for p in kind_problems(*want[i], lab, lab2, out)]
for i in sorted(set(want) - set(got)):
    probs.append(f"missing id {i}")
for i in sorted(set(got) - set(want)):
    probs.append(f"unknown id {i}")
print("\n".join(probs[:60]) if probs else "OK")
print(f"items {len(items)}, wanted lines {len(want)}, lines {len(got)}")
sys.exit(1 if probs else 0)
