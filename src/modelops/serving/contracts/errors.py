class ServingContractError(Exception):
    """Base error for serving contract failures."""


class UnsupportedServingCapabilityError(ServingContractError):
    """Raised when a serving contract does not support a requested capability."""

    def __init__(self, contract_name: str, capability: str) -> None:
        super().__init__(
            f"Serving contract '{contract_name}' does not support capability '{capability}'."
        )
        self.contract_name = contract_name
        self.capability = capability
