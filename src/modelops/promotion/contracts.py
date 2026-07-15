"""Generic, workload-neutral policy contracts."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable

from modelops.promotion.errors import DuplicatePromotionPolicyError, UnknownPromotionPolicyError
from modelops.promotion.models import PromotionContext, PromotionDecision


class PromotionPolicy(ABC):
    policy_id: str
    version: str

    @abstractmethod
    def evaluate(self, context: PromotionContext) -> PromotionDecision:
        """Evaluate fixed evidence deterministically without mutating a registry."""


class PromotionPolicyRegistry:
    """Explicit registry; no import strings or dynamic loading are permitted."""

    def __init__(self, policies: Iterable[PromotionPolicy] = ()) -> None:
        self._policies: dict[str, PromotionPolicy] = {}
        for policy in policies:
            self.register(policy)

    def register(self, policy: PromotionPolicy) -> None:
        if policy.policy_id in self._policies:
            raise DuplicatePromotionPolicyError(f"Policy already registered: {policy.policy_id}")
        self._policies[policy.policy_id] = policy

    def get(self, policy_id: str) -> PromotionPolicy:
        try:
            return self._policies[policy_id]
        except KeyError as exc:
            raise UnknownPromotionPolicyError(f"Unknown promotion policy: {policy_id}") from exc

    def list(self) -> tuple[PromotionPolicy, ...]:
        return tuple(self._policies[key] for key in sorted(self._policies))
