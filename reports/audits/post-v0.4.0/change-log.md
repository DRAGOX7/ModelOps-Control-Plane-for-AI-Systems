# Audit Change Log

## `68ffff1` Pin patched full-install dependencies

- Updated the documented full-install GitPython and pyasn1 pins. GitPython was
  then advanced to `3.1.52` for `GHSA-rwj8-pgh3-r573`.
- Added a release-contract regression test.
- Verified the requirements-file pip-audit result has no non-ignored finding.

## `bc0af2e` Enforce streamed JSON request limits

- Replaced the header-only JSON size check with a reusable ASGI streaming limit
  middleware for `/v1` JSON requests.
- Preserved standardized `PAYLOAD_TOO_LARGE` responses and audit logging.
- Added regression tests and corrected API, security, template, and workload
  documentation.
- Added a readable bounded audit summary under `docs/audits/`.
