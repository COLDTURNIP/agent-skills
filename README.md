# agent-skills

Reusable agent skills for coding agents. Installable skills live in
[`skills/<name>/SKILL.md`](./skills):

- [`ascii-scanner`](./skills/ascii-scanner/SKILL.md): keep every change
  ASCII-only and free of invisible, BiDi, and control characters (Trojan
  Source), in any project. Checks files, file names, added lines, commit
  messages, and pull request titles.
- [`hunk-open`](./skills/hunk-open/SKILL.md): open a [Hunk](https://hunk.dev)
  diff review for the user in a new Herdr app, Herdr, or tmux tab, annotate
  it with an explanation of each change, and read the user's review notes
  after the review.
- [`jj-vcs`](./skills/jj-vcs/SKILL.md): Jujutsu (jj) version-control workflow.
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

## Local development

When working from a clone, replace `COLDTURNIP/agent-skills` in the commands above
with the path to the clone. Make changes in this repository, then reinstall the
skill to refresh the installed copy.