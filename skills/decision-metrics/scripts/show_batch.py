#!/usr/bin/env python3
"""Print a batch file as readable text (decodes the ASCII JSON escapes).

Usage: python3 -I show_batch.py <batch.jsonl> [first-index] [count]
"""
import json, sys

path = sys.argv[1]
first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
count = int(sys.argv[3]) if len(sys.argv) > 3 else 10**9
items = [json.loads(l) for l in open(path)]
for x in items[first:first + count]:
    print("=" * 70)
    if x["kind"] == "R":
        print(f"ID {x['id']}  kind=R  harness={x['harness']}  after_ask={x['after_ask']}  "
              f"prev_has_rec={x['prev_has_rec']}  steering={x['steering']}  skill={x['skill']}  "
              f"tool_calls_before={x['n_tools']}")
        print("--- AGENT (last assistant text before the user message) ---")
        print(x["agent"] or "(none)")
        print("--- USER ---")
        print(x["user"] or "(empty; skill invocation only)")
    elif x["kind"] == "G":
        print(f"ID {x['id']}  kind=G  (grilling round: one outcome for each question)")
        for q in x["questions"]:
            print(f"--- Q{q['q']} ---")
            print(q["question"])
            print(f"RECOMMENDATION Q{q['q']}: {q['rec']}")
        print("--- USER REPLY ---")
        print(x["user"])
    else:
        print(f"ID {x['id']}  kind=S  outcome_by_script={x['outcome_by_script']}")
        print(f"HEADER: {x['header']}")
        print(f"QUESTION: {x['question']}")
        print("OPTIONS: " + " | ".join(x["options"]))
        print(f"RECOMMENDED: {x['recommended']}  SELECTED: {x['selected']}")
        if x.get("custom"):
            print(f"CUSTOM ANSWER: {x['custom']}")
print("=" * 70)
print(f"items shown: {len(items[first:first + count])} of {len(items)}")
