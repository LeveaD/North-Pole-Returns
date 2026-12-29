"""T03 fixed-destination transport and translation. No SDK retries or redirect handling."""
from dataclasses import dataclass, field
from http.client import HTTPSConnection
import json
import os
import re
from time import monotonic
from typing import Any, Callable

from workshop.engine import ACTIONS
from workshop.plans import Rejected, choices, compact, decode, parse, unique
from workshop.session import Request

PRIMARY = "openai/gpt-oss-120b"
SECONDARY = "openai/gpt-oss-20b"
OUTPUT = 1024
TIMEOUT = 20
MAX_RESPONSE = 65536
WIRE = """Transport format: summary is required here, use "" if absent.
Each action has exactly action, x, y. For inspect/take set x=target, climb x=direction,
connect/disconnect x=a and y=b. Set every unused argument to "-". All values are strings."""
SETTINGS = {"max_completion_tokens": OUTPUT, "reasoning_effort": "low",
            "include_reasoning": False, "temperature": 0.2, "stream": False}


class Stop(Exception):
    """Controlled stop with a fixed, non-sensitive code."""


def credential(confirmed: bool) -> str:
    if not confirmed:
        raise Stop("free_plan_unconfirmed")
    key = os.environ.get("GROQ_API_KEY", "")
    if not re.fullmatch(r"gsk_[A-Za-z0-9_-]{20,200}", key):
        raise Stop("missing_or_invalid_key")
    return key


def closed(**fields: object) -> dict[str, Any]:
    return {"type": "object", "properties": fields, "additionalProperties": False,
            "required": list(fields)}


def wire_schema() -> dict[str, Any]:
    values = sorted({v for verb, keys in ACTIONS.items() for k in keys for v in choices(verb, k)})
    item = closed(action={"type": "string", "enum": list(ACTIONS)},
                  x={"type": "string", "enum": ["-", *values]},
                  y={"type": "string", "enum": ["-", *choices("connect", "b")]})
    return closed(subgoal={"type": "string"}, summary={"type": "string"},
                  actions={"type": "array", "items": item})


def payload(req: Request, model: str) -> bytes:
    if model not in (PRIMARY, SECONDARY):
        raise Stop("model_not_approved")
    messages = [{"role": "system", "content": req.instruction + "\n" + WIRE},
                {"role": "user", "content": req.observation}]
    fmt = {"type": "json_schema", "json_schema": {
        "name": "bernard_plan", "strict": True, "schema": wire_schema()}}
    return compact(dict(SETTINGS, model=model, messages=messages, response_format=fmt)).encode()


def translate(raw: str) -> str:
    obj = parse(raw)
    if not isinstance(obj, dict) or set(obj) != {"subgoal", "summary", "actions"}:
        raise Rejected("wire_fields")
    items = obj["actions"]
    if not isinstance(items, list) or not 1 <= len(items) <= 4:
        raise Rejected("action_count")
    actions = []
    for item in items:
        if (not isinstance(item, dict) or set(item) != {"action", "x", "y"}
                or not all(type(v) is str for v in item.values())):
            raise Rejected("wire_action")
        name = item["action"]
        fields = ACTIONS.get(name)
        args = [item["x"], item["y"]]
        if fields is None or any(v != "-" for v in args[len(fields):]):
            raise Rejected("wire_arguments")
        actions.append({"action": name, **dict(zip(fields, args))})
    obj["actions"] = actions
    if obj["summary"] == "":
        del obj["summary"]
    normalized = compact(obj)
    decode(normalized)
    return normalized


@dataclass(frozen=True)
class Usage:
    prompt: int
    completion: int
    total: int
    reasoning: int | None


@dataclass(frozen=True)
class Reply:
    code: str
    usage: Usage | None = None
    plan: str | None = field(default=None, repr=False)
    retry_after: int | None = None


def counts(data: dict[str, Any]) -> Usage:
    u = data["usage"]
    p, c, t = u["prompt_tokens"], u["completion_tokens"], u["total_tokens"]
    r = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if (any(type(n) is not int or n < 0 for n in (p, c, t)) or p == 0 or p + c != t
            or (r is not None and (type(r) is not int or not 0 <= r <= c))):
        raise ValueError
    return Usage(p, c, t, r)


def unpack(status: int, data: bytes, model: str, retry: str = "") -> Reply:
    if status != 200:
        if status == 429:
            delay = int(retry) if re.fullmatch("[0-9]{1,7}", retry) else None
            return Reply("rate_limit", retry_after=delay)
        return Reply({400: "request_or_schema", 401: "auth", 403: "permission",
                      404: "model_unavailable", 408: "timeout",
                      422: "request_or_schema"}.get(status, "provider_error"))
    usage = None
    try:
        if len(data) > MAX_RESPONSE:
            return Reply("oversized_envelope")
        obj = json.loads(data.decode("utf8"), object_pairs_hook=unique)
        usage = counts(obj)
        if obj["model"] != model or len(obj["choices"]) != 1:
            return Reply("unexpected_envelope", usage)
        single = obj["choices"][0]
        if single["finish_reason"] == "length":
            return Reply("truncated", usage)
        msg = single["message"]
        if (single["finish_reason"] != "stop" or msg["role"] != "assistant"
                or msg.get("tool_calls") or msg.get("reasoning") or msg.get("refusal")):
            return Reply("unexpected_message", usage)
        try:
            return Reply("ok", usage, translate(msg["content"]))
        except Rejected as exc:
            return Reply(str(exc), usage)
    except (KeyError, TypeError, AttributeError, IndexError, ValueError, RecursionError):
        return Reply("invalid_envelope", usage)


def post(body: bytes, key: str, timeout: float) -> tuple[int, bytes, str]:
    client = HTTPSConnection("api.groq.com", timeout=timeout)
    try:
        client.request("POST", "/openai/v1/chat/completions", body,
                       {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = client.getresponse()
        return (response.status, response.read(MAX_RESPONSE + 1) if response.status == 200 else b"",
                response.getheader("Retry-After") or "")
    finally:
        client.close()


Transport = Callable[[bytes, str, float], tuple[int, bytes, str]]


class GroqPlanner:
    """Single-slot submission. Only an explicit foreground exchange drains the slot."""

    def __init__(self, model: str):
        self.model = model
        self.queued: Request | None = None

    def submit(self, request: Request) -> None:
        if self.queued is not None:
            raise Stop("busy")
        self.queued = request

    def exchange(self, req: Request, key: str, send: Transport) -> Reply:
        if self.queued != req:
            raise Stop("wrong_ticket")
        self.queued = None
        remaining = req.deadline - monotonic()
        if remaining <= 0:
            return Reply("timeout")
        try:
            status, data, retry = send(payload(req, self.model), key, min(TIMEOUT, remaining))
            if key.encode() in data:
                return Reply("credential_echo")
            result = unpack(status, data, self.model, retry)
            if result.plan and key in result.plan:
                return Reply("credential_echo", result.usage)
            return result
        except TimeoutError:
            return Reply("timeout")
        except Exception:
            return Reply("transport_error")
