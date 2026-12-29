# agent-skills

Reusable agent skills for coding agents. Installable skills live in
[`skills/<name>/SKILL.md`](./skills):

- [`ascii-scanner`](./skills/ascii-scanner/SKILL.md): keep every change
  ASCII-only and free of invisible, BiDi, and control characters (Trojan
  Source), in any project. Checks files, file names, added lines, commit
  messages, and pull request titles.
- [`decision-metrics`](./skills/decision-metrics/SKILL.md): measure the
  decision workflow on past pi sessions, when the user starts a run. Scripts
  extract the messages of one period, and subagents classify them. A script
  then gives the follow-ups for each decision packet. It also puts the
  follow-ups for each decision and the agreement by decision class next to
  the baseline run. No agent reads a raw session file.
- [`decision-packet`](./skills/decision-packet/SKILL.md): prepare each
  design, scope, or fix-or-not question to the user as a decision packet. A
  packet has a fixed form, simple options, and a recommendation. The agent
  records each decision as a precedent in a decision memory. A judgment
  that is true only in one project goes to the project memory, when the
  project has an adapter file. Other judgments go to the personal memory.
  The agent reads the memories before the next packet.
- [`hunk-open`](./skills/hunk-open/SKILL.md): open a [Hunk](https://hunk.dev)
  diff review for the user in a new Herdr app, Herdr, or tmux tab, annotate
  it with an explanation of each change, and read the user's review notes
  after the review.
- [`jj-vcs`](./skills/jj-vcs/SKILL.md): Jujutsu (jj) version-control workflow.
- [`pr-review`](./skills/pr-review/SKILL.md): review a pull request of
  another person for a user who may not know the domain. Finder agents
  find the problems, a challenger on another model family judges each
  finding, and one report gives the issue, the approach of the change, and
  the findings that stand. The models of the roles come from a
  `## Model roles` section of the personal instructions file. Nothing is
  posted to the pull request.
- [`technical-english`](./skills/technical-english/SKILL.md): write English
  for human readers in ASD-STE100 Simplified Technical English (STE), in any
  project. Covers docs, commit messages, pull request text, review notes, and
  replies. The skill gives the STE writing rules in its own words. It does not
  copy the ASD-STE100 specification or its dictionary, which are copyright
  ASD.

## Installation

Install from the public GitHub repository:

```bash
npx --yes skills add COLDTURNIP/agent-skills
```

The installer lets you choose which skills to install and which supported agents
to install them for.

To inspect the available skills first:

```bash
npx --yes skills add COLDTURNIP/agent-skills --list
```

To install a specific skill globally without prompts:

```bash
npx --yes skills add COLDTURNIP/agent-skills --skill jj-vcs --global --yes
```

Without `--global`, the installer writes editable skill files into the current
project. With `--global`, it installs the selected skills in the chosen agents'
global skill directories.

### Personal pi setup

The pi setup has no version control. When you configure a new machine for
`decision-packet` and `decision-metrics`, do these steps again:

1. Add the trigger rule to `~/.pi/agent/AGENTS.md`:

   ```markdown
   ## Decisions
   - Before you ask me for a design, scope, or fix-or-not decision, prepare it with `skill://decision-packet`.
   - When you run `skill://retro`, also check the decision work, and only report it: run the inbox scan of `skill://decision-packet` (with the scan paths of the project adapter, if any), and read the newest END in `~/.local/share/agent-decisions/metrics/runs.md` (no period line: use its `First START` line). If the inbox has an item, or 14 days or more passed since that END, propose that I start a new session for it. Do not start the work.
   ```

   The rule covers the preparation of a packet. The skill description,
   which pi always loads, covers the other cases: the answer in a later turn
   and a rule change.

2. Make sure that pi has the `ask_user_question` tool. The
   `npm:@juicesharp/rpiv-ask-user-question` package gives it.
3. Create the personal decision memory, a local jj repository with no
   remote. A project memory is a part of the project setup, not of this
   step. The command stops at the first error. If the memory folder exists,
   the command stops and changes nothing: keep that folder, because it can
   hold your memory.

   If the command stops at a later step, the folder that it made is
   incomplete. Examine that folder. Remove it by hand. Then run the command
   again:

   ```bash
   (
     m=~/.local/share/agent-decisions/memory
     mkdir -p "$(dirname "$m")" &&
       mkdir "$m" &&
       cd "$m" &&
       jj git init &&
       : > rules.md &&
       printf '# Index\n' > INDEX.md &&
       jj commit -m "memory: create"
   )
   ```

4. For `decision-metrics`, create the project tag map. Each line has a tag
   (`longhorn` or `personal`), a TAB, and the start of a working directory
   path. A session whose working directory has no match gets the tag
   `personal`. The command writes the file only when it does not exist:

   ```bash
   mkdir -p ~/.local/share/agent-decisions/metrics
   f=~/.local/share/agent-decisions/metrics/projects.tsv
   [ -e "$f" ] || (set -C; printf 'longhorn\t%s/\n' "<path of the Longhorn workspace>" > "$f")
   ```

   When you install `decision-packet`, record its install time (UTC) as the
   first START of the metric. The first metric run and the retro rule read
   it. The command writes the file only when it does not exist:

   ```bash
   f=~/.local/share/agent-decisions/metrics/runs.md
   [ -e "$f" ] || (set -C; printf '# Decision metric runs\n\nFirst START: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$f")
   ```

## Local development

When working from a clone, replace `COLDTURNIP/agent-skills` in the commands above
with the path to the clone. Make changes in this repository, then reinstall the
skill to refresh the installed copy.