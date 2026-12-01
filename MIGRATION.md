# Migration notes — pilot: accel-exporter

Phase 0 (this repository) and phase 1 (the `accel-exporter` pilot) of the
shared-workflow migration. Phases 2–5 are separate changes; the contract changes
they need are listed at the end.

- Design: `shared-github-actions-design.md`
- Security review: `security-review-shared-github-workflows.md`,
  verdict **conditional go** — phase 0 + pilot approved, phases 2–3 gated on
  RC1/RC5/RC6/RC8 and RC7.

## 1. What exists now

`taihen/.github` (public), branch `main`. Tags: `v1.0.0` on
`539ede95f1b3415f48c9025b58a9a606f1e08fbe`, `v1.1.0` on
`d208b8abb127c84723d456ae30825fe78088a830` (`go-release-semantic`), and `v1` moved
to the newest `v1.*` release. Both full tags are immutable; `v1` moves by admin
bypass of the `v*` tag ruleset.

| Unit | Type | Permissions (callee) | Secrets |
|---|---|---|---|
| `go-ci.yml` | reusable workflow | `contents: read` | none |
| `go-release-goreleaser.yml` | reusable workflow | `contents: write`, `packages: write` | none (`github.token`) |
| `go-release-semantic.yml` | reusable workflow | `contents: write` | none (`github.token`) |
| `selftest.yml` | workflow | — | none |
| `smoke.yml` | workflow (`@v1` call) | — | none |
| `audit-refs.yml` + `scripts/audit-refs.py` | workflow | — | none |

Repository settings, set before the pilot consumed anything:

```sh
gh api repos/taihen/.github/rulesets \
  --jq '.[]|{name,target,enforcement}'          # 2 active: branch main, tag v*
gh api repos/taihen/.github/actions/permissions  # sha_pinning_required: true
gh api repos/taihen/.github/actions/secrets --jq .total_count  # 0
gh api repos/taihen/.github/actions/permissions/workflow  # default_workflow_permissions: read
```

Rulesets (both active, bypass = repository admin, so `v1` can be moved per
release and direct pushes are possible for the owner only):

- **branch `main`**: `deletion`, `non_fast_forward`, `pull_request`
  (no approving reviews, no last-push approval, thread resolution, squash only),
  `required_status_checks`: `lint-workflows`, `go-ci (defaults) / test`,
  `go-ci (lint-cross) / test`, `go-ci (no-cache) / test` — the four contexts
  `selftest.yml` produces on every PR. `smoke / test` is deliberately **not**
  required: `smoke.yml` fires on `push: main`, `schedule` and
  `workflow_dispatch` only — never on `pull_request`, because it tests the
  moving `@v1` tag rather than the PR's tree — so requiring it on PRs would
  block every merge behind a context that can never be reported.
- **tag `v*`**: `update`, `deletion`.

## 2. Order of operations (and why)

1. Push the workflows and selftest; iterate until `Selftest` is green — twice,
   because actionlint found real errors on the first run (an empty output
   `value: ""` and an unquoted `go test $TEST_ARGS`).
2. Tag ruleset, then `v1.0.0`, then `v1`.
3. `smoke.yml` (which needs `v1` to exist), green.
4. Branch ruleset with the checks that now exist.
5. Harden `actions/permissions` and re-run `Selftest` under the new policy.
6. Migrate the pilot.

The repository was therefore not literally "born" with the branch ruleset —
the ruleset needs the check contexts to exist first — but no consumer existed at
any point before both rulesets were active.

## 3. Pilot result — `accel-exporter` PR #30

<https://github.com/taihen/accel-exporter/pull/30> — merged as `354ef53`.

| Gate | Result |
|---|---|
| PR run, `test / test` | success (`46174882288`) |
| PR run, release path (`--snapshot`, no publish) | success (`46174633341`) |
| `main` push run after merge | success (`46174988929`) |
| Executed step list vs pre-migration run `39318464500` | identical: checkout, setup-go, Test, Cross-compile, golangci-lint |
| Permissions diff | none: `contents: read` on CI, `contents: write` + `packages: write` on release |
| Secrets diff | none: `github.token` only, no `secrets:` block |
| Check names | `test` → `test / test`; `goreleaser` → `release / release`; branch protection unaffected (the repo's ruleset has no required checks) |

`mod-tidy`, `gofmt`, `vet` and `build` were left **off** in the pilot caller:
that repo never ran them, and turning them on would not be a behaviour-neutral
migration. The shared workflow's defaults are `true` for new consumers.

The release path is proven by `release --snapshot --clean` with
`docker-login: false` against the repo's real `.goreleaser.yaml` and
`Dockerfile.release` (job `141070452914`). Publishing — release assets, GHCR
images, `:latest` manifest — is only exercised by a real tag; per design §9(4)
the next real tag proves that, and the PR says so. It was deliberately not
proven with an RC tag: `accel-exporter`'s `.goreleaser.yaml` moves the `:latest`
docker manifest on every release, so an RC would have repointed `latest` at a
prerelease.

## 4. Deviations from the design and the security review

Recorded with the reason and, where relevant, the evidence.

1. **`cache` input instead of `cache-dependency-path: ""` = no cache (§4.2).**
   An empty-string sentinel would have silently removed caching from every
   consumer, which is the opposite of the design's own intent ("next-hop-exporter's
   `actions/cache` step is deleted as redundant"). `cache: true|false` is explicit
   and `cache-dependency-path` keeps setup-go's auto-detection when empty.
2. **No `toolchain: go|mise` input.** The only `mise` consumer is `rosup`, which
   is phase 3 and the design's own "last" item. Shipping an untested branch for
   it now would be dead weight.
3. **Selftest calls the working tree (`./.github/workflows/…`), not `@main`.** A
   PR then tests the commit under test rather than whatever `main` happens to be.
   The tag path is `smoke.yml`'s job.
4. **`allowed_actions: selected` (RC3) is not applied — it breaks the repo.**
   With `selected` — including allowlists `taihen/.github@*`, `taihen/*@*`,
   `github_owned_allowed: true` — every `Selftest` run ends in
   `startup_failure` with no job created, because `selftest.yml` calls this
   repo's own reusable workflows; setting it back to `all` makes the same
   commit green (`46173822975` green → `46174123500`/`46174287414`/
   `46174340157` startup_failure → `46174172812` green again). Standing
   compensating control: `sha_pinning_required: true` plus the required
   `lint-workflows` job, whose zizmor `unpinned-uses` audit (`hash-pin` for
   everything except the deliberate `@v1` smoke call) fails any unpinned action.
5. **Workflow dependency lockfiles are unavailable** — no
   `repos/{owner}/{repo}/actions/permissions/lockfile` endpoint (404), so per
   RC3's fallback the repo uses `sha_pinning_required: true`. Every action in
   the shared workflows is pinned by full SHA with a `# vN` comment.
6. **Branch ruleset omits accel-exporter's `code_scanning`, `code_quality` and
   `copilot_code_review` rules.** CodeQL is not enabled on this repository, and
   a code-scanning rule without an analysis would block every merge. The PR,
   squash-only, thread-resolution and required-checks parts of the shape are
   mirrored.
7. **Step display names differ** from the pre-migration runs (`Checkout` vs
   `Run actions/checkout@v7`) because the shared workflow names its steps. The
   actions, the order and the commands are identical.
8. **`workflow-templates/` support on a personal account is unverified.** The
   templates ship anyway (root `workflow-templates/`, GitHub's documented
   location) but the README is the contract; do not assume the template picker
   shows them.
9. **zizmor runs at `--min-severity high`.** Its `self-repository` audit wants
   `uses: $/…` (GitHub's July-2026 syntax), which actionlint 1.7.12 still
   rejects, and actionlint is the required gate. High is the class that matters
   here (unpinned actions, template injection); the `$/` migration is a
   follow-up once actionlint knows the syntax.
10. **`dependabot-automerge`, `python-ci`, `docker-publish` are not built.**
    They are phases 2–4. RC6 (automerge prerequisites), RC7 (private consumers
    SHA-pin) and RC8 (`secrets: inherit` in three base-image files) therefore
    apply to those phases, not to this one — but they are already written into
    README as contract rules where the contract exists (no `secrets: inherit`,
    SHA pins for anything holding a write token, SHA pins for private
    consumers). RC5 (`tap-script` deletion) was resolved in `v1.1.0` by not
    shipping a `tap-script` input at all: the tap step stays in the caller.

## 5. RC1 done out of band — mcp-ripestat PR #232

<https://github.com/taihen/mcp-ripestat/pull/232> — merged as the automerge
replacement required before 2026-12-02: `pull_request_target` → `pull_request`,
same actor gate, same grants, nothing checked out. No Actions event policy was
created. `grep -r pull_request_target .github/` is empty on `main`; the PR's own
run shows the workflow firing and skipping on the actor gate, which is the new
trigger working. First real Dependabot PR after merge exercises the write path.

## 6. Recipe for the next consumer (phases 2+)

1. Read the unit's table in `README.md`; copy the caller from
   `workflow-templates/` or the README snippet.
2. Keep the caller job name stable if a ruleset requires that check, and record
   `gh pr checks` before/after (reusable calls report as `<caller job> / <callee job>`).
3. Public consumer on a read-only path: `@v1`. Anything holding a write token,
   and every private-repo consumer: `@<sha> # vX.Y.Z`.
4. Set the caller's `permissions:` to the callee's, no more.
5. PR body: what was removed, what inputs replaced it, executed-step diff
   (`gh run view <id> --json jobs`), permission diff, check-name diff, rollback
   (revert the PR).
6. Delete the old workflow files. No commented-out leftovers.
7. Watch the first `main` run after merge; the next tag proves a release path.

## 7. Open items

- Real release publish on `accel-exporter` (next tag, out of scope here), and
  on `ros-exporter` / `dns-benchmark` once #27 / #70 are merged — the next real
  tag on each is the only proof of the publish path.
- Bump consumers to `v1.1.0` where they hold a pin by SHA (the release jobs);
  read-only `@v1` callers pick it up automatically. `accel-exporter`'s
  goreleaser pin can stay on `v1.0.0` until the unit it uses changes.
- `$/` self-repository syntax once the linter supports it (deviation 9).
- Revisit `allowed_actions: selected` if GitHub fixes local reusable-workflow
  calls under that policy (deviation 4).
- Tag-deletion rejection for a non-bypass credential is not testable here: the
  only credential on this host is the account owner's, which bypasses by design.

## 8. Phase 2 rollout — public Go CI consumers

Batch 1 of the public-repo rollout: the two remaining public `go_ci` consumers
migrated to `go-ci.yml@v1`. Both PR runs were green on the first attempt; the
executed-step diffs show behaviour parity.

| Repo | PR | PR run | Golden run (pre) | Executed after | Dropped |
|---|---|---|---|---|---|
| `ros-exporter` | [#26](https://github.com/taihen/ros-exporter/pull/26) | [`46176328289`](https://github.com/taihen/ros-exporter/actions/runs/46176328289) green | `39318310389` | Checkout, Set up Go, build, Test (`-v ./...`, no `-race`) | `go mod download` (setup-go cache covers it) |
| `dns-benchmark` | [#69](https://github.com/taihen/dns-benchmark/pull/69) | [`46176333211`](https://github.com/taihen/dns-benchmark/actions/runs/46176333211) green | `46034176302` | Checkout, Set up Go, tidy, gofmt, vet, build, Test (`-race -v ./...` preserved) | none — all five gates preserved |

Neither repo's `main` ruleset had a required-check list, so the `Test` →
`test / test` check-name change was safe in both. `dns-benchmark`'s test
checkout loses `fetch-depth: 0` — no test step used history; `release.yml`
keeps it. Merge order: the two consumer PRs first, then the README/MIGRATION
change that adds their Consumers rows.

### Consumer gates, corrected 2026-12-01

The paragraph above is accurate about the required-check list and wrong about the
gate as a whole. All three consumer rulesets required one approving review, and
`accel-exporter` and `ros-exporter` also required last-push approval, code-owner
review and an extra approval for unattributed changes. A single-account repo
cannot produce any of those, so every consumer merge so far went through the
repository-role bypass, and a bypass skips the entire ruleset on that push: the
`code_scanning`, `code_quality` and `copilot_code_review` rules never applied to
the changes they were meant to watch.

Repaired on all three (rulesets `4705241`, `7917323`, `4446517`):
`required_approving_review_count: 0`, last-push / code-owner / extra approval
off, and `required_status_checks: test / test` added. Everything else is
unchanged: non-fast-forward, `deletion` where present, `code_scanning`,
`copilot_code_review`, `code_quality`, the merge methods and thread resolution.
`bypass_actors` stays `RepositoryRole: always`, because the owner must retain the
ability to bypass a stuck gate.

`test / test` is the context a `pull_request` run on the migrated callers actually
produced (verified on the migration PR runs, not read off the workflow files). A
repo that renames its caller job has to update its required context in the same
change.

### Batch 2 — `go-release-semantic.yml`

The remaining duplication in both repos was `release.yml`. It is now one unit
(`v1.1.0`, `contents: write`, no secret), and both callers are SHA-pinned by
contract because the job holds a write token:

| Repo | Removed | Caller | PR | Evidence |
|---|---|---|---|---|
| `ros-exporter` | inline checkout + setup-go + 4-target build + checksums + SBOM + semantic-release | `go-release-semantic.yml@d208b8a # v1.1.0`, `version-source: ref`, `sbom: true` | [#27](https://github.com/taihen/ros-exporter/pull/27) | binaries byte-identical to the inline commands (4/4); no-publish run [`46179936582`](https://github.com/taihen/ros-exporter/actions/runs/46179936582) green, semantic-release refused to publish off `main` |
| `dns-benchmark` | same, plus the tidy gate, 6 targets and the tap step split into its own job | `go-release-semantic.yml@d208b8a # v1.1.0`, `version-source: git-describe`, `ldflags: -s -w`, `tidy-check: true` | [#70](https://github.com/taihen/dns-benchmark/pull/70) | binaries byte-identical (6/6); no-publish run [`46179940423`](https://github.com/taihen/dns-benchmark/actions/runs/46179940423) green, `Update Homebrew tap` correctly skipped |

Both callers are SHA-pinned because the job holds `contents: write`. Both PRs
carry a temporary `workflow_dispatch` trigger, used for the no-publish run and
then reverted in the same branch — the merged diff touches only `release.yml`.
`dns-benchmark` also moves `cycjimmy/semantic-release-action` v4 → v8.1.4 as a
consequence of adopting the unit; its next real tag is what proves that.

Neither repo gets a `tap-script`/`script` input: RC5 is resolved by keeping the
tap step in `dns-benchmark`'s caller, not by parameterising `run:`.

### Exceptions — public repos not consuming shared workflows, and why

| Repo | Workflow(s) | Why it stays |
|---|---|---|
| `dns-benchmark` | `catalogue-freshness.yml`, `update-homebrew-tap.yml` | one-offs — design §3 lists them as never centralised |
| `mcp-ripestat` | `ci.yml` monolith (lint/test/build/CodeQL/docker/semantic-release) | phase 4; needs `docker-publish.yml` and split PRs (design §10: two PRs, release last); RC1 already landed (§5) |
| `mcp-ripestat` | `dependabot-auto-merge.yml`, `scorecard.yml`, `trivy.yml` | automerge composite is gated on RC6 prerequisites; scorecard/trivy are phase-5-optional one-offs |
| `kindle-dash` | `tests.yml` (Python) | `python-ci.yml` not built (phase 5, optional) |
| `games`, `taihen.github.io` | Pages deploy — two different mechanisms | phase 5, optional; centralise only if the two mechanisms converge (design §10) |
| `base-image` | 4 workflows, `secrets: inherit` in 3 files | RC8 applies; design §10: unscheduled until its own PR-validation failure is fixed |
| `kubernetes-event-exporter`, `terraform-aws-atlantis` | all workflows | forks — never centralised (upstream sync conflicts) |
