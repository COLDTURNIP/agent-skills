---
name: decision-metrics
description: >
  Measure the decision workflow on past pi sessions and compare the result
  with the baseline run. Use only when the user asks for a metric run (a
  re-run of the session corpus) or asks about the result of a run.
---

# Decision metrics

A metric run shows how many follow-up questions the user asks before a
decision, with and without a decision packet. It also shows how often the
user agrees with the agent recommendation, for each decision class.
Scripts extract the messages of one period. Subagents classify them.
Another script calculates the tables and puts them next to the baseline.

The user starts each run. This skill gives no reminder and no schedule.

## Terms

- **Baseline run**: the first session corpus run, with the sessions up to
  2026-12-20T23:59Z. Its count tables are in `scripts/baseline.json`
  (counts only, no samples).
- **First re-run**: the first metric run after the install of
  `decision-packet`.
- **Pair**: one question of the agent with an outcome. When the human gave
  no answer, the outcome is `no-decision`, or `no-recommendation` for a
  question with no recommendation. There are three sources:
  - (a) a structured question (`ask_user_question`), one pair for each
    question;
  - (b) a grilling round, one pair for each question of the round;
  - (c) other free text, a decision answer after an agent message.
- **Outcome**: `agree`, `partial` (the user accepts with a change or a
  condition), `override`, `no-decision`, or `no-recommendation`. A counted
  pair has the outcome `agree`, `partial`, or `override`.
- **Agreement rate**: the `agree` pairs divided by the counted pairs, with
  the 95% Wilson interval.
- **Agent-sender message**: a user message that another agent wrote. It is
  not a human decision and not a follow-up.
- **Follow-up label**: one of these ten labels of label guide v1:
  `explain-background`, `verify-existence`, `request-experiment`,
  `simplify-or-cut-scope`, `correct-a-fact`, `process-correction`,
  `ask-recommendation`, `propose-alternative`, `raise-risk`, and
  `revise-work`. The other labels of the guide are not follow-ups.
- **Follow-up %**: the part of human messages that have a follow-up label
  as the main or the second label. A grilling reply counts as
  `decision-answer` with no second label, as in the baseline run.
- **Packet marker** (marker): `[packet:<project>-<YYYYMMDD>-<4 hex>]`, with
  an optional `#Qn`, from `decision-packet`. One marker ID (without `#Qn`)
  is one packet.
- **Packet window**: the messages of one session from the first agent
  message with a marker to the decision answer for that marker. After a
  `no-decision` answer, the window continues to the next answer.
- **Follow-ups per packet**: the follow-up messages in the packet windows,
  divided by the packets with a decision. The second label of the
  decision answer also counts. When the answer of one packet has more than
  one dialog call, each call with a follow-up label is one follow-up
  message. The script counts the packets with no answer separately.
- **Window decision**: an (a) call with an item that is not a tool error,
  or a (b) grilling reply. The baseline run used these decisions for the
  follow-ups for each decision.
- **Decided item**: an item with the outcome `agree`, `partial`,
  `override`, or `no-recommendation`. A structured question item also
  needs an answer in the period.
- **Decided decision**: a window decision with a decided item. The marker
  coverage and the marked and unmarked rows use these decisions.
- **Marker coverage**: the part of the decided decisions that have a
  marker on a decided item.
- **Label guide v1**: `scripts/guide-full.md`. It has the labels, the
  classes, the outcome rules, and the sufficiency rule of the baseline run.
- **Sufficiency rule**: a class is sufficient when it has 30 or more
  counted pairs from sources (a) and (b). Below 30, the script gives the
  result with the mark "not sufficient".

## Rules

- No agent reads a raw session file. This also applies to you. Only the
  scripts read `~/.pi/agent/sessions/`. Agents read the batch files with
  `scripts/show_batch.py`, and they read the script output.
- In this procedure, run each script with `python3 -I -B`. Then Python
  writes no cache into the skill folder. The classifier commands of the
  guide use `python3 -I`, because `show_batch.py` and `check_labels.py`
  import no local module.
- Classify in subagents. Run at most 3 subagents at the same time.
- Do the aggregation only after the redaction and a token check with 0
  hits. When the token check finds a hit, stop. Correct the redaction. Then
  do the check again.
- Keep the run data in the run folder, with no version control. Never put
  run data into a repository. The scripts delete nothing. Only the user
  deletes old runs.
- Show the comparison as the script writes it. Give no verdict, for
  example "better" or "worse". The user interprets the values.
- Change label guide v1 only on the explicit instruction of the user. Give
  the changed guide a new version number in its `Version:` line. Change
  the lists of `check_labels.py`, `aggregate.py`, and this skill with the
  guide.
- Do not compare the results of two guide versions directly. The extract
  records the guide version of the run in `data/meta.json`
  (`label_guide`). `aggregate.py` gives no comparison in these cases:
  - the version of `guide-full.md` is not the version of the baseline;
  - the version of `guide-full.md` is not the recorded version of the run;
  - the run has no recorded version.
- The classifier sets the decision class from the guide. The "Decision
  type" of a packet does not replace the class.

## Period

A run covers the period (START, END]: the messages after START, up to and
including END.

- END is the last full day before the run. Give it as a date:
  `--end <YYYY-MM-DD>`. A date means the end of that day (23:59:59.999Z).
- START is the END of the previous run. Read the newest period
  `<START>..<END>` in `~/.local/share/agent-decisions/metrics/runs.md`,
  and give its END as `--start`. A date in `--start` also means the end of
  that day. Thus two runs do not overlap.
- For the first re-run, `runs.md` has no period line. START is then the
  install time of `decision-packet`: the UTC time of the line
  `First START: <time>` in `runs.md`. When that line or the file is
  missing, ask the user for this time. Give it as a UTC time, for example
  `--start 2027-01-04T09:30:00Z`.
- For the first re-run, do not give a date in `--start`. A date means the
  end of that day, and the period then does not include the install day.
- The first period starts at the install of `decision-packet`. Thus the
  runs do not include the sessions from 2026-12-21 to that install.
- The extract reads all top-level session files, then it keeps the messages
  of the period. It must read all files to remove the entries that forks
  and resumed sessions copy. A record can keep agent text from before
  START, as context of a message in the period. The period tag
  `<START>..<END>` replaces the phase tags of the baseline run.

## Procedure

Set `S` to the `scripts/` folder of this skill. Set `M` to
`~/.local/share/agent-decisions/metrics`. Set `RUN` to `$M/<END date>`.

1. Check the project tag map `$M/projects.tsv`. Each line has a tag, a
   TAB, and the start of a working directory path. The longest match sets
   the tag. A session with no match gets the tag `personal`. Use only the
   tags `longhorn` and `personal`.
2. On the first re-run only, check the forked sessions:
   `python3 -I -B $S/fork_times.py ~/.pi/agent/sessions`. The script
   decodes each line in memory and keeps only the type, ID, time, and
   parent session of each entry. It prints only counts. Tell the user the
   counts.
   - When "shared entries, other time" or "shared entries, time missing" is
     not 0, stop. The extract can then count copied messages again.
   - When "forked sessions" is 0, there is nothing to check. Continue.
   - The check is not complete when "parent not found" is not 0, or when
     forks exist but "shared entries" is 0. Then tell the user. Continue
     only when the user agrees.
3. Extract: `python3 -I -B $S/extract.py --start <START> --end <END>
   ~/.pi/agent/sessions $RUN/data`. The script stops when the folder has an
   extract already. It records the version of `$S/guide-full.md` in
   `$RUN/data/meta.json`. Do not change the guide before the aggregation
   of the run.
4. Make the batches: `python3 -I -B $S/make_batches.py $RUN/data 110000
   110000`. The two numbers are the characters for each batch. Then do the
   token check: `python3 -I -B $S/token_check.py $RUN/data`. When the
   exit status is not 0 (the last line is not `TOTAL 0`), stop (see "Rules").
5. Classify. Start subagents, at most 3 at the same time. Give each
   subagent a list of batches, about 165 items in total. Give each
   subagent the label guide `$S/guide-full.md`, the run folder, the scripts
   folder, and the batch names. Each subagent writes
   `$RUN/labels/<batch>.tsv`, and checks it with `check_labels.py` until
   the check prints `OK`.
6. Check each label file again: `python3 -I -B $S/check_labels.py
   $RUN/data/batches/<B>.jsonl $RUN/labels/<B>.tsv`.
7. Redact again: run `python3 -I -B $S/redact_files.py` on every `.jsonl`
   file under `$RUN/data`. Then do the token check on the data and the
   labels. The check script gives `TOTAL 0` also for a folder that does
   not exist. Thus run it only after a check of the two folders:
   `test -d $RUN/data && test -d $RUN/labels && python3 -I -B
   $S/token_check.py $RUN/data $RUN/labels`. Continue only when the exit
   status is 0 and the last line is `TOTAL 0`.
8. Aggregate: `python3 -I -B $S/aggregate.py $RUN --runs $M/runs.md`. The
   script stops when an item has no label.
9. Report to the user. Give the `runs.md` line and the "Packet windows"
   part of `$RUN/aggregate.txt`. When the comparison part says "no direct
   comparison" (the label guide versions are different, or the run has no
   recorded version), give that line and no comparison. Else give the
   "Comparison with the baseline" part as the script wrote
   it. Then name the classes with the mark "not sufficient".

To aggregate the same run again, do steps 6 to 9 again in its folder. The
script gives the comparison only when the guide version that the run
recorded, the version of `guide-full.md`, and the baseline version are the
same. A new extract of the same period needs an empty run folder and the
same START and END. Ask the user to move or delete the old folder first.

## Output

- `$RUN/data/`: the extract (`records.jsonl`, `pairs_struct.jsonl`,
  `grill_rounds.jsonl`, `openings.jsonl`, `meta.json`, `dropped.tsv`), the
  `batches/` folder, `dedup.tsv`, and `samples.tsv`.
- `$RUN/labels/`: one label file for each batch.
- `$RUN/aggregate.txt`: the tables. The last part, "Comparison with the
  baseline", has four tables. The first three tables show the baseline
  values next to the values of the run:
  - The follow-up % by project tag, with the 95% interval and the part of
    decision-answer messages. The baseline P5 row (the last phase before
    the packets) has baseline values only.
  - The follow-ups for each window decision, in the time window of the
    baseline run. The window of a decision has the human messages after the
    previous window decision of the session (or the session start) and
    before the question. For a grilling reply, the window stops before the
    reply.
  - The agreement by class for the marked (a) + (b) pairs, with the 95%
    interval and the sufficiency mark.
  The fourth table compares the marked and the unmarked decided decisions
  of the run. It gives their follow-ups for each decision, their counted
  pairs, and their agreement. The baseline has no markers. The marker
  coverage follows the table.
  The follow-ups per packet (part "Packet windows") have no baseline value,
  because the baseline run had no packets.
- `$M/runs.md`: one line for each run. A new aggregation of the same
  period replaces its line. The line has these values:
  - the period and the human messages;
  - the follow-up %;
  - the packets and the follow-ups per packet;
  - the marker coverage and the marked pairs.

## Scripts

The scripts are in `scripts/` and hold no data. `tests/test_pipeline.py`
tests them on synthetic sessions: `python3 -I tests/test_pipeline.py`.

| File | Use |
| --- | --- |
| `extract.py` | Read the sessions, keep the period, find the markers, redact. |
| `make_batches.py` | Make the classification batches. |
| `show_batch.py` | Show a batch to a classifier. |
| `check_labels.py` | Check a label file against guide v1. |
| `redact_files.py` | Redact the data files again. |
| `token_check.py` | Find text that looks like a secret. |
| `aggregate.py` | Make the tables, the comparison, and the `runs.md` line. |
| `fork_times.py` | Check that forks keep the time of the entries that they copy. |
| `guide-full.md` | Label guide v1, for the classifiers. |
| `baseline.json` | The count tables of the baseline run. |