#!/usr/bin/env python3
"""Report which public taihen repos reference shared workflows in taihen/.github.

Public-only by design: the central repository stores no secrets and holds no
estate-wide read credential (see README, "Secrets"). The GitHub API call is
authenticated when GH_TOKEN or GITHUB_TOKEN is set in the environment (CI
injects the job's own token; only the ephemeral job token is used) and
unauthenticated otherwise. Private consumers are out of scope for this audit;
they self-report or are listed in the README exception table.

Usage: audit-refs.py [--verbose]
Exit: 0 = no contract violation, 1 = a consumer uses a branch ref.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

OWNER = "taihen"
CENTRAL = "taihen/.github"
BRANCH_NAMES = {"main", "master", "develop", "trunk", "HEAD"}
USE_RE = re.compile(
    r"uses:\s*" + re.escape(CENTRAL) + r"/\.github/(?:workflows|actions)/([\w.-]+)@([\w./-]+)"
)
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
MAJOR_RE = re.compile(r"^v(\d+)$")
FULL_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
WORKFLOW_SUFFIXES = (".yml", ".yaml")


def public_repos():
    url = f"https://api.github.com/users/{OWNER}/repos?per_page=100&type=public"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "audit-refs",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        resp = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as exc:
        hint = ""
        if exc.code == 403 and not token:
            hint = " (unauthenticated rate limit; set GH_TOKEN to authenticate)"
        raise SystemExit(f"listing public repos failed: HTTP {exc.code}{hint}") from exc
    with resp:
        repos = json.load(resp)
    # Forks are never centralised (upstream owns their workflows).
    return sorted(r["name"] for r in repos if not r.get("fork") and r["name"] != ".github")


def workflow_files(repo_dir):
    for root, _dirs, files in os.walk(os.path.join(repo_dir, ".github")):
        for name in files:
            if name.endswith(WORKFLOW_SUFFIXES):
                yield os.path.join(root, name)


def classify(ref):
    if SHA_RE.match(ref):
        return "sha", None
    m = MAJOR_RE.match(ref)
    if m:
        return "major", int(m.group(1))
    m = FULL_RE.match(ref)
    if m:
        return "tag", int(m.group(1))
    if ref in BRANCH_NAMES:
        return "branch", None
    return "other", None


def latest_majors(repo):
    """Highest vX.Y.Z per major, from the local clone of the central repo."""
    out = subprocess.run(
        ["git", "-C", repo, "tag", "--list", "v*"],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    best = {}
    for tag in out:
        m = FULL_RE.match(tag)
        if m:
            major = int(m.group(1))
            best[major] = max(best.get(major, ""), tag)
    return best


def main():
    verbose = "--verbose" in sys.argv[1:]
    majors = latest_majors(".")
    rows = []
    violations = []
    skipped = []
    with tempfile.TemporaryDirectory() as tmp:
        for repo in public_repos():
            dest = os.path.join(tmp, repo)
            clone = subprocess.run(
                ["git", "clone", "--depth=1", "--quiet",
                 f"https://github.com/{OWNER}/{repo}.git", dest],
                capture_output=True, text=True,
            )
            if clone.returncode != 0:
                skipped.append(repo)
                continue
            for path in workflow_files(dest):
                rel = os.path.relpath(path, dest)
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
                if CENTRAL not in text:
                    continue
                for unit, ref in sorted(set(USE_RE.findall(text))):
                    kind, major = classify(ref)
                    if kind == "branch" or kind == "other":
                        violations.append(f"{repo}/{rel}: {unit}@{ref}")
                    rows.append((repo, rel, unit, ref, kind, major))

    print(f"# shared workflow refs — {len(rows)} reference(s), {len(skipped)} repo(s) skipped")
    print(f"{'repo':32} {'file':34} {'unit':32} {'ref':22} status")
    for repo, rel, unit, ref, kind, major in rows:
        if kind in ("branch", "other"):
            status = "VIOLATION: branch ref"
        elif kind == "sha":
            status = "ok (pin)"
        elif kind in ("major", "tag") and major is not None:
            newest = majors.get(major)
            if newest and senior(newest, ref):
                status = f"stale (latest {newest})"
            else:
                status = "ok"
        else:
            status = "ok"
        print(f"{repo:32} {rel:34} {unit:32} {ref:22} {status}")
    if skipped:
        print(f"\nskipped (clone failed): {', '.join(skipped)}")
    print("\nprivate consumers are not audited: see README, 'Consumers'.")
    if verbose:
        print(f"majors available: {majors}")
    if violations:
        print("\ncontract violations:")
        for v in violations:
            print(f"  {v}")
        return 1
    return 0


def senior(newest, ref):
    """True when newest (vX.Y.Z) is newer than the referenced full tag."""
    n = FULL_RE.match(newest)
    r = FULL_RE.match(ref)
    if not (n and r):
        return False
    return tuple(map(int, n.groups())) > tuple(map(int, r.groups()))


if __name__ == "__main__":
    sys.exit(main())
