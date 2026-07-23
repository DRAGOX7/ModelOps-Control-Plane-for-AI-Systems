# Documentation Audit

## Corrected statements

- JSON body limits are stream-aware, not only active when `Content-Length` is
  present.
- Template docs and the README now consistently identify four supported
  generated workloads: tabular, image, text, and deterministic RAG.
- `SECURITY.md` now identifies `v0.4.x` rather than obsolete `v0.1.x` as the
  supported release line.
- The README links this audit summary and retains the production-style local
  scope wording.

## Validation

Markdown link validation and release-claim validation passed. Documentation
continues to distinguish local, single-VM staging, and unavailable external
infrastructure; it does not claim Kubernetes, cloud deployment, signing, or
remote staging completion.
