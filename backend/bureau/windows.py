"""Calendar primitives for already grounded facts. No extraction or policy selection."""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .contracts import Assessment


@dataclass(frozen=True)
class Extension:
    first_purchase: date
    last_purchase: date
    floor: date

    def __post_init__(self) -> None:
        if any(type(value) is not date for value in (self.first_purchase, self.last_purchase, self.floor)):
            raise ValueError("Extension dates must be calendar dates")
        if self.first_purchase > self.last_purchase:
            raise ValueError("Invalid purchase interval")


@dataclass(frozen=True)
class Window:
    assessment: Assessment
    deadline: date | None


def merchant_date(instant: datetime, zone: ZoneInfo) -> date:
    if instant.utcoffset() is None:
        raise ValueError("The clock must supply an aware instant")
    try:
        return instant.astimezone(zone).date()
    except OverflowError as exc:
        raise ValueError("Instant outside the merchant calendar") from exc


def assess_window(
    *,
    today: date,
    purchased: date,
    delivered: date | None,
    days: int,
    excluded: bool | None,
    extensions: Iterable[Extension] = (),
) -> Window:
    """Require an applicable base rule and same-authority extensions retaining exclusions."""
    # The receipt must describe an existing purchase. Delivery is unnecessary
    # for a verified unconditional exclusion, but mandatory for any open window.
    if type(today) is not date or type(purchased) is not date or purchased > today:
        return Window(Assessment.SUSPENDED, None)
    if type(days) is not int:
        return Window(Assessment.SUSPENDED, None)
    if days < 0:
        raise ValueError("Negative return window")
    if excluded is True:
        return Window(Assessment.EXCLUDED, None)
    if excluded is not False or type(delivered) is not date or not purchased <= delivered <= today:
        return Window(Assessment.SUSPENDED, None)
    if days > (date.max - delivered).days:
        return Window(Assessment.SUSPENDED, None)
    floors = {
        rule.floor for rule in extensions
        if rule.first_purchase <= purchased <= rule.last_purchase
    }
    if len(floors) > 1:
        return Window(Assessment.SUSPENDED, None)
    standard = delivered + timedelta(days=days)
    deadline = max(standard, next(iter(floors), standard))
    status = Assessment.ELIGIBLE if today <= deadline else Assessment.EXPIRED
    return Window(status, deadline)
