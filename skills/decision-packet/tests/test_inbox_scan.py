#!/usr/bin/env python3
"""Offline test of scripts/inbox_scan.py on a synthetic fixture tree.

Usage: python3 -I tests/test_inbox_scan.py

The test writes ticket files with the status lines, packet files with and
without `Kind: notice` and `Team discussion: needed`, and a personal inbox
in a temporary directory. It runs the script through its command line,
with an override of the inbox root, and checks the lines and their order.
"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "scripts", "inbox_scan.py")
PY = [sys.executable, "-I", "-B"]
TODAY = "2027-01-20"

FAILS = []


def check(name, got, want):
    if got == want:
        print(f"ok   {name}")
    else:
        print(f"FAIL {name}:\n  got  {got!r}\n  want {want!r}")
        FAILS.append(name)


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def packet(pid, question, dtype, created, severity="none", team="none", kind=None):
    head = [f"## Decision: {question} [packet:{pid}]", ""]
    if kind:
        head.append(f"- Kind: {kind}")
    head += [
        f"- Packet: {pid}",
        f"- Decision type: {dtype}",
        f"- Severity: {severity}",
        f"- Created: {created}",
        f"- Team discussion: {team}",
        "- Status file: ticket/demo/issues/01-a.md",
        "",
        "**TL;DR**",
        "- Problem: body lines are not fields.",
        "- Severity: S1 (a body line, not a field)",
        "",
    ]
    return "\n".join(head)


def notice(pid, problem, created):
    return "\n".join([
        f"# Notice: {problem}",
        "",
        "- Kind: notice",
        f"- Packet: {pid}",
        "- Decision type: fix-or-not",
        "- Severity: S1",
        f"- Created: {created}",
        "",
        f"S1 notice: {problem}; evidence now E0; in progress: E2 test; expected: 1 hour.",
        "",
    ])


def ticket(status, packets=(), previous=None, bold=False):
    b = "**" if bold else ""
    lines = ["# 01: Demo ticket", "", f"{b}Status:{b} {status}"]
    lines += [f"{b}Packet:{b} {p}" for p in packets]
    if previous:
        lines.append(f"{b}Previous status:{b} {previous}")
    lines += ["Type: task", "", "## Comments", "", "Packet: lh-20990101-ffff (prose, not a status line)", ""]
    return "\n".join(lines)


def run(args, cwd):
    p = subprocess.run(PY + [SCRIPT] + args, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout.splitlines(), p.stderr


def main():
    tmp = tempfile.mkdtemp(prefix="inbox-scan-test-")
    try:
        ws = os.path.join(tmp, "ws")
        inbox = os.path.join(tmp, "inbox")
        # Ticket folder a: two packets for one ticket, one team discussion.
        write(ws, "ticket/a/issues/01-one.md",
              ticket("needs-decision", ["lh-20270110-a001", "lh-20270112-a002"], "ready-for-agent"))
        write(ws, "ticket/a/packets/lh-20270110-a001.md",
              packet("lh-20270110-a001", "Retry the upload?", "fix-or-not", "2027-01-10",
                     severity="S3 (workaround: retry by hand)", kind="packet"))
        write(ws, "ticket/a/packets/lh-20270112-a002.md",
              packet("lh-20270112-a002", "Add a setting for the limit?", "design-approach", "2027-01-12",
                     team="needed (the roadmap does not cover it)"))
        # S1 notice in the same folder: it does not change the ticket status.
        write(ws, "ticket/a/packets/lh-20270118-a003.md",
              notice("lh-20270118-a003", "possible data loss on resize", "2027-01-18"))
        # An answered packet: not in the inbox.
        write(ws, "ticket/a/packets/lh-20270101-a004.md",
              packet("lh-20270101-a004", "Old question?", "scope", "2027-01-01")
              + "\n## Decision\n\n- Choice: 0\n- Reason: no reason given\n- Date: 2027-01-02\n")
        # Ticket folder b: description.md needs a decision; packet file has
        # no Kind line; ticket b issue 02 is not waiting.
        write(ws, "ticket/b/description.md",
              ticket("needs-decision", ["lh-20270105-b001"], "needs-triage"))
        write(ws, "ticket/b/packets/lh-20270105-b001.md",
              packet("lh-20270105-b001", "Cut the scope to v1?", "scope", "2027-01-05"))
        write(ws, "ticket/b/issues/02-two.md", ticket("ready-for-agent"))
        # Ticket folder d: bold status lines; a grilling question as a
        # background packet (marker with #Q2, file name -Q2); a packet
        # whose body has "## Decision" inside a fenced code block; a
        # Created date in the future (age 0).
        write(ws, "ticket/d/issues/01-z.md",
              ticket("needs-decision", ["lh-20270114-d100#Q2", "lh-20270116-d200"], "ready-for-agent", bold=True))
        write(ws, "ticket/d/packets/lh-20270114-d100-Q2.md",
              packet("lh-20270114-d100#Q2", "Keep the old API?", "scope", "2027-01-14"))
        write(ws, "ticket/d/packets/lh-20270116-d200.md",
              packet("lh-20270116-d200", "Change the file format?", "design-approach", "2027-01-16")
              + "\n```markdown\n## Decision\n\n- Choice: <example>\n```\n")
        write(ws, "ticket/d/packets/lh-20270130-d300.md",
              packet("lh-20270130-d300", "Future date?", "scope", "2027-01-30"))
        # Ticket folder e: a status that was set back while the Packet: and
        # Previous status: lines stayed; an answered grilling packet whose
        # status is not restored; a broken symlink.
        write(ws, "ticket/e/issues/01-p.md", ticket("ready-for-agent", ["lh-20270101-e100"], "ready-for-agent"))
        write(ws, "ticket/e/issues/02-q.md", ticket("needs-decision", ["lh-20270101-e200#Q1"], "needs-triage"))
        write(ws, "ticket/e/packets/lh-20270101-e200-Q1.md",
              packet("lh-20270101-e200#Q1", "Answered grilling question?", "scope", "2027-01-01")
              + "\n## Decision\n\n- Choice: 1\n- Reason: no reason given\n- Date: 2027-01-03\n")
        os.symlink(os.path.join(ws, "ticket/e/nothing.md"), os.path.join(ws, "ticket/e/issues/03-broken.md"))
        os.symlink(os.path.join(ws, "ticket/e/nothing.md"), os.path.join(ws, "ticket/e/packets/lh-20270101-e300.md"))
        # Ticket folder f: "**Status**:" emphasis form; a Packet: line that
        # names an S1 notice.
        write(ws, "ticket/f/issues/01-n.md",
              "# 01: F\n\n**Status**: needs-decision\n**Packet**: lh-20270118-a003\n"
              "**Previous status**: ready-for-agent\n")
        # Ticket folder c: problems (missing packet file, an answered packet
        # with a status that was not restored, no Packet: line).
        write(ws, "ticket/c/issues/01-x.md",
              ticket("needs-decision", ["lh-20270101-c404", "lh-20270101-a004"], "ready-for-agent"))
        write(ws, "ticket/c/issues/02-y.md", ticket("needs-decision"))
        # Personal inbox: a packet and a team-discussion packet of another
        # project, and an S1 notice of a grilling question.
        write(inbox, "myapp/myapp-20270115-d001.md",
              packet("myapp-20270115-d001", "Drop the old flag?", "scope", "2027-01-15"))
        write(inbox, "myapp/myapp-20270102-d002.md",
              packet("myapp-20270102-d002", "Split the module?", "design-approach", "2027-01-02",
                     team="needed (depends on the team plan)"))
        write(inbox, "other/other-20270119-e001-Q2.md",
              notice("other-20270119-e001#Q2", "possible corruption of the index", "2027-01-19"))
        # A file with no fields: the ID comes from the file name.
        write(inbox, "other/other-20270119-e002.md", "# Decision: Bare file?\n\nNo fields.\n")

        args = ["--inbox-root", inbox, "--today", TODAY,
                "ticket/*/description.md", "ticket/*/issues/*.md", "ticket/*/packets/"]
        code, out, err = run(args, ws)
        check("exit status", code, 0)
        check("no stderr", err, "")
        want = [
            "notice\tlh-20270118-a003\tfix-or-not\tS1\t2\tNotice: possible data loss on resize\tticket/a/packets/lh-20270118-a003.md",
            f"notice\tother-20270119-e001#Q2\tfix-or-not\tS1\t1\tNotice: possible corruption of the index\t{inbox}/other/other-20270119-e001-Q2.md",
            f"team\tmyapp-20270102-d002\tdesign-approach\t-\t18\tSplit the module?\t{inbox}/myapp/myapp-20270102-d002.md",
            "team\tlh-20270112-a002\tdesign-approach\t-\t8\tAdd a setting for the limit?\tticket/a/packets/lh-20270112-a002.md",
            "packet\tlh-20270105-b001\tscope\t-\t15\tCut the scope to v1?\tticket/b/packets/lh-20270105-b001.md",
            "packet\tlh-20270110-a001\tfix-or-not\tS3\t10\tRetry the upload?\tticket/a/packets/lh-20270110-a001.md",
            "packet\tlh-20270114-d100#Q2\tscope\t-\t6\tKeep the old API?\tticket/d/packets/lh-20270114-d100-Q2.md",
            f"packet\tmyapp-20270115-d001\tscope\t-\t5\tDrop the old flag?\t{inbox}/myapp/myapp-20270115-d001.md",
            "packet\tlh-20270116-d200\tdesign-approach\t-\t4\tChange the file format?\tticket/d/packets/lh-20270116-d200.md",
            "packet\tlh-20270130-d300\tscope\t-\t0\tFuture date?\tticket/d/packets/lh-20270130-d300.md",
            f"packet\tother-20270119-e002\t-\t-\t-\tBare file?\t{inbox}/other/other-20270119-e002.md",
            "problem\t-\t-\t-\t-\tneeds-decision with no Packet: line\tticket/c/issues/02-y.md",
            "problem\t-\t-\t-\t-\tneeds-decision with no Previous status: line\tticket/c/issues/02-y.md",
            "problem\t-\t-\t-\t-\tcannot read the ticket file\tticket/e/issues/03-broken.md",
            "problem\t-\t-\t-\t-\tcannot read the packet file\tticket/e/packets/lh-20270101-e300.md",
            "problem\tlh-20270101-a004\t-\t-\t-\tthe packet has its decision; restore the previous status\tticket/c/issues/01-x.md",
            "problem\tlh-20270101-c404\t-\t-\t-\tno packet file found for this Packet: line\tticket/c/issues/01-x.md",
            "problem\tlh-20270101-e100\t-\t-\t-\tPacket: or Previous status: line with Status: ready-for-agent\tticket/e/issues/01-p.md",
            "problem\tlh-20270101-e200#Q1\t-\t-\t-\tthe packet has its decision; restore the previous status\tticket/e/issues/02-q.md",
            "problem\tlh-20270118-a003\t-\t-\t-\tthe Packet: line names an S1 notice, not a packet\tticket/f/issues/01-n.md",
        ]
        check("lines and order", out, want)
        check("answered packet not listed as a packet",
              [l for l in out if l.startswith("packet\tlh-20270101-a004")], [])
        check("prose Packet: line below a heading ignored",
              [l for l in out if "lh-20990101-ffff" in l], [])

        # The same packet folder and ticket file twice (from a pattern and
        # as a path): no duplicate lines.
        code, out2, _ = run(args + ["ticket/a/packets", "ticket/c/issues/01-x.md"], ws)
        check("no duplicate lines", out2, want)

        # Only the personal inbox.
        code, out3, _ = run(["--inbox-root", inbox, "--today", TODAY], ws)
        check("personal inbox only", [l.split("\t")[1] for l in out3],
              ["other-20270119-e001#Q2", "myapp-20270102-d002", "myapp-20270115-d001", "other-20270119-e002"])

        # Empty inbox: no output, exit 0. Missing inbox root is not an error.
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        code, out4, err4 = run(["--inbox-root", os.path.join(tmp, "none"), "--today", TODAY, "ticket/*/packets/"], empty)
        check("empty inbox: exit status and output", (code, out4), (0, []))
        check("empty inbox: warning for no match", "no path matched a file" in err4, True)

        # A path with no glob characters that does not exist: exit 2.
        code, out5, err5 = run(["--inbox-root", inbox, "ticket/missing.md"], ws)
        check("missing path exit status", code, 2)
        check("missing path message", "path does not exist: ticket/missing.md" in err5, True)

        # A bad --today value: exit 2.
        code, _, _ = run(["--inbox-root", inbox, "--today", "20270120"], ws)
        check("bad --today exit status", code, 2)
    finally:
        shutil.rmtree(tmp)
    if FAILS:
        print(f"{len(FAILS)} check(s) failed")
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
