# Changelog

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
