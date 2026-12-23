#!/usr/bin/env python3
"""Print the inbox: the background packets and S1 notices that wait.

Usage:
  python3 -I inbox_scan.py [--inbox-root DIR] [--today YYYY-MM-DD] [PATH ...]

Each PATH is a ticket file, a packet folder, or a glob pattern of them (the
script expands a quoted pattern itself). The project adapter gives the
paths. The script always scans the personal inbox too: each `*.md` file in
each project folder of DIR (default: ~/.local/share/agent-decisions/inbox).

- A packet folder (a directory): each `*.md` file in it is a packet file.
  A packet file with a `## Decision` heading (outside a fenced code block)
  has its answer and is not in the inbox.
- The fields of a packet file are the list lines directly after its title
  line: `- Kind:`, `- Packet:`, `- Decision type:`, `- Severity:`,
  `- Created:` (YYYY-MM-DD), `- Team discussion:`. The question is the
  title line without the `Decision:` prefix and without the marker.
- A ticket file: the script reads only the lines above the first `## `
  heading: the `Status:` line, the `Packet:` lines, and the
  `Previous status:` line (`**Status:**` and `**Status**:` are permitted). It
  gives a `problem` line when these lines do not agree with the packet
  files: a `Packet:` line with no packet file in the scan, a `Packet:` line
  of a packet that has its answer or of an S1 notice, `needs-decision` with
  no `Packet:` line
  or no `Previous status:` line, and a `Packet:` or `Previous status:` line
  with a status that is not `needs-decision`.

Output: one line for each item, with tab-separated fields:
  group, packet ID, decision type, severity, age in days, question, path
Groups, in this order: `notice` (S1 notices), `team` (packets with
`Team discussion: needed`), `packet` (the other packets), `problem`.
In a group, the oldest item is first. A missing value is `-`. A file that
cannot be read gives a `problem` line.

Exit status: 0, also when the inbox is empty; 2 for a usage error or a
path that does not exist. When no PATH matches a file, the script also
prints a warning to stderr (for example, the command ran in the wrong
directory).
"""
import argparse, datetime, glob, os, re, sys
from collections import namedtuple

GROUPS = ["notice", "team", "packet", "problem"]
GLOB_CHARS = re.compile(r"[*?\[]")
FIELD = re.compile(r"^\s*-\s*([A-Za-z][A-Za-z ]*?)\s*:\s*(.*?)\s*$")
TITLE = re.compile(r"^#{1,6}\s+(.*?)\s*$")
MARKER = re.compile(r"\s*\[packet:([^\]\s]+)\]\s*$")
ANSWER = re.compile(r"^##\s+Decision\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
HEADER = re.compile(r"^\**(Status|Packet|Previous status)\**:\**\s*`?([^\s`*]*)")

Item = namedtuple("Item", "group id type severity age question path")


def die(msg):
    print(f"inbox_scan.py: {msg}", file=sys.stderr)
    sys.exit(2)


def read_lines(path):
    """Return the lines of a file, or None when it cannot be read."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return None


def parse_day(text):
    """Return the date of YYYY-MM-DD text, or None."""
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def problem(pid, question, path):
    return Item("problem", pid, "-", "-", None, question, path)


def has_answer(lines):
    fenced = False
    for line in lines:
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced and ANSWER.match(line):
            return True
    return False


def parse_packet(path, lines, today):
    """Return (item, answered) of a packet file.

    The fields are the list lines directly after the title line (blank
    lines between them are permitted). Lines of the packet body below
    them are not fields.
    """
    fields, title = {}, None
    for line in lines:
        if title is None:
            m = TITLE.match(line)
            if m:
                title = m.group(1)
            continue
        if not line.strip():
            if fields:
                break
            continue
        m = FIELD.match(line)
        if not m:
            break
        fields.setdefault(m.group(1).lower(), m.group(2).strip("`"))
    question, marker = "-", None
    if title:
        m = MARKER.search(title)
        if m:
            marker = m.group(1)
            title = title[: m.start()]
        question = re.sub(r"^Decision:\s*", "", title).strip() or "-"
    pid = fields.get("packet") or marker or os.path.splitext(os.path.basename(path))[0]
    if fields.get("kind", "packet").lower() == "notice":
        group = "notice"
    elif fields.get("team discussion", "").lower().startswith("needed"):
        group = "team"
    else:
        group = "packet"
    sev = re.match(r"S[1-4]\b", fields.get("severity", ""))
    day = parse_day(fields.get("created", ""))
    age = None if day is None else max(0, (today - day).days)
    item = Item(group, pid, fields.get("decision type") or "-",
                sev.group(0) if sev else "-", age, question, path)
    return item, has_answer(lines)


def parse_ticket(lines):
    """Return (status, packet IDs, previous status) of a ticket header."""
    status, ids, previous = None, [], None
    for line in lines:
        if line.startswith("## "):
            break
        m = HEADER.match(line)
        if not m:
            continue
        name, value = m.groups()
        if name == "Status" and status is None:
            status = value
        elif name == "Packet" and value:
            ids.append(value)
        elif name == "Previous status" and previous is None:
            previous = value
    return status, ids, previous


def unique(paths):
    """Yield each path once, by its real path."""
    seen = set()
    for p in paths:
        real = os.path.realpath(p)
        if real not in seen:
            seen.add(real)
            yield p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="ticket files, packet folders, or quoted glob patterns of them")
    ap.add_argument("--inbox-root", default=os.path.expanduser("~/.local/share/agent-decisions/inbox"),
                    help="root of the personal inbox (default: %(default)s)")
    ap.add_argument("--today", help="date for the age, YYYY-MM-DD (default: the local date)")
    args = ap.parse_args()
    today = datetime.date.today()
    if args.today:
        today = parse_day(args.today)
        if today is None:
            die(f"--today is not YYYY-MM-DD: {args.today}")

    packet_files, ticket_files, matched = [], [], False
    for arg in args.paths:
        if GLOB_CHARS.search(arg):
            found = sorted(glob.glob(arg))
        elif os.path.exists(arg):
            found = [arg]
        else:
            die(f"path does not exist: {arg}")
        matched = matched or bool(found)
        for p in found:
            if os.path.isdir(p):
                packet_files += sorted(glob.glob(os.path.join(glob.escape(p), "*.md")))
            else:
                ticket_files.append(p)
    if args.paths and not matched:
        print("inbox_scan.py: warning: no path matched a file; only the personal inbox was scanned",
              file=sys.stderr)
    if os.path.isdir(args.inbox_root):
        packet_files += sorted(glob.glob(os.path.join(glob.escape(args.inbox_root), "*", "*.md")))

    items, waiting, answered, notices = [], set(), set(), set()
    for p in unique(packet_files):
        if os.path.isdir(p):
            continue
        lines = read_lines(p)
        if lines is None:
            items.append(problem("-", "cannot read the packet file", p))
            continue
        item, done = parse_packet(p, lines, today)
        ids = {os.path.splitext(os.path.basename(p))[0], item.id}
        if done:
            answered.update(ids)
        elif item.group == "notice":
            notices.update(ids)
            items.append(item)
        else:
            waiting.update(ids)
            items.append(item)

    for p in unique(ticket_files):
        lines = read_lines(p)
        if lines is None:
            items.append(problem("-", "cannot read the ticket file", p))
            continue
        status, ids, previous = parse_ticket(lines)
        if status != "needs-decision":
            if ids or previous:
                items.append(problem(ids[0] if ids else "-",
                                     f"Packet: or Previous status: line with Status: {status or 'none'}", p))
            continue
        if not ids:
            items.append(problem("-", "needs-decision with no Packet: line", p))
        if not previous:
            items.append(problem(ids[0] if ids else "-", "needs-decision with no Previous status: line", p))
        for pid in ids:
            if pid in waiting:
                continue
            if pid in notices:
                items.append(problem(pid, "the Packet: line names an S1 notice, not a packet", p))
            elif pid in answered:
                items.append(problem(pid, "the packet has its decision; restore the previous status", p))
            else:
                items.append(problem(pid, "no packet file found for this Packet: line", p))

    def key(it):
        age = it.age if it.age is not None else -1
        return (GROUPS.index(it.group), -age, it.id, it.path)

    for it in sorted(items, key=key):
        age = str(it.age) if it.age is not None else "-"
        fields = [it.group, it.id, it.type, it.severity, age, it.question, it.path]
        print("\t".join(f.replace("\t", " ") for f in fields))


if __name__ == "__main__":
    main()
