"""One isolated Box transfer and a read-only persistence check. No owner data."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from urllib.parse import urlsplit


class Stop(Exception):
    """Only fixed, non-sensitive diagnostic codes may be printed."""


def require(ok: bool, code: str) -> None:
    if not ok:
        raise Stop(code)


def prepare(directory: Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas

    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    marker = f"Bureau T01 synthetic transfer {secrets.token_hex(16)}"
    pdf = Canvas(str(directory / "probe.pdf"), pagesize=A4)
    pdf.drawString(60, 760, marker)
    pdf.drawString(60, 730, "Transport test only. No purchase or return request.")
    pdf.save()
    digest = sha256((directory / "probe.pdf").read_bytes()).hexdigest()
    (directory / "probe.txt").write_bytes(f"{marker}\n{digest}\n".encode())


def box_id(value: str) -> str:
    require(isinstance(value, str) and bool(re.fullmatch(r"[1-9][0-9]{0,31}", value)),
            "INVALID_BOX_ID")
    return value


class Gateway:
    def __init__(self, config: dict):
        result = subprocess.run(
            ["sprite-env", "connectors", "find", "box"], capture_output=True,
            timeout=15, check=True,
        )
        found = json.loads(result.stdout)
        require(found["match"] == "connected", "BOX_UNAVAILABLE")
        base = found["connector"]["gateway_base_url"].rstrip("/")
        require(base == config["gateway"].rstrip("/"), "WRONG_CONNECTION")
        self.url = urlsplit(base)
        require(self.url.scheme in ("http", "https") and self.url.hostname
                and not (self.url.username or self.url.password or self.url.query
                         or self.url.fragment), "INVALID_GATEWAY")
        # Both routes must be confirmed from this connection's usage example.
        self.api = config["api_prefix"]
        self.upload = config["upload_path"]
        for path in (self.api, self.upload):
            require(bool(re.fullmatch(r"(/[a-zA-Z0-9_-]+|/2\.0)*", path)), "INVALID_PATH")
        require(self.upload.endswith("/files/content"), "INVALID_UPLOAD_PATH")

    def request(self, path: str, body: bytes | None = None, mime: str = "application/json") -> bytes:
        # No ambient proxy, token, redirect following, response logging or write retries.
        client = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
        connection = client(self.url.hostname, self.url.port, timeout=20)
        try:
            writing = body is not None
            connection.request("POST" if writing else "GET", self.url.path + path,
                               body, {"Content-Type": mime} if writing else {})
            response = connection.getresponse()
            if response.status != (201 if writing else 200):
                stage = "WRITE" if writing else "CONTENT" if path.endswith("/content") else "METADATA"
                raise Stop(f"{stage}_HTTP_{response.status}")
            data = response.read(65537)
            require(len(data) <= 65536, "OVERSIZE")
            return data
        finally:
            connection.close()

    def read(self, file_id: str, name: str, parent: str, expected: bytes) -> None:
        path = self.api + "/files/" + box_id(file_id)
        info = json.loads(self.request(path + "?fields=id,name,parent"))
        require(info["id"] == file_id and info["name"] == name
                and info["parent"]["id"] == parent, "WRONG_FILE")
        require(self.request(path + "/content") == expected, "BYTE_MISMATCH")

    def transfer(self, parent: str, pdf: bytes) -> dict:
        name = "bureau-t01-" + secrets.token_hex(8)
        payload = json.dumps({"name": name, "parent": {"id": parent}}).encode()
        created = json.loads(self.request(self.api + "/folders", payload))
        folder = box_id(created["id"])
        require(folder != parent and created["name"] == name
                and created["parent"]["id"] == parent, "WRONG_FOLDER")
        boundary = secrets.token_hex(24)
        attributes = json.dumps({"name": "probe.pdf", "parent": {"id": folder}})
        header = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="attributes"\r\n\r\n'
            f'{attributes}\r\n--{boundary}\r\n'
            'Content-Disposition: form-data; name="file"; filename="probe.pdf"\r\n'
            'Content-Type: application/pdf\r\n\r\n'
        )
        body = header.encode() + pdf + f"\r\n--{boundary}--\r\n".encode()
        reply = self.request(self.upload, body, f"multipart/form-data; boundary={boundary}")
        entry, = json.loads(reply)["entries"]
        return {"folder": folder, "file": box_id(entry["id"]), "digest": sha256(pdf).hexdigest()}


def read_fixture(directory: Path) -> tuple[Gateway, str, bytes]:
    config = json.loads((directory / "config.json").read_text(encoding="utf-8-sig"))
    parent = box_id(config["folder_id"])
    text = (directory / "probe.txt").read_bytes()
    pdf = (directory / "probe.pdf").read_bytes()
    require(bool(re.fullmatch(rb"Bureau T01 synthetic transfer [0-9a-f]{32}\n[0-9a-f]{64}\n", text))
            and pdf.startswith(b"%PDF-") and len(pdf) <= 65536
            and text.splitlines()[1] == sha256(pdf).hexdigest().encode(), "INVALID_FIXTURE")
    gateway = Gateway(config)
    gateway.read(config["text_id"], "probe.txt", parent, text)
    return gateway, parent, pdf


def probe(directory: Path, write: bool) -> str:
    gateway, parent, pdf = read_fixture(directory)
    state = directory / "transfer.json"
    if write:
        # Reserve before the first POST. Even an ambiguous failure requires inspection.
        with state.open("x", encoding="utf-8") as stream:
            json.dump(gateway.transfer(parent, pdf), stream)
    record = json.loads(state.read_text(encoding="utf-8"))
    require(record["digest"] == sha256(pdf).hexdigest(), "MARKER_CHANGED")
    gateway.read(record["file"], "probe.pdf", box_id(record["folder"]), pdf)
    return record["digest"][:12]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "read", "transfer", "check"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == "prepare":
            prepare(args.directory)
            print("Prepared local synthetic files")
            return 0
        if args.action == "read":
            read_fixture(args.directory)
            print("TXT_BYTES_MATCH")
            return 0
        started = datetime.now(timezone.utc).isoformat()
        digest = probe(args.directory, args.action == "transfer")
        event = {"action": args.action, "started": started, "marker": digest,
                 "finished": datetime.now(timezone.utc).isoformat()}
        with (args.directory / "checks.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(event) + "\n")
        print(json.dumps(event))
        return 0
    except Stop as error:
        print(error)
    except FileExistsError:
        print("ALREADY_STARTED")
    except Exception as error:
        print("PROBE_FAILED", type(error).__name__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
