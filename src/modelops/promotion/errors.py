"""Errors raised by the policy and execution layers."""


class PromotionError(RuntimeError):
    """Base error for controlled promotion operations."""


class UnknownPromotionPolicyError(PromotionError):
    pass


class DuplicatePromotionPolicyError(PromotionError):
    pass


class PromotionDecisionNotFoundError(PromotionError):
    pass


class PromotionDecisionStaleError(PromotionError):
    pass


class PromotionManualApprovalError(PromotionError):
    pass


class PromotionExecutionError(PromotionError):
    pass


class PromotionRegistryError(PromotionError):
    pass
