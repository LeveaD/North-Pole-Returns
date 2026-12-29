from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bureau.documents import File
from bureau.storage import database
from offline.scan import local_files, scan

ROOT = Path(__file__).resolve().parents[2] / "fixtures"
A = list(local_files([ROOT / "stage-a"]))
B = list(local_files([ROOT / "stage-b"]))
EXTRA = list(local_files([ROOT / "resumption"]))
BASE, RECEIPT, DELIVERY, SOCKS, SOCK_DELIVERY, BANANA = A
HOLIDAY, = B
TODAY = date(2026, 12, 28)
SHOP = "Tinsel Supply"
ZONE = "America/Los_Angeles"


def change(file, identity, *edits):
    body = file.content
    for old, new in edits:
        assert old.encode() in body
        body = body.replace(old.encode(), new.encode())
    return File(identity, "1", "unrelated.txt", body)


LATE = change(HOLIDAY, "late", ("H1.", "H1b."), ("12-01", "12-09"))
OTHER = change(HOLIDAY, "other", ("H1.", "H1c."), ("01-15", "01-10"))


def statuses(result):
    return {row.order_id: row.assessment.value for row in result.rows}


class ScanTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def check(self, files, today=TODAY, complete=True, merchant=SHOP):
        # Reopen between every scan.
        with database(self.path) as db:
            return scan(db, files, merchant=merchant, zone=ZONE, today=today, complete=complete)

    def query(self, sql):
        with database(self.path) as db:
            return db.execute(sql).fetchall()

    def test_stages_reversal_quotes_and_repeat(self):
        before = self.check(reversed(A))
        self.assertEqual(statuses(before), {"NP-101":"EXPIRED","NP-102":"EXCLUDED","NP-103":"SUSPENDED"})
        self.assertEqual(before.total, 0)
        self.assertEqual(self.query("SELECT * FROM exports"), [])
        case = next(r.case_id for r in before.rows if r.order_id == "NP-101")
        after = self.check(B+A)
        self.assertEqual(after.total, 24999)
        self.assertEqual(after.rows[0].case_id, case)
        self.assertEqual(after.rows[0].deadline, date(2027,1,15))
        self.assertEqual(after.extracted, 1)
        self.assertEqual(statuses(after), {"NP-101":"ELIGIBLE","NP-102":"EXCLUDED","NP-103":"SUSPENDED"})
        self.assertEqual(self.query("SELECT case_id,previous_revision,new_revision FROM events "
                                    "WHERE event_type='reversal'"), [(case,1,2)])
        quotes = self.query("SELECT DISTINCT page_or_line,quote FROM facts JOIN decision_facts USING(fact_id) "
                            "JOIN cases USING(case_id) WHERE order_id='NP-101' AND revision=2")
        self.assertIn((3, BASE.content.decode().splitlines()[2]), quotes)
        self.assertIn((2, HOLIDAY.content.decode().splitlines()[1]), quotes)
        history = self.query("SELECT * FROM decisions")
        self.assertIn("2026-12-24", self.query("SELECT rationale FROM decisions JOIN cases USING(case_id) "
                                              "WHERE order_id='NP-101' AND revision=1")[0][0])
        with patch("offline.scan.read", side_effect=AssertionError("unexpected extraction")):
            repeated = self.check(A+B)
        self.assertEqual(repeated.rows, after.rows)
        self.assertEqual(repeated.extracted, 0)
        self.assertEqual(self.query("SELECT * FROM decisions"), history)
        self.assertEqual(self.query("SELECT status FROM exports"), [("PENDING",)])
        self.assertEqual(self.check(A+B+EXTRA).total, 29899)
        self.assertEqual(self.query("SELECT count(*) FROM events WHERE event_type='resumption'"), [(1,)])

    def test_one_day_swap_and_envelopes(self):
        for index, (day1, day2) in enumerate([(8,9),(9,8)]):
            self.path = self.path / str(index)
            first = change(RECEIPT, "first", ("12-08", f"12-{day1:02d}"))
            second = change(RECEIPT, "second", ("NP-101", "NP-104"), ("12-08", f"12-{day2:02d}"))
            pair = [BASE, first, second, DELIVERY, change(DELIVERY, "four", ("NP-101", "NP-104"))]
            self.assertEqual(self.check(pair).total, 0)
            changed = self.check([LATE]+pair[::-1])
            self.assertEqual(changed.total, 24999)
            self.assertEqual(changed.rows[0].order_id, "NP-104" if day2 == 9 else "NP-101")
            self.assertEqual(changed.rows[1].assessment, "EXPIRED")
            self.assertEqual(changed.rows[1].revision, 1)
            self.assertEqual(self.query("SELECT count(*) FROM exports"), [(1,)])
        for index, (new, status, deadline) in enumerate([
            (B,"ELIGIBLE",date(2027,1,15)), ([LATE],"EXPIRED",date(2026,12,24)),
            ([HOLIDAY, OTHER],"SUSPENDED",None), ([OTHER, HOLIDAY],"SUSPENDED",None)
        ]):
            self.path = self.path / ("env" + str(index))
            self.assertEqual(self.check(A[:3]).rows[0].assessment,"EXPIRED")
            result = self.check(A[:3]+new)
            self.assertEqual((result.rows[0].assessment,result.rows[0].deadline),(status,deadline))
            if status == "SUSPENDED":
                self.assertEqual(result.total, 0)
                self.assertEqual(self.query("SELECT count(DISTINCT source_id) FROM facts "
                                            "JOIN decision_facts USING(fact_id) WHERE role='conflict'"), [(2,)])
                self.assertEqual(self.query("SELECT * FROM exports"), [])

    def test_rename_duplicate_and_amount_conflict(self):
        current = self.check(A+B)
        duplicate = replace(RECEIPT, file_id="000", name="copy.txt")
        copy = self.check([duplicate]+A+B)
        self.assertEqual(copy.rows, current.rows)
        self.assertEqual(copy.extracted, 0)
        self.assertEqual(self.query("SELECT count(*) FROM sources WHERE active=1"), [(8,)])
        self.assertEqual(self.query("SELECT count(*) FROM facts WHERE field='amount_cents'"), [(4,)])
        conflict = change(RECEIPT, "new", ("249.99","119.99"))
        self.assertEqual(self.check(A+B+[conflict]).total, 0)
        self.assertEqual(self.query("SELECT status FROM exports"), [("SUPERSEDED",)])
        resumed = self.check(A+B)
        self.assertEqual(resumed.rows[0].revision, 3)
        self.assertEqual(resumed.total, 24999)
        self.assertEqual(self.query("SELECT event_type FROM events JOIN cases USING(case_id) "
                                    "WHERE order_id='NP-101' ORDER BY event_id"),
                         [("initial",),("reassessment",),("resumption",)])

    def test_initial_duplicate_order_selects_same_canonical_source(self):
        files = A[:3]+B+[replace(RECEIPT, file_id="zzz")]
        self.check(files)
        prior = self.query("SELECT fingerprint FROM decisions")
        self.path = self.path / "second"
        self.check(reversed(files))
        self.assertEqual(self.query("SELECT fingerprint FROM decisions"), prior)

    def test_replaced_and_withdrawn_evidence(self):
        old = self.check(A+B)
        replacement = replace(LATE,file_id=HOLIDAY.file_id,revision="replacement")
        self.assertEqual(self.check(A+[replacement]).total, 0)
        self.assertEqual(self.query("SELECT count(*) FROM sources WHERE active=0"), [(1,)])
        self.assertEqual(self.check(A+B).rows[0].revision, 3)
        self.assertEqual(self.check(A).total, 0)
        missing = self.check([BASE,DELIVERY])
        self.assertEqual(len(missing.rows), 3)
        self.assertTrue(all(row.assessment=="SUSPENDED" for row in missing.rows))
        self.assertEqual({r.case_id for r in missing.rows},{r.case_id for r in old.rows})

    def test_incomplete_or_invalid_inventory_cannot_certify(self):
        before = self.check(A+B)
        for files,complete in [(A,False), ([replace(RECEIPT,content=b"bad")],True),
                               (A+[change(RECEIPT,"bad",("Tinsel Supply","Other"))],True),
                               ([replace(RECEIPT,file_id=str(i)) for i in range(51)],True)]:
            result = self.check(files,complete=complete)
            self.assertIsNotNone(result.error)
            self.assertIsNone(result.total)
            self.assertEqual(self.query("SELECT count(*) FROM sources WHERE active=1"), [(7,)])
            self.assertEqual(self.query("SELECT count(*) FROM decisions"), [(3,)])
        self.assertEqual(self.query("SELECT reason FROM review_queue"), [("UNASSIGNED_MERCHANT",)])
        self.assertEqual(self.check(A+B).rows, before.rows)
        self.assertEqual(self.query("SELECT * FROM review_queue"), [])

    def test_clock_expiry_and_future_delivery_reassessed(self):
        future = change(DELIVERY,"later",("12-10","12-29"))
        files = [BASE,RECEIPT,future]
        self.assertEqual(self.check(files).rows[0].assessment,"SUSPENDED")
        self.assertEqual(self.check(files,date(2026,12,29)).rows[0].assessment,"ELIGIBLE")
        for day,urgent in [(10,False),(11,True),(12,True)]:
            when = date(2027,1,day)
            self.assertEqual(self.check(files,when).rows[0].urgent(when), urgent)
        self.assertEqual(self.check(files,date(2027,1,13)).rows[0].assessment,"EXPIRED")
        self.assertEqual(self.query("SELECT event_type FROM events ORDER BY event_id"),
                         [("initial",),("resumption",),("expiry",)])

    def test_store_cannot_be_reused_for_another_merchant(self):
        self.check(A+B)
        with self.assertRaises(ValueError):
            self.check([],merchant="Unrelated merchant")
        self.assertEqual(self.query("SELECT count(*) FROM sources WHERE active=1"), [(7,)])

    def test_overlap_skips_and_interruption_is_recorded_on_restart(self):
        def nested():
            skipped = self.check([])
            self.assertEqual(skipped.error, "OVERLAP")
            yield from A

        self.assertEqual(self.check(nested()).total, 0)
        with patch("offline.scan.read", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.check(A+B)
        self.assertEqual(self.query("SELECT count(*) FROM decisions"), [(3,)])
        self.assertEqual(self.check(B+A).total, 24999)
        self.assertEqual(self.query("SELECT outcome FROM runs ORDER BY rowid"),
                         [("complete",),("skipped",),("interrupted",),("complete",)])

    def test_wrong_zone_cannot_replace_owner_snapshot(self):
        self.check(A)
        with database(self.path) as db, self.assertRaises(ValueError):
            scan(db, [], merchant=SHOP, zone="UTC", today=TODAY)
        self.assertEqual(self.query("SELECT count(*) FROM sources WHERE active=1"), [(6,)])

    def test_changed_base_rule_and_priority_ties(self):
        policy = change(BASE, "policy", ("14th", "18th"))
        other = [change(RECEIPT, "r2", ("NP-101", "C-2"), ("249.99", "99.95")),
                 change(DELIVERY, "d2", ("NP-101", "C-2")),
                 change(RECEIPT, "r3", ("NP-101", "C-3")),
                 change(DELIVERY, "d3", ("NP-101", "C-3")),
                 change(RECEIPT, "r4", ("NP-101", "C-4"), ("249.99", "500.00")),
                 change(DELIVERY, "d4", ("NP-101", "C-4"), ("12-10", "12-11"))]
        files = [policy, RECEIPT, DELIVERY] + other
        result = self.check(files)
        self.assertEqual(result.total, 109993)
        self.assertEqual([r.order_id for r in result.rows[2:]], ["C-2", "C-4"])
        self.assertLess(result.rows[0].case_id, result.rows[1].case_id)
        self.assertEqual(self.check(reversed(files)).rows, result.rows)
        self.assertTrue(all(row.urgent(TODAY) for row in result.rows))
        self.assertEqual(self.check([BASE] + files[1:]).total, 0)

    def test_chronology_through_text_and_same_day_exclusion(self):
        for bought, delivered in [("08", "29"), ("29", "30"), ("08", "28")]:
            receipt = change(RECEIPT, "r"+bought, ("12-08", "12-"+bought))
            delivery = change(DELIVERY, "d"+delivered, ("12-10", "12-"+delivered))
            result = self.check([BASE, receipt, delivery, SOCKS, HOLIDAY])
            self.assertEqual(statuses(result)["NP-102"], "EXCLUDED")
            self.assertEqual(result.total, 24999 if delivered == "28" else 0)
            self.assertEqual(statuses(result)["NP-101"],
                             "ELIGIBLE" if delivered == "28" else "SUSPENDED")

    def test_orphan_delivery_and_conflicting_policy(self):
        self.assertEqual(self.check([BASE, DELIVERY]).rows, [])
        self.assertEqual(self.check(A[:3]+B).total, 24999)
        other_policy = change(BASE, "alternative", ("14th", "10th"))
        self.assertEqual(self.check(A[:3]+B+[other_policy]).rows[0].assessment, "SUSPENDED")
        other_delivery = change(DELIVERY, "other", ("12-10", "12-12"))
        self.assertEqual(self.check(A[:3]+B+[other_delivery]).rows[0].assessment, "SUSPENDED")
        self.assertEqual(self.check(A[:3]+B).total, 24999)
