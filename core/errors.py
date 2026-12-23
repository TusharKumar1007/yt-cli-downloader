class DragonError(Exception):
    """User-facing application error."""


class CancelledError(DragonError):
    pass
