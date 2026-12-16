#!/usr/bin/env python3
"""Show the agent's GitHub inbox for the current repository.

Usage:
    inbox.py              all open issues labelled `agent`
    inbox.py 12 15        only the given issues

For each issue it prints the state (from labels), whether it is actionable, and the
new messages from allowlisted users since the agent's last marked comment. It covers
issue comments, PR comments, PR reviews and inline review comments.
Messages from users who are not on the allowlist are counted but not shown.
"""
import json
import os
import pathlib
import subprocess
import sys

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
MARKER = "<!-- github-dev-agent -->"
OPT_IN = "agent"
STATES = ["agent:in-progress", "agent:needs-input", "agent:review"]
PREVIEW = 800  # characters of each message to show


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        if check:
            sys.exit(f"error: gh {' '.join(args)}\n{r.stderr.strip()}")
        return None
    return json.loads(r.stdout) if r.stdout.strip() else None


def load_allowlist():
    path = SKILL_DIR / "allowlist.txt"
    users = {
        line.strip().lower()
        for line in path.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    if not users:
        sys.exit(f"error: {path} is empty; refusing to run without an allowlist")
    return users


def login(obj):
    return ((obj or {}).get("login") or "ghost").lower()


def event(kind, who, at, body, url):
    body = body or ""
    return {"kind": kind, "who": who, "at": at or "", "body": body,
            "url": url or "", "agent": MARKER in body}


def pr_events(pr):
    data = gh("pr", "view", str(pr["number"]), "--json", "comments,reviews")
    out = [event("pr-comment", login(c.get("author")), c.get("createdAt"),
                 c.get("body"), c.get("url")) for c in data.get("comments", [])]
    for r in data.get("reviews", []):
        body = r.get("body") or ""
        if body.strip() or r.get("state") == "CHANGES_REQUESTED":
            label = f"review ({r.get('state', '').lower()})"
            out.append(event(label, login(r.get("author")), r.get("submittedAt"),
                             body or "(no summary text)", pr["url"]))
    pages = gh("api", f"repos/{{owner}}/{{repo}}/pulls/{pr['number']}/comments",
               "--paginate", "--slurp") or []
    for page in pages:
        for c in page:
            where = f"{c.get('path')}:{c.get('line') or c.get('original_line') or '?'}"
            out.append(event(f"inline {where}", login(c.get("user")), c.get("created_at"),
                             c.get("body"), c.get("html_url")))
    return out


def main():
    allow = load_allowlist()
    numbers = [a.lstrip("#") for a in sys.argv[1:]]
    target = [os.environ["GH_REPO"]] if os.environ.get("GH_REPO") else []
    repo = gh("repo", "view", *target, "--json", "nameWithOwner,defaultBranchRef")
    print(f"Repo: {repo['nameWithOwner']} (default branch: "
          f"{(repo.get('defaultBranchRef') or {}).get('name', '?')})")
    print(f"Allowlist: {', '.join(sorted(allow))}\n")

    if not numbers:
        issues = gh("issue", "list", "--state", "open", "--label", OPT_IN,
                    "--limit", "100", "--json", "number", check=False)
        if issues is None:
            sys.exit(f"Could not list issues with label '{OPT_IN}'. "
                     "Does the label exist? Run scripts/setup-labels.sh.")
        numbers = sorted(str(i["number"]) for i in issues)
    if not numbers:
        print(f"Inbox empty: no open issues labelled '{OPT_IN}'.")
        return

    prs = gh("pr", "list", "--state", "open", "--limit", "200",
             "--json", "number,url,headRefName,isDraft") or []

    actionable = 0
    for n in sorted(numbers, key=int):
        issue = gh("issue", "view", n, "--json",
                   "number,title,url,state,author,labels,comments,createdAt")
        labels = {l["name"] for l in issue["labels"]}
        state = next((s for s in STATES if s in labels), "new")
        author = login(issue.get("author"))

        events = [event("issue-comment", login(c.get("author")), c.get("createdAt"),
                        c.get("body"), c.get("url")) for c in issue["comments"]]
        linked = [p for p in prs if p["headRefName"].startswith(f"agent/issue-{n}-")]
        for p in linked:
            events += pr_events(p)
        events.sort(key=lambda e: e["at"])

        last_agent = max((e["at"] for e in events if e["agent"]), default="")
        new = [e for e in events if not e["agent"] and e["at"] > last_agent]
        trusted = [e for e in new if e["who"] in allow]
        untrusted = len(new) - len(trusted)
        vouched = author in allow or any(
            e["who"] in allow and not e["agent"] for e in events)

        if issue["state"] != "OPEN":
            verdict = "skip: issue is closed"
        elif OPT_IN not in labels:
            verdict = f"skip: missing '{OPT_IN}' label (user has not opted in)"
        elif not vouched:
            verdict = (f"skip: author @{author} is not allowlisted and no "
                       "allowlisted user has commented")
        elif state == "new":
            verdict = "ACTIONABLE: pick up (plan or ask)"
        elif state == "agent:in-progress":
            verdict = "ACTIONABLE: resume (in progress; a previous run may have stopped)"
        elif trusted:
            verdict = f"ACTIONABLE: {len(trusted)} new trusted message(s)"
        else:
            verdict = "waiting: no new trusted messages"
        if verdict.startswith("ACTIONABLE"):
            actionable += 1

        print("=" * 72)
        print(f"#{issue['number']}  {issue['title']}")
        print(f"  {issue['url']}")
        print(f"  author: @{author}{'' if author in allow else ' (NOT allowlisted)'}"
              f" | state: {state}")
        for p in linked:
            print(f"  PR #{p['number']}{' (draft)' if p['isDraft'] else ''}: "
                  f"{p['url']}  [{p['headRefName']}]")
        print(f"  last agent comment: {last_agent or 'none'}")
        print(f"  -> {verdict}")
        if untrusted:
            print(f"  ! {untrusted} new message(s) from non-allowlisted users "
                  "ignored (untrusted)")
        for e in trusted:
            body = e["body"].strip()
            if len(body) > PREVIEW:
                body = body[:PREVIEW] + " [...truncated; read the full thread]"
            print(f"\n  --- {e['kind']} by @{e['who']} at {e['at']}")
            print(f"      {e['url']}")
            print("      " + body.replace("\n", "\n      "))
        print()

    print("=" * 72)
    print(f"{actionable} actionable issue(s) out of {len(numbers)}.")


if __name__ == "__main__":
    main()
