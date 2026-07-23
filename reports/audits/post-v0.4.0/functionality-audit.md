# Functionality Audit

## Verified flows

- API request/response, authentication, authorization, rate limiting, audit,
  model lifecycle, jobs, monitoring, adapter, promotion, rollback, identity,
  and release-contract tests were exercised by the 447-test unit suite.
- OpenAPI was regenerated and remains version `0.4.0` with 56 paths; the audit
  introduces no route or response-contract change.
- DVC DAG and local Compose configuration passed. Staging Compose correctly
  fails without mandatory image variables and passes when evaluated with
  `deploy/staging/.env.staging.example`.
- The aggregate Copier validator and individual generated runtime checks passed
  for tabular, image, text, and deterministic RAG workloads.

## Confirmed defect

| ID | Severity | Entry point | Evidence | Resolution |
| --- | --- | --- | --- | --- |
| FUNC-001 | Medium | `/v1/*` JSON request body | The old guard in `src/modelops/serving/app.py` rejected only an oversized declared `Content-Length`; a chunked body without that header bypassed the byte cap. | `bc0af2e` installs stream-aware ASGI enforcement and tests declared and streamed oversize bodies. |

The changed behavior is intentionally limited to invalid oversized `/v1` JSON:
it now receives the existing `413 PAYLOAD_TOO_LARGE` shape rather than reaching
downstream parsing or prediction logic.
