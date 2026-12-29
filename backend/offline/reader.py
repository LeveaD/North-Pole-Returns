"""Strict limited English formats for offline exercises. No model or network."""
import calendar
from datetime import date, datetime
import re

from bureau.documents import Review, Span
from bureau.evidence import Amendment, Base, Delivery, Document, Receipt

SCHEMA = 1
ISO = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
LABEL = r"(?:[A-Za-z0-9]+\. )?"


def match(pattern: str, line: Span) -> tuple[str, ...]:
    found = re.fullmatch(pattern, line.quote)
    if not found:
        raise Review("UNSUPPORTED_WORDING")
    return found.groups()


def read(lines: tuple[Span, ...]) -> Document:
    """Bind every value directly to a full matched line. Reject additional claims."""
    try:
        result = _read(lines)
    except Review:
        raise
    except (ValueError, OverflowError):
        raise Review("INVALID_FACT") from None
    result.verify_spans(lines)
    return result


def _read(lines: tuple[Span, ...]) -> Document:
    if not 2 <= len(lines) <= 4:
        raise Review("UNSUPPORTED_LAYOUT")
    header, first, *rest = lines
    merchant = header.quote.strip()
    citations = {"merchant": header}
    data: Receipt | Delivery | Base | Amendment
    if not rest and first.quote.startswith("Receipt."):
        order, bought, item, dollars, cents, personal = match(
            rf"Receipt\. Order ([\w-]+)\. Purchased ({ISO})\. ([^.\r\n]+)\. "
            r"USD ([0-9]{1,17})\.([0-9]{2})\. Personalized: (yes|no)\.", first)
        data = Receipt(merchant=merchant, order_id=order, purchased=date.fromisoformat(bought),
                       item=item, amount_cents=int(dollars)*100 + int(cents), personalized=personal == "yes")
    elif not rest:
        order, delivered = match(rf"Delivery confirmation\. Order ([\w-]+)\. Delivered ({ISO})\.", first)
        data = Delivery(merchant=merchant, order_id=order, delivered=date.fromisoformat(delivered))
    elif len(rest) == 2:
        period, zone = match(
            LABEL + rf"This policy applies to all {re.escape(merchant)} purchases made in "
            r"([A-Za-z]+ [0-9]{4})\. All dates use ([A-Za-z_/]+)\.", first)
        start = datetime.strptime(period, "%B %Y").date()
        last = start.replace(day=calendar.monthrange(start.year, start.month)[1])
        window, exclusion = rest
        (days,) = match(
            LABEL + r"Returns close at the end of the ([0-9]{1,9})(?:st|nd|rd|th) calendar day after delivery\. "
            r"Delivery is day zero\. Proof of delivery is required for any return\.", window)
        match(LABEL + r"Personalized items are excluded from returns, including during holiday extensions\.",
              exclusion)
        data = Base(merchant=merchant, first_purchase=start, last_purchase=last, zone=zone,
                    days=int(days), delivery_required=True, excludes_personalized=True)
        citations.update(days=window, delivery_required=window, excludes_personalized=exclusion)
    else:
        lower, upper, floor = match(
            LABEL + rf"For purchases made from ({ISO}) through ({ISO}) inclusive, "
            rf"the return deadline is the later of the standard deadline and ({ISO})\.", first)
        match(LABEL + r"The proof of delivery requirement and all exclusions remain in force\.", rest[0])
        data = Amendment(merchant=merchant, first_purchase=date.fromisoformat(lower),
                         last_purchase=date.fromisoformat(upper), floor=date.fromisoformat(floor),
                         rule="later_of", retains_conditions=True, authority="merchant")
        citations.update(retains_conditions=rest[0], authority=header)
    for field in data.model_dump().keys() - {"kind"}:
        citations.setdefault(field, first)
    return Document(data=data, citations=citations)
