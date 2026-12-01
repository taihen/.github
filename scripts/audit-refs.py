#!/usr/bin/env python3
"""Report which taihen repos reference shared workflows in taihen/.github.

Public repos are enumerated from the API and cloned anonymously. Private
consumers are read from `private-consumers.txt` and audited over the API when
GH_TOKEN or GITHUB_TOKEN is set; without a token they are reported as skipped,
never silently ignored. The central repository stores no secrets and holds no
estate-wide read credential (see README, "Secrets"), so the CI run cannot see
private repos and says so.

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


def token():
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def public_repos():
    url = f"https://api.github.com/users/{OWNER}/repos?per_page=100&type=public"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "audit-refs",
    }
    if token():
        headers["Authorization"] = f"Bearer {token()}"
    req = urllib.request.Request(url, headers=headers)
    try:
        resp = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as exc:
        hint = ""
        if exc.code == 403 and not token():
            hint = " (unauthenticated rate limit; set GH_TOKEN to authenticate)"
        raise SystemExit(f"listing public repos failed: HTTP {exc.code}{hint}") from exc
    with resp:
        repos = json.load(resp)
    # Forks are never centralised (upstream owns their workflows).
    return sorted(r["name"] for r in repos if not r.get("fork") and r["name"] != ".github")


def manifest_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, os.pardir, "private-consumers.txt")


def manifest_repos():
    path = manifest_path()
    if not os.path.exists(path):
        return []
    repos = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                repos.append(line.rstrip("/").split("/")[-1])
    return repos


def api_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "audit-refs",
        "Authorization": f"Bearer {token()}",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def api_raw(url):
    headers = {
        "Accept": "application/vnd.github.raw",
        "User-Agent": "audit-refs",
        "Authorization": f"Bearer {token()}",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def private_workflows(repo):
    """(relative path, text) for each workflow file in a private consumer."""
    base = f"https://api.github.com/repos/{OWNER}/{repo}/contents/.github/workflows"
    entries = api_get(base)
    out = []
    for entry in entries:
        if entry.get("type") != "file" or not entry["name"].endswith(WORKFLOW_SUFFIXES):
            continue
        out.append((f".github/workflows/{entry['name']}", api_raw(entry["url"])))
    return out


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


def collect(rows, violations, repo, rel, text):
    if CENTRAL not in text:
        return
    for unit, ref in sorted(set(USE_RE.findall(text))):
        kind, major = classify(ref)
        if kind in ("branch", "other"):
            violations.append(f"{repo}/{rel}: {unit}@{ref}")
        rows.append((repo, rel, unit, ref, kind, major))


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
                    collect(rows, violations, repo, rel, fh.read())

    wanted = manifest_repos()
    private_rows = []
    private_skipped = []
    if wanted and not token():
        private_skipped = list(wanted)
    elif wanted:
        for repo in wanted:
            try:
                for rel, text in private_workflows(repo):
                    collect(private_rows, violations, repo, rel, text)
            except urllib.error.HTTPError as exc:
                private_skipped.append(f"{repo} (HTTP {exc.code})")
            except Exception as exc:  # network, JSON, timeouts
                private_skipped.append(f"{repo} ({exc.__class__.__name__})")

    print(f"# shared workflow refs — {len(rows)} reference(s), {len(skipped)} repo(s) skipped")
    print(f"{'repo':32} {'file':34} {'unit':32} {'ref':22} status")
    for repo, rel, unit, ref, kind, major in rows + private_rows:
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
    if not wanted:
        print("\nprivate consumers: no manifest entries.")
    elif private_skipped and not private_rows:
        print(f"\nprivate consumers: {len(wanted)} in private-consumers.txt, none audited")
        print("  reason: no token with access to private repos "
              f"(skipped: {', '.join(private_skipped)})")
    else:
        audited = sorted({r[0] for r in private_rows})
        print(f"\nprivate consumers: {len(private_rows)} reference(s) across "
              f"{len(audited)} of {len(wanted)} manifest entr(ies)")
        empty = [r for r in wanted if r not in audited and r not in private_skipped]
        if empty:
            print(f"  no shared-workflow refs found in: {', '.join(empty)}")
        if private_skipped:
            print(f"  skipped: {', '.join(private_skipped)}")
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
