"""Inventory domain validation rules."""

from retailpulse.core.exceptions import InvalidLeadTimeError


def validate_lead_time(lead_time: int) -> None:
    """Validate supplier lead time in whole days."""
    if isinstance(lead_time, bool) or not isinstance(lead_time, int):
        raise InvalidLeadTimeError(
            f"Lead time must be a whole number of days (int), got {type(lead_time).__name__}."
        )

    if lead_time < 0:
        raise InvalidLeadTimeError(
            f"Lead time cannot be negative: received {lead_time} days."
        )
