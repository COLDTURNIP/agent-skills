#!/usr/bin/env python3
"""Make classification batches from the extract. The script uses no model.

Usage: python3 -I make_batches.py <data-dir> <char-budget-R-G> <char-budget-S>

The script writes <data-dir>/batches/<kind><NNN>.jsonl (ASCII JSON). Kinds:
  R  user records (follow-up label; outcome and class for decision answers)
  G  grilling replies (one item for each reply, with its questions)
  S  structured questions (class; outcome only for custom answers)
The script also writes <data-dir>/dedup.tsv: the records (also grilling
replies) that it excludes as repeated long texts. It makes no pilot batch.
It stops when the batches folder has files already: use a new run folder
for a new extract.
"""
import collections, json, os, sys

d, nr, ns = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R = [json.loads(l) for l in open(os.path.join(d, "records.jsonl"))]
S = [json.loads(l) for l in open(os.path.join(d, "pairs_struct.jsonl"))]
G = [json.loads(l) for l in open(os.path.join(d, "grill_rounds.jsonl"))]
bd = os.path.join(d, "batches")
if os.path.isdir(bd) and os.listdir(bd):
    sys.exit(f"{bd} has batches already: use a new run folder")

seen, dup = {}, []
keep = []
for r in R:
    k = (r["text"], r["prev"])
    if r["text_len"] >= 200 and k in seen:
        dup.append((r["rid"], seen[k]))
        continue
    seen.setdefault(k, r["rid"])
    keep.append(r)
with open(os.path.join(d, "dedup.tsv"), "w") as f:
    for a, b in dup:
        f.write(f"{a}\t{b}\n")

grill_rids = collections.OrderedDict()
dup_rids = {a for a, _ in dup}
for g in G:
    if g["rid"] not in dup_rids:
        grill_rids.setdefault(g["rid"], []).append(g)

items_r = []
for r in keep:
    if r["rid"] in grill_rids:
        continue
    items_r.append({"id": r["rid"], "kind": "R", "harness": r["harness"],
                    "after_ask": r["after_ask"], "prev_has_rec": r["prev_has_rec"],
                    "steering": r["steering"], "skill": r["skill"],
                    "n_tools": r["n_tools"], "agent": r["prev"], "user": r["text"]})
items_g = []
for rid, qs in grill_rids.items():
    items_g.append({"id": rid, "kind": "G",
                    "questions": [{"q": g["q"], "question": g["question"], "rec": g["rec"]} for g in qs],
                    "user": qs[0]["reply"]})
items_s = []
for s in S:
    if s["outcome"] in ("tool-error",):
        continue
    items_s.append({"id": s["pid"], "kind": "S", "header": s["header"], "question": s["question"],
                    "options": s["options"], "recommended": s["recommended"],
                    "selected": s["selected"], "custom": s["custom"],
                    "outcome_by_script": s["outcome"]})

os.makedirs(bd, exist_ok=True)


def size(x):
    return len(json.dumps(x, ensure_ascii=False))


def dump(name, items):
    with open(os.path.join(bd, name + ".jsonl"), "w") as f:
        for x in items:
            f.write(json.dumps(x, ensure_ascii=True) + "\n")


def split_budget(prefix, items, budget, maxn):
    out, cur, cs = [], [], 0
    for x in items:
        if cur and (cs + size(x) > budget or len(cur) >= maxn):
            out.append(cur)
            cur, cs = [], 0
        cur.append(x)
        cs += size(x)
    if cur:
        out.append(cur)
    for i, b in enumerate(out, 1):
        dump("%s%03d" % (prefix, i), b)


split_budget("R", items_r, nr, 150)
split_budget("S", items_s, ns, 250)
split_budget("G", items_g, nr, 60)
print("records kept", len(keep), "dups", len(dup), "R items", len(items_r),
      "G items", len(items_g), "S items", len(items_s))
for n in sorted(os.listdir(bd)):
    print(n, sum(1 for _ in open(os.path.join(bd, n))),
          sum(size(json.loads(l)) for l in open(os.path.join(bd, n))))
