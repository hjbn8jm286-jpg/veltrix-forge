class ForgeError(Exception):
    def __init__(self, message: str, **ctx):
        super().__init__(message)
        self.ctx = ctx


class Forbidden(ForgeError):
    pass


class NotFound(ForgeError):
    pass


class ValidationError(ForgeError):
    pass


class DependencyBlocked(ForgeError):
    """Honest marker when a real Foedus/Native capability is unavailable."""

    pass
