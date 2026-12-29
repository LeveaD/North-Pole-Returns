"""Typed, attributed assertions accepted by the decision engine."""
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .contracts import Cents, Record, Text
from .documents import Review, Span

Order = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")]


class Receipt(Record):
    kind: Literal["receipt"] = "receipt"
    merchant: Text
    order_id: Order
    purchased: date
    item: Text
    amount_cents: Cents
    personalized: bool


class Delivery(Record):
    kind: Literal["delivery"] = "delivery"
    merchant: Text
    order_id: Order
    delivered: date


class Policy(Record):
    merchant: Text
    first_purchase: date
    last_purchase: date

    @model_validator(mode="after")
    def interval(self) -> Self:
        if self.first_purchase > self.last_purchase:
            raise ValueError("Invalid policy interval")
        return self

    def applies(self, purchased: date) -> bool:
        return self.first_purchase <= purchased <= self.last_purchase


class Base(Policy):
    kind: Literal["base"] = "base"
    zone: Text
    days: Annotated[int, Field(ge=0)]
    delivery_required: Literal[True]
    excludes_personalized: bool


class Amendment(Policy):
    kind: Literal["amendment"] = "amendment"
    floor: date
    rule: Literal["later_of"]
    retains_conditions: Literal[True]
    authority: Literal["merchant"]


class Document(Record):
    data: Annotated[Receipt | Delivery | Base | Amendment, Field(discriminator="kind")]
    citations: dict[str, Span]

    def verify_spans(self, source: tuple[Span, ...]) -> None:
        # Each adapter must separately establish that normalized values follow
        # from their quotes. Exact span membership alone cannot establish that.
        fields = self.data.model_dump().keys() - {"kind"}
        if self.citations.keys() != fields or set(self.citations.values()) != set(source):
            raise Review("UNSUPPORTED_EVIDENCE")
