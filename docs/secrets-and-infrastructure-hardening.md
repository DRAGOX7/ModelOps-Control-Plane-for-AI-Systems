# Secrets And Infrastructure Hardening

The staging package uses file-backed secrets, least-privilege database and
object-storage identities, segmented internal networks, hardened containers,
security scanning, SBOM generation, optional image-signature verification, and
encrypted-backup support. It is not an independently audited or certified
production security environment.

## Secret Sources

Application settings resolve a logical secret from an explicit `*_FILE` path,
then an explicitly supplied direct environment value, then a safe development
default where one exists. A direct value and a file path for the same logical
secret are rejected as ambiguous. Secret files must be regular, non-symlink
files; POSIX deployments require no group/world permission bits. Windows ACL
validation remains a host responsibility.

The local Compose stack keeps clearly marked demo values for frictionless
development. Staging uses `/opt/modelops/secrets` and does not put secret
values in `.env.staging`.

```bash
deploy/staging/scripts/generate-secrets.sh \
  --output=/opt/modelops/staging/.env.staging \
  --secret-dir=/opt/modelops/secrets
deploy/staging/scripts/validate-secrets.sh --secret-dir=/opt/modelops/secrets
deploy/staging/scripts/rotate-secrets.sh --secret-dir=/opt/modelops/secrets
```

Rotation takes a backup when the stack is running, writes files through a
0600 temporary file followed by an atomic rename, and prints no secret values.
The database bootstrap password is not rotated automatically without a
verified migration procedure.

## Data And Network Boundaries

PostgreSQL has separate application, MLflow, migration, and backup identities.
MinIO policies separate MLflow artifacts, job artifacts, backup readers, and
backup writers. The API receives job-artifact access and never receives the
MinIO root credential. PostgreSQL and MinIO are on the state network only;
application, observability, and edge memberships are explicit in the staging
Compose file.

Services use `no-new-privileges`, dropped Linux capabilities, bounded PIDs,
health checks, and non-root execution where compatible. Stateful services keep
writable volumes as documented exceptions to a blanket read-only filesystem.

## Images, CI, And Backups

The staging API base image is digest-pinned. `verify-image.sh` rejects
`latest`, checks a repository digest, and verifies a Cosign signature when
`--require-signature` is enabled. `sign-image.sh` supports keyless or explicit
Cosign keys without printing private material. Real signing identity setup is
still an external operator step.

CI blocks critical vulnerabilities and high vulnerabilities unless an explicit,
owned, expiring exception is introduced. Medium and low findings are reported.
CI uploads API and MLflow SBOMs plus scan reports for seven days.

Staging backups can be encrypted with `age`:

```bash
deploy/staging/scripts/backup.sh \
  --env-file=/opt/modelops/staging/.env.staging \
  --encrypt --age-recipient="$MODELOPS_BACKUP_AGE_RECIPIENT"
deploy/staging/scripts/restore-check.sh \
  --backup-path=/opt/modelops/staging/backups/modelops-staging-...tar.gz.age
```

Keep the age recipient/private key separately from the backup destination. A
local encrypted file is not off-host disaster recovery; use an access-limited
remote S3-compatible bucket, secure mounted volume, or encrypted remote store
with retention, immutability, and restore verification.

## Residual Risks

Docker Compose network segmentation is not a substitute for host firewalling.
MLflow remains an internally trusted, unauthenticated service unless a reverse
proxy policy is added. Certificate issuance, HSTS rollout, VM patching, SSH
key rotation, secret retention, object versioning, and alert ownership remain
deployment responsibilities. Future work includes managed secret providers,
centralized tamper-evident logs, signed provenance/attestation, and a formal
vulnerability exception process.

Deployment rollback evaluates secret-reference compatibility by logical name
only. It never restores old plaintext secrets, stores raw environment files in
release evidence, or treats a secret rotation as a transactional rollback. A
target requiring an unavailable logical secret is blocked for operator review.

## Kubernetes Boundary

Phase 84 evaluated but deferred Kubernetes. No Kubernetes Secret, RBAC object,
or cluster credential is committed. If adoption is revisited, secrets should
be externally created or supplied by an approved secret-management process;
placeholder values must remain outside tracked manifests.
