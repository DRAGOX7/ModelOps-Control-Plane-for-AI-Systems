"""Fixed permission identifiers used by the authorization policy."""

from enum import Enum


class Permission(str, Enum):
    HEALTH_READ = "health:read"
    METRICS_READ = "metrics:read"
    RELIABILITY_READ = "reliability:read"
    PREDICTIONS_INVOKE = "predictions:invoke"
    PREDICTIONS_READ = "predictions:read"
    MONITORING_READ = "monitoring:read"
    JOBS_CREATE = "jobs:create"
    JOBS_READ = "jobs:read"
    JOBS_CANCEL = "jobs:cancel"
    JOBS_ADMIN = "jobs:admin"
    MODELS_READ = "models:read"
    MODELS_PROMOTE_EVALUATE = "models:promote:evaluate"
    MODELS_PROMOTE_EXECUTE = "models:promote:execute"
    MODELS_PROMOTE_APPROVE = "models:promote:approve"
    MODELS_ROLLBACK = "models:rollback"
    AUDIT_READ = "audit:read"
    ADMIN_IDENTITY_READ = "admin:identity:read"
    ADMIN_IDENTITY_WRITE = "admin:identity:write"
    ADMIN_ROLE_READ = "admin:role:read"
    ADMIN_ROLE_WRITE = "admin:role:write"
    DEPLOYMENTS_READ = "deployments:read"
    DEPLOYMENTS_ROLLBACK_PLAN = "deployments:rollback:plan"
    DEPLOYMENTS_ROLLBACK_EXECUTE = "deployments:rollback:execute"


ALL_PERMISSIONS = frozenset(Permission)
