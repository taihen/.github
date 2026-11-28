# Changelog

## v1.1.0

New unit. `go-ci.yml` and `go-release-goreleaser.yml` are unchanged, so the
pilot needs no action; the moving `v1` tag picks this up.

- `go-release-semantic.yml`: semantic-release release job for Go repos whose
  history is the release process. Full-history checkout, setup-go, optional
  `go mod tidy -diff` gate, one `CGO_ENABLED=0` cross build per `GOOS/GOARCH`
  target into `dist/<binary-name>-<goos>-<goarch>[.exe]`, `sha256sum`
  checksums written before the SBOM, optional SPDX-JSON SBOM, then
  semantic-release via the repo's own `.releaserc.json`. Outputs
  `new_release_published` and `new_release_git_tag`; job name `release`.
- Permissions: `contents: write` only (no `packages: write`). Callers grant the
  same; nothing in the unit pushes a container image.
- No tap/script input and no secrets block. A repo-specific post-release step
  stays in the caller as a second job reading the outputs — `HOMEBREW_TAP`
  remains a repo-local secret and is never passed here (security review RC5).
- `selftest.yml`: `release-semantic-snapshot` exercises the whole unit against
  `fixtures/go-simple` (four-target build, checksums, SBOM, semantic-release
  with `dry-run: true`), so the release path is covered without publishing. It
  is skipped for `pull_request`, like `release-snapshot`, because it holds a
  write token.
- `readme`: unit table, input table, caller snippet, consumer rows.
  `workflow-templates/go-release-semantic.yml` added.

Consumer-visible deltas for the two migrations: none in the built artifacts
(byte-identical binaries verified against the inline commands), and the release
config stays in each repo's `.releaserc.json`. The check name moves from
`Create Release` to `<caller job> / release`, and the unit pins
`cycjimmy/semantic-release-action` at v8.1.4 — `dns-benchmark` moves from the
v4 action as part of adopting the unit.

## v1.0.0

First release. Phase 0 of the shared-workflow migration: the central repo is
protected and gated before any consumer exists.

- `go-ci.yml`: test job with tidy/gofmt/vet/build/test/cross-compile/lint,
  `contents: read`, no secrets.
- `go-release-goreleaser.yml`: goreleaser release job with QEMU/buildx and
  container-registry login, `contents: write` + `packages: write`, output `tag`.
- `selftest.yml`: actionlint + zizmor, a `go-ci` fixture matrix (lint on/off,
  cache on/off, cache path set/empty, cross-compile set/empty, each boolean step
  on and off, non-root working directory) and a `release-snapshot` job that
  exercises the release path with `--snapshot` and no registry login.
- `smoke.yml`: calls `go-ci.yml@v1`, the ref consumers use.
- `audit-refs.yml` + `scripts/audit-refs.py`: weekly public-only, unauthenticated
  drift report; fails on branch refs in consumers.
- Third-party actions inside the shared workflows are pinned by commit hash,
  `persist-credentials` is disabled, and the release job runs without the
  Actions cache.
