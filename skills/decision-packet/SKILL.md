---
name: decision-packet
description: >
  Prepare each decision question to the user as a decision packet. Use
  before you ask the user for a design, scope, or fix-or-not decision, also
  in a grilling round and in background work. Also use when the user answers
  a packet, asks for the inbox of packets, or takes an item of the inbox, and
  when the user tells you to add or change a decision rule.
---

# Decision packet

A decision packet gives the user one fixed form for each decision: simple
options, a recommendation, and a packet marker. Each decision of the user
becomes a precedent, and the agent reads the precedents before the next
packet.

## Terms

- **Decision packet** (packet): a decision question in the full form or the
  short form, with one packet marker.
- **Full form**: the complete packet, see "Full form".
- **Short form**: the small packet, see "Short form". "Form selection" tells
  which form a packet uses.
- **Packet ID**: `<project tag>-<YYYYMMDD>-<4 hex digits>`, for example
  `myapp-20261222-a3f9`. Make one packet ID for each single question, and one
  for each grilling round.
- **Packet marker** (marker): the plain text `[packet:<packet ID>]`. In a
  grilling round, each question has a question marker: `#Qn` follows the
  packet ID, for example `[packet:myapp-20261222-a3f9#Q3]`.
- **Marker ID**: the text between `[packet:` and `]`, with its `#Qn`. One
  marker ID identifies one decision.
- **Project tag**: the short name of the project in a packet ID and in a
  precedent.
- **Project adapter** (adapter): a file of a project that gives the project
  values of this skill, see "Project adapter".
- **Decision type**: `fix-or-not` (fix a possible problem or not),
  `design-approach` (how to build it), or `scope` (what to build, or when).
- **Severity tier**: S1 (critical) to S4 (minor), the impact of a possible
  problem, see "Evidence gate".
- **Evidence level**: E0 to E4, how well the evidence shows that the problem
  exists, see "Evidence gate".
- **Likelihood**: how often the problem occurs: always, often, rare, or
  unknown.
- **Impact scope**: where the problem occurs: the versions, setups, and
  conditions that the problem affects.
- **Evidence minimum**: the lowest evidence level at which you ask a
  `fix-or-not` question, for each severity tier.
- **Evidence gate**: the rules that tell you when you can ask a `fix-or-not`
  question, see "Evidence gate".
- **Evidence cost request**: a request to the user to approve the cost of
  more evidence for one item. It is not a packet.
- **S1 notice**: a file with a one-line notice about a possible S1 problem,
  while you get the evidence. It asks for no decision.
- **Background packet**: a packet in a file, for a question that the user
  cannot answer in this session, see "Background packet and stop-work".
- **Work item**: the task, ticket, or issue that the decision is for.
- **Status file**: the file that holds the status of a work item, for
  example a ticket file with a `Status:` line. The adapter tells which file
  it is.
- **Inbox**: the list of the background packets and S1 notices that wait,
  which a scan script makes each time, see "Inbox".
- **Decision memory** (memory): a store of rules and precedents, see
  "Decision memory". The personal memory applies to all projects. A project
  with an adapter also has a project memory.
- **Precedent**: the judgment of one packet decision. Agents use it again
  for the same type of question.
- **Rule**: a general judgment that the user gave as a rule.
- **Ticket decision**: an entry in the decision log of a ticket or a work
  item. It applies only to the scope that it states, and it is the source of
  truth for that item.
- **Standing authorization** (in this skill): a rule that the user writes in
  an `AGENTS.md` file, which lets an agent decide a class of items with no
  question.

## When to use

Prepare a packet before you ask the user to decide a question of a decision
type. This applies also when the user raises the risk or the question first.
Other questions (a fact, a file name, a permission) do not need a packet.

1. If a standing authorization covers the item, decide the item as that
   authorization says, with no packet and no precedent. Only the user writes
   a standing authorization: never propose or create one. Else, continue
   with step 2.
2. Find the adapter ("Project adapter"), then read the memory ("Memory
   read").
3. Make the packet ID ("Packet marker").
4. For a `fix-or-not` decision, use the evidence gate ("Evidence gate").
   Continue with step 5 when the evidence meets the minimum, or when a rule
   of "Below the minimum" tells you to send the packet. While you get
   evidence, or while an evidence cost request waits for the answer, the
   packet waits. Then use step 4 again, unless the procedure stopped
   ("Verification procedure", step 6).
5. Choose the form ("Form selection").
6. Write the packet and ask the user ("Live session"). When the user cannot
   answer in this session, write a background packet ("Background packet
   and stop-work").
7. Update the `cited` count of each precedent that the packet cites
   ("Citations").
8. When the user decides, write the memory ("Memory write"). This applies
   also when the answer comes in a later turn.

A rule is an input to the recommendation. A precedent is an input to the
recommendation and to "Matches precedent". Ask the user also when a rule or
a precedent gives the answer.

## Project adapter

A project can have an adapter file. A line of a project `AGENTS.md` in
your context names that file as the adapter of `decision-packet`. Paths in
the adapter are relative to the directory of that `AGENTS.md`.

- Find the adapter before each use of the memory: a packet, an answer, and
  a rule change.
- No such line: the project has no adapter. Use the defaults of this skill:
  the project tag of "Packet marker", only the personal memory, and "no
  roadmap file".
- If the adapter file is missing, stop and tell the user the path.
- Else, read the adapter before "Memory read". The adapter must give these
  items:
  - the project tag;
  - the project memory: the rules file, the index, the precedent folder,
    the memory repository, and the precedent ID prefix (not `P`);
  - the project test of a judgment ("Memory write").
- If one of these items is missing, stop and tell the user its name.
- The adapter can also give the form of the evidence link ("Memory write"),
  the roadmap file ("Roadmap overlap"), the packet path and the status file
  of a work item ("Background packet and stop-work"), the inbox scan paths
  ("Inbox"), and the evidence items: a project label for each severity tier
  and each likelihood, the E3 environment, the pre-approved and the not
  pre-approved evidence actions, the time budget, cost numbers, the
  experiment child, and the report gate ("Evidence gate", "Verification
  procedure").

## Packet marker

- Make the packet ID with this command. The 4 hex digits are random, so use
  no counter:

  ```bash
  ADAPTER_TAG=''
  ANSWER=''
  norm() { LC_ALL=C tr -cd '[:alnum:]' | tr '[:upper:]' '[:lower:]'; }
  ROOT=$(git rev-parse --show-toplevel 2>/dev/null ||
    jj root 2>/dev/null || true)
  if [ -n "$ADAPTER_TAG" ]; then
    TAG=$(printf '%s' "$ADAPTER_TAG" | norm)
  else
    TAG=$(basename "${ROOT:-/}" | norm)
    [ -n "$TAG" ] || TAG=$(printf '%s' "$ANSWER" | norm)
  fi
  DAY=$(date +%Y%m%d || true)
  HEX=$(od -An -N2 -tx1 /dev/urandom | tr -d ' \n' || true)
  if [ -z "$TAG" ]; then
    echo "no packet ID: empty tag" >&2
  elif [[ $DAY =~ ^[0-9]{8}$ && $HEX =~ ^[0-9a-f]{4}$ ]]; then
    echo "[packet:${TAG}-${DAY}-${HEX}]"
  else
    echo "no packet ID: date '${DAY}', hex '${HEX}'" >&2
  fi
  ```

- Project tag: with an adapter, put the project tag of the adapter in
  `ADAPTER_TAG=''`. Then "empty tag" means that the adapter tag has no
  letter or digit: stop and tell the user.
- With no adapter, the command uses the name of the root directory of the
  repository, in lower case, with letters and digits only (`My_App-2` gives
  `myapp2`). If the command gives "empty tag", stop and ask the user for the
  project tag. Then run the command again with the answer in `ANSWER=''`.
  It applies the same conversion. If the tag is still empty, ask again.
- If the command gives "no packet ID" for the date or the hex digits, stop
  and tell the user.
- Two packets can get the same ID. If the new packet ID is in an earlier
  marker of this session, in a `- packet:` line of a memory, in a
  `cited (<marker ID>)` commit of a memory, or in the name of a file in the
  inbox scan paths or the personal inbox ("Inbox"), make a new ID.
- The marker goes at the end of the title line of the packet. It also starts
  the `question` text of the `ask_user_question` call.
- Write the marker as plain text, in each language the same. A renderer can
  hide an HTML comment.
- One marker identifies one decision until the user decides. When you ask
  again after a follow-up question of the user, use the same marker.

## Form selection

Use the first rule that applies:

1. The user asks for the full form: write the full form with the same
   marker. This applies also to a question of a grilling round.
2. A question of a grilling round: use the short form. A `fix-or-not`
   question of S1, S2, or S3 also gets the gate block of the full form.
3. A single question: use the short form when all three conditions are
   true. Else, use the full form.
   - Reversibility is easy.
   - Cost to reviewers is "none".
   - The decision is not a `fix-or-not` decision of S1, S2, or S3.

## Full form

Write the fields in this order. Fields 1 to 12 are mandatory. When a
mandatory field has no content, write "none".

1. `## Decision: <one-line question> [packet:<marker ID>]`
2. **TL;DR**: 3 lines: the problem, the evidence, the recommendation.
3. **Decision type**: see Terms.
4. **Gate block**: only for `fix-or-not`, else "none". Give the lines of
   "Gate report" ("Evidence gate").
5. **Background**: the current behavior, for a reader who does not know the
   code. 10 lines or less, with code citations (`path:line`). When two
   matching precedents conflict, state the conflict here.
6. **Roadmap overlap**: see "Roadmap overlap".
7. **Options**: 2 or 3, option 0 included, simplest first. Option
   `0. Do nothing / defer / document only` is always there. Add
   "Evaluate first" when more evidence can change the decision. For each
   option, give the diff size (an estimate in lines) and the number of new
   concepts. For each option that is not the recommendation, option 0
   included, give the reason against it: its cost or risk compared with the
   recommendation. The user often does not know the code behind the
   decision.
8. **Cost to reviewers**: each new setting, field, state, or concept that a
   reviewer must learn.
9. **Recommendation**: the option number and a one-line reason. Then, for
   each rules file that you read, its name and the rule that applies, or
   "no rule".
10. **Reversibility**: how easy it is to undo the decision.
11. **Matches precedent**: the ID of each matching `active` precedent, from
    each memory (`P-NNN`, or the project prefix, for example `APP-NNN`), or
    "none". For each precedent from which the recommendation differs, add
    `differs-from: <ID>` and the factor.
12. **Likely questions**: see "Likely questions".
13. **Memory note**: only when "Memory read" gives a note.

Length: 40 lines or less, without the gate block. If the packet is longer,
shorten Background first. Give the path or the code citation of the
details.

Example of the start of a full form:

```markdown
## Decision: Retry the upload on a timeout? [packet:myapp-20261222-a3f9]

**TL;DR**
- Problem: an upload fails on the first network timeout.
- Evidence: E2, a unit test reproduces it (`upload/client_test.go:88`).
- Recommendation: option 1, retry 3 times with backoff.

**Decision type**: fix-or-not
```

## Short form

Fields, in this order: the title line with the marker, TL;DR, Options (with
option 0), Recommendation, Matches precedent. The fields have the content of
the full form.

- Length: 12 lines or less, without the gate block.
- Matches precedent: when two matching precedents conflict, state the
  conflict in this field. The short form has no Background.
- Gate block: only when "Form selection" asks for it. Put it after TL;DR.
- Memory note: when "Memory read" gives a note, add it as the last line.

## Evidence gate

The gate applies only to a `fix-or-not` decision, also when the user raises
the risk. It does not apply to a `design-approach` or a `scope` decision.
Ask the `fix-or-not` question when the evidence meets the minimum of the
tier, or when a rule of "Below the minimum" tells you to send the packet.

### Severity

| Tier | Impact |
| --- | --- |
| S1 critical | Data loss or corruption, a security problem, or a failed upgrade or an upgrade that cannot be recovered. |
| S2 major | A function fails or is stuck, or the behavior is wrong, with no workaround. |
| S3 moderate | As S2, with a workaround. |
| S4 minor | Cosmetic, a log, or document wording. |

- Set the tier and give the reason. Between two tiers, use the higher tier.
- When the adapter gives a project label for the tier, write the label next
  to the tier.
- When the user changes the tier, this is a follow-up question of the same
  packet, not a decision. Keep the marker, use the new tier, and use the
  gate again. In the evidence summary of the precedent, write both tiers,
  for example `severity: S2 (the user); S3 (the agent)`.

### Evidence levels

The levels are in order: E4 is higher than E3, E3 than E2, E2 than E1, and
E1 than E0. A level measures only that the problem exists. Likelihood and
impact scope are separate lines of the gate report.

| Level | Evidence |
| --- | --- |
| E0 | Code reading. |
| E1 | Quantified analysis: an estimate of the timing window or the trigger condition. |
| E2 | Reproduced in a unit test or an integration test. |
| E3 | Reproduced in an environment near production; fault injection or an added delay is permitted. The adapter names the environment. |
| E4 | Field data (for example a support bundle or a user report), with the link from the symptom to the cause. |

The next level is the lowest level above the current level that an
available method or environment can give.

### Minimum

| Tier | Evidence minimum |
| --- | --- |
| S1 | E3. |
| S2 | E2. For a race that a test cannot reproduce reliably: E1 with a likelihood estimate. |
| S3 | E1, with the likelihood and the workaround. |
| S4 | E0. The default recommendation is option 0. |

### S1 notice

- When the tier is S1 and the evidence is below E3, write an S1 notice
  before you get more evidence or send an evidence cost request. Write no
  notice for S2, S3, or S4.
- Path: the folder of the packet file ("Background packet and stop-work",
  step 2).
- File name: `<packet ID>.md`. In a grilling round, `<packet ID>-Q<n>.md`,
  so that each question has its own notice.
- A notice does not change the status of the work item.
- Content, in English:

  ```markdown
  # Notice: <the problem, one line>

  - Kind: notice
  - Packet: <marker ID>
  - Decision type: fix-or-not
  - Severity: S1
  - Created: <YYYY-MM-DD>

  S1 notice: <the problem>; evidence now <level>; in progress: <the evidence that you get>; expected: <time>.
  ```

- The title line has no marker: the decision starts with the packet.
- Change the last line when the level, the work in progress, or the
  expected time changes. This includes when the work waits for the answer
  to an evidence cost request, and when the user defers the item.
- Remove the notice file when you send the packet of the item, when the
  tier changes from S1, or when the evidence shows that the problem does
  not exist. In the last case, tell the user. A background packet of the
  item has the same file name ("Background packet and stop-work", step 2):
  its packet file replaces the notice file.

### Below the minimum

Use the first rule that applies:

1. Gate skip: the user said "ask me now" or "no more evidence" for this
   item. Send the packet now. The skip applies to this item only.
2. No-change exception: the tier is S3 or S4, and you give the same
   recommendation for each possible result of more evidence. For example,
   you recommend option 0 when the problem exists and when it does not,
   because its only effect is one wrong log line. Send the packet now, and
   give the reason. This rule does not apply to S1 or S2.
3. Cost: the next step needs an approval-gated action or resource, the
   next level is not reachable, or your estimate for the next level is more
   than the remaining time budget. Send an evidence cost request, and wait
   for the answer.
4. Else, get the next level yourself ("Verification procedure"). That
   procedure tells you when to use the gate again.

- A packet below the minimum has the mark "below minimum" with its reason:
  `below minimum (gate skip by the user)`,
  `below minimum (no-change exception: <reason>)`, or
  `below minimum (not reachable: <reason>)`.
- Approval-gated: an action or a resource that the adapter lists as not
  pre-approved, a CI trigger, a shared or paid resource, and each action
  that an `AGENTS.md` rule or a skill gates on the user. Code reading, a
  local analysis, and local tests are pre-approved. The adapter can
  pre-approve more.
- Not reachable: no available method or environment can give a level above
  the current level.
- Time budget: the total agent wall time of the evidence work on one item
  that needs no approval, for all attempts. The default is 60 minutes; the
  adapter can give a different value.

### Evidence cost request

An evidence cost request is a permission question, not a packet: it has no
marker, and its answer gives no precedent.

1. In the text of your message, give the gate report of the item with the
   line `Minimum: below minimum (evidence cost request)`. Then give the
   request:
   - Evidence: the level to get, and the reason for the request: the gated
     action or resource, the estimate against the remaining time budget, or
     why the level is not reachable and what the user can give (for
     example field data or an environment).
   - Steps.
   - Pass and fail criteria.
   - Time limit.
   - Effect: how each result changes the recommendation of the item.
2. In the same message, call `ask_user_question` with these options. Put
   the option that you recommend first, with "(Recommended)":
   - `Approve`: you get the evidence as the request says. When the level
     is not reachable, wait until the user gives what the request names.
   - `Ask me now`: you send the packet now, with the mark
     `below minimum (not reachable: <reason>)` when the level is not
     reachable, else `below minimum (gate skip by the user)`.
   - `Defer`: no evidence work; the item waits.
3. After `Approve`, use only the approved actions and resources, and stop at
   the time limit. For more, send a new request.

### Gate report

The gate block has these lines:

- Severity: the tier, its project label when the adapter gives one, and
  the reason.
- Workaround: the workaround, or "none".
- Evidence: the highest level reached; how you reached it (the path of the
  test, the report, or the bundle); what is not verified.
- Likelihood: the value, and its project label when one applies. For a
  race, also the estimated probability, or "unknown" and the input that is
  missing.
- Impact scope.
- Minimum: "met", or the "below minimum" mark with its reason.

When a `fix-or-not` packet with no gate block (a short form) is below the
minimum, it gives the "below minimum" mark in the evidence line of the
TL;DR.

## Verification procedure

Use this procedure when "Below the minimum" rule 4 tells you to get the next
level, or after the user approves an evidence cost request.

1. Design the experiment for the next level before you run it, and write it
   in your message: the steps, the pass and fail criteria, and the time
   limit. The time limit is in the remaining time budget, or in the time
   limit that the user approved.
2. Run the experiment:
   - Code reading, an analysis, or a local test: run it yourself, or in one
     child.
   - An environment (E3): run it as the adapter says. An experiment that
     changes a cluster or a shared environment goes to one experiment
     child. Use one mutator for each cluster or shared environment: while
     the child runs, only the child changes the environment. With no E3
     environment from the adapter or the user, E3 is not reachable.
   - The brief of the child gives the experiment of step 1, the
     environment, the permitted actions (pre-approved, or approved in the
     request), the path of the report, and the stop triggers (the time
     limit, an action that is not permitted).
3. Get a short report in which each fact has a citation (a file and line,
   a command and its output, or a log path). Before you use a fact, pass
   the report gate of the adapter. When the adapter gives no report gate,
   check the citations of a sample of the facts yourself.
4. For a race, the report answers two questions:
   - Can it occur? For a reproduction, try to make the window occur with
     fault injection or an added delay. Give the result: it occurred, it
     did not occur, or not attempted.
   - How often? The size of the natural window, the frequency of the
     event, and the estimated probability from these two values. When an
     input is not available, write "unknown" and the missing input.
5. Use the result:
   - Analysis: an estimate with its inputs gives E1. This is also true when
     a reproduction of the same item did not occur. For the S2 race
     minimum, the estimate of "How often?" is necessary.
   - Reproduction: reproduced gives the level of the experiment (E2 or E3).
     Not reproduced, or no result at the time limit, does not change the
     level.
   - Field data: the link from the symptom to the cause gives E4.
   - A new attempt (the same or a different experiment) needs its reason.
     It must fit in the remaining time budget or the approved time limit.
6. When the evidence shows that the problem does not exist, tell the user
   and remove the S1 notice. Send no `fix-or-not` packet, and stop this
   procedure.
7. Else, use the gate again.

## Roadmap overlap

The roadmap file lists known future designs of the project, one line for
each. The adapter gives its path and its line format.

- No adapter, or the adapter gives no roadmap file: write "no roadmap
  file".
- The adapter gives a roadmap file that is missing: write "no roadmap file
  (`<path>` is missing)".
- Else, read the file. Compare the area tags and the key words of each item
  line with the question and the options. For each matching line, write
  its title, state, and link. With no match, write "none".
- Change the roadmap file only on an explicit instruction of the user. When
  the file is in a memory repository, make each change as one update
  ("Memory update") with the message `roadmap: <short change>`.

## Likely questions

Answer only the questions that apply, in 1 to 2 lines each. Use 8 lines or
less in total.

1. Real trigger: does the case occur in real use, and on which condition?
2. Assumptions: which assumptions does the option depend on, and what shows
   that they are true?
3. Tests: which tests ran, or will run before merge?
4. Effect: is there a regression, upgrade, or compatibility effect?
5. Approach: why this approach and not another?

## Grilling rounds

These rules apply also when another skill runs the round.

- Each question gets its question marker (Terms), with `n` from 1.
- "Form selection" gives the form of each question.
- Put up to 4 questions in one `ask_user_question` call. For more questions,
  use more calls, with the same packet ID and the next `#Qn` numbers.

## Live session

1. Write the packet, in its selected form, in the text of your message.
2. In the same message, call `ask_user_question`:
   - `question`: the marker, the one-line question, and the 3 TL;DR lines.
     The dialog must be clear without the message text. In a grilling round,
     each question starts with its question marker.
   - One tool option for each packet option. The label keeps the packet
     number (`0. Do nothing`). The description gives the diff size and the
     number of new concepts of the option.
   - The recommended option is first, with "(Recommended)" at the end of the
     label. The number in the label connects the dialog to the packet.

If `ask_user_question` is not available, stop before the packet. Tell the
user that the tool is missing, and refer to the setup steps in the README
of the skill repository.

## Background packet and stop-work

Write a background packet when the user cannot answer in this session:

- You run as a child agent or in the background.
- The user tells you to put the question in the inbox.
- The user says that the item needs a team discussion ("Team discussion").

1. Prepare the packet as "When to use" steps 1 to 5 say. When "Below the
   minimum" tells you to send an evidence cost request, write no packet.
   Give the request ("Evidence cost request", step 1) in your last message.
   Report `needs approval (<marker ID>): <the evidence to get>` as step 6
   says, with no packet marker, and stop the evidence work for the item.
2. Folder of the packet file: the packet path of the adapter for the work
   item. With no adapter, no packet path, or no folder of the work item:
   `~/.local/share/agent-decisions/inbox/<project tag>/`. Create the folder
   when it is missing. File name: `<packet ID>.md`. A question of a
   grilling round keeps its question marker, and its file name is
   `<packet ID>-Q<n>.md`. Background work that has more questions writes
   one background packet for each question, each with its own packet ID.
3. Write the packet file, in English ("Language"). Put the list lines
   directly after the title line, because the scan script reads them:

   ```markdown
   ## Decision: <one-line question> [packet:<marker ID>]

   - Kind: packet
   - Packet: <marker ID>
   - Decision type: <decision type>
   - Severity: <the tier and the reason, or "none">
   - Created: <YYYY-MM-DD>
   - Team discussion: none
   - Status file: <the path of the status file, or "none">

   <the other fields of the selected form, from TL;DR on>
   ```

4. Status file: when the adapter gives a status file for the work item,
   change its status lines. Write them in this plain form, with no Markdown
   emphasis, one after the other:

   ```text
   Status: needs-decision
   Packet: <marker ID>
   Previous status: <the old Status value>
   ```

   When the status is already `needs-decision` (another packet of the item
   waits), add one more `Packet:` line after the last one, and keep the
   `Previous status:` line. With no status file, change no status: the
   packet file is the only record.
5. Update the citations ("Citations"). The packet file is the first send of
   the marker.
6. Report the packet at once. When your brief gives a report command, send
   `needs decision [packet:<marker ID>]: <packet file path>` with it. Else,
   give the same line to the user, in your next message. A child agent then
   ends.
7. Stop-work: after steps 3 and 4, do not write for the item until the
   user decides: no change of code or files, no commit, and no work on one
   of the options. You can continue read-only work for the item (for
   example facts for "Likely questions"), and work that does not depend on
   the item. The answer ("Answer to a background packet") ends the
   stop-work.

## Inbox

The inbox has no list file. Make the list with the scan script each time
that the user asks for it, or before you take an inbox item:

```bash
python3 -I <directory of this skill>/scripts/inbox_scan.py <scan paths>
```

- Scan paths: the inbox scan paths of the adapter. Run the command from the
  directory of the `AGENTS.md` that names the adapter, and quote each
  pattern. With no adapter, give no scan path. The script always scans the
  personal inbox `~/.local/share/agent-decisions/inbox/`.
- Each output line has tab-separated fields: group, packet ID, decision
  type, severity, age in days, question, and path. The groups come in this
  order: `notice` (S1 notices), `team` (team discussion), `packet` (the
  other packets), and `problem`. In each group, the oldest item is first.
- A `problem` line tells about status lines that do not agree with the
  packet files, for example a `Packet:` line with no packet file, or a
  decided packet with a status that is not restored. It also tells about a
  file that cannot be read. Tell the user. For a decided packet, complete
  the answer ("Answer to a background packet", step 1).
- Show the list to the user in the reply language, in the same order. The
  workflow sets no time when the user must look at the inbox.

## Team discussion

- In a background packet, set `- Team discussion: needed (<one-line
  reason>)` when the decision depends on a direction of the team that the
  roadmap file does not cover.
- In a live session, give that reason in the Recommendation of the packet,
  and ask as usual. When the user says that the item needs a team
  discussion, write the packet as a background packet, with its marker and
  this line.
- The status stays `needs-decision`, and the inbox shows the item in the
  `team` group. After the discussion, the user answers the packet as
  "Answer to a background packet" says. A change of the roadmap file needs
  an explicit instruction of the user ("Roadmap overlap").

## Answer to a background packet

Use these steps when the user takes an item of the inbox, or names the
packet ID of a background packet.

1. Read the packet file. If it has a `## Decision` section, the user
   decided before: do not ask again. Do steps 5.2, 6, and 7 if they are not
   complete, then stop.
2. Find the adapter and read the memory ("When to use", step 2).
3. Show the packet again in this session, in the reply language, with its
   original marker. Use the form of the file, or the full form when the
   user asks for it. Then ask as "Live session" says. Make no new packet
   ID. This is not a new citation ("Citations").
4. When the user does not decide ("Memory write"), change nothing. The item
   waits in the inbox.
5. When the user decides:
   1. Add this section at the end of the packet file. The packet file stays
      as evidence.

      ```markdown
      ## Decision

      - Choice: <the option number and label, or the custom answer>
      - Reason: <the reason of the user, or "no reason given">
      - Date: <YYYY-MM-DD>
      ```

   2. Write the memory ("Memory write"). Its step 3 prevents a second
      precedent when you do this step again.
6. Restore the status: in the file of the `- Status file:` line of the
   packet file, remove the `Packet:` line of the marker ID. When no other
   `Packet:` line stays, set `Status:` to the value of `Previous status:`,
   and remove the `Previous status:` line. When the `- Status file:` line
   is "none", there is nothing to restore.
7. Tell the user that the work item can continue. The stop-work of this
   packet ends.

## Language

- Field headings are in English.
- Field content is in the reply language of the user.
- A file that stores a packet or a precedent is in English, in Simplified
  Technical English (`skill://technical-english`).

## Decision memory

The personal memory is `~/.local/share/agent-decisions/memory/`. A project
with an adapter also has a project memory, at the paths of the adapter.
Each memory repository is a local jj repository with no remote. Run each jj
command for a memory as `jj -R <memory repository> <command>`. Never add a
remote, and never push a memory repository.

| Item | Personal memory | Project memory |
| --- | --- | --- |
| Rules file | `rules.md` | the rules file of the adapter |
| Index | `INDEX.md` | the index of the adapter |
| Precedents | `P-NNN.md` | `<prefix>-NNN.md` in the precedent folder of the adapter |

- The prefix of an ID tells its memory: `P` is the personal memory, the
  prefix of the adapter (for example `APP`) is the project memory.
- The evidence is the items that the precedents link to.
- One writer at a time uses a memory repository. There is no lock.
- A `supersedes` or `superseded-by` link joins two precedents of the same
  memory. A move between the two memories is a cleanup step, not in this
  skill.
- A new memory has an empty rules file (or a file with only a title line)
  and an index with only the line `# Index`. This is a valid memory with no
  rules and no precedents.
- A memory is not available when its folder, its jj repository, its rules
  file, or its index is missing, or when a read or a jj command fails. Then
  stop. Tell the user what is missing. For the personal memory, refer to
  the setup steps in the README of the skill repository; for the project
  memory, to the adapter. Do not create or repair a memory.

### Memory update

Each change of a memory repository is one update with one commit: a new
precedent, a citation, a supersession, or a rule change. Do each update in
the memory repository of the changed files, in this order:

1. `describe -m "<message of the update>"`.
2. Change the files of the update.
3. `new`.

A rules file of the adapter that is not in the project memory repository
does not use these steps ("Rules file").

Before each update, and before "Memory read", resume a stopped update in
each memory repository:

1. Run `st` and `log --no-graph -r @ -T 'description'`.
2. If `@` has a description, that update stopped. Compare `diff` with
   that update. If the changes are complete, run `new`. If they are not
   complete and this session has the input of the update (the decision, the
   citation, or the instruction of the user), complete them and run `new`.
   Else, stop and tell the user the message of the stopped update.
3. If `@` has changes but no description, stop. Tell the user that the
   memory has changes of an unknown update.

### Memory read

Read the personal memory. With an adapter, also read the project memory.

1. Resume a stopped update ("Memory update").
2. Search the precedents for lines `- supersedes: <old ID>`. If the old
   precedent of such a line is not `superseded`, a supersession stopped.
   Complete it ("Memory write", step 9). If the old precedent file is
   missing, add a Memory note with the two IDs.
3. Read each rules file in full. When a personal rule and a project rule
   conflict, the project rule applies in the project.
4. Read each index.
5. Open each precedent whose tags or judgment match the question, from each
   memory and from any project. If the file of an index line is missing, do
   not use it, and add a Memory note with its ID.
6. Use only `active` precedents. For a `superseded` precedent, follow its
   `superseded-by` links to the `active` precedent. If the link is missing,
   goes to a missing precedent, or goes back to a precedent of the same
   chain, use no precedent of that chain. Add a Memory note with the IDs.
7. If an index has more than 150 lines, add this Memory note to the
   packet: "`<index path>` has <N> lines (more than 150). A cleanup of the
   decision memory is due." The note does not stop work.

### Citations

Each precedent in Matches precedent is cited, also a `differs-from`
precedent. Update each one time for each marker ID, in the turn in which you
first send the packet with that marker. To send the same marker again (after
a follow-up question, or in the full form) is not a new citation.

1. Resume a stopped update ("Memory update").
2. Find the earlier citations of the marker ID in each memory repository:
   `log --no-graph -r '::@' -T 'description ++ "\n"'`. If a line is
   `<ID>: cited (<marker ID>)`, that precedent has its update.
3. For each other cited precedent, do one update ("Memory update") in its
   memory repository, with the message `<ID>: cited (<marker ID>)`: add 1
   to its `cited` count, and set `last` to the date.

### Memory write

The user decided when the user chose an option (option 0 also), or gave a
custom answer that decides the question. Write a precedent only for a
decided packet. An Esc, no answer, or "ask me later" with no option is not a
decision.

Each step that changes files is one update ("Memory update"), with no
approval step.

1. Resume a stopped update ("Memory update").
2. If the file of an index line is missing, stop and tell the user: the
   check for an existing precedent is not possible.
3. Search the precedents of each memory for the line
   `- packet: <marker ID>`. If a precedent has it, the decision has its
   precedent: write no second precedent, and continue with step 9 if it
   applies.
4. Store: with no adapter, use the personal memory. With an adapter, use
   the project test of the adapter ("Is the judgment also true in a project
   that is not <project>?"). Yes: the personal memory. No: the project
   memory.
5. ID: the prefix of the store, and the highest number of that prefix in
   its index and in its file names, plus 1, with at least 3 digits. The
   first IDs are `P-001` and `<prefix>-001`.
6. Update `<ID>: add`: write `<ID>.md` in the store, with the project tag of
   the packet:

   ```markdown
   # <ID>: <the judgment, one line>

   - state: active
   - project: <project tag>
   - tags: <class tags, for example error-handling, scope-cut>
   - packet: <the marker ID, for example myapp-20261222-a3f9#Q3>
   - date: <YYYY-MM-DD>
   - cited: 0 (last: none)

   ## Judgment

   <the decision and the reason, as the user gave them, or "no reason given">

   ## Evidence summary

   <the facts that the decision used, with code citations>

   ## Evidence link

   <the evidence link, see below>
   ```

   - Make the evidence summary complete without the evidence link, so that
     the precedent stays usable when the link breaks.
   - Evidence link: when the adapter gives a form and the work item has
     the item that the form names, use that form. Else, when the decision
     log of the work item has the ticket decision that records this
     decision, link to it. Else, give a project path (for example the
     packet file of a background packet) or an item ID. You can
     also link to an architecture decision record. Use a reference, never a
     copy of session text.
   - For each matching precedent from which the user decided differently,
     add the line `- differs-from: <ID> (factor: <the factor>)`, when the
     user did not say that it does not apply any more. Both precedents stay
     `active`.
   - When the user says that an old precedent does not apply any more:
     - old precedent in the store of the new one: add the line
       `- supersedes: <old ID>`;
     - old precedent in the other memory: add the line
       `- differs-from: <old ID> (factor: the user said that it does not
       apply any more)`, and tell the user that the old precedent stays
       `active` until a cleanup of the decision memory.
   - Add the line `- revisit-when: <trigger>` only when the decision has a
     clear trigger.
7. In the same update, add one line to the index of the store:
   `- <ID> [<tags>] <judgment, one line> (active)`.
8. For a packet with no `supersedes`, the write is complete.
9. For `supersedes`, check the old precedent first, in the same store. If
   it has `- state: superseded` and `- superseded-by: <new ID>`,
   and its index line has `(superseded)`, the write is complete. If it has
   a different `superseded-by`, stop and tell the user. Else, do the update
   `<old ID>: superseded by <new ID>` in its memory repository: set
   `- state: superseded` and add `- superseded-by: <new ID>` in the old
   precedent, and set `(superseded)` in its index line.

## Rules file

- Add or change a rule only on an explicit instruction of the user.
- Rules file: with no adapter, the personal `rules.md`. With an adapter, a
  change of an existing rule uses the file of that rule. A new rule goes to
  the file that the user names. If the user names no file, ask the user,
  and give the result of the project test ("Memory write", step 4) as the
  proposal. The adapter can give more conditions for a project rule. When a
  project rule cannot meet them, do not write it: tell the user that the
  judgment stays a precedent only.
- First, resume a stopped update ("Memory update").
- If the rules file already has the requested change, the change is done.
- Before each write, count the lines that the file will have. If the count
  is more than 60, do not write. Send a packet that asks the user which rules
  to merge or remove.
- When the user chooses rules to merge or remove, change them. Then count
  again with the original change. If the count is 60 or less, make the
  original change. Else, send a new packet.
- When the user chooses option 0, change no rule, and do not make the
  original change. Tell the user that the original change is not done.
- Make each change of a rules file in a memory repository as one update
  ("Memory update") with the message `rules: <short change>`. Change and
  commit a rules file outside the memory repositories as the adapter says.
  If the adapter does not say how, stop and ask the user.