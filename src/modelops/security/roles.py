"""Versioned built-in role definitions."""

from dataclasses import dataclass

from modelops.security.permissions import ALL_PERMISSIONS, Permission


@dataclass(frozen=True)
class RoleDefinition:
    role_id: str
    display_name: str
    permissions: frozenset[Permission]
    version: int = 1
    builtin: bool = True


BUILTIN_ROLES: tuple[RoleDefinition, ...] = (
    RoleDefinition(
        "viewer",
        "Viewer",
        frozenset(
            {
                Permission.MODELS_READ,
                Permission.MONITORING_READ,
                Permission.JOBS_READ,
                Permission.RELIABILITY_READ,
                Permission.DEPLOYMENTS_READ,
            }
        ),
    ),
    RoleDefinition(
        "operator",
        "Operator",
        frozenset(
            {
                Permission.PREDICTIONS_INVOKE,
                Permission.JOBS_CREATE,
                Permission.JOBS_READ,
                Permission.JOBS_CANCEL,
                Permission.MONITORING_READ,
                Permission.MODELS_READ,
                Permission.MODELS_PROMOTE_EVALUATE,
                Permission.RELIABILITY_READ,
                Permission.DEPLOYMENTS_READ,
                Permission.DEPLOYMENTS_ROLLBACK_PLAN,
            }
        ),
    ),
    RoleDefinition(
        "model_reviewer",
        "Model reviewer",
        frozenset(
            {
                Permission.MODELS_READ,
                Permission.MODELS_PROMOTE_EVALUATE,
                Permission.MONITORING_READ,
                Permission.RELIABILITY_READ,
            }
        ),
    ),
    RoleDefinition(
        "model_approver",
        "Model approver",
        frozenset(
            {
                Permission.MODELS_READ,
                Permission.MODELS_PROMOTE_APPROVE,
                Permission.MODELS_PROMOTE_EXECUTE,
                Permission.MODELS_ROLLBACK,
            }
        ),
    ),
    RoleDefinition("administrator", "Administrator", ALL_PERMISSIONS),
    RoleDefinition(
        "deployment_operator",
        "Deployment operator",
        frozenset(
            {
                Permission.DEPLOYMENTS_READ,
                Permission.DEPLOYMENTS_ROLLBACK_PLAN,
                Permission.DEPLOYMENTS_ROLLBACK_EXECUTE,
            }
        ),
    ),
    RoleDefinition("service_account", "Service account", frozenset()),
)

BUILTIN_ROLE_MAP = {role.role_id: role for role in BUILTIN_ROLES}
