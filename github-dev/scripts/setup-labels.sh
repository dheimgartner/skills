#!/usr/bin/env bash
# Create (or update) the agent labels in the current repository.
# Safe to re-run: --force updates existing labels instead of failing.
set -euo pipefail

repo="$(gh repo view --json nameWithOwner -q .nameWithOwner)"
echo "Setting up agent labels in $repo"

label() { gh label create "$1" --color "$2" --description "$3" --force; }

label "agent"             "5319e7" "Opt-in: the agent may work on this issue"
label "agent:in-progress" "fbca04" "Agent is working on this"
label "agent:needs-input" "d93f0b" "Agent asked a question and is waiting for a reply"
label "agent:review"      "0e8a16" "Agent opened a PR; waiting for review"
