"""Typed deployment rollback failures."""


class DeploymentError(RuntimeError):
    """Base error for deployment lifecycle operations."""


class ReleaseNotFoundError(DeploymentError):
    pass


class RollbackPlanNotFoundError(DeploymentError):
    pass


class DeploymentStateStaleError(DeploymentError):
    code = "DEPLOYMENT_STATE_STALE"


class RollbackBlockedError(DeploymentError):
    code = "ROLLBACK_BLOCKED"


class RollbackLockConflictError(DeploymentError):
    code = "ROLLBACK_LOCK_CONFLICT"


class RollbackApprovalError(DeploymentError):
    code = "ROLLBACK_APPROVAL_REQUIRED"


class RollbackExecutionError(DeploymentError):
    pass
