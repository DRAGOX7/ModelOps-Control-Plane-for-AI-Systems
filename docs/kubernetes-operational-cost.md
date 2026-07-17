# Kubernetes Operational Cost Comparison

This document compares the current single-VM Compose blueprint with a future
Kubernetes deployment. It is a planning comparison, not a cloud quote. Costs
vary by provider, region, instance class, storage tier, traffic, and support
plan.

## Summary

For the current workload, Docker Compose on one VM has the lower operational
cost and the smaller failure surface. Kubernetes becomes economically sensible
when its scheduling, independent scaling, and availability capabilities avoid a
larger operational or business cost than the cluster itself.

| Cost area | Single-VM Compose | Kubernetes | Current conclusion |
| --- | --- | --- | --- |
| Compute | One VM sized for API, worker, and local services. | At least a control plane plus worker capacity, or a managed cluster fee plus nodes. | Compose is cheaper for one host. |
| Control plane | Docker Engine and Compose maintenance. | Managed control-plane charge or self-managed control-plane operations. | No current requirement offsets this cost. |
| Storage | VM-attached PostgreSQL/MinIO volumes with backup scripts. | Persistent volumes, storage classes, snapshots, reclaim policy, and backup integration. | Kubernetes adds storage policy and failure-mode work. |
| Networking | Nginx and host firewall. | Ingress, load balancer, CNI, network policies, and TLS integration. | More capability, more components to operate. |
| Observability | Prometheus, Grafana, Loki, and Alertmanager in Compose. | Pod/container metrics, rollout/HPA/PV metrics, log shipping, and retention. | Existing observability remains useful but needs aggregation. |
| Security | Compose networks, secret files, non-root images, scans, SBOMs, and manual gates. | Kubernetes Secrets, RBAC, network policies, admission/signature checks, and policy tooling. | Kubernetes strengthens enforcement only when its controls are operated correctly. |
| Backup/DR | Local backup, verification, restore, and isolated drill. | External backup destination plus cluster, PVC, database, and object-storage recovery. | In-cluster-only backups would not be sufficient. |
| Maintenance | Patch one host and a small service set. | Cluster upgrades, node lifecycle, CNI, ingress, storage, policies, and workload upgrades. | Maintenance burden is materially higher. |
| Developer experience | `docker compose up` and local scripts. | kind/k3d, image loading, manifests, secrets, and cluster cleanup. | Compose remains the fastest path for contributors. |

## Cost Drivers

The largest future cost drivers are not only CPU and memory:

- minimum node count required for failure tolerance;
- managed control-plane and load-balancer charges;
- persistent database and object-storage capacity;
- off-host backups, snapshots, and retention;
- centralized log and metric ingestion;
- TLS certificate and DNS operations;
- cluster patching, upgrades, and incident response;
- engineering time for policy, RBAC, network, and storage debugging.

The API and worker resource requests should be based on measured Phase 80
reports, not invented values. The repository currently defines bounded test
profiles and thresholds but does not contain a committed production capacity
measurement from which to size a cluster.

## Break-Even Questions

Before selecting Kubernetes, answer:

1. What host failure or scaling event is expensive enough to justify the
   additional platform cost?
2. What minimum replica count and availability target are required?
3. Can PostgreSQL and MinIO remain externally managed or VM-hosted?
4. Who owns cluster upgrades, security patches, backups, and alerts?
5. Is a managed cluster already available through the organization?
6. Can the measured traffic keep the minimum cluster nodes meaningfully used?

## Cost-Controlled Adoption Path

If a trigger is reached, start with a local kind rehearsal and a managed-state
staging design. Keep Compose as a supported fallback. Add cluster resources in
small steps: API and worker deployments first, then ingress/policies, then
observability and controlled rollback. Avoid self-hosting PostgreSQL and MinIO
in Kubernetes until storage, backup, and upgrade ownership are explicit.

## Decision

Kubernetes is **deferred** for the current project. The recommended deployment
remains the Phase 81 single-VM Compose package. Reassess after measured
representative load, a real multi-host requirement, or an available managed
Kubernetes platform changes the cost/benefit balance.
