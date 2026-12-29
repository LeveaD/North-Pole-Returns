"""Isolated calendar tests. These inputs bypass extraction and case resolution."""
from datetime import date, datetime, timedelta, timezone
from unittest import TestCase
from zoneinfo import ZoneInfo

from bureau.contracts import Assessment as A
from bureau.windows import Extension, Window, assess_window, merchant_date

LA = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 28, 12, tzinfo=LA)
H1 = Extension(date(2026, 12, 1), date(2026, 12, 24), date(2027, 1, 15))
H1B = Extension(date(2026, 12, 9), H1.last_purchase, H1.floor)
H1C = Extension(H1.first_purchase, H1.last_purchase, date(2027, 1, 10))
BASE = date(2026, 12, 24)


def fixture(*rules, today=NOW.date(), day=8, delivered=date(2026, 12, 10), excluded=False):
    return assess_window(today=today, purchased=date(2026, 12, day), delivered=delivered,
                         days=14, excluded=excluded, extensions=rules)


class WindowTests(TestCase):
    def test_future_evidence_cannot_open_a_window(self):
        for purchase, delivery in [(8, 29), (29, 30), (29, 28)]:
            for rules in [(), (H1,)]:
                with self.subTest(purchase=purchase, delivery=delivery, extended=bool(rules)):
                    self.assertEqual(fixture(*rules, day=purchase, delivered=date(2026, 12, delivery)),
                                     Window(A.SUSPENDED, None))

    def test_today_and_unconditional_exclusion(self):
        for purchase in (8, 28):
            self.assertEqual(fixture(day=purchase, delivered=NOW.date()),
                             Window(A.ELIGIBLE, date(2027, 1, 11)))
        self.assertEqual(fixture(H1, delivered=date(2026, 12, 29), excluded=True),
                         Window(A.EXCLUDED, None))
        self.assertEqual(fixture(day=29, delivered=None, excluded=True), Window(A.SUSPENDED, None))

    def test_unrepresentable_deadlines_and_boundary(self):
        for days in (1, 10**40):
            with self.subTest(days=days):
                self.assertEqual(assess_window(today=date.max, purchased=date.min, delivered=date.max,
                                               days=days, excluded=False), Window(A.SUSPENDED, None))
        for bound in (date.min, date.max):
            self.assertEqual(assess_window(today=bound, purchased=bound, delivered=bound,
                                           days=0, excluded=False), Window(A.ELIGIBLE, bound))

    def test_malformed_inputs(self):
        for field, bad in [("purchased", "2026-02-30"), ("delivered", NOW),
                           ("today", "2026-13-01"), ("days", True), ("days", 1.5)]:
            args = dict(today=NOW.date(), purchased=NOW.date(), delivered=NOW.date(),
                        days=0, excluded=False)
            args[field] = bad
            with self.subTest(field=field, value=bad):
                self.assertEqual(assess_window(**args), Window(A.SUSPENDED, None))
        with self.assertRaises(ValueError):
            Extension(date.min, date.max, "2026-02-30")
        with self.assertRaises(ValueError):
            merchant_date(datetime.min.replace(tzinfo=timezone.utc), LA)

    def test_separate_stages_and_resumption(self):
        self.assertEqual(fixture(), Window(A.EXPIRED, BASE))
        self.assertEqual(fixture(H1), Window(A.ELIGIBLE, date(2027, 1, 15)))
        for rules in [(), (H1,)]:
            self.assertEqual(fixture(*rules, excluded=True), Window(A.EXCLUDED, None))
            self.assertEqual(fixture(*rules, day=9, delivered=None), Window(A.SUSPENDED, None))
        self.assertEqual(fixture(H1, day=9, delivered=date(2026, 12, 20)),
                         Window(A.ELIGIBLE, date(2027, 1, 15)))

    def test_last_day_and_merchant_midnight(self):
        for rules, deadline, midnight_utc in [
            ((), BASE, datetime(2026, 12, 25, 8, tzinfo=timezone.utc)),
            ((H1,), date(2027, 1, 15), datetime(2027, 1, 16, 8, tzinfo=timezone.utc)),
        ]:
            local = midnight_utc.astimezone(ZoneInfo("Asia/Kolkata"))
            before = merchant_date(local - timedelta(microseconds=1), LA)
            after = merchant_date(local, LA)
            self.assertEqual(before, deadline)
            self.assertEqual(fixture(*rules, today=before), Window(A.ELIGIBLE, deadline))
            self.assertEqual(fixture(*rules, today=after), Window(A.EXPIRED, deadline))
        with self.assertRaises(ValueError):
            merchant_date(datetime(2026, 12, 28), LA)

    def test_cutoff_and_conflict_ignore_input_order(self):
        for days in [(8, 9), (9, 8)]:
            result = {day: fixture(H1B, day=day) for day in days}
            self.assertEqual(result[8], Window(A.EXPIRED, BASE))
            self.assertEqual(result[9], Window(A.ELIGIBLE, date(2027, 1, 15)))
        for rules in [(H1, H1C), (H1C, H1)]:
            self.assertEqual(fixture(*rules), Window(A.SUSPENDED, None))
        self.assertEqual(fixture(H1, H1), fixture(H1))
        self.assertEqual(fixture(H1B, H1C), Window(A.ELIGIBLE, date(2027, 1, 10)))

    def test_inclusive_end_and_following_day(self):
        for day, expected in [(24, date(2027, 1, 15)), (25, date(2027, 1, 9))]:
            self.assertEqual(fixture(H1, day=day, delivered=date(2026, 12, 26)).deadline, expected)

    def test_different_window_across_leap_day_and_shorter_floor(self):
        rule = Extension(date(2028, 2, 1), date(2028, 2, 27), date(2028, 2, 29))
        result = assess_window(today=date(2028, 3, 1), purchased=date(2028, 2, 1),
                               delivered=date(2028, 2, 28), days=2, excluded=False,
                               extensions=[rule])
        self.assertEqual(result, Window(A.ELIGIBLE, date(2028, 3, 1)))

    def test_missing_evidence_and_invalid_dates(self):
        self.assertEqual(fixture(H1, excluded=True, delivered=None), Window(A.EXCLUDED, None))
        self.assertEqual(fixture(H1, excluded=None), Window(A.SUSPENDED, None))
        self.assertEqual(fixture(H1, delivered=date(2026, 12, 7)), Window(A.SUSPENDED, None))
        with self.assertRaises(ValueError):
            Extension(H1.last_purchase, H1.first_purchase, H1.floor)
