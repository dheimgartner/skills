# github-dev

An OpenCode skill that lets the agent work on GitHub issues like a teammate.
Issues are the inbox, comments are the conversation, and pull requests are what the agent hands back.

## What it does

1. Finds open issues labelled `agent` in the current repo.
2. Posts a plan as a comment, or asks a question and waits if the issue is unclear.
3. Works on a branch `agent/issue-<N>-<slug>`, runs the tests, and commits.
4. Opens a PR containing `Closes #N` and links it on the issue.
5. On later runs, reads new comments and reviews and pushes follow-up commits.

Labels track where each issue stands, so runs don't need to remember anything:

| Labels | Meaning |
| --- | --- |
| `agent` | Opted in, not started |
| `agent` + `agent:in-progress` | Being worked on |
| `agent` + `agent:needs-input` | Agent asked a question and is waiting for you |
| `agent` + `agent:review` | PR is open and waiting for your review |

## Safety

- It only follows instructions from users in `allowlist.txt`. It ignores everyone else's comments
  and skips issues opened by other users until an allowlisted user comments on them.
- It never pushes to the default branch, and never merges, approves, force-pushes, or closes issues.
- It posts as your `gh` account. Its comments start with a hidden `<!-- github-dev-agent -->`
  marker and end with a small "posted by agent" line.

## Setup (once per repo)

```sh
cd <your-project>
/home/dev/skills/github-dev/scripts/setup-labels.sh   # creates the 4 labels on GitHub
```

Requires an authenticated `gh` CLI and Python 3. The skill is registered through
`"skills": ["/home/dev/skills"]` in `~/.config/opencode/opencode.json`.

## Usage

1. Add the `agent` label to an issue.
2. In OpenCode, from the project directory, say one of:
   - "check my issues": handle everything that's actionable
   - "work on #12": handle a single issue
3. Reply on the issue or review the PR, then run it again to have the agent follow up.

To see the inbox yourself without running the agent:

```sh
python3 /home/dev/skills/github-dev/scripts/inbox.py        # all `agent` issues
python3 /home/dev/skills/github-dev/scripts/inbox.py 12     # one issue
```

## Configuration

- **Allowlist:** edit `allowlist.txt` (one GitHub username per line).
- **Templates:** edit the comment and PR templates in `templates/`. Keep the marker on the first line.

## Roadmap

- Scheduled runs: a recurring OpenCode job that checks the inbox every N minutes.
