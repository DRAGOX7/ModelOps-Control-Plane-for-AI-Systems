# ModelOps Single-VM Staging Package

This directory is a deployable staging package for a single Ubuntu or Debian
VM. It runs the existing production-style local ModelOps control plane behind
Nginx with HTTPS termination, persistent Compose volumes, PostgreSQL-backed
state, MinIO artifacts, Prometheus, Alertmanager, Loki, Promtail, and Grafana.

It is an operational package, not evidence that this repository has been
deployed to a real VM. Remote validation remains pending until a VM, DNS, TLS
certificate, and operator credentials are supplied.

## Host Preparation

```bash
sudo deploy/staging/scripts/bootstrap-host.sh --dry-run
sudo deploy/staging/scripts/bootstrap-host.sh
sudo deploy/staging/scripts/configure-firewall.sh --dry-run
sudo deploy/staging/scripts/configure-firewall.sh --apply --ssh-source=203.0.113.10/32
```

The firewall script never flushes rules and refuses to apply rules without an
explicit SSH source CIDR. Keep SSH restricted to the approved operator or
bastion network.

## Configure Secrets

Copy the package and repository monitoring configuration to the VM, then run:

```bash
chmod +x deploy/staging/scripts/*.sh
deploy/staging/scripts/generate-secrets.sh --output=/opt/modelops/staging/.env.staging
chmod 600 /opt/modelops/staging/.env.staging
```

Review hostnames, DNS, image tags, and certificate paths. The generated file
must never be committed or printed. Obtain a certificate with Certbot or use a
managed certificate process, then place `fullchain.pem` and `privkey.pem` in
the configured certificate directory with restrictive permissions.

Before the first identity-mode readiness check, bootstrap exactly one
administrator against the initialized PostgreSQL state. Run this interactively
on the VM and keep the one-time credential out of CI logs and shell history:

```bash
docker compose --env-file /opt/modelops/staging/.env.staging \
  -f /opt/modelops/staging/docker-compose.staging.yml \
  run --rm --no-deps api python /app/scripts/bootstrap_identity.py --output-key-once
```

Store the returned `mops_...` credential in the operator secret process, then
use it for `MODELOPS_VERIFY_API_KEY`. The bootstrap utility refuses a second
enabled administrator. Do not put the one-time credential in the repository,
Compose YAML, or a service log.

## Deploy and Verify

```bash
deploy/staging/scripts/deploy.sh --env-file=/opt/modelops/staging/.env.staging --dry-run
deploy/staging/scripts/deploy.sh --env-file=/opt/modelops/staging/.env.staging --image-tag=staging-0.3.0
deploy/staging/scripts/verify.sh --env-file=/opt/modelops/staging/.env.staging --base-url=https://staging.example.com
```

The deployment script validates Compose, copies monitoring configuration into
the host config path, backs up a running prior stack, initializes idempotent
database schemas through the existing application composition, starts the
stack, and runs verification. It does not use `docker compose down -v`.

Release metadata is written to `/opt/modelops/releases/current.json` and the
deployment manifest is kept under the package runtime directory. Metadata
contains hashes and image references, never passwords or API keys.

## Backup, Recovery, and Rollback

```bash
deploy/staging/scripts/backup.sh --env-file=/opt/modelops/staging/.env.staging
deploy/staging/scripts/restore-check.sh --backup-path=/opt/modelops/staging/backups/modelops-staging-YYYYMMDDTHHMMSSZ
deploy/staging/scripts/rollback.sh --env-file=/opt/modelops/staging/.env.staging --release-path=/opt/modelops/releases/previous.json --dry-run
deploy/staging/scripts/collect-diagnostics.sh --env-file=/opt/modelops/staging/.env.staging
```

`restore-check.sh` verifies the backup without mutating live state. A real
restore requires the existing restore procedure and operator approval. The
rollback script restores an explicitly selected application image/release and
does not perform a destructive database rollback. Preserve failed-stack
diagnostics with `--keep-failed-stack` when investigating an incident.

## Service Access

Only Nginx publishes ports 80 and 443. PostgreSQL, MinIO, MLflow, Prometheus,
Alertmanager, Loki, and Grafana stay on the internal network; Grafana is
reached through its separate restricted hostname. `/metrics` is intentionally
not public through the proxy. Use the API readiness endpoint before routing
traffic:

```text
GET /v1/health/live
GET /v1/health/ready
```

Install the systemd unit after validating the manual deployment:

```bash
sudo cp deploy/staging/systemd/modelops-staging.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now modelops-staging.service
```

This package is a single-VM staging design. It has no high availability,
distributed secret manager, centralized audit retention, managed database,
off-host encrypted backup, or disaster-recovery certification.

## Phase 82 Hardening

Use `generate-secrets.sh` to create a non-secret environment file plus 0600
secret files under `/opt/modelops/secrets`; use `validate-secrets.sh` before
startup. The staging Compose file mounts each secret only where required and
uses `edge`, `application`, `state`, and `observability` networks. The API is
non-root with dropped capabilities and a digest-pinned Python base image.

```bash
deploy/staging/scripts/generate-secrets.sh \
  --output=/opt/modelops/staging/.env.staging \
  --secret-dir=/opt/modelops/secrets
deploy/staging/scripts/validate-secrets.sh --secret-dir=/opt/modelops/secrets
python scripts/validate_infrastructure_security.py
```

Optional `verify-image.sh --require-signature` and `backup.sh --encrypt` fail
closed unless Cosign or age configuration is supplied. These are operator
controls for a production-style local staging blueprint, not a certification.
