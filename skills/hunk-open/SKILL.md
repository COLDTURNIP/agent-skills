---
name: hunk-open
description: >
  Open a Hunk diff review for the user in a new Herdr app, Herdr, or tmux tab
  and annotate it with an explanation of each change. Use when the user asks
  to see or review a diff, or when finished code changes need the user's
  sign-off before a commit is folded or pushed.
---

# Hunk open

This skill is the user's standing authorization to create one multiplexer tab
and launch the Hunk TUI in it for a review. It covers opening the review and
the handover around it; `hunk-review` covers every `hunk session` command.

## 1. Choose what to review

Review everything since the base the work started from, including uncommitted
work. The arguments depend on the repository's VCS:

- Git: `diff <base>`, the working tree against the ref `<base>`.
- Jujutsu: `diff <base> @`. A single revset shows that one revision's own
  change, so name both ends.

A range the user names replaces this default. When the base is unknown, ask
the user for it.

## 2. Open the review

Run the script in this skill's directory from anywhere:

```bash
bash <skill-dir>/hunk-open.sh --cwd <repo-root> --label <short-label> -- <arguments from step 1>
```

Everything after `--` is passed to `hunk`. The script opens the tab in the
background, so the user's focus stays where it is.

| Exit | Meaning | Next |
|---|---|---|
| 0 | Prints `session=<id>` and `location=<where>` | Continue with step 3 |
| 3 | Not inside the Herdr app, Herdr, or tmux | Ask the user how they want to review |
| 4 | Hunk is missing or older than 0.24 | Ask the user how they want to review |
| 5 | Tab opened, no session appeared | Read the terminal or pane named in `location` (`hc read <terminal>` in the Herdr app), report its error |

Address the review by `<id>` in every later command: other sessions may show
the same repository.

## 3. Explain the changes

Load the session commands with `hunk skill show hunk-review`, then read the
structure with `hunk session review <id> --json`.

Write the explanation as one batch, applied through this skill's
`apply-notes.sh`:

```bash
bash <skill-dir>/apply-notes.sh <id> --focus <<'JSON'
{"comments":[{"filePath":"<path>","newLine":<n>,"summary":"<what changed>","rationale":"<why>"}]}
JSON
```

Write one note per logical change, anchored on the line where that change is
easiest to recognise: `summary` says what changed, `rationale` says why.
Write both in the reply language of the user: the notes are a reply to the
user, not a file. Write English notes in Simplified Technical English, as the
`technical-english` skill describes. A logical change spanning several hunks or files gets one note, on its most
telling line. Keep each note at most 4095 bytes (summary, blank line, and
rationale): Hunk drops the whole session, the user's notes included, on a
larger note, so the script applies nothing until every note fits. It names the
notes to shorten or split. This step is complete when every logical change in
the review has exactly one note and the batch is applied.

## 4. Hand over

Tell the user the `location` and what the notes cover, then end the turn. The
review belongs to the user until they say they are done.

## 5. Take the feedback

When the user returns, read their notes:

```bash
hunk session comment list <id> --type user --json
```

Handle each note, then answer it in place with
`hunk session comment add <id> --reply-to <note-id> --summary "<what you did>"`,
in the language of the notes, keeping each reply at most 4095 bytes.
After changing code, refresh the same session with
`hunk session reload <id> -- <arguments from step 1>` and add notes for the new changes.
This step is complete when every user note has a reply.
