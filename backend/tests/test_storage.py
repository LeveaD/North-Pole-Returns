from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bureau.storage import MIGRATIONS, REPOSITORY, database, migrate


class DatabaseTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def seed(self, db):
        db.execute("INSERT INTO runs(run_id,started_at,trigger,outcome) "
                   "VALUES ('r','2026-12-28T20:00:00Z','fixture','complete')")
        db.execute("INSERT INTO cases VALUES ('case','Shop','order',1)")
        db.execute("INSERT INTO decisions VALUES ('case',1,?,'EXPIRED','2026-12-24',"
                   "499,'deadline passed','v1','r')", ("a" * 64,))
        db.execute("INSERT INTO sources VALUES (1,'file','a',?,'receipt',1,'ok')", ("b"*64,))
        db.execute("INSERT INTO facts VALUES (1,1,'amount_cents','499','line',2,"
                   "'USD 4.99','verified',1)")
        db.execute("INSERT INTO decision_facts VALUES ('case',1,1,'support')")

    def test_restart_preserves_history_and_pending_export(self):
        with database(self.directory) as db, db:
            self.seed(db)
            db.execute("INSERT INTO decisions VALUES ('case',2,?,'ELIGIBLE','2027-01-16',"
                       "499,'extended','v1','r')", ("c" * 64,))
            db.execute("UPDATE cases SET current_revision=2")
            db.execute("INSERT INTO events VALUES (1,'case','r','2026-12-28T20:00:00Z',"
                       "'reversal',1,2,'amendment')")
            db.execute("INSERT INTO exports(case_id,revision,status) VALUES ('case',2,'PENDING')")
        with database(self.directory) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (len(MIGRATIONS),))
            self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone(), (1,))
            self.assertEqual(db.execute("PRAGMA busy_timeout").fetchone(), (3000,))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT assessment FROM decisions ORDER BY revision").fetchall(),
                             [("EXPIRED",), ("ELIGIBLE",)])
            self.assertEqual(db.execute("SELECT quote FROM facts JOIN decision_facts USING(fact_id)")
                             .fetchone(), ("USD 4.99",))
            self.assertEqual(db.execute("SELECT revision,status FROM exports").fetchall(), [(2, "PENDING")])
            for sql in ["UPDATE exports SET status='VERIFIED'",
                        "UPDATE exports SET revision=1",
                        "INSERT INTO exports SELECT * FROM exports"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)

    def test_constraints(self):
        with database(self.directory) as db, db:
            self.seed(db)
            for sql in [
                "INSERT INTO cases VALUES ('other','Shop','order',NULL)",
                "INSERT INTO sources SELECT 2,box_file_id,revision,digest,kind,0,parse_status FROM sources",
                "INSERT INTO sources SELECT 2,box_file_id,'b',digest,kind,1,parse_status FROM sources",
                "INSERT INTO decisions SELECT * FROM decisions",
                "INSERT INTO exports(case_id,revision,status) VALUES ('case',1,'PENDING')",
                "INSERT INTO decision_facts VALUES ('case',1,999,'support')",
                "UPDATE decisions SET amount_cents=-1",
                "UPDATE decisions SET amount_cents=1.5",
                "UPDATE decisions SET assessment='SUSPENDED'",
            ]:
                with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)
            db.execute("INSERT INTO cases VALUES ('other','Another shop','order',NULL)")

    def test_bad_migration_rolls_back_schema_and_version(self):
        script = self.directory / "broken.sql"
        script.write_text("CREATE TABLE partial (value TEXT);\nINVALID SQL;\n")
        with database(self.directory) as db:
            with patch("bureau.storage.MIGRATIONS", (*MIGRATIONS, script)):
                with self.assertRaises(sqlite3.OperationalError):
                    migrate(db)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_schema WHERE name='partial'").fetchone())
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (len(MIGRATIONS),))

    def test_upgrade_existing_v1_history(self):
        with patch("bureau.storage.MIGRATIONS", MIGRATIONS[:1]):
            with database(self.directory) as db, db:
                self.seed(db)
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
        with database(self.directory) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (2,))
            self.assertEqual(db.execute("SELECT current_revision FROM cases").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT quote FROM facts").fetchone(), ("USD 4.99",))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_interrupted_write_and_newer_schema(self):
        with database(self.directory) as db:
            self.seed(db)  # close with no commit
        with database(self.directory) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM cases").fetchone(), (0,))
            db.execute("PRAGMA user_version=99")
        with self.assertRaises(ValueError), database(self.directory):
            self.fail("Unknown schema accepted")

    def test_relative_or_repository_path_refused(self):
        for path in [Path("local"), REPOSITORY / "backend"]:
            with self.assertRaises(ValueError), database(path):
                self.fail("Unsafe location accepted")
