#!/usr/bin/env python3
"""Extract and filter the session corpus for one period. The script uses no model.

Usage: python3 -I extract.py --start <START> --end <END>
           [--projects <file>] <sessions-dir> <out-data-dir>

START and END are a date (YYYY-MM-DD) or a full UTC time. A date means the
end of that day (23:59:59.999Z). A message is in the period if
START < time <= END. Thus the END of the previous run is also the START of
the next run. For the first run, give the install time of decision-packet
as a UTC time.

The script reads the top-level *.jsonl file of each project folder. It
skips the folders of child sessions and tool logs. It reads the files of
all times, because a forked session copies earlier entries. The script
removes the copies first (key: entry ID and time, or tool call ID), and
then it keeps only the messages in the period.

The project tag map (default: ~/.local/share/agent-decisions/metrics/
projects.tsv) has one line for each tag: <tag> TAB <cwd prefix>. The
longest matching prefix sets the tag. With no match, the tag is
"personal". The tags are "longhorn" and "personal", as in the first run.
A line that starts with "#" is a comment.

The script writes these files to a new data folder:
  records.jsonl      one record for each kept user message
  dropped.tsv        counts of dropped user messages by reason
  pairs_struct.jsonl one record for each question of ask/ask_user_question
  grill_rounds.jsonl one record for each question of a grilling round
  openings.jsonl     one record for each agent message with a packet marker
  meta.json          run facts (period, counts by layout and project, and
                     "label_guide": the version of guide-full.md that the
                     classifiers of this run use)
The script stops when guide-full.md has no valid "Version:" line.
The "markers" field holds the packet marker IDs
("<project>-<YYYYMMDD>-<hex>", with "#Qn" for a grilling question). The
script finds them in the full text before it cuts the text, and only in
agent messages of the period. In a record, the newest marker is the last.

From a tool result, the script keeps only the answer of a structured
question (the selected options and the custom answer). It copies no other
tool result content, no thinking, and no attachments. It sends the copied
message text, question text, option labels, and custom answers through
redact(). It does not redact the recommended and the selected option
labels and the marker IDs.

Malformed input does not stop the script. It decodes tool call arguments
that are a JSON string. These structured question calls and questions give
no pair, and the script counts them in meta.json:
  ask-calls-no-id          a call with no call ID
  ask-calls-bad-arguments  a call with no question list in its arguments
  questions-malformed      a question that is not an object
An answer that is not an object, or an empty answer, is no answer: the
item is not a decided item.
"""
import argparse, collections, datetime, json, os, re, sys

DEFAULT_PROJECTS = "~/.local/share/agent-decisions/metrics/projects.tsv"
GUIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guide-full.md")
DEFAULT_TAG = "personal"
METRIC_TAGS = {"longhorn", DEFAULT_TAG}  # the metric tags of the first run
MARKER_RE = re.compile(r"\[packet:([A-Za-z0-9]+-[0-9]{8}-[0-9A-Fa-f]{4})(#Q[0-9]+)?\]")
HARNESS_CMDS = {"model", "exit", "quit", "rename", "resume", "advsor", "advisor",
                "compact", "fork", "tree", "login", "logout", "settings", "reload",
                "new", "clear", "session", "hotkeys", "copy", "export", "share",
                "the", "name", "fast", "thinking"}

SECRET_PATTERNS = [
    r"gh[pousr]_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{20,}",
    r"sk-[A-Za-z0-9_\-]{20,}", r"sk-ant-[A-Za-z0-9_\-]{20,}",
    r"AKIA[0-9A-Z]{16}", r"xox[abprs]-[A-Za-z0-9\-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}",
    r"AIza[0-9A-Za-z_\-]{30,}", r"glpat-[A-Za-z0-9_\-]{20,}", r"tskey-[A-Za-z0-9\-]{20,}",
    r"(?i:password|passwd|secret|token|api[_-]?key|access[_-]?key)['\"]?\s*[:=]\s*['\"]?[^\s'\"]{8,}",
    r"(?i:password|passwd|passphrase|pwd|\u5bc6\u78bc)['\"]?\s*(?:[:=\uff1a]|\u662f|\u70ba)\s*['\"]?[^\s'\",;]{6,}",
    r"(?i:authorization:\s*(?:bearer|basic))\s+[A-Za-z0-9._\-+/=]{8,}",
    r"\b(?=[A-Za-z0-9+/]{40})(?=[A-Za-z0-9+/]*[0-9])(?=[A-Za-z0-9+/]*[A-Z])(?=[A-Za-z0-9+/]*[a-z])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9+/=])",
    r"\b[0-9a-f]{48,}\b", r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)",
]
SECRET_RE = re.compile("|".join(f"(?:{p})" for p in SECRET_PATTERNS))


def redact(s):
    if not s:
        return s
    return SECRET_RE.sub("[REDACTED]", s)


TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})(:\d{2})?(\.\d+)?Z")


def norm_ts(s):
    """Return a UTC timestamp as YYYY-MM-DDTHH:MM:SS.mmmZ, so that strings compare."""
    m = TS_RE.fullmatch(s or "")
    if not m:
        return s or ""
    return m.group(1) + (m.group(2) or ":00") + ((m.group(3) or ".") + "000")[:4] + "Z"


def bound(s):
    """Return a period bound as a normalized UTC timestamp."""
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            datetime.date.fromisoformat(s)
            return s + "T23:59:59.999Z"
        if TS_RE.fullmatch(s):
            datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
            return norm_ts(s)
    except ValueError:
        pass
    sys.exit(f"bad time {s!r}: use YYYY-MM-DD or a UTC time such as 2026-12-22T08:00:00Z")


def guide_version():
    """Return the version of the label guide (for example "v1").

    Return None when the guide has no "Version:" line, more than one, or a
    version that is not "v<number>[.<number>...]".
    """
    with open(GUIDE) as fh:
        lines = [l for l in fh.read().splitlines() if l.startswith("Version:")]
    m = re.match(r"Version: (v\d+(?:\.\d+)*)\.?(?:\s|$)", lines[0]) if len(lines) == 1 else None
    return m.group(1) if m else None


def in_period(ts, start, end):
    return bool(ts) and start < norm_ts(ts) <= end


def load_projects(path):
    """Return the (cwd prefix, tag) pairs of the map, longest prefix first."""
    prefixes = []
    path = os.path.expanduser(path)
    if not os.path.exists(path):
        sys.exit(f"project tag map not found: {path}")
    for n, line in enumerate(open(path), 1):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) != 2 or not f[0].strip() or not f[1].strip().strip("/"):
            sys.exit(f"{path}:{n}: want two fields: <tag> TAB <cwd prefix>")
        if f[0] not in METRIC_TAGS:
            sys.exit(f"{path}:{n}: tag {f[0]!r} is not a metric tag ({', '.join(sorted(METRIC_TAGS))})")
        prefixes.append((os.path.expanduser(f[1]).rstrip("/"), f[0]))
    return sorted(prefixes, key=lambda r: -len(r[0]))


def project_of(cwd, prefixes):
    for prefix, tag in prefixes:
        if cwd == prefix or cwd.startswith(prefix + "/"):
            return tag
    return DEFAULT_TAG


def by_last_occurrence(ids):
    """Return the unique IDs, ordered by their last occurrence."""
    out = {}
    for x in ids:
        out.pop(x, None)
        out[x] = None
    return list(out)


def markers_in(*texts):
    """Return the packet marker IDs in the texts, ordered by the last occurrence."""
    return by_last_occurrence(m.group(1).lower() + (m.group(2) or "")
                              for t in texts for m in MARKER_RE.finditer(t or ""))


def as_list(x):
    """Return x when it is a list. Return an empty list for a malformed value."""
    return x if isinstance(x, list) else []


def str_or_empty(x):
    """Return x when it is a string. Return "" for a missing or malformed value."""
    return x if isinstance(x, str) else ""


def answer_text(x):
    """Return a typed answer that is not empty, or None."""
    return x if isinstance(x, str) and x.strip() else None


def call_arguments(call):
    """Return the arguments of a tool call as an object, or None when they are malformed.

    Some harnesses store the arguments as a JSON string. The script decodes it.
    """
    args = call.get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            return None
    return args if isinstance(args, dict) else None


def questions_of(call):
    """Return the question list of a structured question call, or None when it has none.

    Items of the list can be malformed.
    """
    qs = (call_arguments(call) or {}).get("questions")
    return qs if isinstance(qs, list) else None


def agent_markers(message):
    """Return the marker IDs in the full text and question text of an agent message."""
    texts = [texts_of(message.get("content"))]
    for b in blocks(message):
        if b.get("type") == "toolCall" and b.get("name") in ("ask", "ask_user_question"):
            for q in questions_of(b) or []:
                if isinstance(q, dict):
                    texts.append(str_or_empty(q.get("question")))
    return markers_in(*texts)


def headtail(s, head, tail):
    s = s or ""
    if len(s) <= head + tail + 20:
        return s
    return s[:head] + "\n[...cut " + str(len(s) - head - tail) + " chars...]\n" + s[-tail:]


def texts_of(content):
    if isinstance(content, str):
        return content
    out = []
    for b in content or []:
        if isinstance(b, dict) and b.get("type") == "text":
            out.append(b.get("text") or "")
    return "\n".join(out)


SKILL_RE = re.compile(r"<skill\s+name=\"([^\"]+)\"[^>]*>.*?</skill>", re.S)
SYSREM_RE = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
FILE_RE = re.compile(r"<file\s+name=\"[^\"]*\"[^>]*>.*?</file>", re.S)
REC_RE = re.compile(r"(?i)\brecommend|\u27a1|\u5efa\u8b70|\u63a8\u85a6|\bI suggest|\bI propose")
Q_SPLIT_MARK = re.compile(r"\u2753\s*\*\*Q(\d+)\b")
Q_SPLIT_LINE = re.compile(r"(?m)^\s*\*\*Q(\d+)\b")
REC_SUFFIX = re.compile(r"\s*\((?i:recommended)\)\s*$")


def clean_label(s):
    return REC_SUFFIX.sub("", str_or_empty(s).strip())


def clean_user(text):
    """Return (text, skill, flags)."""
    flags = []
    skill = None
    m = SKILL_RE.search(text)
    if m:
        skill = m.group(1)
        text = SKILL_RE.sub("", text)
        flags.append("skill")
    if SYSREM_RE.search(text):
        text = SYSREM_RE.sub("", text)
        flags.append("sysrem")
    if FILE_RE.search(text):
        text = FILE_RE.sub("[attached file]", text)
        flags.append("file")
    return text.strip(), skill, flags


def drop_reason(raw, text, skill, harness, attribution):
    s = raw.lstrip()
    if s.startswith("<hc"):
        return "hc-message"
    if harness == "old" and attribution not in (None, "user"):
        return "non-user-attribution"
    if harness == "old" and attribution is None:
        return "no-attribution"
    if re.search(r"Handoff from|\bhc send t\d+", text):
        return "agent-handoff-prompt"
    if not text and not skill:
        return "empty"
    m = re.match(r"^/([a-z\-:]+)\s*(.*)$", text, re.S)
    if m and m.group(1) in HARNESS_CMDS:
        return "harness-command"
    return None


def user_drop_reason(entry, harness):
    """Return why a user entry is not a human message, or None for a human message."""
    m = entry["message"]
    raw = texts_of(m.get("content"))
    text, skill, _ = clean_user(raw)
    return drop_reason(raw, text, skill, harness, m.get("attribution"))


def blocks(message):
    """Return the content blocks of a message that are objects."""
    content = message.get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def show_bound(ts):
    """Return a period bound for display: a date for the end of a day."""
    return ts[:10] if ts.endswith("T23:59:59.999Z") else ts


def grill_split(text):
    """Split a grilling round into questions with their recommendation."""
    if "\u27a1" not in text:
        return []
    splitter = Q_SPLIT_MARK if "\u2753" in text else Q_SPLIT_LINE
    parts = splitter.split(text)
    out = []
    # parts: [pre, n1, body1, n2, body2, ...]
    for i in range(1, len(parts) - 1, 2):
        n, body = parts[i], parts[i + 1]
        if "\u27a1" not in body:
            continue
        q, _, rec = body.partition("\u27a1")
        rec = re.split(r"\n\s*---|\u2753", rec.lstrip("\ufe0f "))[0].strip()
        suffix = f"#Q{int(n)}"
        out.append({"q": int(n), "question": headtail(q.strip(), 500, 200),
                    "rec": headtail(rec, 500, 100),
                    "markers": ([x for x in markers_in(body) if x.endswith(suffix)]
                                or [x for x in markers_in(body) if "#Q" not in x]
                                or [x for x in markers_in(text) if x.endswith(suffix)])})
    return out


def main():
    ap = argparse.ArgumentParser(description="Extract the session corpus for one period.")
    ap.add_argument("--start", required=True, help="previous END, or the first START")
    ap.add_argument("--end", required=True, help="last full day before the run")
    ap.add_argument("--projects", default=DEFAULT_PROJECTS, help="project tag map file")
    ap.add_argument("src", help="sessions folder")
    ap.add_argument("outdir", help="output data folder")
    a = ap.parse_args()
    src, outdir = a.src, a.outdir
    START, END = bound(a.start), bound(a.end)
    if START >= END:
        sys.exit(f"START ({START}) must be before END ({END})")
    if os.path.exists(os.path.join(outdir, "records.jsonl")):
        sys.exit(f"{outdir} has an extract already: use a new run folder")
    period = f"{show_bound(START)}..{show_bound(END)}"
    tag_rows = load_projects(a.projects)
    guide = guide_version()
    if guide is None:
        sys.exit(f"{GUIDE}: want exactly one line 'Version: v<number>[.<number>...]', the label guide version")
    os.makedirs(outdir, exist_ok=True)
    files = []
    for folder in sorted(os.listdir(src)):
        fp = os.path.join(src, folder)
        if not os.path.isdir(fp):
            continue
        harness = "current" if folder.startswith("--") else "old"
        for name in os.listdir(fp):
            if name.endswith(".jsonl"):
                files.append((name[:24], os.path.join(fp, name), harness))
    files.sort()
    seen = set()
    seen_calls = set()
    openings = []
    dropped = collections.Counter()
    meta = collections.Counter()
    recs, pairs, grills = [], [], []
    sess_no = 0
    for _, path, harness in files:
        entries = []
        with open(path, errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except Exception:
                    e = None
                if isinstance(e, dict):
                    entries.append(e)
                else:
                    meta["bad-lines"] += 1
        hdr = next((e for e in entries if e.get("type") == "session"), None)
        if not hdr:
            meta["no-header"] += 1
            continue
        cwd = hdr.get("cwd") or ""
        project = project_of(cwd, tag_rows)
        sess_no += 1
        sid = "s%04d" % sess_no
        meta["sessions-read"] += 1
        n_before = len(recs) + len(pairs)
        byid = {e.get("id"): e for e in entries if e.get("id")}
        results = {}
        for e in entries:
            m = e.get("message")
            if isinstance(m, dict) and m.get("role") == "toolResult":
                results[m.get("toolCallId")] = (e, m)
        base = {"sid": sid, "period": period, "project": project, "harness": harness}

        # Source (a): structured questions.
        for e in entries:
            m = e.get("message")
            if not (isinstance(m, dict) and m.get("role") == "assistant"):
                continue
            for b in blocks(m):
                if not (b.get("type") == "toolCall" and b.get("name") in ("ask", "ask_user_question")):
                    continue
                ts = e.get("timestamp") or ""
                cid = b.get("id")
                if not isinstance(cid, str) or not cid:
                    # No call ID: the answer and the copies of a fork are
                    # not known. Count the call (a fork counts it again).
                    # Its question markers still open a packet, which then
                    # has no structured answer.
                    if in_period(ts, START, END):
                        meta["ask-calls-no-id"] += 1
                    continue
                if cid in seen_calls:
                    meta["ask-calls-dup"] += 1
                    continue
                seen_calls.add(cid)
                if not in_period(ts, START, END):
                    continue
                meta["ask-calls " + harness] += 1
                if questions_of(b) is None:
                    meta["ask-calls-bad-arguments"] += 1
                res = results.get(cid)
                if res and not in_period(res[0].get("timestamp"), START, END):
                    res = None  # the answer is not in the period
                    meta["results-outside-period"] += 1
                pairs.extend(struct_pairs(b, res, base, ts, harness, meta))

        # Packet openings: each agent message in the period with a marker,
        # for each session (a fork has its own openings).
        for e in entries:
            m = e.get("message")
            if not (isinstance(m, dict) and m.get("role") == "assistant"):
                continue
            ts = e.get("timestamp") or ""
            found = agent_markers(m)
            if found and in_period(ts, START, END):
                openings.append(dict(base, ts=ts, markers=found))

        # User messages.
        for e in entries:
            m = e.get("message")
            if not (e.get("type") == "message" and isinstance(m, dict) and m.get("role") == "user"):
                continue
            key = (e.get("id"), norm_ts(e.get("timestamp")))
            if key in seen:
                meta["user-dup"] += 1
                continue
            seen.add(key)
            ts = e.get("timestamp") or ""
            if not in_period(ts, START, END):
                continue
            raw = texts_of(m.get("content"))
            text, skill, flags = clean_user(raw)
            reason = drop_reason(raw, text, skill, harness, m.get("attribution"))
            if reason:
                dropped[reason] += 1
                continue
            # Walk back to the previous user message. The cut text and the
            # counts stop there, as in the first run. The markers continue
            # past user entries that are not human messages (for example
            # agent status messages), up to the previous human message.
            n_tools, prev_text, had_ask, prev_in_period = 0, "", False, False
            found = []  # marker lists of the agent messages in the period, newest first
            past_user = False
            cur = byid.get(e.get("parentId"))
            hops = 0
            while cur is not None and hops < 20000:
                hops += 1
                cm = cur.get("message")
                if isinstance(cm, dict):
                    if cm.get("role") == "user":
                        if user_drop_reason(cur, harness) is None:
                            break
                        past_user = True
                    if cm.get("role") == "assistant":
                        in_p = in_period(cur.get("timestamp"), START, END)
                        if in_p:
                            found.append(agent_markers(cm))
                        if not past_user:
                            for bb in blocks(cm):
                                if bb.get("type") == "toolCall":
                                    n_tools += 1
                                    if bb.get("name") in ("ask", "ask_user_question"):
                                        had_ask = True
                            if not prev_text:
                                prev_text = texts_of(cm.get("content")).strip()
                                prev_in_period = in_p
                cur = byid.get(cur.get("parentId"))
            markers = by_last_occurrence(x for f in reversed(found) for x in f)  # newest last
            rid = "r%05d" % (len(recs) + 1)
            rec = dict(base, rid=rid, ts=ts, skill=skill, flags=flags,
                       steering=bool(m.get("steering")), n_tools=n_tools,
                       after_ask=had_ask,
                       prev_has_rec=bool(REC_RE.search(prev_text)),
                       text=redact(headtail(text, 1800, 700)),
                       prev=redact(headtail(prev_text, 700, 800)),
                       text_len=len(text), markers=markers)
            recs.append(rec)
            for g in grill_split(prev_text):
                grills.append(dict(base, rid=rid, ts=ts, q=g["q"],
                                   question=redact(g["question"]), rec=redact(g["rec"]),
                                   reply=redact(headtail(text, 2500, 500)),
                                   markers=g["markers"] if prev_in_period else []))
        if len(recs) + len(pairs) > n_before:
            meta[f"sessions {harness} {project}"] += 1
            if hdr.get("parentSession"):
                meta["sessions-forked"] += 1
    with open(os.path.join(outdir, "records.jsonl"), "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
    with open(os.path.join(outdir, "pairs_struct.jsonl"), "w") as f:
        for r in pairs:
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
    with open(os.path.join(outdir, "grill_rounds.jsonl"), "w") as f:
        for r in grills:
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
    with open(os.path.join(outdir, "openings.jsonl"), "w") as f:
        for r in openings:
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
    with open(os.path.join(outdir, "dropped.tsv"), "w") as f:
        for k, v in sorted(dropped.items()):
            f.write(f"{k}\t{v}\n")
    meta["period"] = period
    meta["start"] = START
    meta["end"] = END
    meta["records"] = len(recs)
    meta["struct-questions"] = len(pairs)
    meta["grill-questions"] = len(grills)
    meta["packet-openings"] = len(openings)
    meta["label_guide"] = guide
    with open(os.path.join(outdir, "meta.json"), "w") as f:
        json.dump(dict(sorted(meta.items())), f, indent=1)
    print(json.dumps(dict(sorted(meta.items())), indent=1))
    print("dropped:", dict(dropped))


def outcome_of(rec_set, sel_set, multi):
    if not rec_set:
        return "no-recommendation"
    if not sel_set:
        return "no-decision"
    if multi:
        if sel_set == rec_set:
            return "agree"
        return "partial" if sel_set & rec_set else "override"
    return "agree" if sel_set & rec_set else "override"


def struct_pairs(call, res, base, ts, harness, meta):
    """Return one pair for each question of a call.

    The script skips a question that is not an object, and counts it in
    meta["questions-malformed"]. An answer that is not an object, or an
    empty answer, is no answer.
    """
    qs = questions_of(call) or []
    out = []
    rm = res[1] if res else None
    details = (rm or {}).get("details") if rm else None
    res_ts = res[0].get("timestamp") if res else None
    latency = None
    try:
        from datetime import datetime
        if res_ts and ts:
            f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
            latency = round((f(res_ts) - f(ts)).total_seconds(), 1)
    except Exception:
        pass
    err_text = texts_of((rm or {}).get("content"))[:200] if rm else ""
    for qi, q in enumerate(qs):
        if not isinstance(q, dict):
            meta["questions-malformed"] += 1
            continue
        raw_labels = [str_or_empty(o.get("label")) if isinstance(o, dict) else str(o) for o in as_list(q.get("options"))]
        labels = [clean_label(l) for l in raw_labels]
        multi = bool(q.get("multiSelect") or q.get("multi"))
        question = str_or_empty(q.get("question"))
        if harness == "old":
            r = q.get("recommended")
            rec_set = {labels[r]} if isinstance(r, int) and 0 <= r < len(labels) else set()
        else:
            rec_set = {clean_label(l) for l in raw_labels if REC_SUFFIX.search(l)}
        sel, custom, status = set(), None, "answered"
        if rm is None:
            status = "no-result"
        elif not isinstance(details, dict) or not details:
            status = "cancelled" if re.search(r"(?i)cancel|abort|dismiss", err_text) else "tool-error"
        elif harness == "old":
            if details.get("__synthetic"):
                status = "cancelled"
            else:
                items = as_list(details.get("results")) or ([details] if "question" in details else [])
                it = items[qi] if qi < len(items) else None
                if not isinstance(it, dict):
                    status = "no-result"
                else:
                    sel = {clean_label(s) for s in as_list(it.get("selectedOptions"))}
                    custom = answer_text(it.get("customInput"))
        else:
            if details.get("cancelled"):
                status = "cancelled"
            else:
                ans = [a for a in as_list(details.get("answers"))
                       if isinstance(a, dict) and a.get("questionIndex") == qi]
                if not ans:
                    status = "no-answer"
                else:
                    a = ans[0]
                    if a.get("kind") == "custom":
                        custom = answer_text(a.get("answer"))
                    elif a.get("kind") == "multi":
                        sel = {clean_label(s) for s in as_list(a.get("selected"))}
                    else:
                        sel = {clean_label(a.get("answer"))}
        sel.discard("")
        if status == "answered" and not sel and not custom:
            status = "no-answer"  # an empty answer
        if status in ("cancelled", "no-answer", "no-result"):
            outcome = "no-decision" if rec_set else "no-recommendation"
        elif status == "tool-error":
            outcome = "tool-error"
        elif custom and not sel:
            outcome = "needs-classification" if rec_set else "no-recommendation"
        else:
            outcome = outcome_of(rec_set, sel, multi)
            if custom and outcome != "no-recommendation":
                outcome = "needs-classification"
        header = q.get("header")
        out.append(dict(base, pid=f"{call.get('id')}#{qi}", ts=ts, latency=latency,
                        answer_ts=res_ts,
                        header=redact(header) if isinstance(header, str) else None,
                        question=redact(headtail(question, 500, 200)),
                        options=[redact(l[:150]) for l in labels], multi=multi,
                        recommended=sorted(rec_set), selected=sorted(sel),
                        custom=redact(headtail(custom, 1200, 300)) if custom else None,
                        status=status, outcome=outcome,
                        markers=markers_in(question)))
    return out


if __name__ == "__main__":
    main()
