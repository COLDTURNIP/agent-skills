---
name: technical-english
description: >
  Write English for human readers in ASD-STE100 Simplified Technical English
  (STE). Use when writing or editing English docs, READMEs, design documents,
  commit messages, pull request or issue text, review notes, reports, or
  English replies to the user, in any project.
---

# Technical English

Write English for human readers in ASD-STE100 Simplified Technical English
(STE). The reader's first language is often not English: when two rules
conflict, choose the text that this reader understands with the least effort.
The specification is
<https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf>. Read it to
check whether a word is approved.

## Scope

- Keep as is: code, identifiers, commands, logs and tool output, quoted text,
  template headings, the Conventional Commit `type(scope):` token, and
  trailers.
- Agent instructions (`AGENTS.md`, `CLAUDE.md`, skills, agent definitions, and
  prompts to other agents) follow `writing-for-agents` when it is available.
- Text in other languages follows the conventions of that language.
- A project's own style guide or template wins for its format and for any rule
  it sets. STE governs the rest of the prose.

## Core rules

Apply these rules to every sentence.

- **One term for one concept.** Use the name from the project's glossary or
  from the code. If a term is new, define it at its first use. After that, use
  the same term each time, and never a synonym. Technical names (products, API
  and resource names, settings, file names) are valid STE words; write them as
  the code writes them.
- **Sentence length.** A procedure sentence has a maximum of 20 words. A
  descriptive sentence has a maximum of 25 words. Each number, identifier,
  code element, and quoted text counts as one word, and text in parentheses
  counts as one word. A paragraph has one topic and a maximum of six sentences.
- **Complete sentences.** Keep articles and the word "that", and write
  "do not", not "don't".
- **One instruction for each sentence.** Write instructions in the imperative.
  Put a condition before its instruction: "If the volume is detached, attach
  it."
- **Active voice.** Name the actor: "The controller deletes the replica", not
  "The replica is deleted". In a description, use the passive voice only when
  the actor is unknown.
- **Verbs for actions.** Use the verb, not a noun made from it: "verify the
  backup", not "perform verification of the backup".
- **Modal verbs.** Use "must" for a requirement, "can" for an ability or a
  possibility, and "will" for a future result. Use "could" only as the past
  tense of "can" for an ability. Do not use "should", "may", "might", or
  "would". For a recommendation, give the instruction and its reason: "Back up
  the volume first. The upgrade can delete data."
- **Important information first.** Give the result before the reason, and the
  instruction before the explanation. Put a warning before the step it applies
  to.

## Preferred rules

Apply these rules when the sentence stays natural. Break one when the result is
unclear or stiff, and keep the core rules.

- Use the simplest common word.
  [references/word-choices.md](references/word-choices.md) lists frequent
  replacements.
- Use simple tenses: present, past, and future. Use the past participle as an
  adjective ("the deleted replica").
- Use lists and tables for sequences, options, and comparisons.
- Write a noun cluster of a maximum of three words. Break a longer cluster with
  a preposition: "the count of failed rebuilds", not "the replica rebuild
  failure count".
- Use a period, not a semicolon: write two sentences.
- Use American English spelling.

## Examples

Commit message body:

> Before: Due to the fact that the replica count was not being validated, it
> was possible for users to create volumes that might never become healthy.
> This change adds validation in order to ensure this cannot happen.
>
> After: The webhook did not validate the replica count, so a user can create a
> volume that never becomes healthy. The webhook now rejects a replica count
> that is larger than the number of nodes.

Procedure:

> Before: In the event that the volume is still attached, it should be
> detached prior to performing the resize operation.
>
> After: If the volume is attached, detach it. Then resize the volume.

Description:

> Before: Snapshots are utilized by the system to facilitate the restoration
> of data, and they can also be leveraged for the creation of backups.
>
> After: The system uses snapshots to restore data. It also uses snapshots to
> create backups.

## Check

Before you finish, examine the new text for each item below, and correct each
finding:

1. A procedure sentence with more than 20 words, or a descriptive sentence with
   more than 25 words.
2. A sentence with more than one instruction.
3. A passive verb ("is deleted", "was created", "be detached").
4. "should", "may", "might", or "would", or "could" that is not the past
   tense of "can".
5. A noun made from a verb, after "perform", "provide", "make", or "do".
6. One concept with two names, or a new term without a definition.
7. A contraction, or a sentence without its articles.

The text is done when no item has a finding, or when a project rule replaces
the STE rule for that finding.
