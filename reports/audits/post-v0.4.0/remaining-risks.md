# Remaining Risks

## Confirmed scope limitations

- This is a production-style local control-plane prototype, not a fully
  production-ready, highly available, or cloud-deployed service.
- Docker Desktop was unavailable during this audit. Remote CI security evidence
  was inspected, but no new image or runtime scan was produced from this branch.
- Remote staging, external DNS/TLS, image signing, managed secret rotation,
  DAST, and real disaster-recovery infrastructure remain external work.
- Legacy unversioned compatibility routes remain unauthenticated by design.
- Rate limiting and some audit/operational state are intentionally local-process
  controls unless the PostgreSQL distributed-state topology is selected.

## Recommendation

The two fixes are backward-compatible security and documentation corrections.
After remote CI, Docker/Trivy, and release-evidence gates pass for this branch,
recommend a `v0.4.1` patch release. Do not move or modify the existing `v0.4.0`
tag or draft release.
