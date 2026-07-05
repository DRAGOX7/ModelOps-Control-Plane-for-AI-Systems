from __future__ import annotations

from functools import lru_cache

from modelops.adapters import AdapterRegistry
from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter
from modelops.tasks.tabular_breast_cancer.api_contract import TabularBreastCancerServingContract
from modelops.tasks.tabular_breast_cancer.monitoring_contract import (
    TabularBreastCancerMonitoringContract,
)

SELECTED_ADAPTER_NAME = "tabular_breast_cancer"


def _load_selected_model() -> object:
    from modelops.serving import prediction

    return prediction.load_champion_model()


def _get_selected_model_uri() -> str:
    from modelops.serving import prediction

    return prediction.get_champion_model_uri()


def create_adapter_registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    registry.register(
        SELECTED_ADAPTER_NAME,
        lambda: TabularBreastCancerAdapter(
            model_loader=_load_selected_model,
            model_uri_provider=_get_selected_model_uri,
        ),
    )
    return registry


@lru_cache
def get_prediction_adapter() -> TabularBreastCancerAdapter:
    registry = create_adapter_registry()
    adapter = registry.create(SELECTED_ADAPTER_NAME)
    if not isinstance(adapter, TabularBreastCancerAdapter):
        raise TypeError(f"Selected adapter '{SELECTED_ADAPTER_NAME}' is misconfigured.")
    return adapter


def clear_prediction_adapter_cache() -> None:
    get_prediction_adapter.cache_clear()


@lru_cache
def get_serving_contract() -> TabularBreastCancerServingContract:
    return TabularBreastCancerServingContract()


@lru_cache
def get_monitoring_contract() -> TabularBreastCancerMonitoringContract:
    return TabularBreastCancerMonitoringContract()


def get_workload_components() -> tuple[
    TabularBreastCancerAdapter,
    TabularBreastCancerServingContract,
    TabularBreastCancerMonitoringContract,
]:
    return get_prediction_adapter(), get_serving_contract(), get_monitoring_contract()


def clear_serving_contract_cache() -> None:
    get_serving_contract.cache_clear()


def clear_monitoring_contract_cache() -> None:
    get_monitoring_contract.cache_clear()
