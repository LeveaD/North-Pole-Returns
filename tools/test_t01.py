"""Offline contract tests. No target, credentials or external requests."""
from contextlib import redirect_stdout
from io import StringIO
import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import t01


class ProbeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pdf = b"%PDF-1.4\nmock bytes"
        self.text = (b"Bureau T01 synthetic transfer " + b"0" * 32 + b"\n"
                     + sha256(self.pdf).hexdigest().encode() + b"\n")
        (self.root / "probe.txt").write_bytes(self.text)
        (self.root / "probe.pdf").write_bytes(self.pdf)
        self.base = "http://gateway.invalid/box"
        config = {"gateway": self.base, "folder_id": "11", "text_id": "12",
                  "api_prefix": "/2.0", "upload_path": "/api/2.0/files/content"}
        (self.root / "config.json").write_text(json.dumps(config))
        discovery = patch("t01.subprocess.run")
        self.find = discovery.start()
        self.addCleanup(discovery.stop)
        self.connect()
        client = patch("t01.http.client.HTTPConnection")
        self.conn = client.start().return_value
        self.addCleanup(client.stop)
        self.conn.request.side_effect = self.serve
        self.writes = []
        self.remote = self.pdf
        self.status = 200
        self.redirect_path = None
        self.lose_response = False

    def connect(self, match="connected", base=None):
        self.find.return_value.stdout = json.dumps({
            "match": match, "connector": {"gateway_base_url": base or self.base}
        })

    def serve(self, method, path, body, headers):
        self.assertNotIn("Authorization", headers)
        response = self.conn.getresponse.return_value
        response.status = self.status
        if path == self.redirect_path:
            response.status = 302
            response.getheader.return_value = "https://invalid.example/private-content"
        if method == "POST":
            self.writes.append(path)
            response.status = 201
            if path == "/box/2.0/folders":
                folder = json.loads(body)
                self.assertEqual(folder["parent"]["id"], "11")
                data = json.dumps(dict(folder, id="13")).encode()
            else:
                self.assertEqual(path, "/box/api/2.0/files/content")
                self.assertLess(body.index(b'name="attributes"'), body.index(b'name="file"'))
                self.assertIn(b'"id": "13"', body)
                self.assertIn(self.pdf, body)
                if self.lose_response:
                    raise TimeoutError
                data = b'{"entries":[{"id":"14"}]}'
        else:
            self.assertEqual(method, "GET")
            data = {
                "/box/2.0/files/12?fields=id,name,parent":
                    b'{"id":"12","name":"probe.txt","parent":{"id":"11"}}',
                "/box/2.0/files/12/content": self.text,
                "/box/2.0/files/14?fields=id,name,parent":
                    b'{"id":"14","name":"probe.pdf","parent":{"id":"13"}}',
                "/box/2.0/files/14/content": self.remote,
            }[path]
        response.read.return_value = data

    def test_repeated_checks_rediscover_and_only_read(self):
        marker = t01.probe(self.root, True)
        for _ in range(2):
            self.assertEqual(t01.probe(self.root, False), marker)
        self.assertEqual(self.find.call_count, 3)
        with self.assertRaises(FileExistsError):
            t01.probe(self.root, True)
        self.assertEqual(len(self.writes), 2)

    def test_mismatch_cannot_certify_or_reupload(self):
        self.remote = b"other"
        with self.assertRaisesRegex(t01.Stop, "BYTE_MISMATCH"):
            t01.probe(self.root, True)
        with self.assertRaises(FileExistsError):
            t01.probe(self.root, True)
        self.assertEqual(len(self.writes), 2)

    def test_lost_upload_response_blocks_second_transfer(self):
        self.lose_response = True
        with self.assertRaises(TimeoutError):
            t01.probe(self.root, True)
        with self.assertRaises(FileExistsError):
            t01.probe(self.root, True)
        self.assertEqual(len(self.writes), 2)

    def test_replaced_pdf_stops_before_upload(self):
        (self.root / "probe.pdf").write_bytes(b"%PDF-1.4\nwrong file")
        with self.assertRaisesRegex(t01.Stop, "INVALID_FIXTURE"):
            t01.probe(self.root, True)
        self.assertEqual(self.writes, [])

    def test_restricted_or_wrong_account_never_contacts_gateway(self):
        for match, url in (("restricted", self.base), ("connected", self.base + "-other")):
            self.connect(match, url)
            with self.assertRaises(t01.Stop):
                t01.probe(self.root, True)
        self.conn.request.assert_not_called()

    def test_wrong_fixture_and_redirect_stop_before_writes(self):
        self.text = b"another marker"
        with self.assertRaisesRegex(t01.Stop, "BYTE_MISMATCH"):
            t01.probe(self.root, True)
        self.status = 302
        with self.assertRaisesRegex(t01.Stop, "^METADATA_HTTP_302$"):
            t01.probe(self.root, True)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.conn.request.call_count, 3)

    def test_download_redirect_never_follows_or_discloses_location(self):
        self.redirect_path = "/box/2.0/files/12/content"
        output = StringIO()
        with patch("sys.argv", ["t01.py", "transfer", str(self.root)]), redirect_stdout(output):
            self.assertEqual(t01.main(), 1)
        self.assertEqual(output.getvalue().strip(), "CONTENT_HTTP_302")
        self.conn.getresponse.return_value.getheader.assert_not_called()
        self.assertEqual(self.conn.request.call_count, 2)
        self.assertEqual(self.writes, [])
        self.assertFalse((self.root / "transfer.json").exists())

    def test_read_only_preflight_without_transfer_record(self):
        output = StringIO()
        with patch("sys.argv", ["t01.py", "read", str(self.root)]), redirect_stdout(output):
            self.assertEqual(t01.main(), 0)
        self.assertEqual(output.getvalue().strip(), "TXT_BYTES_MATCH")
        self.assertEqual(self.conn.request.call_count, 2)
        self.assertFalse((self.root / "transfer.json").exists())
        self.assertFalse((self.root / "checks.jsonl").exists())

    def test_pdf_redirect_does_not_verify_or_repeat_upload(self):
        self.redirect_path = "/box/2.0/files/14/content"
        with self.assertRaisesRegex(t01.Stop, "^CONTENT_HTTP_302$"):
            t01.probe(self.root, True)
        self.assertFalse((self.root / "checks.jsonl").exists())
        self.redirect_path = None
        t01.probe(self.root, False)
        self.assertEqual(len(self.writes), 2)

    def test_provider_error_is_redacted(self):
        self.find.side_effect = ValueError("sensitive provider detail")
        output = StringIO()
        with patch("sys.argv", ["t01.py", "check", str(self.root)]), redirect_stdout(output):
            self.assertEqual(t01.main(), 1)
        self.assertEqual(output.getvalue().strip(), "PROBE_FAILED ValueError")
        self.assertFalse((self.root / "checks.jsonl").exists())
