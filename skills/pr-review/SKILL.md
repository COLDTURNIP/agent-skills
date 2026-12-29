---
name: pr-review
description: >
  Review a pull request of another person for the user, who may not know the
  domain: explain the issue and what the pull request does, find the
  problems with finder agents, challenge each finding on a model of another
  family, and write one report with the findings that stand. Use when the
  user asks to review, check, or help with a pull request that is not their
  own, or writes "pr review <link>".
---

# PR review

The user reviews a pull request of a colleague and may not know that part
of the code. You write one report that a reader without the domain can use:
first the issue and the approach of the change, then the findings that
survived a challenge on another model family. You never write to the pull
request: no comment, no review, no label. The user posts what they choose.

Roles: you are the lead. **Finders** are read-only agents that find
problems. A **challenger** is a read-only agent on another model family
that judges the findings. The models of the roles are in the
`## Model roles` section of the user's personal instructions file
(`review-finder`, `review-challenger`, optional `second-finder`). When the
section or a model is missing, ask the user; use no other model.

Rule with no exception: the finder and the challenger of one finding are
of different model families.

## 0. Ask the report language

Before any other step, ask the user which language the report uses: the
explanation of the issue, the approach, the findings, and the questions
for the author. Offer the language of the user's message and the language
of the project as options, and take a third one when the user names it.
Also ask which language the draft comments use when the project language
differs from the report language. Wait for the answer; do not assume it
from the request, from a project rule, or from an earlier session.

Done when the user named the report language and the draft comment
language, and `context.md` of step 1 will record both.

## 1. Read

Collect the material into one scratch directory under `/tmp`, so every
agent reads the same files:

- The pull request: title, body, commits, and the diff without vendored
  and generated files (`gh pr view`, `gh pr diff`, or the `git` commands of
  the host). Note the base and the head commit.
- Each linked issue, with its comments, and a linked design document when
  the pull request or the issue names one.
- The project rules: the `AGENTS.md` or contributing guide of the
  repository at its default branch, and the review standards of the
  project when the project instructions name one.
- A checkout of the head, read only (`git worktree add --detach` or
  `git archive` into the scratch directory).

Done when the scratch directory has the pull request text, the issue
text, the diff, the checkout, and a `context.md` with the base, the head,
the paths, and the two languages of step 0.

## 2. Explain

Write the first part of the report yourself, for a reader who knows
software but not this domain:

- **Issue**: the problem in two or three sentences, who hits it, and what
  happens today. Define each domain term at its first use (a component, a
  state, a protocol name).
- **Approach**: what the pull request changes, in the order a reader
  follows the code, with the file and function of each step. Name the
  design choices the author made and the alternative each one rejects,
  when the issue, the body, or the commits say so.
- **Scope**: what the issue asks for that the pull request does not do,
  and what the pull request does that the issue does not ask for.

Done when a reader can say, from this part alone, what is broken and how
the change fixes it.

## 3. Find

Start one finder agent for each axis, at the same time, on the
`review-finder` model, with the agent tool of the harness and the `model`
field of each task. Each brief names the scratch directory, the head and
the base, the project rules, and forbids GitHub, the web, and other review
notes. Axes:

- **Correctness**: what input, state, timing, failure after a partial
  update, crash point, or version skew makes the change wrong.
- **Spec**: the issue or the design document asks for X; the change does
  Y, part of X, or X plus Z.
- **Standards and shape**: the project rules, and what can go or become
  simpler with no change of behavior.

Report line, one per finding:
`F<n> | <path>:<line at head> | <class> | <what> | <requested change> | <evidence>`.
A finding without a `path:line` and evidence from the code is not a
finding.

When the user asks for it, or the change touches a data path, a
concurrency path, or an upgrade path, also start the `second-finder` on
the correctness axis only.

Done when each agent wrote its file and each line has the form above.
Merge the files into one list, keep the source of each finding outside the
list, and remove exact duplicates.

## 4. Challenge

Give every finding to a challenger of another family than its source: the
findings of the `review-finder` to the `review-challenger`; the findings
of the `second-finder` to the challenger that `## Model roles` names for
its family. One file for each challenger, one finding per line, with no
author and no confidence.

The brief of a challenger (fill the paths):

```text
You are the second reviewer of pull request <owner/repo#n>. A first
reviewer wrote findings. Judge each finding on the code, not on who wrote
it. Work alone, do not ask questions, change no file except your output.

Input (read only these): <findings file>; the checkout at the head
<path>; the diff <path>; the issue and pull request text <path>; the
project rules <path>. No GitHub, no web, no other review notes.

For each finding, read the quoted code yourself and give one verdict:
- confirm: you traced the claim in the code and it holds.
- refute: the code shows that the claim is wrong. Quote the line, the
  type, the invariant, or the guard that makes it wrong.
- no-trigger: the state cannot occur (name the precondition and the code
  that enforces it), the wrong result has no visible effect, or the pull
  request does not touch the behavior.
- smaller-request: the claim holds, and a smaller change than the
  requested one solves it. Name it.
- downgrade: the claim holds but is not worth a review comment.
A refute or a no-trigger without evidence from the code is not allowed:
use confirm then. A realistic runtime state that you cannot disprove (a
node down, a process restart, an upgrade in progress, a stale cache, a
component that fails during an operation) is not a no-trigger.

Then look where the first reviewer did not. Add a new finding only when
it is a blocking defect and you can name the trigger and the wrong
result. Zero new findings is the normal result.

Output: write <output path>: one line for each finding of the input, in
order, then the new findings, then a line with the count of each verdict.
F<n> | <verdict> | <reason, one or two sentences> | <evidence: path:line or quoted code>
N<n> | <path>:<line> | <what: trigger and wrong result> | <requested change> | <evidence>
```

Done when each challenger wrote its file, with one line for each finding
of its input and evidence on each refute and no-trigger.

## 5. Decide

Decide each finding yourself. Read the code again for each verdict that is
not `confirm`.

- Keep a finding when the claim holds in the code. Withdraw it only with
  your own reason from the code (a line, a guard, an invariant, a sentence
  of the issue). "The challenger disagreed" is not a reason.
- When the challenger is wrong and you can show why, keep the finding as
  **contested**, with one sentence on what the challenger said.
- A `smaller-request` that holds replaces the requested change.
- A `downgrade` keeps a finding about a name, a text, or a test; it moves
  the finding to the minor list, not out of the report.
- A new finding of a challenger passes the same check as the others
  before it enters the report.

Done when every finding has one of: kept, kept as contested, minor,
withdrawn with a reason.

## 6. Report

Write `<scratch>/report.md` and give the user its path and the summary.
Sections, in this order:

1. **Issue** and **Approach** and **Scope** from step 2.
2. **Verdict**: one line. Ready to merge, ready after the listed changes,
   or needs a design discussion, with the one finding that decides it.
3. **Findings**: the kept findings, blocking first, then the others, each
   with `path:line`, the trigger and the wrong result, the requested
   change, and the evidence. A contested finding says so and gives the
   challenger's position in one sentence.
4. **Minor**: names, texts, tests, one line each.
5. **Questions for the author**: what the material does not answer and the
   author can answer in one sentence.
6. **Withdrawn**: each withdrawn finding with the reason, one line each.
7. **Draft comments**: for each kept finding, the text the user can paste
   into the pull request, one paragraph per comment, in the draft comment
   language of step 0, with no tool name, no model name, and no role name. The
   user posts them; you do not.
8. **Models**: the model of each role in this run, and the date.

Write the report in the report language of step 0 and the draft comments
in the draft comment language of step 0. State what you did not verify: for example that no agent read a
forbidden source, that the change was not built or run.
