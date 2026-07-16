"""Application composition for the selected promotion policy and registry."""

from __future__ import annotations

from threading import Lock

from modelops.core.config import get_settings
from modelops.promotion.contracts import PromotionPolicyRegistry
from modelops.promotion.evidence import PromotionEvidenceCollector
from modelops.promotion.policies.tabular_classifier import TabularClassifierPromotionPolicy
from modelops.promotion.registry import MlflowPromotionRegistry
from modelops.promotion.service import PromotionService
from modelops.serving.model_loader import reload_champion_model
from modelops.serving.state_composition import get_state_components

_service: PromotionService | None = None
_lock = Lock()


def get_promotion_service() -> PromotionService:
    global _service
    with _lock:
        if _service is None:
            settings = get_settings()
            state = get_state_components()
            registry = MlflowPromotionRegistry()
            policies = PromotionPolicyRegistry(
                [
                    TabularClassifierPromotionPolicy(
                        policy_id=settings.modelops_promotion_policy_id,
                        min_accuracy=settings.modelops_promotion_min_accuracy,
                        min_precision=settings.modelops_promotion_min_precision,
                        min_recall=settings.modelops_promotion_min_recall,
                        min_f1=settings.modelops_promotion_min_f1,
                        max_f1_regression=settings.modelops_promotion_max_f1_regression,
                        require_signature=settings.modelops_promotion_require_signature,
                        require_smoke_test=settings.modelops_promotion_require_smoke_test,
                        require_manual_approval_for_champion=(
                            settings.modelops_promotion_require_manual_approval_for_champion
                        ),
                        block_on_high_drift=settings.modelops_promotion_block_on_high_drift,
                    )
                ]
            )
            _service = PromotionService(
                policies=policies,
                registry=registry,
                evidence=PromotionEvidenceCollector(registry),
                store=state.promotion_repository,
                reload_callback=reload_champion_model,
                separation_of_duties=(
                    settings.modelops_promotion_separation_of_duties
                    and settings.modelops_enforce_promotion_separation_of_duties
                ),
                coordination=state.coordination,
                instance_id=settings.modelops_instance_id,
                promotion_lock_seconds=settings.modelops_promotion_lock_seconds,
            )
        return _service


def reset_promotion_service() -> None:
    global _service
    with _lock:
        _service = None
