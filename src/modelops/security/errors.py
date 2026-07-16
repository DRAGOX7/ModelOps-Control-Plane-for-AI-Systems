"""Domain errors for identity and authorization operations."""


class IdentityError(Exception):
    """Base identity-domain error."""


class IdentityNotFoundError(IdentityError):
    pass


class CredentialNotFoundError(IdentityError):
    pass


class CredentialAlreadyExistsError(IdentityError):
    pass


class InvalidCredentialError(IdentityError):
    pass


class PermissionDeniedError(IdentityError):
    pass


class FinalAdministratorProtectionError(IdentityError):
    pass


class OptimisticConcurrencyError(IdentityError):
    pass
