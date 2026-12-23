#!/usr/bin/env python3
"""Offline test of the decision-metrics pipeline on synthetic sessions.

Usage: python3 -I tests/test_pipeline.py

The test uses synthetic sessions only. It writes session JSONL files, a
project tag map, and label files in a temporary directory. It runs the
scripts through their command lines: extract.py, make_batches.py,
check_labels.py, redact_files.py, token_check.py, aggregate.py,
show_batch.py, and fork_times.py. Then it
checks the `markers` fields, the packet windows, the follow-ups for each
packet, and the runs.md line. It also checks the comparison with the
baseline (Wilson intervals, "not sufficient" marks, the label guide
version), the pages of show_batch.py, and the fork time counts.
"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
PY = [sys.executable, "-I", "-B"]  # -B: redact_files.py imports extract.py

P1 = "lh-20270102-aaaa"
P2 = "lh-20270102-bbbb"
P3 = "other-20270103-cccc"
P4 = "other-20270103-dddd"
P5 = "other-20270101-eeee"  # only in messages outside the period
P6 = "other-20270111-ffff"  # only in messages outside the period
P7 = "other-20270101-7777"  # agent message before START, reply in the period
P8 = "other-20270105-8888"  # one dialog call with two questions
P9 = "other-20270105-9999"  # older of two markers before one free-text answer
P10 = "other-20270105-aaa0"  # newer of two markers before one free-text answer
P11 = "other-20270105-b0b0"  # marker in the middle of a long question; answer after END
P12 = "other-20270105-c0c0"  # last agent message of a session, no reply
P13 = "other-20270105-d0d0"  # times with and without milliseconds
P14 = "lh-20270101-e0e0"  # grilling question before START, reply in the period
P15 = "lh-20270106-f0f0"  # markers A, B, A before one answer: A takes it
P16 = "lh-20270106-f1f1"  # the B of A, B, A: unanswered
P17 = "lh-20270106-f2f2"  # dialog with two custom answers, two follow-up labels
P18 = "lh-20270106-f3f3"  # agent status message (not human) between packet and answer
P19 = "lh-20270106-f4f4"  # dialog asked again after its decision: the first decision ends the window

FAILS = []


def check(name, got, want):
    if got == want:
        print(f"ok   {name}")
    else:
        print(f"FAIL {name}: got {got!r}, want {want!r}")
        FAILS.append(name)


class Session:
    """A synthetic session file. Each entry links to the entry before it."""

    def __init__(self, sid, ts, cwd, parent=None):
        self.entries = [{"type": "session", "id": sid, "timestamp": ts, "cwd": cwd}]
        if parent:
            self.entries[0]["parentSession"] = parent
        self.last = None
        self.n = 0
        self.sid = sid

    def add(self, ts, message):
        self.n += 1
        eid = f"{self.sid}-e{self.n}"
        self.entries.append({"type": "message", "id": eid, "parentId": self.last,
                             "timestamp": ts, "message": message})
        self.last = eid

    def user(self, ts, text):
        self.add(ts, {"role": "user", "content": [{"type": "text", "text": text}]})

    def agent(self, ts, text, calls=()):
        """Add an agent message; calls: [(call ID, [(question, options)])]."""
        content = [{"type": "text", "text": text}] if text else []
        for cid, questions in calls:
            qs = [{"question": q, "header": "h", "options": [{"label": o} for o in opts]}
                  for q, opts in questions]
            content.append({"type": "toolCall", "id": cid, "name": "ask_user_question",
                            "arguments": {"questions": qs}})
        self.add(ts, {"role": "assistant", "content": content})

    def result(self, ts, cid, details):
        self.add(ts, {"role": "toolResult", "toolCallId": cid,
                      "content": [{"type": "text", "text": "done"}], "details": details})

    def write(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            for e in self.entries:
                f.write(json.dumps(e) + "\n")


def build(root):
    sessions = os.path.join(root, "sessions")
    folder = os.path.join(sessions, "--synthetic[x]--")  # pattern characters in the name
    long_text = "x" * 1400 + f" [packet:{P1}] " + "y" * 1400

    # Session A (project tag longhorn): structured answer after two follow-ups,
    # then a grilling round.
    a = Session("A", "2027-01-02T09:59:00.000Z", "/synthetic/ws/repo")
    a.user("2027-01-02T10:00:00.000Z", "start the task")
    a.agent("2027-01-02T10:01:00.000Z", long_text)
    a.user("2027-01-02T10:02:00.000Z", "why is that needed")
    a.agent("2027-01-02T10:03:00.000Z", "because of the reason")
    a.user("2027-01-02T10:04:00.000Z", "does it really occur")
    a.agent("2027-01-02T10:05:00.000Z", "here is the dialog",
            [("c1", [(f"[packet:{P1}] Pick one? TL;DR: short.", ["Opt 1 (Recommended)", "Opt 0"])])])
    a.result("2027-01-02T10:06:00.000Z", "c1",
             {"answers": [{"questionIndex": 0, "kind": "single", "answer": "Opt 1 (Recommended)"}]})
    a.user("2027-01-02T10:07:00.000Z", "thanks, now do the next thing")
    a.agent("2027-01-02T10:08:00.000Z",
            "Round\n\u2753 **Q1 [packet:" + P2 + "#Q1]** Name?\n\u27a1\ufe0f Recommend: foo\n---\n"
            "\u2753 **Q2 [packet:" + P2 + "#Q2]** Scope?\n\u27a1\ufe0f Recommend: small\n")
    a.user("2027-01-02T10:09:00.000Z", "Q1 yes. Q2 yes, but why small")
    a.write(os.path.join(folder, "2027-01-02T09-59-00-000Z_A.jsonl"))

    # Session C: a fork of A. It copies the entries of A with their time.
    c = Session("C", "2027-01-04T08:00:00.000Z", "/synthetic/ws/repo", parent="A")
    c.entries.extend(e for e in a.entries[1:])
    c.last = a.last
    c.user("2027-01-04T08:01:00.000Z", "new work after the fork")
    c.write(os.path.join(folder, "2027-01-04T08-00-00-000Z_C.jsonl"))

    # Session B (personal): unmarked dialog, then a packet that the user first
    # cancels (no-decision) and later answers in free text, then an
    # unanswered packet.
    b = Session("B", "2027-01-03T08:59:00.000Z", "/home/someone/other")
    b.user("2027-01-03T09:00:00.000Z", "do the other task")
    b.agent("2027-01-03T09:00:30.000Z", "",
            [("c3", [("Which name?", ["x (Recommended)", "y"])])])
    b.result("2027-01-03T09:00:40.000Z", "c3",
             {"answers": [{"questionIndex": 0, "kind": "single", "answer": "y"}]})
    b.agent("2027-01-03T09:01:00.000Z", f"## Decision: foo [packet:{P3}]\nbody",
            [("c2", [(f"[packet:{P3}] Foo? " + "z" * 900, ["A (Recommended)", "B"])])])
    b.result("2027-01-03T09:02:00.000Z", "c2", {"cancelled": True})
    b.user("2027-01-03T09:03:00.000Z", "what do you recommend")
    b.agent("2027-01-03T09:04:00.000Z", f"[packet:{P3}] I recommend A")
    b.user("2027-01-03T09:05:00.000Z", "ok, A")
    b.agent("2027-01-03T09:06:00.000Z", f"## Decision: bar [packet:{P4}]\nbody")
    b.user("2027-01-03T09:07:00.000Z", "explain more about bar")
    b.write(os.path.join(folder, "2027-01-03T08-59-00-000Z_B.jsonl"))

    # Session E: messages at both edges of the period, cwd next to the
    # mapped prefix (must not match it).
    e = Session("E", "2027-01-01T11:00:00.000Z", "/synthetic/ws2")
    e.agent("2027-01-01T11:30:00.000Z", f"## Decision: early [packet:{P5}]")
    e.user("2027-01-01T12:00:00.000Z", "message on the START day")
    e.user("2027-01-10T23:59:59Z", "last message of the period")
    e.user("2027-01-10T23:59:59.500Z", "an agent brief")
    e.agent("2027-01-11T00:00:00.500Z", f"## Decision: late [packet:{P6}]")
    e.user("2027-01-11T00:00:01.000Z", "message after END")
    e.write(os.path.join(folder, "2027-01-01T11-00-00-000Z_E.jsonl"))

    # Session F (personal): edge cases of the period and of the answers.
    f = Session("F", "2027-01-01T22:00:00.000Z", "/home/someone/f")
    f.agent("2027-01-01T23:00:00.000Z", f"## Decision: old [packet:{P7}]")
    f.user("2027-01-05T08:00:00.000Z", "reply after a pre-start packet")
    f.agent("2027-01-05T08:01:00.000Z", "two questions",
            [("c5", [(f"[packet:{P8}#Q1] First?", ["a (Recommended)", "b"]),
                     (f"[packet:{P8}#Q2] Second?", ["c (Recommended)", "d"])])])
    f.result("2027-01-05T08:02:00.000Z", "c5",
             {"answers": [{"questionIndex": 0, "kind": "single", "answer": "a (Recommended)"},
                          {"questionIndex": 1, "kind": "custom", "answer": "c, but why"}]})
    f.agent("2027-01-05T08:03:00.000Z", f"[packet:{P9}] one and [packet:{P10}] two")
    f.user("2027-01-05T08:04:00.000Z", "ok to the second")
    f.agent("2027-01-05T08:05:00.000Z", "",
            [("c6", [("Long question " + "q" * 800 + f" [packet:{P11}] " + "r" * 800,
                      ["e (Recommended)", "f"])])])
    f.result("2027-01-11T09:00:00.000Z", "c6",
             {"answers": [{"questionIndex": 0, "kind": "single", "answer": "e (Recommended)"}]})
    f.agent("2027-01-05T09:00:00.000Z", f"## Decision: ts [packet:{P13}]")
    f.user("2027-01-05T09:00:09Z", "why that ts")
    f.agent("2027-01-05T09:00:09.100Z", f"[packet:{P13}] because")
    f.user("2027-01-05T09:00:09.200Z", "fine, go")
    f.agent("2027-01-05T09:01:00.000Z", f"## Decision: last [packet:{P12}]")
    f.write(os.path.join(folder, "2027-01-01T22-00-00-000Z_F.jsonl"))

    # Session H (cwd equal to the mapped prefix): more answer cases.
    h = Session("H", "2027-01-01T19:00:00.000Z", "/synthetic/ws")
    h.agent("2027-01-01T20:00:00.000Z",
            "Old round\n\u2753 **Q1 [packet:" + P14 + "#Q1]** Old?\n\u27a1\ufe0f Recommend: x\n")
    h.user("2027-01-06T08:00:00.000Z", "Q1 yes (old round)")
    h.agent("2027-01-06T08:01:00.000Z", f"[packet:{P15}] first, [packet:{P16}] second, [packet:{P15}] again")
    h.user("2027-01-06T08:04:00.000Z", "yes to that")
    h.agent("2027-01-06T08:05:00.000Z", "dialog",
            [("c7", [(f"[packet:{P17}#Q1] A?", ["g (Recommended)", "h"]),
                     (f"[packet:{P17}#Q2] B?", ["i (Recommended)", "j"])])])
    h.result("2027-01-06T08:06:00.000Z", "c7",
             {"answers": [{"questionIndex": 0, "kind": "custom", "answer": "g, but does it occur"},
                          {"questionIndex": 1, "kind": "custom", "answer": "i, why"}]})
    h.agent("2027-01-06T08:08:00.000Z", f"## Decision: status [packet:{P18}]")
    h.user("2027-01-06T08:09:00.000Z", "<hc from=\"t1\">status report of another agent</hc>")
    h.agent("2027-01-06T08:10:00.000Z", "a reminder with no marker")
    h.user("2027-01-06T08:11:00.000Z", "go with it")
    h.agent("2027-01-06T08:12:00.000Z", "", [("c8", [(f"[packet:{P19}] Pick?", ["k (Recommended)", "l"])])])
    h.result("2027-01-06T08:13:00.000Z", "c8",
             {"answers": [{"questionIndex": 0, "kind": "single", "answer": "k (Recommended)"}]})
    h.user("2027-01-06T08:14:00.000Z", "why did you pick that")
    h.agent("2027-01-06T08:15:00.000Z", "", [("c9", [(f"[packet:{P19}] Pick again?", ["k (Recommended)", "l"])])])
    h.result("2027-01-06T08:16:00.000Z", "c9",
             {"answers": [{"questionIndex": 0, "kind": "single", "answer": "k (Recommended)"}]})
    h.write(os.path.join(folder, "2027-01-01T19-00-00-000Z_H.jsonl"))

    tags = os.path.join(root, "projects.tsv")
    with open(tags, "w") as fh:
        fh.write("# tag\tcwd prefix\nlonghorn\t/synthetic/ws/\n")
    return sessions, tags


# Labels by user text (R items): label, label2, outcome, class.
R_LABELS = {
    "start the task": ("new-task", "-", "-", "-"),
    "why is that needed": ("explain-background", "-", "-", "-"),
    "does it really occur": ("verify-existence", "-", "-", "-"),
    "thanks, now do the next thing": ("new-task", "-", "-", "-"),
    "new work after the fork": ("new-task", "-", "-", "-"),
    "do the other task": ("new-task", "-", "-", "-"),
    "what do you recommend": ("ask-recommendation", "-", "-", "-"),
    "ok, A": ("decision-answer", "-", "agree", "design-approach"),
    "explain more about bar": ("explain-background", "-", "-", "-"),
    "last message of the period": ("new-task", "-", "-", "-"),
    "an agent brief": ("agent-sender", "-", "-", "-"),
    "reply after a pre-start packet": ("new-task", "-", "-", "-"),
    "ok to the second": ("decision-answer", "-", "agree", "process-policy"),
    "why that ts": ("explain-background", "-", "-", "-"),
    "fine, go": ("decision-answer", "-", "agree", "work-plan"),
    "yes to that": ("decision-answer", "-", "agree", "scope"),
    "go with it": ("decision-answer", "-", "agree", "work-plan"),
    "why did you pick that": ("explain-background", "-", "-", "-"),
}
G_LABELS = {1: ("decision-answer", "-", "agree", "naming"),
            2: ("decision-answer", "explain-background", "partial", "scope")}
S_LABELS = {"c1#0": ("decision-answer", "-", "agree", "design-approach"),
            "c2#0": ("decision-answer", "-", "no-decision", "design-approach"),
            "c3#0": ("decision-answer", "-", "override", "naming"),
            "c5#0": ("decision-answer", "-", "agree", "scope"),
            "c5#1": ("decision-answer", "explain-background", "partial", "scope"),
            "c6#0": ("decision-answer", "-", "no-decision", "scope"),
            "c7#0": ("decision-answer", "verify-existence", "agree", "work-plan"),
            "c7#1": ("decision-answer", "explain-background", "agree", "work-plan"),
            "c8#0": ("decision-answer", "-", "agree", "scope"),
            "c9#0": ("decision-answer", "-", "agree", "scope")}


def run(args):
    p = subprocess.run(PY + args, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stdout, p.stderr)
        raise SystemExit(f"FAIL command: {args}")
    return p.stdout


def fails(args):
    return subprocess.run(PY + args, capture_output=True, text=True).returncode != 0


def fork_fixture(root):
    """Return a sessions folder with forks for fork_times.py."""
    sessions = os.path.join(root, "fork-sessions")
    folder = os.path.join(sessions, "--fork[1]--")
    parent = Session("PA", "2027-01-01T00:00:00.000Z", "/x")
    for i in range(3):
        parent.user(f"2027-01-01T00:0{i + 1}:00.000Z", "t")
    ppath = os.path.join(folder, "1_PA.jsonl")
    parent.write(ppath)
    same = Session("K1", "2027-01-02T00:00:00.000Z", "/x", parent=ppath)
    same.entries += parent.entries[1:]
    same.write(os.path.join(folder, "2_K1.jsonl"))
    other = Session("K2", "2027-01-02T00:00:00.000Z", "/x", parent="PA")
    other.entries += [dict(e) for e in parent.entries[1:]]
    other.entries[1]["timestamp"] = "2027-01-02T00:05:00.000Z"
    del other.entries[2]["timestamp"]
    other.entries[3]["timestamp"] = "2027-01-01T00:03:00Z"  # same time, no milliseconds
    other.write(os.path.join(folder, "3_K2.jsonl"))
    lost = Session("K3", "2027-01-02T00:00:00.000Z", "/x", parent="NOPE")
    lost.write(os.path.join(folder, "4_K3.jsonl"))
    return sessions


def jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def tables(text):
    """Return {title: {first cell: other cells}} for the "### " tables of an aggregate text."""
    out, title = {}, None
    for line in text.splitlines():
        if line.startswith("### "):
            title = line[4:]
            out[title] = {}
        elif title and line.startswith("| "):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            out[title].setdefault(cells[0], cells[1:])
        elif not line.startswith("|"):
            title = None
    return out


def sufficiency_case(root):
    """Run the pipeline on one session with marked dialog pairs; return aggregate.txt.

    Call d1 has 30 agree pairs (scope), d2 has 28 agree and 1 override
    (naming), and d3 has 5 override pairs (work-plan). Call d4 has 2 agree
    pairs (doc-content); only its first question has a marker.
    """
    sessions = os.path.join(root, "suff-sessions")
    s = Session("S", "2027-01-05T07:00:00.000Z", "/home/someone/s")
    s.user("2027-01-05T08:00:00.000Z", "go")
    calls = (("d1", "s-20270105-3030", 30, 1, "scope"), ("d2", "s-20270105-2929", 29, 3, "naming"),
             ("d3", "s-20270105-0505", 5, 5, "work-plan"), ("d4", "s-20270105-0202", 2, 7, "doc-content"))
    for cid, pid, n, minute, _ in calls:
        mark = lambda i: "" if cid == "d4" and i == 1 else f"[packet:{pid}#Q{i + 1}] "
        s.agent(f"2027-01-05T08:0{minute}:00.000Z", "dialog",
                [(cid, [(f"{mark(i)}Q{i + 1}?", ["a (Recommended)", "b"]) for i in range(n)])])
        answers = [{"questionIndex": i, "kind": "single",
                    "answer": "b" if cid == "d3" or (cid == "d2" and i == 0) else "a (Recommended)"}
                   for i in range(n)]
        s.result(f"2027-01-05T08:0{minute + 1}:00.000Z", cid, {"answers": answers})
    s.write(os.path.join(sessions, "--suff--", "2027-01-05T07-00-00-000Z_S.jsonl"))
    classes = {cid: cls for cid, _, _, _, cls in calls}
    tags = os.path.join(root, "suff-projects.tsv")
    open(tags, "w").write("longhorn\t/synthetic/none/\n")
    rundir = os.path.join(root, "suff-run")
    data = os.path.join(rundir, "data")
    run([os.path.join(SCRIPTS, "extract.py"), "--start", "2027-01-04", "--end", "2027-01-06",
         "--projects", tags, sessions, data])
    run([os.path.join(SCRIPTS, "make_batches.py"), data, "100000", "100000"])
    labels = os.path.join(rundir, "labels")
    os.makedirs(labels)
    for name in sorted(os.listdir(os.path.join(data, "batches"))):
        with open(os.path.join(labels, name.replace(".jsonl", ".tsv")), "w") as f:
            for x in jsonl(os.path.join(data, "batches", name)):
                if x["kind"] == "R":
                    row = [x["id"], "new-task", "-", "-", "-"]
                else:
                    row = [x["id"], "decision-answer", "-", x["outcome_by_script"], classes[x["id"].split("#")[0]]]
                f.write("\t".join(row + ["synthetic note"]) + "\n")
    run([os.path.join(SCRIPTS, "aggregate.py"), rundir])
    return open(os.path.join(rundir, "aggregate.txt")).read()


def main():
    with tempfile.TemporaryDirectory() as root:
        sessions, tags = build(root)
        rundir = os.path.join(root, "metrics", "2027-01-10")
        data = os.path.join(rundir, "data")
        extract = [os.path.join(SCRIPTS, "extract.py"), "--start", "2027-01-01", "--end", "2027-01-10",
                   "--projects", tags, sessions, data]
        bad_map = os.path.join(root, "bad-map.tsv")
        open(bad_map, "w").write("third\t/synthetic/ws\n")
        check("extract: a tag that is not a metric tag fails",
              fails(extract[:5] + ["--projects", bad_map] + extract[7:-1] + [os.path.join(root, "y")]), True)
        check("extract: impossible date fails",
              fails(extract[:4] + ["2027-02-30"] + extract[5:-1] + [os.path.join(root, "x")]), True)
        run(extract)
        check("extract: a second extract to the same folder fails", fails(extract), True)

        # ---- Extract ----
        recs = jsonl(os.path.join(data, "records.jsonl"))
        by_text = {r["text"]: r for r in recs}
        meta = json.load(open(os.path.join(data, "meta.json")))
        check("period tag", {r["period"] for r in recs}, {"2027-01-01..2027-01-10"})
        check("period filter: kept user texts", sorted(by_text),
              sorted(list(R_LABELS) + ["Q1 yes. Q2 yes, but why small", "Q1 yes (old round)"]))
        check("forked copy: copied user messages removed", meta.get("user-dup"), 5)
        check("forked copy: copied dialog removed", meta.get("ask-calls-dup"), 1)
        check("project tag map (prefix with a trailing slash)",
              {r["project"] for r in recs if r["sid"] == by_text["start the task"]["sid"]}, {"longhorn"})
        check("project tag: cwd equal to the prefix", by_text["yes to that"]["project"], "longhorn")
        check("project tag: no match is personal", by_text["do the other task"]["project"], "personal")
        check("project tag: prefix boundary", by_text["last message of the period"]["project"], "personal")
        r = by_text["why is that needed"]
        check("marker in the middle of a long agent message", r["markers"], [P1])
        check("cut size of agent text unchanged", ("[...cut 1327 chars...]" in r["prev"], "packet:" in r["prev"]),
              (True, False))
        check("no marker after a short agent message", by_text["does it really occur"]["markers"], [])
        check("marker from question text", by_text["thanks, now do the next thing"]["markers"], [P1])
        check("markers before a free-text answer", by_text["ok, A"]["markers"], [P3])
        check("agent message before START gives no marker",
              by_text["reply after a pre-start packet"]["markers"], [])
        check("all markers since the last human message",
              by_text["ok to the second"]["markers"], [P8 + "#Q1", P8 + "#Q2", P9, P10])
        check("newest marker last (A, B, A in one message)", by_text["yes to that"]["markers"], [P16, P15])
        check("markers past a user entry that is not human",
              by_text["go with it"]["markers"], [P17 + "#Q1", P17 + "#Q2", P18])
        check("markers outside the period not in markers fields",
              [m for m in (P5, P6, P7) if any(m in x["markers"] for x in recs)], [])

        pairs = {s["pid"]: s for s in jsonl(os.path.join(data, "pairs_struct.jsonl"))}
        ids = ["c1#0", "c2#0", "c3#0", "c5#0", "c5#1", "c6#0", "c7#0", "c7#1", "c8#0", "c9#0"]
        check("structured pairs", sorted(pairs), ids)
        check("structured markers", [pairs[k]["markers"] for k in ids],
              [[P1], [P3], [], [P8 + "#Q1"], [P8 + "#Q2"], [P11], [P17 + "#Q1"], [P17 + "#Q2"], [P19], [P19]])
        check("marker in the middle of a long question: text cut, marker kept",
              ("[...cut" in pairs["c6#0"]["question"], "packet:" in pairs["c6#0"]["question"]), (True, False))
        check("structured outcomes", [pairs[k]["outcome"] for k in ids],
              ["agree", "no-decision", "override", "agree", "needs-classification", "no-decision",
               "needs-classification", "needs-classification", "agree", "agree"])
        check("answer after END is no answer", pairs["c6#0"]["status"], "no-result")
        grills = jsonl(os.path.join(data, "grill_rounds.jsonl"))
        check("grilling markers with #Qn; none from a round before START",
              sorted((g["q"], g["markers"]) for g in grills), [(1, []), (1, [P2 + "#Q1"]), (2, [P2 + "#Q2"])])
        openings = {m.split("#")[0] for o in jsonl(os.path.join(data, "openings.jsonl")) for m in o["markers"]}
        check("packet openings in the period", sorted(openings),
              sorted([P1, P2, P3, P4, P8, P9, P10, P11, P12, P13, P15, P16, P17, P18, P19]))
        same = os.path.join(root, "same-period")
        run(extract[:4] + ["2027-01-10T23:59:59.999Z"] + extract[5:-1] + [same])
        check("period tag of an equal END in time form",
              json.load(open(os.path.join(same, "meta.json")))["period"], "2027-01-01..2027-01-10")

        # ---- Batches and labels ----
        batches_cmd = [os.path.join(SCRIPTS, "make_batches.py"), data, "100000", "100000"]
        run(batches_cmd)
        batches = sorted(os.listdir(os.path.join(data, "batches")))
        check("batches (no pilot)", batches, ["G001.jsonl", "R001.jsonl", "S001.jsonl"])
        check("make_batches: a second run fails", fails(batches_cmd), True)
        labels = os.path.join(rundir, "labels")
        os.makedirs(labels)
        for name in batches:
            bpath = os.path.join(data, "batches", name)
            lpath = os.path.join(labels, name.replace(".jsonl", ".tsv"))
            with open(lpath, "w") as f:
                for x in jsonl(bpath):
                    if x["kind"] == "R":
                        rows = [(x["id"],) + R_LABELS[x["user"]]]
                    elif x["kind"] == "S":
                        rows = [(x["id"],) + S_LABELS[x["id"]]]
                    else:
                        rows = [(f"{x['id']}#Q{q['q']}",) + G_LABELS[q["q"]] for q in x["questions"]]
                    for row in rows:
                        f.write("\t".join(row + ("synthetic note",)) + "\n")
            out = run([os.path.join(SCRIPTS, "check_labels.py"), bpath, lpath])
            check(f"check_labels {name}", out.splitlines()[0], "OK")
        bad = os.path.join(root, "bad-labels.tsv")
        rows = open(os.path.join(labels, "R001.tsv")).read().splitlines()
        f0 = rows[0].split("\t")
        rows[0] = "\t".join([f0[0], "xyz"] + f0[2:])  # an unknown label on an existing ID
        open(bad, "w").write("\n".join(rows) + "\n")
        check("check_labels: an unknown label fails",
              fails([os.path.join(SCRIPTS, "check_labels.py"), os.path.join(data, "batches", "R001.jsonl"), bad]),
              True)

        # ---- Redact and token check before aggregation ----
        run([os.path.join(SCRIPTS, "redact_files.py")]
            + [os.path.join(dp, n) for dp, _, ns in os.walk(data) for n in ns if n.endswith(".jsonl")])
        out = subprocess.run(PY + [os.path.join(SCRIPTS, "token_check.py"), data, labels],
                             capture_output=True, text=True)
        check("token check on synthetic data and labels", (out.returncode, out.stdout.splitlines()[-1]),
              (0, "TOTAL 0"))
        if out.returncode:
            print(out.stdout)

        # ---- Aggregate ----
        runs = os.path.join(root, "metrics", "runs.md")
        with open(runs, "w") as f:
            f.write("# Decision metric runs\n\n- 2026-12-22..2026-12-31: older run\n"
                    "- 2027-01-01..2027-01-10: stale line\n- 2027-01-11..2027-01-20: newer run\n")
        with open(os.path.join(labels, "R999.tsv"), "w") as f:  # no batch R999: ignored
            f.write("\t".join([jsonl(os.path.join(data, "batches", "R001.jsonl"))[0]["id"],
                               "revise-work", "-", "-", "-", "stale"]) + "\n")
        aggregate = [os.path.join(SCRIPTS, "aggregate.py"), rundir, "--runs", runs]
        out = run(aggregate)
        agg = open(os.path.join(rundir, "aggregate.txt")).read()
        want_line = ("- 2027-01-01..2027-01-10: human messages 19; follow-up % 31.6; "
                     "packets 10 with a decision, 5 unanswered; follow-ups per packet 0.70; "
                     "marker coverage 6/8 (75%); marked pairs 9 (not sufficient)")
        check("packet counts", "- packets: 15; with a decision: 10; unanswered: 5" in agg, True)
        check("unanswered packets apart (no reply, answer after END, other of two markers)",
              f"- unanswered packets: {P16}, {P4}, {P9}, {P11}, {P12}" in agg, True)
        check("part with 0 follow-ups", "- packets with 0 follow-ups: 4 of 10 (40%)" in agg, True)
        check("free-text answers after more than one marker",
              "(given to the newest marker): 3" in agg, True)
        rows = {}
        for line in agg.splitlines():
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == 5 and cells[0].startswith(("lh-", "other-")):
                rows[cells[0]] = (cells[2], cells[3], cells[4])
        check("packets with a decision", sorted(rows), sorted([P1, P2, P3, P8, P10, P13, P15, P17, P18, P19]))
        check("window: the first decision ends it (dialog asked again)", rows.get(P19), ("a-structured", "0", "-"))
        check("window: structured answer after 2 follow-ups", rows.get(P1),
              ("a-structured", "2", "explain-background 1, verify-existence 1"))
        check("window: grilling round, second label of the answer", rows.get(P2),
              ("b-grilling", "1", "explain-background 1"))
        check("window continues after no-decision", rows.get(P3),
              ("c-free-text", "1", "ask-recommendation 1"))
        check("window: one call with two questions is one answer", rows.get(P8),
              ("a-structured", "1", "explain-background 1"))
        check("window: two follow-up labels in one dialog answer", rows.get(P17),
              ("a-structured", "1", "explain-background 1, verify-existence 1"))
        check("window: newest of two markers takes the answer", rows.get(P10), ("c-free-text", "0", "-"))
        check("window: newest of A, B, A takes the answer", rows.get(P15), ("c-free-text", "0", "-"))
        check("window: answer past a user entry that is not human", rows.get(P18), ("c-free-text", "0", "-"))
        check("window: times with and without milliseconds", rows.get(P13),
              ("c-free-text", "1", "explain-background 1"))
        check("follow-ups by label",
              ["| explain-background | 5 |" in agg, "| verify-existence | 2 |" in agg,
               "| ask-recommendation | 1 |" in agg], [True, True, True])
        check("runs.md line printed (a label file with no batch is ignored)",
              out.strip().splitlines()[-1], want_line)
        want_runs = ["# Decision metric runs", "", "- 2026-12-22..2026-12-31: older run", want_line,
                     "- 2027-01-11..2027-01-20: newer run"]
        check("runs.md: the stale line of the period is replaced in place", open(runs).read().splitlines(),
              want_runs)
        run(aggregate)
        check("runs.md: a second aggregate keeps one line", open(runs).read().splitlines(), want_runs)

        def broken(name, change):
            """Return the error text of aggregate.py on a changed copy of the run folder."""
            copy = os.path.join(root, name)
            shutil.copytree(rundir, copy)
            change(os.path.join(copy, "labels"))
            p = subprocess.run(PY + [os.path.join(SCRIPTS, "aggregate.py"), copy], capture_output=True, text=True)
            return p.returncode != 0 and p.stderr.strip().splitlines()[-1]

        def drop_line(d):
            lines = open(os.path.join(d, "R001.tsv")).read().splitlines()
            open(os.path.join(d, "R001.tsv"), "w").write("\n".join(lines[1:]) + "\n")

        def copy_line(d):
            line = open(os.path.join(d, "R001.tsv")).readline()
            open(os.path.join(d, "S001.tsv"), "a").write(line)

        check("aggregate: an item with no label fails",
              "items with no label: R 1" in (broken("no-label", drop_line) or ""), True)
        check("aggregate: a row with 4 fields fails", "4 fields, want 6" in (broken("bad-row", lambda d: open(
            os.path.join(d, "R001.tsv"), "a").write("r99999\tnew-task\t-\t-\n")) or ""), True)
        check("aggregate: an ID in two label files fails",
              "is also in another label file" in (broken("two-files", copy_line) or ""), True)
        check("aggregate: a batch with no label file fails", "no label file for batch G001" in (
            broken("no-file", lambda d: os.remove(os.path.join(d, "G001.tsv"))) or ""), True)

        # ---- Comparison with the baseline ----
        cmp = tables(agg)
        fu = cmp.get("Follow-up % by project tag", {})
        check("comparison: follow-up % with 95% CI and decision-answer %, by project tag",
              [fu.get(g) for g in ("all", "longhorn", "personal", "P5")],
              [["19", "6", "31.6", "15.4-54.0", "36.8", "2626", "49.8", "47.9-51.7", "19.7"],
               ["10", "3", "30.0", "10.8-60.3", "40.0", "2338", "51.2", "49.2-53.3", "20.4"],
               ["9", "3", "33.3", "12.1-64.6", "33.3", "288", "37.8", "32.4-43.6", "13.9"],
               ["-"] * 5 + ["148", "33.8", "26.7-41.7", "37.2"]])
        w = cmp.get("Follow-ups for each decision (time window of the baseline run)", {})
        check("comparison: follow-ups for each decision with the baseline window",
              [w.get(g) for g in ("(a) + (b)", "(a)", "(b)", "P5")],
              [["10", "3", "0.30", "20", "498", "1.08", "38"],
               ["8", "3", "0.38", "25", "427", "1.16", "40"],
               ["2", "0", "0.00", "0", "71", "0.59", "28"],
               ["-"] * 4 + ["37", "0.41", "30"]])
        ag = cmp.get("Agreement by class, marked (a) + (b) pairs", {})
        check("comparison: agreement by class for marked pairs, with the baseline",
              [ag.get(c) for c in ("scope", "design-approach", "naming", "work-plan", "verification")],
              [["5", "60", "23-88", "not sufficient", "88", "64", "53-73", "yes"],
               ["1", "100", "21-100", "not sufficient", "241", "63", "56-69", "yes"],
               ["1", "100", "21-100", "not sufficient", "23", "74", "54-87", "not sufficient"],
               ["2", "100", "34-100", "not sufficient", "36", "64", "48-78", "yes"],
               ["0", "-", "-", "not sufficient", "85", "71", "60-79", "yes"]])
        check("comparison: all 12 classes of guide v1", sorted(set(ag) - {"class"}),
              sorted(["scope", "design-approach", "naming", "work-plan", "verification", "environment",
                      "vcs-and-publish", "review-response", "test-policy", "process-policy", "doc-content", "other"]))
        mu = cmp.get("Marked against unmarked decided (a) + (b) decisions", {})
        check("comparison: marked against unmarked decided decisions (no cancelled or late answers)",
              [mu.get("marked"), mu.get("unmarked")],
              [["6", "3", "0.50", "33", "9", "78", "45-94", "not sufficient"],
               ["2", "0", "0.00", "0", "2", "50", "9-91", "not sufficient"]])
        check("comparison: marker coverage, equal to the marked and unmarked rows and to runs.md",
              ("- marker coverage: 6 of 8 decided (a) + (b) decisions (75%); baseline: no markers" in agg,
               "marker coverage 6/8 (75%)" in open(runs).read()), (True, True))
        check("comparison: the published baseline value 49.7 is shown",
              "the baseline run summary shows 49.7%; the counts give 49.77%" in agg, True)
        check("comparison: no verdict word",
              any(word in agg.lower() for word in ("better", "worse", "improv")), False)

        def other_guide(name, version_line):
            """Return aggregate.txt of the run with a copy of the scripts whose guide has another version."""
            scripts = os.path.join(root, name, "scripts")
            shutil.copytree(SCRIPTS, scripts)
            guide = os.path.join(scripts, "guide-full.md")
            text = open(guide).read()
            open(guide, "w").write(text.replace("Version: v1.", version_line, 1))
            copy = os.path.join(root, name, "run")
            shutil.copytree(rundir, copy)
            run([os.path.join(scripts, "aggregate.py"), copy])
            return open(os.path.join(copy, "aggregate.txt")).read()

        for name, line, shown in (("guide-v2", "Version: v2.", "v2"), ("guide-v11", "Version: v1.1.", "v1.1"),
                                  ("guide-none", "Guide v1.", "None"), ("guide-bad", "Version: v1..", "None"),
                                  ("guide-two", "Version: v1.\nVersion: v2.", "None"),
                                  ("guide-empty", "Version: v1.\nVersion:", "None"),
                                  ("guide-space", "Version:  v2.", "None")):
            text = other_guide(name, line)
            check(f"comparison: label guide {shown} gives no comparison tables",
                  (f"- label guide {shown} of guide-full.md is not the label guide v1 of the baseline: "
                   "no direct comparison" in text, "### " in text), (True, False))
        suff = tables(sufficiency_case(root))
        check("sufficiency: 30 marked pairs are sufficient, 29 are not; 0 of 5 gives 0-43",
              [suff.get("Agreement by class, marked (a) + (b) pairs", {}).get(c, [])[:4]
               for c in ("scope", "naming", "work-plan", "doc-content")],
              [["30", "100", "89-100", "yes"], ["29", "97", "83-99", "not sufficient"],
               ["5", "0", "0-43", "not sufficient"], ["1", "100", "21-100", "not sufficient"]])
        mu = suff.get("Marked against unmarked decided (a) + (b) decisions", {})
        check("sufficiency: a call with one marked question is one marked decision with all its pairs",
              [mu.get("marked"), mu.get("unmarked")],
              [["4", "0", "0.00", "0", "66", "91", "82-96", "yes"],
               ["0", "0", "-", "-", "0", "-", "-", "not sufficient"]])

        # ---- Show batch ----
        for name in batches:
            path = os.path.join(data, "batches", name)
            ids = [x["id"] for x in jsonl(path)]
            pages = [run([os.path.join(SCRIPTS, "show_batch.py"), path, first, count])
                     for first, count in (("0", "2"), ("2", "1000"))]
            check(f"show_batch {name}: each page shows its own items",
                  [[l.split()[1] for l in page.splitlines() if l.startswith("ID ")] for page in pages],
                  [ids[:2], ids[2:]])
        # ---- Fork times ----
        out = run([os.path.join(SCRIPTS, "fork_times.py"), fork_fixture(root)])
        got = dict(l.split("\t") for l in out.strip().splitlines())
        check("fork_times counts", got, {
            "forked sessions": "3", "parent found by path": "1", "parent found by session id": "1",
            "parent not found": "1", "forks with shared entry ids": "2", "shared entries": "6",
            "shared entries, same time": "4", "shared entries, other time": "1",
            "shared entries, time missing": "1", "shared entries, time before fork start": "4"})
        check("no __pycache__ in the skill folder",
              [d for d, _, _ in os.walk(os.path.dirname(SCRIPTS)) if d.endswith("__pycache__")], [])

    if FAILS:
        print(f"FAILED: {len(FAILS)}")
        sys.exit(1)
    print("PASS")


if __name__ == "__main__":
    main()
