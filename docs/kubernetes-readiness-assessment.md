# Kubernetes Readiness Assessment

## Decision

**KUBERNETES_DEFERRED**

Kubernetes was evaluated and deferred because the current single-host
deployment, traffic profile, availability requirements, and operational scope
do not yet justify the added complexity. The application remains
Kubernetes-ready through portable configuration, health probes, shared-state
contracts, immutable image controls, and deployment contracts.

This is a deployment decision for the current production-style local ModelOps
control plane, not a claim that Kubernetes is unnecessary permanently.

## Evidence Reviewed

| Area | Current evidence | Assessment |
| --- | --- | --- |
| Deployment | Phase 81 provides a single-VM Docker Compose/Nginx/systemd staging package. | A single host is the supported staging target. |
| Capacity | Phase 80 defines smoke, baseline, load, stress, spike, soak, recovery, jobs, auth, and multi-replica scenarios. | The repository contains the harness and thresholds, but no committed measured report that certifies production capacity. |
| Traffic | The documented profiles range from 1 RPS smoke to bounded local stress/spike scenarios. | No sustained production traffic requirement is established. |
| Availability | SLOs are explicit engineering objectives, including 99.5% API availability and 99.0% prediction availability. | They are not independently measured production guarantees and there is no multi-zone requirement. |
| State | PostgreSQL and MinIO support a small coordinated replica rehearsal; SQLite remains the local default. | Shared state is a useful portability boundary, not evidence that a cluster is required. |
| Jobs | API and workers have separate contracts, leases, heartbeats, recovery codes, and bounded local workers. | Worker separation is ready for a later deployment target, but queue scale is not yet a Kubernetes driver. |
| Operations | The project is maintained as a portfolio/local system with documented runbooks and manual controls. | There is no dedicated platform team or 24x7 on-call requirement represented here. |
| Recovery | Backup, verification, isolated restore, and deployment rollback tooling exist for local/VM operation. | Kubernetes would add rollout primitives, not remove the need for database/object-storage recovery design. |
| Security | Digest-pinned images, SBOMs, scans, secret-file handling, least-privilege Compose networks, and rollback gates exist. | Kubernetes controls would be an additional enforcement layer, not a substitute for current controls. |

## Decision Criteria

Kubernetes is justified when it solves a demonstrated operational problem whose
value exceeds the cost of cluster ownership. The relevant criteria are:

| Criterion | Current state | Kubernetes impact |
| --- | --- | --- |
| More than one host | Not required | Strong trigger for scheduling and service discovery. |
| Independent scaling | Not demonstrated | Useful when API and workers have materially different load curves. |
| Host-failure rescheduling | Not required for current staging | Strong trigger for a real availability objective. |
| Multiple environments | Compose and a VM blueprint are sufficient today | Kubernetes becomes more valuable when repeatable environment parity is required. |
| Rolling releases | Manual/controlled Compose deployment exists | Kubernetes adds standard rollout primitives, but does not replace compatibility gates. |
| Strict availability target | Not established | Required before paying for HA control-plane and multi-node operation. |
| Tenant/workload isolation | Not required | Namespace and policy isolation may justify Kubernetes later. |
| Managed cluster available | Not selected | Lowers platform burden, but still introduces cloud and cluster cost. |
| Platform operating capacity | Small project scope | Current staffing does not justify self-managed cluster ownership. |

## What Compose Satisfies Today

The current Compose and single-VM packages already provide:

- separate API, trainer, MLflow, PostgreSQL, MinIO, and observability services;
- explicit liveness and readiness probes;
- environment-driven configuration and file-backed staging secrets;
- digest-pinned staging API images and CI security/SBOM evidence;
- shared PostgreSQL/MinIO contracts for the small multi-replica rehearsal;
- bounded background workers with leases, heartbeats, cancellation, and restart
  recovery behavior;
- model promotion, rollback, backup verification, and operational smoke checks;
- persistent volumes and documented backup/restore procedures for one host.

These controls are production-style local engineering evidence. They are not a
high-availability or cloud deployment claim.

## Current Compose Limitations

Compose does not provide automatic host-failure rescheduling, multi-zone
availability, a cluster scheduler, distributed ingress, or a shared control
plane. The current local rate limiter and some metrics remain process-local,
and local Docker volumes are not a disaster-recovery destination. These are
known limitations, but none is currently tied to a measured requirement that
would justify Kubernetes.

## Adoption Triggers

Reopen this decision when one or more of these conditions is real and funded:

1. Sustained need for more than one host or automatic recovery after host loss.
2. Independent API and worker scaling based on measured queue depth or request
   rate.
3. Multiple staging/production environments requiring identical rollout policy.
4. Frequent rolling releases where bounded deployment downtime is a material
   risk.
5. A stricter availability target with an owner, error budget, and on-call
   process.
6. Tenant or workload isolation that cannot be handled by the current network
   and credential boundaries.
7. A managed Kubernetes platform is already available and its cost is lower
   than operating equivalent VM automation.
8. An operator with time and expertise to maintain cluster upgrades, policies,
   networking, storage, and incident response.

## Reassessment Sequence

When a trigger is reached, use this bounded sequence:

1. Capture representative API and job traffic with the Phase 80 harness.
2. Define the availability, latency, recovery, and scaling requirements.
3. Decide whether managed PostgreSQL and object storage remain external to the
   cluster.
4. Select one packaging approach, preferably Kustomize for this repository;
   do not maintain Helm and Kustomize versions in parallel without a need.
5. Validate a local kind rehearsal before any real cluster deployment.
6. Add policy, signature, rollback, backup, and failure-injection gates before
   calling the package staging-ready.

## Portability Boundary

No application runtime code depends on Kubernetes. Configuration remains
environment-driven, health endpoints use standard HTTP, PostgreSQL and MinIO
contracts are deployment-neutral, and API/workers communicate through existing
repository and artifact contracts. This keeps a future Kubernetes package at
the deployment boundary.

## Limitations

This assessment does not provide cloud pricing, cluster performance results,
multi-zone recovery evidence, or a production capacity certification. It is a
reasoned deferment based on the current repository evidence and scope.
