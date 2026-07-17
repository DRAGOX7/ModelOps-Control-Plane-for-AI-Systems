# Staging Deployment Blueprint

## Phase 81 Package

The repository now includes a concrete single-VM staging package under
[`deploy/staging/`](../deploy/staging/). It is designed for an Ubuntu/Debian VM
with Docker Compose, Nginx TLS termination, persistent volumes, internal
PostgreSQL/MinIO/MLflow/observability services, and manual deployment control.

Use the package README for the operator sequence:

```bash
deploy/staging/scripts/bootstrap-host.sh --dry-run
deploy/staging/scripts/generate-secrets.sh --output=/opt/modelops/staging/.env.staging
deploy/staging/scripts/deploy.sh --env-file=/opt/modelops/staging/.env.staging --dry-run
deploy/staging/scripts/verify.sh --env-file=/opt/modelops/staging/.env.staging --base-url=https://staging.example.com
```

`deploy/staging/docker-compose.staging.yml` is separate from the local
development Compose file and does not change the normal Docker volumes or
service definitions. The repository has not been connected to a real VM, DNS
zone, certificate issuer, or GitHub environment, so remote deployment and
public HTTPS verification remain pending.

This is a realistic staging plan for ModelOps Control Plane on a single VM. It
is a blueprint, not an implemented cloud deployment.

## Kubernetes Evaluation

Phase 84 evaluated Kubernetes and recorded `KUBERNETES_DEFERRED`. The current
traffic, single-host availability scope, and operating model do not justify
replacing this Compose package. Reconsider Kubernetes when measured traffic
requires more than one host, API and workers need independent scaling, or a
strict availability target and platform owner exist. See the
[readiness assessment](kubernetes-readiness-assessment.md) and
[cost comparison](kubernetes-operational-cost.md).

The project remains a production-style local prototype. This document describes
how a small staging environment could be operated with Docker Compose before a
larger production deployment is designed.

## Target Shape

- One Linux VM.
- Docker Engine and Docker Compose plugin.
- Reverse proxy such as Caddy or Nginx.
- HTTPS at the reverse proxy.
- Environment-specific `.env` file based on `.env.staging.example`.
- Persistent Docker volumes for PostgreSQL, MinIO, Grafana, MLflow artifacts,
  and reports.
- Firewall exposing only required ports.
- Smoke tests after deploy.

## Suggested Network Exposure

Expose through the reverse proxy:

- FastAPI: `https://modelops-api.staging.example.com`
- MLflow: private network, VPN, or restricted admin hostname
- Grafana: private network, VPN, or restricted admin hostname
- MinIO console: private network or temporarily exposed only for admin tasks

Keep direct service ports closed to the public internet where possible:

- PostgreSQL `5432`
- MinIO API `9000`
- MinIO console `9001`
- MLflow `5000`
- Prometheus `9090`
- Grafana `3000`

## Reverse Proxy

Caddy example concept:

```text
modelops-api.staging.example.com {
  reverse_proxy localhost:8000
}
```

For Nginx, terminate TLS at Nginx and proxy to `localhost:8000`. Keep API keys
in headers and avoid logging raw `X-API-Key` values.

## Environment

Create a staging env file from placeholders:

```bash
cp .env.staging.example .env
```

Replace every placeholder value before starting the stack. Do not reuse local
demo API keys, database passwords, or MinIO credentials.

## Persistent Data

Persist and back up:

- PostgreSQL MLflow metadata volume.
- MinIO artifact storage volume.
- Grafana dashboard state volume.
- `reports/` for audit logs, drift reports, batch reports, and inference logs.
- `configs/` and DVC metadata through Git.

Use tested volume backups before changing model registry aliases or upgrading
images.

For the current single-VM blueprint, use the local backup automation before
risky operations:

```bash
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 \
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

The generated backup captures PostgreSQL MLflow metadata, MinIO MLflow
artifacts, audit logs, and batch prediction reports. It intentionally excludes
`.env` files and secrets. Store environment secrets separately in the staging
secret process.

Periodically run the isolated restore drill from an operator workstation:

```bash
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 \
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

The drill validates restore mechanics in temporary Docker volumes. It is useful
staging evidence, but it is not a substitute for encrypted off-host backups,
scheduled restore drills, or formal RPO/RTO ownership.

## Start And Smoke Test

```bash
docker compose --env-file .env up -d api prometheus grafana
docker compose ps
curl --fail https://modelops-api.staging.example.com/v1/health
curl --fail https://modelops-api.staging.example.com/v1/metadata
```

Then run authenticated checks:

```bash
curl --fail \
  -H "X-API-Key: ${MODELOPS_API_KEY}" \
  https://modelops-api.staging.example.com/v1/models/current
```

Run the local k6 smoke script from an operator workstation by setting
`BASE_URL` to the staging URL and `API_KEY` to the staging API key.

## Rollback Procedure

1. List versions with `GET /v1/models/versions`.
2. Confirm the target version and reason.
3. Call admin-protected `/v1/models/rollback`.
4. Confirm `/v1/models/current`.
5. Run a prediction smoke test.
6. Check audit events and API logs.
7. Notify stakeholders that the staging alias moved.

## Promotion Procedure

1. Promote a validated version to `staging`.
2. Run smoke predictions and review metrics.
3. Promote `staging` to `champion` with reload enabled.
4. Confirm current model and prediction readiness.
5. Check audit events.

## Monitoring URLs

Suggested restricted staging URLs:

- FastAPI docs: `https://modelops-api.staging.example.com/docs`
- MLflow: restricted admin hostname or VPN
- Prometheus: restricted admin hostname or VPN
- Grafana: restricted admin hostname or VPN
- MinIO console: restricted admin hostname or VPN

## Operational Risks

- Docker Compose on one VM is not highly available.
- In-process rate limits reset on API restart and are not distributed.
- Local JSONL audit logs are not tamper-evident.
- Backups must be tested; volume snapshots alone are not a restore strategy.
- Local backup artifacts are not encrypted or copied off-host unless the
  operator adds that process.
- MLflow, MinIO, Grafana, and PostgreSQL need stronger access control before
  exposure beyond a private staging network.
- HTTPS and firewall rules are operator responsibilities in this blueprint.

## Phase 82 Secret And Infrastructure Controls

Generate staging configuration with secret files outside the repository:

```bash
deploy/staging/scripts/generate-secrets.sh \
  --output=/opt/modelops/staging/.env.staging \
  --secret-dir=/opt/modelops/secrets
deploy/staging/scripts/validate-secrets.sh --secret-dir=/opt/modelops/secrets
python scripts/validate_infrastructure_security.py
```

The staging Compose file mounts only the secret files needed by each service.
PostgreSQL and MinIO are state-network-only; the API uses an application role
and job-artifact policy rather than storage root credentials. The proxy is the
only published service. `cap_drop: ALL`, no-new-privileges, PID limits, a
non-root API image, read-only compatible filesystems, and explicit tmpfs paths
are applied where compatible. Stateful volume services are documented
exceptions.

The package supports optional Cosign digest/signature verification and `age`
backup encryption. Neither is claimed as active until the operator supplies a
signing identity or recipient and enables the corresponding verification.

Deployment rollback is exposed as a protected, checkpointed workflow with
release history and compatibility gates. Use the manual rollback workflow or
the staging rollback scripts. It requires a verified backup, uses maintenance
mode to pause mutable operations, and does not automatically downgrade
PostgreSQL schemas or delete Docker volumes.
