from datetime import date
from unittest import TestCase

from pydantic import ValidationError

from bureau.api import app, health
from bureau.contracts import Assessment, Case, Citation, Decision, Evidence, Export


class ContractTests(TestCase):
    def test_api_exposes_only_health(self):
        self.assertEqual([(route.path, route.methods) for route in app.routes], [("/health", {"GET"})])
        self.assertEqual(health().model_dump(), {"status": "ok"})

    def test_case_and_evidence(self):
        case = Case(case_id="1", merchant="Shop", order_id="A")
        self.assertIsNone(case.current_revision)
        cite = Citation(source_id=1, revision="2", location="line", number=1, quote="Personalized: no")
        fact = Evidence(field="personalized", value=False, citation=cite,
                        validation="verified", schema_version=1)
        self.assertIs(fact.value, False)
        with self.assertRaises(ValidationError):
            Citation(**(cite.model_dump() | {"quote": " "}))
        with self.assertRaises(ValidationError):
            Case(**case.model_dump(), token="unrecognized")

    def test_strict_cents_and_deadline(self):
        decision = Decision(case_id="1", revision=2, fingerprint="a"*64,
                            assessment=Assessment.ELIGIBLE, deadline=date(2027, 1, 16),
                            amount_cents=499, rationale="Open", rules_version="1", run_id="r")
        for invalid in [-1, 1.5, "499", True, None, 2**63]:
            with self.assertRaises(ValidationError):
                Decision(**(decision.model_dump() | {"amount_cents": invalid}))
        with self.assertRaises(ValidationError):
            Decision(**(decision.model_dump() | {"assessment": Assessment.SUSPENDED}))

    def test_unverified_export(self):
        with self.assertRaises(ValidationError):
            Export(case_id="1", revision=1, status="VERIFIED", box_file_id="123")
