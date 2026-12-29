"""Limits and source coordinates shared by extraction adapters."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from typing import Literal


class Review(ValueError):
    """Only use fixed diagnostic codes, never source contents."""


@dataclass(frozen=True)
class File:
    file_id: str
    revision: str
    name: str
    content: bytes

    def validate(self) -> None:
        if not self.file_id.strip() or not self.revision.strip():
            raise Review("MISSING_IDENTITY")
        if not 0 < len(self.content) <= 5 * 1024 * 1024:
            raise Review("INVALID_SIZE")
        extension = Path(self.name).suffix.lower()
        if extension not in (".pdf", ".txt"):
            raise Review("UNSUPPORTED_FORMAT")
        if self.content.startswith(b"%PDF-") != (extension == ".pdf"):
            raise Review("SIGNATURE_MISMATCH")

    @property
    def digest(self) -> str:
        return sha256(self.content).hexdigest()


@dataclass(frozen=True)
class Span:
    location: Literal["line", "page"]
    number: int
    quote: str


def parse(file: File) -> tuple[Span, ...]:
    file.validate()
    if file.content.startswith(b"%PDF-"):
        try:
            child = subprocess.run(
                [sys.executable, "-I", str(Path(__file__).with_name("pdf_worker.py"))],
                input=file.content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=10, check=True,
            )
            pages = json.loads(child.stdout)
        except (ValueError, subprocess.SubprocessError, OSError):
            raise Review("UNREADABLE_PDF") from None
        if (not isinstance(pages, list) or not 1 <= len(pages) <= 10
                or any(not isinstance(page, str) or not page.strip() for page in pages)
                or sum(map(len, pages)) > 40_000):
            raise Review("INVALID_PAGES")
        return tuple(Span("page", n, line) for n, text in enumerate(pages, 1)
                     for line in text.splitlines() if line.strip())
    try:
        text = file.content.decode("utf-8-sig")
    except UnicodeError:
        raise Review("INVALID_UTF8") from None
    if (len(text) > 40_000 or not text.strip() or "\ufffd" in text
            or any(not c.isprintable() and c not in "\r\n\t" for c in text)):
        raise Review("INVALID_TEXT")
    return tuple(Span("line", n, line) for n, line in enumerate(text.splitlines(), 1) if line.strip())
