"""Problems a person using the app can understand and fix."""

from enum import StrEnum


class DomainError(Exception):
    """A rule was broken. `field` names the input it belongs to, when there is one."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


class NotFound(DomainError):
    pass


class NotSignedIn(DomainError):
    pass


class SignInProblem(StrEnum):
    NOT_REGISTERED = "not_registered"
    NO_ACCESS = "no_access"
    DIFFERENT_ACCOUNT = "different_account"
    NOT_CONFIRMED = "not_confirmed"


class NotAllowed(DomainError):
    def __init__(self, message: str, problem: SignInProblem) -> None:
        super().__init__(message)
        self.problem = problem
