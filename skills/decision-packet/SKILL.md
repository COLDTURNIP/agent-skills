---
name: decision-packet
description: >
  Prepare each decision question to the user as a decision packet. Use
  before you ask the user for a design, scope, or fix-or-not decision, also
  in a grilling round. Also use when the user answers a packet, and when the
  user tells you to add or change a decision rule.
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
- **Short form**: the small packet for an easy decision, see "Short form".
- **Packet marker** (marker): the plain text `[packet:<ID>]`. The ID is
  `<project tag>-<YYYYMMDD>-<4 hex digits>`, for example
  `[packet:myapp-20261222-a3f9]`. In a grilling round, `#Qn` follows the ID:
  `[packet:myapp-20261222-a3f9#Q3]`.
- **Project tag**: the short name of the project in a packet ID and in a
  precedent.
- **Decision type**: `fix-or-not` (fix a possible problem or not),
  `design-approach` (how to build it), or `scope` (what to build, or when).
- **Severity tier**: S1 critical (data loss or corruption, security, a failed
  or not recoverable upgrade); S2 major (a function fails or is stuck, or the
  behavior is wrong, with no workaround); S3 moderate (as S2, with a
  workaround); S4 minor (cosmetic, a log, document wording). Between two
  tiers, use the higher tier.
- **Evidence level**: how well the evidence shows that the problem exists.
  E0 code reading; E1 quantified analysis; E2 reproduced in a unit or
  integration test; E3 reproduced in an environment near production; E4
  field data with the link from the symptom to the cause.
- **Likelihood**: how often the problem occurs: always, often, rare, or
  unknown.
- **Impact scope**: where the problem occurs: which users, setups, or data.
- **Decision memory** (memory): four layers: the rules (`rules.md`), the
  index (`INDEX.md`, one line for each precedent), the precedents
  (`P-NNN.md`), and the evidence (the items that the precedents link to).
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

1. Read the memory ("Memory read").
2. Make the marker ("Packet marker").
3. Choose the form. Each question of a grilling round is a short-form packet
   ("Grilling rounds"). For a single question, use the short form when its
   three conditions are true ("Short form"). Else, use the full form.
4. Write the packet and ask the user ("Live session").
5. Record each precedent that the packet cites ("Memory write", step 6).
6. When the user decides, write the memory ("Memory write"). This applies
   also when the answer comes in a later turn.

## Packet marker

- Make the ID once for each packet. The random part prevents equal IDs in
  parallel sessions, so use no counter:

  ```bash
  ROOT=$(git rev-parse --show-toplevel 2>/dev/null || jj root)
  TAG=$(basename "$ROOT" | LC_ALL=C tr -cd '[:alnum:]' |
    tr '[:upper:]' '[:lower:]')
  HEX=$(od -An -N2 -tx1 /dev/urandom | tr -d ' \n')
  echo "[packet:${TAG}-$(date +%Y%m%d)-${HEX}]"
  ```

- Project tag: the name of the root directory of the repository, in lower
  case, with letters and digits only (`My_App-2` gives `myapp2`). If the tag
  is empty, stop and ask the user for the project tag.
- The marker goes at the end of the title line of the packet. It also starts
  the `question` text of the `ask_user_question` call.
- Write the marker as plain text, in each language the same. A renderer can
  hide an HTML comment.
- One marker identifies one decision until the user decides. When you ask
  again after a follow-up question of the user, use the same marker.

## Full form

Write the fields in this order. Fields 1 to 12 are mandatory. When a
mandatory field has no content, write "none".

1. `## Decision: <one-line question> [packet:<ID>]`
2. **TL;DR**: 3 lines: the problem, the evidence, the recommendation.
3. **Decision type**: `fix-or-not`, `design-approach`, or `scope`.
4. **Gate block**: only for `fix-or-not`, else "none". Give these lines:
   - Severity: the tier and its reason.
   - Evidence: the highest level reached, how you reached it, and what is
     not verified.
   - Likelihood.
   - Impact scope.
   - "below minimum", when the evidence is below the minimum of the tier.
5. **Background**: the current behavior, for a reader who does not know the
   code. 10 lines or less, with code citations (`path:line`).
6. **Roadmap overlap**: "no roadmap file" when the project has none.
7. **Options**: 3 or less, simplest first. Option
   `0. Do nothing / defer / document only` is always there. Add
   "Evaluate first" when more evidence can change the decision. For each
   option, give the diff size (an estimate in lines) and the number of new
   concepts.
8. **Cost to reviewers**: each new setting, field, state, or concept that a
   reviewer must learn.
9. **Recommendation**: the option number and a one-line reason.
10. **Reversibility**: how easy it is to undo the decision.
11. **Matches precedent**: the ID of a matching precedent (`P-NNN`),
    `differs-from: <ID>` and the factor when the recommendation differs from
    that precedent, or "none".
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

Use the short form for a single question only when all three conditions are
true:

- Reversibility is easy.
- Cost to reviewers is "none".
- The decision is not a `fix-or-not` decision of S1, S2, or S3.

Fields, in this order: the title line with the marker, TL;DR, Options (with
option 0), Recommendation, Matches precedent. 12 lines or less. When
"Memory read" gives a note, add it as the last line. When the user asks for
the full form, write the full form with the same marker.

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

- Make one marker for the round. Each question gets `#Qn` in its marker.
- Each question is a short-form packet.
- A `fix-or-not` question of S1 to S3 also gets the gate block of the full
  form.
- Put up to 4 questions in one `ask_user_question` call. For more questions,
  use more calls, with the same marker and the next `#Qn` numbers.

## Live session

1. Write the packet, in its selected form, in the text of your message.
2. In the same message, call `ask_user_question`:
   - `question`: the marker, the one-line question, and the 3 TL;DR lines.
     The dialog must be clear without the message text. In a grilling round,
     each question starts with its `#Qn` marker.
   - One tool option for each packet option. The label keeps the packet
     number (`0. Do nothing`). The description gives the diff size and the
     number of new concepts of the option.
   - The recommended option is first, with "(Recommended)" at the end of the
     label. The number in the label connects the dialog to the packet.

## Language

- Field headings are in English.
- Field content is in the reply language of the user.
- A file that stores a packet or a precedent is in English, in Simplified
  Technical English (`skill://technical-english`).

## Rules and the question

A rule is an input to the recommendation. A precedent is an input to the
recommendation and to "Matches precedent". Ask the user also when a rule or
a precedent gives the answer. You can act with no question only when the
user wrote a standing authorization for the item in an `AGENTS.md` file.
Do not propose or create a standing authorization: only the user writes it.

## Memory read

The memory is `~/.local/share/agent-decisions/memory/`, a local jj
repository with no remote. Run each jj command for the memory as
`jj -R ~/.local/share/agent-decisions/memory <command>`. Never add a remote.

1. Read `rules.md` in full.
2. Read `INDEX.md`.
3. Open each precedent whose tags or judgment match the question, from any
   project.
4. Use only `active` precedents. For a `superseded` precedent, use the
   precedent of its `superseded-by` field.
5. If `INDEX.md` has more than 150 lines, add this Memory note to the
   packet: "`INDEX.md` has <N> lines (more than 150). A cleanup of the
   decision memory is due." The note does not stop work.

## Memory write

Make one commit for each update in the steps below, with no approval step.

The user decided when the user chose an option (option 0 also), or gave a
custom answer that decides the question. Write no precedent when the user
did not decide: no answer, an Esc, or "ask me later" with no option. A
decision with no packet does not become a precedent.

1. Store: the memory above, with the project tag of the packet.
2. ID: the highest `P-NNN` number plus 1, with at least 3 digits. The first
   ID is `P-001`.
3. Write `P-NNN.md`:

   ```markdown
   # P-NNN: <the judgment, one line>

   - state: active
   - project: <project tag>
   - tags: <class tags, for example error-handling, scope-cut>
   - packet: <the ID, for example myapp-20261222-a3f9 or myapp-20261222-a3f9#Q3>
   - date: <YYYY-MM-DD>
   - cited: 0 (last: none)

   ## Judgment

   <the decision and the reason, as the user gave them>

   ## Evidence summary

   <the facts that the decision used, with code citations>

   ## Evidence link

   <a project path, an item ID, a ticket decision, or an architecture
   decision record>
   ```

   - Make the evidence summary complete without the evidence link, so that
     the precedent stays usable when the link breaks.
   - Use a reference as the evidence link, never a copy of session text.
   - Add `differs-from: <ID> (factor: <the factor>)` when the user decided
     differently from a matching precedent and did not say that it does not
     apply any more. Both precedents stay `active`.
   - Add `supersedes: <old ID>` only when the user says that the old
     precedent does not apply any more. Step 7 updates the old precedent.
   - Add `revisit-when: <trigger>` only when the decision has a clear
     trigger.
4. Add one line to `INDEX.md`:
   `- P-NNN [<tags>] <judgment, one line> (active)`.
5. Commit the two files: `commit -m "P-NNN: add"`.
6. When a packet cites a precedent in "Matches precedent", add 1 to its
   `cited` count and set `last` to the date. Do this when you send the
   packet. Commit: `commit -m "P-NNN: cited"`.
7. For `supersedes`, set `state: superseded` and
   `superseded-by: <new ID>` in the old precedent, and set `(superseded)` in
   its index line. Commit: `commit -m "<old ID>: superseded by <new ID>"`.

## Rules file

- Add or change a rule in `rules.md` only on an explicit instruction of the
  user.
- Before each write, count the lines that the file will have. If the count
  is more than 60, do not write. Send a packet that asks the user which rules
  to merge or remove.
- Commit each change: `commit -m "rules: <short change>"`.
