# Changelog

## v1.1.0 (unreleased)

- Add `go-release-goreleaser.yml`: goreleaser release job with QEMU/buildx and
  GHCR login, output `tag`.
- Selftest: `release-snapshot` job exercising the release path with
  `--snapshot` and no registry login.

## v1.0.0 (unreleased)

- Add `go-ci.yml`: test/tidy/gofmt/vet/build/cross-compile/lint, `contents: read`.
- Add `selftest.yml` (actionlint + zizmor + fixture matrix), `smoke.yml`
  (major-tag path), `audit-refs.yml` + `scripts/audit-refs.py` (public,
  unauthenticated drift report).
- Actions inside the shared workflows are pinned by commit hash; `persist-credentials`
  is disabled and the release job runs without the Actions cache.
