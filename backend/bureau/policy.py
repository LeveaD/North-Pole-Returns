"""Pure assessment of cited documents for one merchant and one order."""
from dataclasses import dataclass
from datetime import date, timedelta

from .contracts import Assessment
from .evidence import Amendment, Base, Delivery, Document, Receipt
from .windows import Extension, Window, assess_window

RULES_VERSION = "1"


@dataclass(frozen=True)
class Finding:
    window: Window
    amount: int | None
    reason: str
    sources: tuple[int, ...]
    conflicts: tuple[int, ...] = ()


def evaluate(documents: dict[int, Document], merchant: str, order: str, today: date, zone: str) -> Finding:
    receipts: dict[int, Receipt] = {}
    deliveries: dict[int, Delivery] = {}
    for key, document in documents.items():
        data = document.data
        if data.merchant != merchant:
            continue
        if isinstance(data, Receipt) and data.order_id == order:
            receipts[key] = data
        elif isinstance(data, Delivery) and data.order_id == order:
            deliveries[key] = data
    used = list(receipts)
    amount: int | None = None

    def suspended(reason: str, conflicts: tuple[int, ...] = ()) -> Finding:
        return Finding(Window(Assessment.SUSPENDED, None), amount, reason, tuple(used), conflicts)

    if not receipts:
        return suspended("Receipt withdrawn. Supply a current receipt.")
    if len(set(receipts.values())) != 1:
        return suspended("Conflicting receipts. Confirm the order details.", tuple(receipts))
    receipt = next(iter(receipts.values()))
    amount = receipt.amount_cents
    if receipt.purchased > today:
        return suspended("Purchase is in the future. Confirm the purchase date.")

    bases: dict[int, Base] = {}
    amendments: dict[int, Amendment] = {}
    for key, document in documents.items():
        rule = document.data
        if rule.merchant != merchant:
            continue
        if isinstance(rule, Base) and rule.applies(receipt.purchased):
            bases[key] = rule
        elif isinstance(rule, Amendment) and rule.applies(receipt.purchased):
            amendments[key] = rule
    used.extend(bases)
    if not bases:
        return suspended("Supply an applicable base policy.")
    if len(set(bases.values())) != 1:
        return suspended("Conflicting base policies. Confirm which governs.", tuple(bases))
    base = next(iter(bases.values()))
    if base.zone != zone:
        return suspended("Confirm the merchant time zone.")
    used.extend(amendments)
    if base.excludes_personalized and receipt.personalized:
        return Finding(Window(Assessment.EXCLUDED, None), amount,
                       "The policy excludes personalized items.", tuple(used))

    used.extend(deliveries)
    if len({rule.floor for rule in amendments.values()}) > 1:
        return suspended("Conflicting applicable amendments. Confirm which deadline governs.",
                         tuple(amendments))
    dates = {d.delivered for d in deliveries.values()}
    if not dates:
        return suspended("Supply proof of delivery.")
    if len(dates) > 1:
        return suspended("Conflicting delivery dates. Confirm delivery.", tuple(deliveries))
    delivered = dates.pop()
    result = assess_window(
        today=today, purchased=receipt.purchased, delivered=delivered, days=base.days,
        excluded=False, extensions=[Extension(a.first_purchase, a.last_purchase, a.floor)
                                    for a in amendments.values()],
    )
    if result.deadline is None:
        return suspended("Confirm delivery chronology and return window length.")
    standard = delivered + timedelta(days=base.days)
    reason = f"Delivery {delivered} + {base.days} calendar days = {standard}."
    if amendments:
        amendment = next(iter(amendments.values()))
        reason += (f" Purchase {receipt.purchased} qualifies for the amendment."
                   f" Later of {standard} and {amendment.floor} is {result.deadline}.")
    return Finding(result, amount, reason, tuple(used))
