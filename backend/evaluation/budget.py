"""One durable admission ledger for all T03 runs and models on this checkout."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sqlite3
import time
from typing import Any

from workshop.plans import compact
from .groq import OUTPUT, Reply, Stop

LEDGER = Path(__file__).resolve().parents[2] / ".private" / "t03" / "ledger.sqlite"
MAX_CALLS, MAX_TOKENS = 25, 60_000


@dataclass(frozen=True)
class Limits:
    calls: int = MAX_CALLS
    tokens: int = MAX_TOKENS
    minute: int = 8000
    input_minute: int = 8000
    output_minute: int = 8000


def reservation(body: bytes) -> int:
    # One token per serialized byte plus framing margin and all generated tokens.
    return len(body) + 512 + OUTPUT


class Ledger:
    def __init__(self, path: Path, baseline: str, limits: Limits = Limits()):
        self.baseline = baseline
        self.limits = limits
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=1)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS calls(
            id TEXT PRIMARY KEY, label TEXT UNIQUE NOT NULL, baseline TEXT NOT NULL,
            model TEXT NOT NULL, started REAL NOT NULL, reserved INTEGER NOT NULL,
            spent INTEGER NOT NULL, finished REAL, state TEXT NOT NULL, report TEXT)""")

    def close(self) -> None:
        self.db.close()

    def rows(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM calls ORDER BY rowid").fetchall()

    def reserve(self, ident: str, label: str, model: str, budget: int) -> float:
        """Return seconds to wait, or commit a non-reusable slot before any HTTP."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = self.rows()
            if any(r["baseline"] != self.baseline for r in rows):
                raise Stop("baseline_drift")
            if any(r["state"] != "done" for r in rows):
                raise Stop("outstanding_or_uncertain_usage")
            if any(r["label"] == label or r["id"] == ident for r in rows):
                raise Stop("already_attempted")
            if len(rows) >= min(MAX_CALLS, self.limits.calls):
                raise Stop("request_limit")
            if sum(r["spent"] for r in rows) + budget > min(MAX_TOKENS, self.limits.tokens):
                raise Stop("token_limit")
            if (budget > min(8000, self.limits.minute) or budget < OUTPUT or
                    budget - OUTPUT > self.limits.input_minute or OUTPUT > self.limits.output_minute):
                raise Stop("minute_limit")
            now = time.time()
            if rows:
                wait = rows[-1]["finished"] + 61 - now
                if wait > 0:
                    return float(wait)
            self.db.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?,NULL,'pending',NULL)",
                            (ident, label, self.baseline, model, now, budget, budget))
        return 0.0

    def finish(self, ident: str, reply: Reply, elapsed: int, result: dict[str, Any]) -> None:
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT reserved FROM calls WHERE id=? AND state='pending'",
                                  (ident,)).fetchone()
            if row is None:
                raise Stop("no_reservation")
            reserve = row[0]
            u = reply.usage
            safe = (u is not None and u.total <= reserve and u.completion <= OUTPUT
                    and u.prompt <= reserve - OUTPUT)
            state = "done" if safe and reply.code not in (
                "invalid_envelope", "unexpected_message", "unexpected_envelope",
                "credential_echo") else "halted"
            report = dict(result, provider=reply.code, usage=asdict(u) if u else None,
                          latency_ms=elapsed, retry_after=reply.retry_after)
            self.db.execute("UPDATE calls SET spent=?, finished=?, state=?, report=? WHERE id=?",
                            (u.total if safe and u else max(reserve, u.total if u else 0),
                             time.time(), state, compact(report), ident))
        if state != "done":
            raise Stop("experiment_halted_" + reply.code)

    def summary(self) -> dict[str, Any]:
        rows = self.rows()
        reports: list[dict[str, Any]] = [json.loads(r["report"] or "{}") for r in rows]
        basic = [p for r, p in zip(rows, reports) if r["label"].startswith("first/")]
        spent = sum(r["spent"] for r in rows)
        return {"attempts": len(rows), "requests_left": MAX_CALLS - len(rows),
                "tokens_left_after_reserves": MAX_TOKENS - spent,
                "reported": sum((p.get("usage") or {}).get("total", 0) for p in reports),
                "blocked": any(r["state"] != "done" for r in rows),
                "first_attempts": len(basic), "target_trials": 10,
                "structural": sum(bool(p.get("structural")) for p in basic),
                "physical": sum(bool(p.get("physical")) for p in basic),
                "fully_executed": sum(bool(p.get("complete")) for p in basic),
                "causal_support": [r["label"] for r, p in zip(rows, reports)
                                   if any(t["causal"] for t in p.get("probes", []))]}
