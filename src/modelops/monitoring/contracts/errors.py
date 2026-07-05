class MonitoringContractError(Exception):
    """Base error for monitoring contract failures."""


class UnsupportedMonitoringCapabilityError(MonitoringContractError):
    """Raised when a monitoring contract does not support a capability."""

    def __init__(self, monitoring_name: str, capability: str) -> None:
        super().__init__(
            f"Monitoring contract '{monitoring_name}' does not support capability '{capability}'."
        )
        self.monitoring_name = monitoring_name
        self.capability = capability


class InvalidMonitoringObservationError(MonitoringContractError):
    """Raised when a task monitoring observation is invalid."""
