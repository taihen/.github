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
| `.github/workflows/go-release-semantic.yml` | reusable workflow | semantic-release job: version-stable builds, checksums, optional SBOM, `.releaserc.json` |
| `.github/workflows/selftest.yml` | workflow | Gate: calls every reusable workflow against `fixtures/` on push and PR |
| `.github/workflows/smoke.yml` | workflow | Gate: calls the major tag (`@v1`) consumers actually use |
| `.github/workflows/audit-refs.yml` | workflow | Weekly drift report over public consumers, plus the private manifest when a token is available |
| `fixtures/go-simple/` | Go module | Selftest target |
| `scripts/audit-refs.py` | script | The drift report itself (public repos unauthenticated locally; the job token in CI; private manifest needs a token with repo access) |
| `private-consumers.txt` | manifest | Private repos the drift report should cover; audited only when `GH_TOKEN`/`GITHUB_TOKEN` can read them |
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
| `go-release-semantic.yml` | `contents: write` | same | none (`github.token`); a caller's own post-release tap step keeps its own secret |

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

## `go-release-semantic.yml`

| Input | Type | Default | Meaning |
|---|---|---|---|
| `runs-on` | string | `ubuntu-latest` | Runner label |
| `working-directory` | string | `.` | Directory with the module and `.releaserc.json` |
| `go-version-file` | string | `go.mod` | go.mod used to pick the toolchain |
| `cache` | boolean | `true` | Enable the setup-go cache |
| `binary-name` | string | **required** | Base name of the assets: `dist/<binary-name>-<goos>-<goarch>[.exe]` |
| `main-package` | string | `.` | Package to build, e.g. `./cmd/ros-exporter` |
| `targets` | string | **required** | Space-separated `GOOS/GOARCH` pairs |
| `ldflags` | string | `""` | Extra `-ldflags` values, applied before the injected variables |
| `version-source` | string | `git-describe` | `git-describe` (`git describe --tags --always`) or `ref` (`refs/tags/` stripped) |
| `version-package` | string | `main` | Package path for the `-X` injections |
| `inject-version` | boolean | `true` | `-X <version-package>.version=<version>` |
| `inject-commit` | boolean | `false` | `-X <version-package>.commit=<short sha>` |
| `inject-date` | boolean | `false` | `-X <version-package>.date=<UTC ISO-8601 build date>` |
| `tidy-check` | boolean | `false` | Fail when `go mod tidy -diff` reports changes |
| `sbom` | boolean | `false` | Write an SPDX-JSON SBOM to `dist/` |
| `dry-run` | boolean | `false` | Run semantic-release without publishing (selftest) |

Outputs: `new_release_published`, `new_release_git_tag`. Job name in the
callee: `release`. Permissions: `contents: write` — the job pushes the version
commit and the release tag, so the checkout keeps its credentials on purpose.

The job does exactly what the two inline workflows did: full-history checkout
(semantic-release needs the tags), setup-go, optional tidy gate, one
`CGO_ENABLED=0` cross build per target with the shared `-ldflags` string,
`dist/checksums.txt` **before** the SBOM (so the SBOM is never checksummed),
optional SBOM as `dist/<binary-name>-sbom.spdx.json`, then semantic-release
driven by the repo's own `.releaserc.json`. This workflow only produces the
files; which of them become release assets stays in `.releaserc.json`.

There is no tap input and no script input. A repo-specific post-release step
(the `HOMEBREW_TAP` formula update) stays in the caller as a second job that
reads the two outputs — an arbitrary script path interpolated into `run:` is a
template injection, and `HOMEBREW_TAP` stays a repo-local secret (RC5).

```yaml
name: Release
on:
  push: { branches: [main] }
permissions: { contents: write }
jobs:
  release:
    name: Create Release
    uses: taihen/.github/.github/workflows/go-release-semantic.yml@<sha> # v1.1.0
    with:
      runs-on: ubuntu-22.04
      binary-name: dns-benchmark
      main-package: ./cmd
      targets: "linux/amd64 linux/arm64 darwin/amd64 darwin/arm64 windows/amd64 windows/arm64"
      version-source: git-describe
      ldflags: "-s -w"
      tidy-check: true
  homebrew:
    name: Update Homebrew tap
    needs: release
    if: needs.release.outputs.new_release_published == 'true'
    runs-on: ubuntu-22.04
    permissions: { contents: read }
    steps:
      - uses: actions/checkout@<sha> # v7
      - name: Update Homebrew tap
        run: bash ./scripts/update-homebrew-formula.sh
        env:
          TAG_NAME: ${{ needs.release.outputs.new_release_git_tag }}
          TAP_TOKEN: ${{ secrets.HOMEBREW_TAP }}
```

The output names are snake_case on purpose: a hyphenated output would need
`needs.release.outputs['new-release-published']`, because the expression
parser reads the hyphens as subtraction.

Migration note: `version-source: ref` reproduces the old
`VERSION=${GITHUB_REF#refs/tags/}` line, including its quirk that a branch push
embeds `refs/heads/main` rather than the released version. That is carried over
as-is; changing it is a separate, consumer-visible decision.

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
   `release-semantic-snapshot` does the same for `go-release-semantic.yml`:
   build, checksums, SBOM and semantic-release with `dry-run: true` against
   `fixtures/go-simple/.releaserc.json`, so nothing is published. Same
   `pull_request` skip, same reason.
2. `smoke.yml` calls `go-ci.yml@v1` — the ref consumers use — so a broken tag is
   found here, not by a consumer.
3. `audit-refs.yml` weekly: repo × file × unit × ref, stale majors and branch
   refs flagged. Private repos come from `private-consumers.txt` and are read
   over the API, so the CI run (whose job token cannot see them) reports them as
   skipped rather than passing them. Run the script locally with `GH_TOKEN` set
   to audit them for real.

## Consumers

| Repo | Unit | Ref | Notes |
|---|---|---|---|
| `taihen/accel-exporter` | `go-ci.yml`, `go-release-goreleaser.yml` | `@v1` | pilot, public, read-only CI + SHA-pinned release |
| `taihen/ros-exporter` | `go-ci.yml`, `go-release-semantic.yml` | `@v1`, `@<sha> # v1.1.0` | public; write-token release is SHA-pinned |
| `taihen/dns-benchmark` | `go-ci.yml`, `go-release-semantic.yml` | `@v1`, `@<sha> # v1.1.0` | public; write-token release is SHA-pinned; `HOMEBREW_TAP` stays repo-local in the caller's second job |

Private consumers are listed in `private-consumers.txt` and audited by
`audit-refs.py` whenever it runs with a token that can read them. They take SHA
pins when phase 3 lands, because the release units hold a write token. Their
`main` branches carry no ruleset: repository rulesets on private repos need a
paid plan, so a private consumer's gate is the workflow plus review discipline,
not a required check.

Every consumer's `main` requires `test / test` (the caller job is named `test`,
so the two-job chain reports under that context) plus thread resolution where
the ruleset already had it. No approval is required: one approving review cannot
be produced on a single-account repo, and the bypass that forces would skip the
ruleset's `code_scanning` rule along with the checks. Renaming a caller job
changes the required context, so change both in the same PR.

## Deliberate non-consumers

Fork-owned workflows (`kubernetes-event-exporter`, `terraform-aws-atlantis`) stay
upstream: centralising guarantees sync conflicts.

`mcp-ripestat` keeps its monolith until phase 4, but its `main` now requires
`Linting` and `Testing` from that workflow, so the `gh pr merge --auto` in
`dependabot-auto-merge.yml` waits for a result instead of merging on mergeability.
The `Build (<os>, <arch>)` contexts are deliberately not required: per-cell matrix
names break the gate whenever the matrix changes. The two required jobs are
unconditional on `pull_request`, which is what makes them safe to require.
