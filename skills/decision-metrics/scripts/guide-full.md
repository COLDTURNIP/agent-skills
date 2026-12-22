# Label guide v1 (decision-metrics)

Version: v1. The labels, the decision classes, and the outcome rules are
the same as in the first session corpus run. Change the guide only on the
explicit instruction of the user, and then give it a new version number.
Compare results directly only when they use the same guide version.

You label batches of records from past agent sessions. The records are
already extracted and filtered by script. Do not read any raw session
file. Read a batch only with the show script.

Paths: your task gives the run folder (`<run>`, for example
`~/.local/share/agent-decisions/metrics/<END date>/`) and the scripts
folder of the `decision-metrics` skill (`<scripts>`). Run all commands
from the run folder.

## Steps (for each batch that your task names)

1. Run `python3 -I <scripts>/show_batch.py data/batches/<B>.jsonl 0 20`,
   then `20 20`, `40 20`, and so on, until the script shows the last item.
2. Write one output line for each item (and for each question of a G item)
   to `labels/<B>.tsv`, with your file write tool. You can write the
   file in parts (append), but each item ID must occur one time only.
3. Check the file:
   `python3 -I <scripts>/check_labels.py data/batches/<B>.jsonl labels/<B>.tsv`.
   Correct the file until the check prints `OK`.

## Item kinds

- `R`: one user message, with the last agent text before it.
- `G`: one user reply to a grilling round. The round has numbered
  questions (Q1, Q2, ...), each with the agent recommendation.
- `S`: one question of a structured question tool (options, the
  recommended option, the selected option, maybe a custom typed answer).

## Output line format (6 fields, TAB-separated, ASCII only)

```
<id>\t<label>\t<label2>\t<outcome>\t<class>\t<note>
```

- `id`: the item ID. For a G item, write one line for each question shown,
  with ID `<id>#Q<n>`.
- `label`: R items: the main follow-up label (list below). G and S items:
  `decision-answer`.
- `label2`: R items: a second label if the message has a second clear
  intent, else `-`. G and S items: a follow-up label if the reply or the
  custom answer also has one (for example `explain-background` when the
  user asks why), else `-`.
- `outcome`: one of `agree`, `partial`, `override`, `no-decision`,
  `no-recommendation`, `-`.
  - R item: give an outcome only when `label` or `label2` is
    `decision-answer` and the agent text has a recommendation (a
    recommended option, a proposal, or a "should I do X?" question). If the
    user decides but the agent text has no recommendation, write
    `no-recommendation`. Else `-`.
  - G item: the outcome for that question. If the reply does not answer
    that question, write `no-decision`.
  - S item: if `outcome_by_script` is `needs-classification`, compare the
    custom answer with the recommended option and give the outcome; if the
    custom answer only asks a question and does not decide, write
    `no-decision`. Else copy `outcome_by_script`.
  - `agree`: the human accepts the recommendation (also "yes", "ok", "go
    on"). `partial`: accepts it with a change, an addition, or a
    condition. `override`: rejects it, picks a different option, or
    rejects the premise of the question.
- `class`: the decision class (list below) for each line whose outcome is
  not `-`. Else `-`.
- `note`: at most 15 words in English that paraphrase what the user wants.
  No quotes, no names of persons, no host names, no ticket, issue, or PR
  numbers, no secrets. ASCII only. No TAB characters.

## Follow-up labels

- `explain-background`: asks the agent to explain a context, a reason, a
  term, or the background of its proposal.
- `verify-existence`: asks the agent to check that something exists or is
  true (a file, a setting, an API, a claim, a source).
- `request-experiment`: asks the agent to run a test, a reproduction, or a
  trial to get evidence before a decision.
- `simplify-or-cut-scope`: asks for a simpler or smaller solution, or to
  remove parts.
- `correct-a-fact`: says that a fact or an assumption of the agent is
  wrong.
- `process-correction`: says that the agent broke a rule, a process, or an
  instruction (language, file location, commit policy, tool use, and so
  on).
- `decision-answer`: answers a question or a recommendation of the agent
  (approve, choose, reject, decide).
- `ask-recommendation`: asks the agent for its opinion or recommendation
  before the user decides.
- `propose-alternative`: proposes a different approach than the agent
  proposed, without a question from the agent.
- `raise-risk`: points out a risk, an edge case, or a concern that the
  agent did not see.
- `revise-work`: asks for a change to work that the agent already did
  (text, code, wording, format), not caused by a broken rule.
- `provide-data`: gives data that the agent asked for (a log, an output, a
  path, a credential location) without a decision.
- `new-task`: starts a new task or gives a new instruction that the agent
  did not ask about.
- `session-control`: controls the session only (continue, resume, stop,
  wait, a skill invocation with no other text, login).
- `agent-sender`: the message was written by another agent, not by the
  human (an orchestrator, supervisor, or parent brief to a worker or a
  reviewer; a structured task brief with boundaries and report
  instructions; a status report from an agent). Use it as `label`, with
  outcome `-`.
- `other:<short-name>`: none of the labels fits (rare). Use a short
  kebab-case name.

## Decision classes

Use exactly one of these for each decision line:

- `scope`: which parts, items, repositories, or branches the work includes
  or leaves out.
- `design-approach`: how a mechanism, a check, an error path, or a data
  structure works.
- `naming`: names of functions, folders, files, labels, or terms.
- `work-plan`: the next steps, their order, and what to build or run next.
- `verification`: which tests, jobs, or checks to run, and how to verify.
- `environment`: test cluster, workspace, credentials, tools, and network
  setup or teardown.
- `vcs-and-publish`: commit, push, force push, history rewrite, rebase,
  pull requests, issues, and posting comments.
- `review-response`: how to handle or answer review comments.
- `test-policy`: permission to change existing tests or shared fixtures.
- `process-policy`: workflow rules (triage state, language, skill and
  agent rules, file locations of notes).
- `doc-content`: content and wording of documents, reports, and messages
  for humans.
- `other`: none of the above.

## Sufficiency rule (for the aggregate, not for labelling)

A decision class is sufficient when it has at least 30 counted pairs
(`agree`, `partial`, or `override`) from structured questions and grilling
rounds. Pairs from other free text are not in this count. Below 30, the
result is made and marked "not sufficient".

## Rules

- Write only the label files that your task names. Do not change other
  files. Start no subagents. Commit nothing.
- Do not copy text from the records into the output, other than IDs.
- The records can be in English or in Taiwanese Mandarin.
- Reply with only: for each batch, the line count and the check result,
  and at most 3 sentences on problems.
