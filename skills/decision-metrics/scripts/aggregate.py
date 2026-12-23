#!/usr/bin/env python3
"""Aggregate the labels of one re-run of the session corpus. The script uses no model.

Usage: python3 -I aggregate.py <run-dir> [--runs <runs.md>]

<run-dir> has data/ (the extract output) and labels/ (the label files).
The script writes <run-dir>/aggregate.txt (tables) and
<run-dir>/data/samples.tsv (candidate notes for each label, for the parent
to paraphrase). With --runs, the script writes the line of this run to
<runs.md>. It replaces the line of the same period, or it adds the line.

The last part of aggregate.txt compares the run with baseline.json (the
counts of the baseline run, next to this script). The comparison is side
by side, with no verdict. The script gives the comparison only when three
versions are the same. These are the version of guide-full.md, the label
guide version of the baseline, and the version that the extract recorded
("label_guide" in data/meta.json). Thus a new aggregation of an old run
does not compare labels of another guide version.

The script reads only the label files of the batches in data/batches/.
It stops when a label row does not have 6 fields, when an ID occurs in two
label files, or when an item has no label. Run check_labels.py on each
batch first.

A packet window is a part of one session. It starts at the first agent
message with a packet marker. It ends at the decision answer for that
marker.

A follow-up is a human message in the window with a follow-up label. The
main label or the second label can be the follow-up label. The second
label of the decision answer also counts. The answer of one marker can
have more than one dialog call, for example one call for each "#Qn"
question. Then each call with a follow-up label is one follow-up message.
One marker ID (without "#Qn") is one unit. The script counts the packets
with no decision answer in the period separately.

The decision answer of a packet has one of these sources:
  a-structured  the answer to the structured questions with the marker
                (later calls with new "#Qn" questions of the same marker
                are parts of the same answer)
  b-grilling    a grilling reply to questions with the marker
  c-free-text   a free-text decision answer after an agent message with
                the marker (when there are more markers, the newest one)

The follow-up % uses the rule of the first corpus run: a grilling reply
counts as a decision answer with no second label. Thus the value stays
comparable with the baseline.
"""
import argparse, collections, json, math, os, random, sys

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract import guide_version, norm_ts  # noqa: E402

FOLLOW = ["explain-background", "verify-existence", "request-experiment", "simplify-or-cut-scope",
          "correct-a-fact", "process-correction", "ask-recommendation", "propose-alternative",
          "raise-risk", "revise-work"]
FOLLOW_SET = set(FOLLOW)
COUNTED = ("agree", "partial", "override")
OUT = list(COUNTED) + ["no-decision", "no-recommendation"]
DECIDED = set(COUNTED) | {"no-recommendation"}
SUFFICIENT = 30
BASELINE = os.path.join(HERE, "baseline.json")
Pair = collections.namedtuple("Pair", "source cls outcome harness project marked")


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0, 0)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / den, (c + h) / den)


def norm(label):
    return "other" if label.startswith("other:") else label


def base_id(marker):
    return marker.split("#Q")[0]


def bases(markers):
    """Return the marker IDs without "#Qn", first occurrence first."""
    return list(dict.fromkeys(base_id(m) for m in markers or []))


class Run:
    """The extract data and the labels of one run."""

    def __init__(self, run):
        d = os.path.join(run, "data")
        self.meta = json.load(open(os.path.join(d, "meta.json")))
        self.recs = {r["rid"]: r for r in read_jsonl(os.path.join(d, "records.jsonl"))}
        self.struct = {s["pid"]: s for s in read_jsonl(os.path.join(d, "pairs_struct.jsonl"))}
        self.grill = {f"{g['rid']}#Q{g['q']}": g for g in read_jsonl(os.path.join(d, "grill_rounds.jsonl"))}
        self.openings = read_jsonl(os.path.join(d, "openings.jsonl"))
        dedup = os.path.join(d, "dedup.tsv")
        dedup = {l.split("\t")[0] for l in open(dedup)} if os.path.exists(dedup) else set()
        self.recs = {k: v for k, v in self.recs.items() if k not in dedup}
        self.grill = {k: v for k, v in self.grill.items() if v["rid"] not in dedup}
        self.lab_r, self.lab_g, self.lab_s = {}, {}, {}
        bd = os.path.join(d, "batches")
        names = sorted(n[:-len(".jsonl")] for n in os.listdir(bd) if n.endswith(".jsonl"))
        for name in names:
            p = os.path.join(run, "labels", name + ".tsv")
            if not os.path.exists(p):
                sys.exit(f"no label file for batch {name}: {p}")
            for n, line in enumerate(open(p), 1):
                line = line.rstrip("\n")
                if not line or line.startswith("#"):
                    continue
                f = line.split("\t")
                if len(f) != 6:
                    sys.exit(f"{p}:{n}: {len(f)} fields, want 6")
                if f[0] in self.lab_r or f[0] in self.lab_g or f[0] in self.lab_s:
                    sys.exit(f"{p}:{n}: ID {f[0]} is also in another label file")
                if "#Q" in f[0]:
                    self.lab_g[f[0]] = f
                elif "#" in f[0] or f[0] not in self.recs:
                    self.lab_s[f[0]] = f
                else:
                    self.lab_r[f[0]] = f
        self.rounds = collections.defaultdict(list)  # reply record ID -> grilling question IDs
        for gid, g in self.grill.items():
            self.rounds[g["rid"]].append(gid)
        self.calls = collections.defaultdict(list)  # tool call ID -> structured question IDs
        for pid in self.struct:
            self.calls[pid.rsplit("#", 1)[0]].append(pid)

    def struct_outcome(self, pid):
        """Return the outcome of a structured question; a custom answer takes the label outcome."""
        oc = self.struct[pid]["outcome"]
        if oc == "needs-classification":
            f = self.lab_s.get(pid)
            oc = f[3] if f else "unlabelled"
        return oc

    def struct_decided(self, pid):
        return self.struct[pid]["status"] == "answered" and self.struct_outcome(pid) in DECIDED

    def grill_decided(self, gid):
        f = self.lab_g.get(gid)
        return bool(f) and f[3] in DECIDED

    def free_decided(self, rid):
        f = self.lab_r.get(rid)
        return bool(f) and f[1] != "agent-sender" and "decision-answer" in (f[1], f[2]) and f[3] in DECIDED

    def record_follow_ups(self, rid):
        """Return the follow-up labels of a record. Return None for an agent-sender record."""
        if rid in self.rounds:
            return {norm(self.lab_g[g][2]) for g in self.rounds[rid] if g in self.lab_g} & FOLLOW_SET
        f = self.lab_r.get(rid)
        if not f or f[1] == "agent-sender":
            return None
        return {norm(f[1]), norm(f[2])} & FOLLOW_SET

    def struct_follow_ups(self, pid):
        f = self.lab_s.get(pid)
        return ({norm(f[2])} & FOLLOW_SET) if f else set()

    def unlabelled(self):
        """Return the counts of R, G, and S items with no label."""
        r = sum(1 for rid in self.recs if rid not in self.rounds and rid not in self.lab_r)
        g = sum(1 for gid in self.grill if gid not in self.lab_g)
        s = sum(1 for pid, x in self.struct.items() if x["outcome"] != "tool-error" and pid not in self.lab_s)
        return r, g, s


def answer_events(run):
    """Return the answer events, the follow-up events of dialogs, and the ambiguous count.

    The answer events are {marker: [(time, session, source, reference IDs,
    follow-up label sets)]}, with one label set for each answer message
    that has a follow-up label. The dialog follow-up events are {session: [(time,
    call ID, follow-up labels)]}: the second labels of structured answers.
    The ambiguous count is the number of free-text answers after more than
    one marker.
    """
    events = collections.defaultdict(list)
    dialog_fu = collections.defaultdict(list)
    ambiguous = 0
    for rid, r in run.recs.items():
        if rid in run.rounds or not run.free_decided(rid) or not r.get("markers"):
            continue
        ambiguous += len(bases(r["markers"])) > 1
        fu = run.record_follow_ups(rid)
        events[base_id(r["markers"][-1])].append(
            (norm_ts(r["ts"]), r["sid"], "c-free-text", {rid}, [fu] if fu else []))
    for rid, gids in run.rounds.items():
        r = run.recs[rid]
        for m in bases(x for g in gids for x in run.grill[g].get("markers") or []):
            own = [g for g in gids if m in bases(run.grill[g].get("markers"))]
            if any(run.grill_decided(g) for g in own):
                fu = run.record_follow_ups(rid)
                events[m].append((norm_ts(r["ts"]), r["sid"], "b-grilling", {rid}, [fu] if fu else []))
    decided_calls = collections.defaultdict(list)  # (marker, session) -> [(time, call, labels, suffixes)]
    for call, pids in run.calls.items():
        first = run.struct[pids[0]]
        ts = norm_ts(first.get("answer_ts") or first["ts"])
        fu = set().union(*(run.struct_follow_ups(p) for p in pids))
        if fu:
            dialog_fu[first["sid"]].append((ts, call, fu))
        for m in bases(x for p in pids for x in run.struct[p].get("markers") or []):
            if any(run.struct_decided(p) for p in pids if m in bases(run.struct[p].get("markers"))):
                suffixes = {x[len(m):] for p in pids for x in run.struct[p].get("markers") or []
                            if base_id(x) == m}
                decided_calls[(m, first["sid"])].append((ts, call, fu, suffixes))
    for (m, sid), calls in decided_calls.items():
        # The first decided call is the answer. A later call is a part of the
        # same answer only when it asks new "#Qn" questions of a round.
        calls.sort(key=lambda c: c[0])
        part, covered = [calls[0]], set(calls[0][3])
        for c in calls[1:]:
            if "" in covered or "" in c[3] or not covered.isdisjoint(c[3]):
                break
            part.append(c)
            covered |= c[3]
        # Each call of the answer is one answer message: its labels count
        # as one follow-up message.
        events[m].append((part[-1][0], sid, "a-structured", {c[1] for c in part},
                          [c[2] for c in part if c[2]]))
    return events, dialog_fu, ambiguous


def packet_windows(run):
    opened = collections.defaultdict(dict)  # marker -> {session: first time}
    for o in run.openings:
        ts = norm_ts(o["ts"])
        for m in bases(o["markers"]):
            if o["sid"] not in opened[m] or ts < opened[m][o["sid"]]:
                opened[m][o["sid"]] = ts
    by_sid = collections.defaultdict(list)  # session -> [(time, record ID)], in time order
    for rid, r in run.recs.items():
        by_sid[r["sid"]].append((norm_ts(r["ts"]), rid))
    for v in by_sid.values():
        v.sort()
    events, dialog_fu, ambiguous = answer_events(run)
    rows, unanswered = [], []
    by_label = collections.Counter()
    for m in sorted(opened):
        if not events.get(m):
            unanswered.append(m)
            continue
        ats, sid, source, refs, ans_fu = min(events[m], key=lambda e: (e[0], e[2]))
        start = opened[m].get(sid, ats)
        msgs = []  # follow-up label sets, one for each follow-up message
        for ts, rid in by_sid.get(sid, []):
            if rid in refs or ts < start or ts > ats:
                continue
            fu = run.record_follow_ups(rid)
            if fu:
                msgs.append(fu)
        msgs += [fu for ts, call, fu in dialog_fu.get(sid, []) if call not in refs and start <= ts <= ats]
        msgs += ans_fu
        packet_labels = collections.Counter(l for s in msgs for l in s)
        by_label.update(packet_labels)
        rows.append([m, sid, source, len(msgs),
                     ", ".join(f"{k} {v}" for k, v in sorted(packet_labels.items())) or "-"])
    return opened, rows, unanswered, by_label, ambiguous


def coverage(run):
    """Return (decided calls, marked), (decided grilling rounds, marked)."""
    a = [[p for p in pids if run.struct_decided(p)] for pids in run.calls.values()]
    a = [d for d in a if d]
    b = [[g for g in gids if run.grill_decided(g)] for gids in run.rounds.values()]
    b = [d for d in b if d]
    marked_a = sum(1 for d in a if any(run.struct[p].get("markers") for p in d))
    marked_b = sum(1 for d in b if any(run.grill[g].get("markers") for g in d))
    return (len(a), marked_a), (len(b), marked_b)


def build_pairs(run):
    pairs = []
    for pid, s in run.struct.items():
        f = run.lab_s.get(pid)
        if s["outcome"] == "tool-error" or not f:
            continue
        pairs.append(Pair("a-structured", f[4], run.struct_outcome(pid), s["harness"], s["project"],
                          bool(s.get("markers"))))
    for gid, f in run.lab_g.items():
        g = run.grill.get(gid)
        if g:
            pairs.append(Pair("b-grilling", f[4], f[3], g["harness"], g["project"], bool(g.get("markers"))))
    for rid, f in run.lab_r.items():
        if rid in run.rounds or f[1] == "agent-sender":
            continue
        if "decision-answer" in (f[1], f[2]) and f[3] in OUT:
            r = run.recs[rid]
            pairs.append(Pair("c-free-text", f[4], f[3], r["harness"], r["project"], bool(r.get("markers"))))
    return pairs


# One (a) or (b) decision of the baseline time window.
Decision = collections.namedtuple("Decision", "sid asked answered source decided marked pairs agree follow_ups")


def window_decisions(run):
    """Return the (a) and (b) decisions, each with its follow-ups in the baseline time window.

    An (a) decision is a structured question call with an item that is not
    a tool error. A (b) decision is a grilling reply. The baseline run used
    these decisions.

    The window of a decision is in one session. It starts after the answer
    of the previous (a) or (b) decision, or at the session start. It stops
    before the question. For a (b) decision, the window stops before the
    reply, because the records do not keep the time of the grilling round.
    The reproduction of the baseline table used the same rule. A follow-up
    is a human message in the window with a follow-up label (main or
    second). Free-text decisions do not limit a window.

    Each item is a Decision with these fields (and the session and times):
      source      "a" or "b"
      decided     the call or reply has a decided item (as for the marker coverage)
      marked      a decided item has a marker
      pairs       the counted pairs of the decided items
      agree       the agree pairs of the decided items
      follow_ups  the count of follow-up messages in the window
    """
    found = []
    for pids in run.calls.values():
        if all(run.struct[p]["status"] == "tool-error" for p in pids):
            continue
        first = run.struct[pids[0]]
        done = [p for p in pids if run.struct_decided(p)]
        outcomes = [run.struct_outcome(p) for p in done]
        found.append(Decision(first["sid"], norm_ts(first["ts"]), norm_ts(first.get("answer_ts") or first["ts"]),
                              "a", bool(done), any(run.struct[p].get("markers") for p in done),
                              sum(o in COUNTED for o in outcomes), outcomes.count("agree"), 0))
    for rid, gids in run.rounds.items():
        r = run.recs[rid]
        t = norm_ts(r["ts"])
        done = [g for g in gids if run.grill_decided(g)]
        outcomes = [run.lab_g[g][3] for g in done]
        found.append(Decision(r["sid"], t, t, "b", bool(done), any(run.grill[g].get("markers") for g in done),
                              sum(o in COUNTED for o in outcomes), outcomes.count("agree"), 0))
    fu_times = collections.defaultdict(list)  # session -> times of follow-up messages
    for rid, r in run.recs.items():
        if rid not in run.rounds and run.record_follow_ups(rid):
            fu_times[r["sid"]].append(norm_ts(r["ts"]))
    out, prev_answer = [], {}
    for d in sorted(found, key=lambda d: (d.sid, d.asked, d.answered)):
        after = prev_answer.get(d.sid)
        n = sum(1 for t in fu_times[d.sid] if (after is None or t > after) and t < d.asked)
        prev_answer[d.sid] = d.answered
        out.append(d._replace(follow_ups=n))
    return out


def pct(k, n, digits=1):
    return f"{100*k/n:.{digits}f}" if n else "-"


def interval(k, n, digits=0):
    """Return the 95% Wilson interval in percent, for example "45-94"; "-" when n is 0."""
    if not n:
        return "-"
    lo, hi = wilson(k, n)
    return f"{100*max(lo, 0.0):.{digits}f}-{100*min(hi, 1.0):.{digits}f}"


def window_cells(decisions):
    """Return decisions, follow-ups, follow-ups per decision, and the % with 1 or more."""
    n = len(decisions)
    if not n:
        return [0, 0, "-", "-"]
    k = sum(d.follow_ups for d in decisions)
    one = sum(1 for d in decisions if d.follow_ups)
    return [n, k, f"{k/n:.2f}", pct(one, n, 0)]


def comparison(run, human, pairs, base):
    """Return the lines of the comparison with the baseline (no verdict).

    human: (record ID, label, label2) of the human messages. pairs: the
    pairs of the run. base: the content of the baseline file.
    """
    out = []
    P = lambda *a: out.append(" ".join(str(x) for x in a))

    def table(title, rows, cols):
        P("")
        P("### " + title)
        P("| " + " | ".join(cols) + " |")
        P("|" + "---|" * len(cols))
        for r in rows:
            P("| " + " | ".join(str(x) for x in r) + " |")

    P("")
    P("## Comparison with the baseline")
    version = guide_version()
    if version != base["label_guide"]:
        P(f"- label guide {version} of guide-full.md is not the label guide {base['label_guide']} "
          "of the baseline: no direct comparison")
        return out
    recorded = run.meta.get("label_guide") or None
    if recorded is None:
        P("- the run has no recorded label guide version (data/meta.json): no direct comparison")
        return out
    if recorded != version:
        P(f"- label guide {recorded} of the run (data/meta.json) is not the label guide {version} "
          "of guide-full.md: no direct comparison")
        return out
    P(f"- label guide {version} (of the run and of guide-full.md); baseline: {base['source']}")
    P("- side by side, with no verdict. 95% CI: Wilson interval. A dash: no data.")
    for note in base.get("notes", []):
        P(f"- baseline note: {note}")

    # (1) Follow-up % by project tag, with the part of decision-answer messages.
    groups = collections.defaultdict(lambda: [0, 0, 0])  # human, follow-ups, decision answers
    for rid, l, l2 in human:
        fu = norm(l) in FOLLOW_SET or norm(l2) in FOLLOW_SET
        for g in ("all", run.recs[rid]["project"]):
            groups[g][0] += 1
            groups[g][1] += fu
            groups[g][2] += norm(l) == "decision-answer"
    rows = []
    names = ["all"] + sorted(set(groups) - {"all"})
    for g in names + [g for g in base["follow_up"] if g not in names]:
        n, k, da = groups.get(g, (0, 0, 0))
        b = base["follow_up"].get(g)
        run_cells = [n, k, pct(k, n), interval(k, n, 1), pct(da, n)] if n else ["-"] * 5
        base_cells = ([b["human"], pct(b["follow_ups"], b["human"]), interval(b["follow_ups"], b["human"], 1),
                       pct(b["decision_answers"], b["human"])] if b and b["human"] else ["-"] * 4)
        rows.append([g] + run_cells + base_cells)
    table("Follow-up % by project tag", rows,
          ["group", "human msgs", "follow-ups", "follow-up %", "95% CI", "decision-answer %",
           "baseline human msgs", "baseline follow-up %", "baseline 95% CI", "baseline decision-answer %"])

    # (2) Follow-ups for each decision, with the time window of the baseline run.
    decisions = window_decisions(run)
    by_source = {"(a) + (b)": decisions, "(a)": [d for d in decisions if d.source == "a"],
                 "(b)": [d for d in decisions if d.source == "b"]}
    rows = []
    for g in list(by_source) + [g for g in base["window"] if g not in by_source]:
        b = base["window"].get(g)
        run_cells = window_cells(by_source[g]) if g in by_source else ["-"] * 4
        base_cells = ([b["decisions"], f"{b['follow_ups']/b['decisions']:.2f}",
                       pct(b["with_follow_ups"], b["decisions"], 0)] if b and b["decisions"] else ["-"] * 3)
        rows.append([g] + run_cells + base_cells)
    table("Follow-ups for each decision (time window of the baseline run)", rows,
          ["group", "decisions", "follow-ups", "per decision", "with 1 or more %",
           "baseline decisions", "baseline per decision", "baseline with 1 or more %"])

    # (3) Agreement by class for the marked (a) + (b) pairs.
    counted_ab = [p for p in pairs if p.source != "c-free-text" and p.outcome in COUNTED]
    by_cls = collections.defaultdict(lambda: [0, 0])  # pairs, agree
    for p in counted_ab:
        if p.marked:
            by_cls[p.cls][0] += 1
            by_cls[p.cls][1] += p.outcome == "agree"
    suff = lambda n: "yes" if n >= SUFFICIENT else "not sufficient"
    rows = []
    for c in list(base["agreement_ab"]) + sorted(set(by_cls) - set(base["agreement_ab"])):
        n, k = by_cls.get(c, (0, 0))
        b = base["agreement_ab"].get(c, {"pairs": 0, "agree": 0})
        rows.append([c, n, pct(k, n, 0), interval(k, n), suff(n),
                     b["pairs"], pct(b["agree"], b["pairs"], 0), interval(b["agree"], b["pairs"]), suff(b["pairs"])])
    table("Agreement by class, marked (a) + (b) pairs", rows,
          ["class", "pairs", "agreement %", "95% CI", "sufficient",
           "baseline pairs", "baseline agreement %", "baseline 95% CI", "baseline sufficient"])

    # (4) Marked against unmarked decided decisions, and the marker coverage.
    decided = [d for d in decisions if d.decided]
    rows = []
    for name, flag in (("marked", True), ("unmarked", False)):
        group = [d for d in decided if d.marked == flag]
        n, k = sum(d.pairs for d in group), sum(d.agree for d in group)
        rows.append([name] + window_cells(group) + [n, pct(k, n, 0), interval(k, n), suff(n)])
    table("Marked against unmarked decided (a) + (b) decisions", rows,
          ["group", "decisions", "follow-ups", "per decision", "with 1 or more %",
           "pairs", "agreement %", "95% CI", "sufficient"])
    n_mark = sum(1 for d in decided if d.marked)
    P("")
    P(f"- marker coverage: {n_mark} of {len(decided)} decided (a) + (b) decisions "
      f"({pct(n_mark, len(decided), 0)}{'%' if decided else ''}); baseline: no markers")
    return out


def main():
    ap = argparse.ArgumentParser(description="Aggregate the labels of one run.")
    ap.add_argument("run", help="run folder with data/ and labels/")
    ap.add_argument("--runs", help="runs.md file to update")
    args = ap.parse_args()
    with open(BASELINE) as fh:
        base = json.load(fh)
    run = Run(args.run)
    missing = run.unlabelled()
    if any(missing):
        sys.exit("items with no label: R %d, G %d, S %d; label all batches first" % missing)
    out = []
    P = lambda *a: out.append(" ".join(str(x) for x in a))

    def table(title, rows, cols):
        P("")
        P("## " + title)
        P("| " + " | ".join(cols) + " |")
        P("|" + "---|" * len(cols))
        for r in rows:
            P("| " + " | ".join(str(x) for x in r) + " |")

    # ---- Follow-up labels (R records and G replies) ----
    human = []  # (rid, label, label2)
    agent_sent = 0
    for rid in run.recs:
        if rid in run.rounds:
            human.append((rid, "decision-answer", "-"))
            continue
        f = run.lab_r.get(rid)
        if not f:
            continue
        if f[1] == "agent-sender":
            agent_sent += 1
            continue
        human.append((rid, f[1], f[2]))
    n_fu = sum(1 for _, l, l2 in human if norm(l) in FOLLOW_SET or norm(l2) in FOLLOW_SET)
    fu_pct = f"{100*n_fu/len(human):.1f}" if human else "-"
    meta = run.meta
    P("# Session corpus aggregate")
    P("")
    P(f"- period: {meta.get('period')} (after {meta.get('start')}, up to {meta.get('end')})")
    P(f"- label guide of the run: {meta.get('label_guide') or 'not recorded'}")
    P(f"- records in extract: {meta.get('records')}; after the removal of repeated texts: {len(run.recs)}; "
      f"agent-sender: {agent_sent}; human messages: {len(human)}")
    P(f"- follow-up % (main or second label; a grilling reply counts with no second label): {fu_pct}")
    main_c = collections.Counter(norm(l) for _, l, _ in human)
    anyl = collections.Counter()
    for _, l, l2 in human:
        anyl[norm(l)] += 1
        if l2 != "-" and norm(l2) != norm(l):
            anyl[norm(l2)] += 1
    rows = [(k, main_c[k], f"{100*main_c[k]/len(human):.1f}", anyl[k]) for k, _ in anyl.most_common()]
    table("Follow-up labels (human messages)", rows, ["label", "main", "main %", "main or second"])
    others = collections.Counter(l for _, l, l2 in human for l in (l, l2) if l.startswith("other:"))
    P("")
    P("other labels: " + ", ".join(f"{k} {v}" for k, v in others.most_common(25)))

    def dim_table(title, key):
        groups = collections.defaultdict(list)
        for rid, l, l2 in human:
            groups[key(run.recs[rid])].append((norm(l), norm(l2)))
        rows = []
        for g in sorted(groups):
            items = groups[g]
            n = len(items)
            c = collections.Counter(l for l, _ in items)
            fu = sum(1 for l, l2 in items if l in FOLLOW_SET or l2 in FOLLOW_SET)
            rows.append([g, n, f"{100*fu/n:.1f}"] + [c[x] for x in FOLLOW + ["decision-answer", "new-task"]])
        table(title, rows, ["group", "human msgs", "follow-up % (main or second)"]
              + FOLLOW + ["decision-answer", "new-task"])

    dim_table("Labels by period", lambda r: r["period"])
    dim_table("Labels by project", lambda r: r["project"])
    dim_table("Labels by harness", lambda r: r["harness"])

    # ---- Pairs ----
    pairs = build_pairs(run)

    def pair_rows(key, keep=lambda p: True):
        g = collections.defaultdict(collections.Counter)
        for p in pairs:
            if keep(p):
                g[key(p)][p.outcome] += 1
        rows = []
        for k in sorted(g):
            c = g[k]
            n = sum(c[o] for o in COUNTED)
            lo, hi = wilson(c["agree"], n)
            rate = f"{100*c['agree']/n:.0f}" if n else "-"
            rows.append([k] + [c[o] for o in OUT] + [n, rate, f"{100*lo:.0f}-{100*hi:.0f}" if n else "-"])
        return rows

    marked = lambda p: p.marked
    cols = ["group"] + OUT + ["counted", "agreement %", "95% CI"]
    table("Pairs by source", pair_rows(lambda p: p.source), cols)
    table("Pairs by source, marked pairs only", pair_rows(lambda p: p.source, marked), cols)
    table("Pairs by class (all sources)", pair_rows(lambda p: p.cls), cols)
    table("Pairs by class and source", pair_rows(lambda p: p.cls + " / " + p.source), cols)
    table("Pairs by class, marked pairs only", pair_rows(lambda p: p.cls, marked), cols)
    table("Pairs by harness and source", pair_rows(lambda p: p.harness + " / " + p.source), cols)
    table("Pairs by project", pair_rows(lambda p: p.project), cols)
    g = collections.defaultdict(collections.Counter)
    for p in pairs:
        g[p.cls][p.outcome] += 1
    rows = []
    for k in sorted(g):
        c = g[k]
        n = sum(c[o] for o in COUNTED)
        if n:
            lo, _ = wilson(c["agree"] + c["partial"], n)
            rows.append([k, n, f"{100*(c['agree']+c['partial'])/n:.0f}", f"{100*lo:.0f}"])
    table("Class view with partial as agree", rows, ["class", "counted", "agree+partial %", "Wilson lower %"])

    # ---- Packet windows ----
    opened, packet_rows, unanswered, by_label, ambiguous = packet_windows(run)
    n_answered = len(packet_rows)
    n_fu_total = sum(r[3] for r in packet_rows)
    n_zero = sum(1 for r in packet_rows if r[3] == 0)
    per_packet = f"{n_fu_total/n_answered:.2f}" if n_answered else "-"
    zero_part = f"{100*n_zero/n_answered:.0f}%" if n_answered else "-"
    P("")
    P("## Packet windows")
    P(f"- packets: {len(opened)}; with a decision: {n_answered}; unanswered: {len(unanswered)}")
    P(f"- follow-ups per packet with a decision: {per_packet} ({n_fu_total} follow-ups)")
    P(f"- packets with 0 follow-ups: {n_zero} of {n_answered} ({zero_part})")
    P(f"- unanswered packets: {', '.join(unanswered) or 'none'}")
    P(f"- free-text answers after more than one marker (given to the newest marker): {ambiguous}")
    table("Follow-ups in packet windows by label", [[k, by_label[k]] for k in FOLLOW if by_label[k]],
          ["label", "messages"])
    table("Packets with a decision", packet_rows, ["packet", "session", "answer source", "follow-ups", "labels"])

    # ---- Marker coverage of (a) + (b) decisions ----
    (n_a, m_a), (n_b, m_b) = coverage(run)
    n_dec, n_mark = n_a + n_b, m_a + m_b
    cover = f"{100*n_mark/n_dec:.0f}%" if n_dec else "-"
    marked_pairs = sum(1 for p in pairs if p.marked and p.source != "c-free-text" and p.outcome in COUNTED)
    mark_note = "" if marked_pairs >= SUFFICIENT else " (not sufficient)"
    P("")
    P("## Marker coverage")
    P(f"- (a) + (b) decisions: {n_dec} ((a) calls {n_a}, (b) rounds {n_b}); with a marker: {n_mark} ({cover})")
    P(f"- marked (a) + (b) pairs: {marked_pairs}{mark_note}")
    out.extend(comparison(run, human, pairs, base))

    with open(os.path.join(args.run, "aggregate.txt"), "w") as fh:
        fh.write("\n".join(out) + "\n")

    period = meta.get("period")
    line = (f"- {period}: human messages {len(human)}; follow-up % {fu_pct}; "
            f"packets {n_answered} with a decision, {len(unanswered)} unanswered; "
            f"follow-ups per packet {per_packet}; marker coverage {n_mark}/{n_dec} ({cover}); "
            f"marked pairs {marked_pairs}{mark_note}")
    if args.runs:
        old = (open(args.runs).read().splitlines() if os.path.exists(args.runs)
               else ["# Decision metric runs", ""])
        key = f"- {period}:"
        new = [line if l.startswith(key) else l for l in old]
        if line not in new:
            new.append(line)
        tmp = args.runs + ".tmp"
        with open(tmp, "w") as fh:
            fh.write("\n".join(new) + "\n")
        os.replace(tmp, args.runs)

    # Samples: up to 6 random notes for each main label.
    rng = random.Random(7)
    by = collections.defaultdict(list)
    for rid, f in run.lab_r.items():
        by[norm(f[1])].append((rid, f[5]))
    with open(os.path.join(args.run, "data", "samples.tsv"), "w") as fh:
        for k in sorted(by):
            for rid, note in rng.sample(by[k], min(6, len(by[k]))):
                fh.write(f"{k}\t{rid}\t{note}\n")
    print("\n".join(out))
    print("")
    print("runs.md line:")
    print(line)


if __name__ == "__main__":
    main()
