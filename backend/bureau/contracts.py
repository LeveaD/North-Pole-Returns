"""Validated storage boundaries. Extracted claims still require source verification."""
from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
Cents = Annotated[int, Field(ge=0, le=2**63 - 1)]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Citation(Record):
    source_id: PositiveInt
    revision: Text
    location: Literal["line", "page"]
    number: PositiveInt
    quote: Text


class Evidence(Record):
    field: Text
    value: Text | int | bool | date
    citation: Citation
    validation: Literal["pending", "verified", "rejected"]
    schema_version: PositiveInt


class Case(Record):
    case_id: Text
    merchant: Text
    order_id: Text
    current_revision: PositiveInt | None = None


class Assessment(StrEnum):
    SUSPENDED = "SUSPENDED"
    EXCLUDED = "EXCLUDED"
    EXPIRED = "EXPIRED"
    ELIGIBLE = "ELIGIBLE"


class Decision(Record):
    case_id: Text
    revision: PositiveInt
    fingerprint: Digest
    assessment: Assessment
    deadline: date | None
    amount_cents: Cents | None
    rationale: Text
    rules_version: Text
    run_id: Text

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        dated = self.assessment in (Assessment.ELIGIBLE, Assessment.EXPIRED)
        if dated != (self.deadline is not None):
            raise ValueError("Only an open or expired window has a deadline")
        if self.assessment != Assessment.SUSPENDED and self.amount_cents is None:
            raise ValueError("A resolved assessment needs an amount")
        return self


class Export(Record):
    case_id: Text
    revision: PositiveInt
    status: Literal["PENDING", "VERIFIED", "FAILED", "SUPERSEDED"]
    attempts: Annotated[int, Field(ge=0)] = 0
    digest: Digest | None = None
    local_path: Text | None = None
    box_file_id: Text | None = None
    error_code: Text | None = None

    @model_validator(mode="after")
    def validate_verification(self) -> Self:
        if self.status == "VERIFIED" and not (self.box_file_id and self.digest):
            raise ValueError("Verified exports require a remote file and digest")
        return self
