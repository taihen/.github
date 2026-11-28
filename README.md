# taihen/.github

Shared reusable workflows for taihen repositories. This repository is the
contract: if a consumer disagrees with the tables below, one of us is wrong.

Public on purpose. A public caller can only call public reusable workflows, so
this repository has to be public for the 27 public repos to use it, and private
repos can call it too. That also means everything here is world-readable and
**no secret may ever be stored here**.

Pilot migration notes, phase-0 settings and every deviation from the design:
[`MIGRATION.md`](MIGRATION.md).

## What lives here

| Path | Kind | Purpose |
|---|---|---|
| `.github/workflows/go-ci.yml` | reusable workflow | Go test job: tidy/gofmt/vet/build/test/cross-compile/lint |
| `.github/workflows/go-release-goreleaser.yml` | reusable workflow | goreleaser release job with GHCR login |
| `.github/workflows/selftest.yml` | workflow | Gate: calls every reusable workflow against `fixtures/` on push and PR |
| `.github/workflows/smoke.yml` | workflow | Gate: calls the major tag (`@v1`) consumers actually use |
| `.github/workflows/audit-refs.yml` | workflow | Weekly drift report over public consumers |
| `fixtures/go-simple/` | Go module | Selftest target |
| `scripts/audit-refs.py` | script | The drift report itself (public, unauthenticated) |
| `workflow-templates/` | templates | Copy-paste callers (template picker support on personal accounts is not verified; the README is the contract) |

Rule of thumb: **a reusable workflow owns a job, a composite action owns a step
sequence**. A composite action cannot narrow permissions, cannot be a separate
required check, and cannot own a matrix — so anything with its own token scope
is a reusable workflow. Nesting stays at one level.

## Versioning

The contract, restated:

- Full tags `vX.Y.Z` are immutable. Never re-tagged, never force-moved. The `v*`
  tag ruleset restricts updates and deletions; the owner can bypass it, and that
  bypass is the only way `vX` moves.
- Moving major tag `vX` points at the newest `vX.*` release.
- **`@vX` (read-only CI paths, public repos).** Blast radius of a bad tag is a
  red build.
- **`@<sha> # vX.Y.Z` (anything else).** Mandatory when the job holds a write
  token (`contents: write`, `packages: write`, …) **and for all private-repo
  consumers**, where a moved tag means central code reading private source, not
  a red build. The SHA is always published in the release notes.
- `@main` appears only inside `selftest.yml`, where the working tree is the code
  under test. Branch refs in consumers are a contract violation; the weekly
  drift report fails on them.

Bump rules: new optional input → minor. Changed default, removed input, renamed
job, changed required permission → major. Action version bump inside a workflow →
patch (minor when it changes a toolchain major). `vN` keeps getting security
fixes for at least 90 days after `vN+1` lands; at most two majors alive.

Consumers upgrade by editing one ref. There is no bot and no lockfile consumer
side: the drift report tells you what is stale.

## Governance

These workflows run with every consumer's token, so a change lands the same way
no matter who proposes it.

**Requesting a change.** Open an issue on this repository describing the gap
between the documented contract and the behaviour you need; a PR straight to
`main` works too and skips a round trip. Anything that changes an input
default, a check name, a permission grant or a step's commands is a contract
change: it bumps the version (rules above), gets a selftest/fixture case for
the combination it alters, and lands in `CHANGELOG.md` before any tag moves.
Repo-specific behaviour does not go here — express it in your caller via
inputs, or keep the step local to your repo.

**Bumping versions.** Central side: PR to `main` (selftest green) → tag
`vX.Y.Z` from the release commit → move the `vX` major tag → bump the pilot
first, then the rest; never re-tag or force-move an existing tag, and publish
the SHA and any permission delta in the release notes. Consumer side: edit the
ref in your caller — `@vX` takes minor/patch automatically; a SHA-pinned
consumer upgrades by editing one line.

**Reporting failures.** Open an issue here with the failing run URL and the
repo/ref affected. Roll a consumer back by reverting its caller PR — the old
inline workflow is in that repo's git history. If a moved `v1` tag is the
problem, the fix is moving `v1` forward after a green selftest, not re-tagging;
consumers that must move first pin `@<sha> # vX.Y.Z` temporarily. The 90-day
support window and the two-majors rule are in [Versioning](#versioning).

## Permissions and secrets

- Every reusable workflow declares `permissions: {}` at workflow level and the
  minimum per job. The caller grants; the callee can only narrow, never widen,
  and over-granting fails at startup. That is enforced by the platform, not by
  review.
- No `secrets:` blocks. `github.token` is injected into the callee
  automatically, which is why no release token has to be provisioned.
- No `secrets: inherit`, ever.
- This repository stores zero secrets. The drift audit reads public repos
  unauthenticated; private consumers are listed below and self-report.

| Workflow | Job permissions (callee) | Caller must grant | Secrets |
|---|---|---|---|
| `go-ci.yml` | `contents: read` | `contents: read` | none |
| `go-release-goreleaser.yml` | `contents: write`, `packages: write` | same | none (`github.token`) |

**Trust apex, stated plainly:** public repo + moving major tag = shared supply
chain. Anyone who can push a tag here runs code with every consumer's token.
Controls are the tag ruleset, SHA pins on write paths, selftest-before-release,
and 2FA on the account. Account compromise is estate CI compromise; nothing in
this repository defends against the account itself.

## `go-ci.yml`

| Input | Type | Default | Meaning |
|---|---|---|---|
| `runs-on` | string | `ubuntu-latest` | Runner label |
| `working-directory` | string | `.` | Directory the Go module lives in |
| `go-version-file` | string | `go.mod` | go.mod used to pick the toolchain, relative to the repo root |
| `cache` | boolean | `true` | Enable the setup-go module/build cache |
| `cache-dependency-path` | string | `""` | Path(s) hashed for the cache key; empty = auto-detect `go.sum` |
| `test-args` | string | `-race -count=1 ./...` | Arguments for `go test` |
| `mod-tidy` | boolean | `true` | Fail when `go mod tidy` changes go.mod/go.sum |
| `gofmt` | boolean | `true` | Fail when `gofmt -l` reports files |
| `vet` | boolean | `true` | Run `go vet ./...` |
| `build` | boolean | `true` | Run `go build ./...` |
| `lint` | boolean | `false` | Run golangci-lint |
| `lint-version` | string | `latest` | golangci-lint version |
| `cross-compile` | string | `""` | Space-separated `GOOS/GOARCH` pairs to build |

No outputs. Job name in the callee: `test`.

```yaml
name: Test
on:
  push:         { branches: [main] }
  pull_request: { types: [opened, synchronize, reopened, ready_for_review] }
permissions: { contents: read }
concurrency: { group: "ci-${{ github.ref }}", cancel-in-progress: true }
jobs:
  test:
    name: test
    uses: taihen/.github/.github/workflows/go-ci.yml@v1
    with:
      lint: true
      cross-compile: "linux/arm64 darwin/arm64"
```

`concurrency` stays in the caller: inside a callee `${{ github.workflow }}`
resolves to the caller's name and cancels it.

## `go-release-goreleaser.yml`

| Input | Type | Default | Meaning |
|---|---|---|---|
| `runs-on` | string | `ubuntu-latest` | Runner label |
| `working-directory` | string | `.` | Directory with the module and `.goreleaser.yaml` |
| `go-version-file` | string | `go.mod` | go.mod used to pick the toolchain |
| `goreleaser-args` | string | `release --clean` | Arguments for `goreleaser` |
| `goreleaser-version` | string | `latest` | goreleaser version |
| `docker-login` | boolean | `true` | Log in to `registry` before running |
| `registry` | string | `ghcr.io` | Registry to log in to |

Output: `tag`. Job name in the callee: `release`.

```yaml
name: Release
on:
  push: { tags: ["v*"] }
permissions:
  contents: write
  packages: write
jobs:
  release:
    name: release
    uses: taihen/.github/.github/workflows/go-release-goreleaser.yml@<sha> # v1.1.0
```

The caller must set `permissions` at workflow or job level to at least
`contents: write` and `packages: write`, or the run fails at startup. This is
the case where a SHA pin is not optional.

## Testing (this repository)

Nothing is tagged until it is green here.

1. `selftest.yml` on every push/PR: `lint-workflows` (actionlint + zizmor) and a
   `go-ci` matrix that exercises the combinations consumers use — lint on/off,
   cache on/off, cache path set/empty, cross-compile set/empty, every boolean
   step on and off, and a non-root working directory. `release-snapshot` runs
   the release workflow with `docker-login: false` and
   `args: release --snapshot --clean`, so the release path is exercised
   without publishing. It is skipped for `pull_request` because it holds a
   write token.
2. `smoke.yml` calls `go-ci.yml@v1` — the ref consumers use — so a broken tag is
   found here, not by a consumer.
3. `audit-refs.yml` weekly: repo × file × unit × ref, stale majors and branch
   refs flagged.

## Consumers

| Repo | Unit | Ref | Notes |
|---|---|---|---|
| `taihen/accel-exporter` | `go-ci.yml`, `go-release-goreleaser.yml` | `@v1` | pilot, public, read-only CI + SHA-pinned release |
| `taihen/ros-exporter` | `go-ci.yml` | `@v1` | public, read-only CI; release still local until `go-release-semantic.yml` exists |
| `taihen/dns-benchmark` | `go-ci.yml` | `@v1` | public, read-only CI; release still local until `go-release-semantic.yml` exists (`HOMEBREW_TAP` stays repo-local) |

Private consumers (audited by hand, not by `audit-refs.py`) will appear here
with SHA pins when phase 3 lands.

## Deliberate non-consumers

Fork-owned workflows (`kubernetes-event-exporter`, `terraform-aws-atlantis`) stay
upstream: centralising guarantees sync conflicts.
