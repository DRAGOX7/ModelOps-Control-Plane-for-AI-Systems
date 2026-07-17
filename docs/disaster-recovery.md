# Disaster Recovery Notes

The repository contains local backup/restore automation and an isolated
restore drill. Phase 77 adds explicit PostgreSQL state and MinIO artifact
coordination, but it does not make the system highly available or provide
exactly-once recovery.

For a PostgreSQL-mode recovery rehearsal:

1. Restore PostgreSQL and MinIO into an isolated environment.
2. Initialize the versioned state schema.
3. Verify the backup manifest and checksums.
4. Start replicas with unique instance IDs.
5. Confirm `/v1/health/live` and `/v1/health/ready`.
6. Confirm MLflow resolves `baseline-classifier` and its `champion` alias.
7. Run the multi-replica coordination validator. It bootstraps the reference
   model inside its isolated MLflow/MinIO project and does not mutate the real
   champion alias.

Existing SQLite state remains usable in SQLite mode. Use
`scripts/migrate_state_to_postgres.py --dry-run` before any explicit import;
source files are never deleted and conflicting IDs are refused. Local files
that were not copied to MinIO are not magically available to another replica.

Production recovery still requires encrypted off-host backups, tested restore
procedures, retention policy, database point-in-time recovery, object-storage
versioning, and an operational approval process.

The Phase 81 single-VM package adds `backup.sh` and `restore-check.sh` for
Linux staging. The latter verifies checksums and compressed PostgreSQL dump
readability without changing live Docker state. This is local recovery
evidence, not disaster-recovery certification; encrypted off-host storage and
an isolated restore environment remain required.

The staging package supports optional `age` encryption for backup archives and
keeps the encryption recipient/key separate from the backup path. It also
provides explicit secret validation, least-privilege object-storage identities,
and an encrypted archive readability check. These are local recovery controls;
they do not prove off-host durability or disaster-recovery certification.

Deployment rollback is bounded to versioned application and configuration evidence. PostgreSQL schema downgrades, host changes, DNS, TLS, and Docker Engine changes are separate manual recovery operations.

## Kubernetes Boundary

Kubernetes is not currently a disaster-recovery target. Phase 84 recorded
`KUBERNETES_DEFERRED`; a future cluster would still require external database
and object-storage backups, tested restore procedures, storage ownership, and
an explicit RPO/RTO. Deleting a kind cluster must never be described as a
production recovery test.
