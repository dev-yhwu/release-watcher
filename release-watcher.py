#!/usr/bin/env python3
"""release-watcher — watch GitHub repos for new releases.

Give it one or more public repos (owner/repo) and it fetches each repo's
latest release from the public GitHub API, compares it with the last tag
it saw, and prints a short changelog-style summary for anything new.

No token, no account, no dependencies: Python 3 standard library only.

State (last-seen tags) lives outside the repo by default at
~/.cache/release-watcher/state.json. On the first run, with no state
file, current tags are recorded silently — nothing is reported as new.

Usage:
    python3 release-watcher.py owner/repo [owner/repo ...]
    python3 release-watcher.py --config repos.txt
    python3 release-watcher.py --list
    python3 release-watcher.py --reset
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

API_URL = "https://api.github.com/repos/{repo}/releases/latest"
USER_AGENT = "release-watcher/1.0"
BODY_LINES = 10

DEFAULT_STATE = os.path.join(
    os.path.expanduser("~"), ".cache", "release-watcher", "state.json"
)


def human_size(n):
    """Format a byte count the way a person would read it."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def clean_date(iso):
    """2026-11-29T14:32:10Z -> 2026-11-29 14:32 UTC."""
    return iso.replace("T", " ", 1).rsplit(":", 1)[0] + " UTC" if iso else "unknown"


def fetch_latest(repo):
    """Return the latest release dict for owner/repo, or None if the
    repo has no releases. Raises on network/API errors."""
    req = urllib.request.Request(
        API_URL.format(repo=repo),
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code == 403:
            raise RuntimeError(
                f"{repo}: GitHub rate limit hit (60 unauthenticated "
                "requests/hour). Try again later."
            ) from e
        raise RuntimeError(f"{repo}: GitHub API returned HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"{repo}: network error: {e.reason}") from e


def load_state(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_state(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def load_repos(args):
    """Repos from CLI args, or from a config file (one owner/repo per
    line, # comments and blank lines ignored)."""
    repos = list(args.repos)
    if args.config:
        try:
            with open(args.config, encoding="utf-8") as f:
                for line in f:
                    line = line.split("#", 1)[0].strip()
                    if line:
                        repos.append(line)
        except OSError as e:
            print(f"error: cannot read config {args.config}: {e}", file=sys.stderr)
            sys.exit(1)
    seen, unique = set(), []
    for repo in repos:
        if "/" not in repo:
            print(f"error: '{repo}' is not owner/repo", file=sys.stderr)
            sys.exit(1)
        if repo not in seen:
            seen.add(repo)
            unique.append(repo)
    return unique


def print_release(repo, rel):
    tag = rel.get("tag_name", "?")
    name = rel.get("name") or tag
    print(f"{repo} — {tag}")
    print(f"  Released: {clean_date(rel.get('published_at'))}")
    print(f"  Name:     {name}")
    body = (rel.get("body") or "").strip()
    if body:
        lines = body.splitlines()[:BODY_LINES]
        print("  Notes:")
        for line in lines:
            print(f"    {line}")
        if len(body.splitlines()) > BODY_LINES:
            print("    ...")
    assets = rel.get("assets") or []
    if assets:
        print("  Assets:")
        for a in assets:
            print(f"    {a['name']} ({human_size(a.get('size', 0))})")
    print(f"  {rel.get('html_url', '')}")
    print()


def cmd_check(repos, state_path):
    state = load_state(state_path)
    first_run = not os.path.exists(state_path)
    new_found = False
    for repo in repos:
        try:
            rel = fetch_latest(repo)
        except RuntimeError as e:
            print(f"error: {e}", file=sys.stderr)
            continue
        if rel is None:
            print(f"{repo}: no releases yet")
            continue
        tag = rel.get("tag_name")
        if first_run or repo not in state:
            state[repo] = tag
            if not first_run:
                new_found = True
                print_release(repo, rel)
            continue
        if state[repo] != tag:
            state[repo] = tag
            new_found = True
            print_release(repo, rel)
    save_state(state_path, state)
    if first_run:
        print(f"Recorded current releases for {len(repos)} repo(s).")
        print("Run again and only new releases will be shown.")
    elif not new_found:
        print("No new releases.")


def cmd_list(state_path):
    state = load_state(state_path)
    if not state:
        print("Nothing tracked yet. Run a check first.")
        return
    width = max(len(r) for r in state)
    for repo in sorted(state):
        print(f"{repo:<{width}}  {state[repo]}")


def cmd_reset(state_path):
    if os.path.exists(state_path):
        os.remove(state_path)
        print(f"Removed {state_path}")
    else:
        print("No state file to remove.")


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Watch GitHub repos and report new releases.",
    )
    p.add_argument("repos", nargs="*", help="repos to check, as owner/repo")
    p.add_argument("--config", "-c", metavar="FILE",
                   help="file with one owner/repo per line")
    p.add_argument("--state", default=DEFAULT_STATE,
                   help=f"state file (default: {DEFAULT_STATE})")
    p.add_argument("--list", action="store_true",
                   help="show tracked repos and last-seen tags")
    p.add_argument("--reset", action="store_true",
                   help="forget all last-seen tags")
    args = p.parse_args(argv)

    if args.list and args.reset:
        p.error("--list and --reset cannot be combined")
    if args.reset:
        cmd_reset(args.state)
        return 0
    if args.list:
        cmd_list(args.state)
        return 0

    repos = load_repos(args)
    if not repos:
        p.error("give at least one owner/repo, or a --config file")
    cmd_check(repos, args.state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
