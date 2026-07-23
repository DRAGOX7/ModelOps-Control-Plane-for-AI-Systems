# Test Gap Analysis

## Coverage added

- `tests/unit/test_request_size.py` adds direct ASGI coverage for a streamed
  JSON body without `Content-Length`, a declared-length short circuit, standard
  error formatting, audit behavior, and non-`/v1` compatibility.
- `tests/unit/test_release_contract.py` asserts the documented full install
  retains patched GitPython and pyasn1 pins.

## Existing coverage exercised

The suite covers route and identity controls, failures, registry operations,
jobs and persistence contracts, monitoring, templates, Docker/staging
configuration, backup/restore scripts, and release workflow contracts.

## Remaining coverage limits

- No local Docker Desktop runtime verification was possible in this audit.
- Model artifact attacks and production database failure modes still require
  controlled external integration environments.
- The full suite needs sharding under the execution harness time limit; all
  447 collected tests passed in bounded shards, with one existing skip and one
  MLflow integer-schema warning.
