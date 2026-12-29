"""Foreground-only experimental CLI. Default and review modes have no HTTP path."""
import argparse
from contextlib import closing
import json
import time
from typing import Any

from workshop.plans import compact
from workshop.session import Session
from .budget import LEDGER, Ledger, Limits, reservation
from .groq import PRIMARY, SECONDARY, GroqPlanner, Stop, Transport, credential, payload, post, unpack
from .trials import BASIC, EPISODES, assess, scenario, verify


def decision(s: Session, case: str, label: str, model: str, ledger: Ledger, key: str,
             send: Transport) -> dict[str, Any]:
    planner = GroqPlanner(model)
    request = s.dispatch(planner)
    ident = request.ticket.request_id
    wait = ledger.reserve(ident, label, model, reservation(payload(request, model)))
    if wait:
        raise Stop("cooldown_retry_later")
    print("LIVE GROQ REQUEST" if send is post else "OFFLINE TEST", label, model, ident, flush=True)
    start = time.monotonic()
    reply = planner.exchange(request, key, send)
    elapsed = round(1000 * (time.monotonic() - start))
    result = assess(s, case, request, reply)
    result.update(source_revision=request.ticket.revision, correction=label.endswith("/correction"))
    ledger.finish(ident, reply, elapsed, result)
    print(compact(dict(result, provider=reply.code, latency_ms=elapsed,
                       usage=vars(reply.usage) if reply.usage else None)), flush=True)
    return result


def offline() -> None:
    print("OFFLINE ONLY. Frozen experiment verified", verify())
    for name in BASIC:
        request = scenario(name).dispatch(GroqPlanner(PRIMARY))
        print(name, "conservative reservation", reservation(payload(request, PRIMARY)))
    # Exercise the parser and execution boundary without constructing an HTTP client.
    s = scenario("A1")
    request = s.dispatch(GroqPlanner(PRIMARY))
    fixture = compact({"subgoal": "Observe", "summary": "", "actions": [
        {"action": "inspect", "x": "rail", "y": "-"}]})
    envelope = compact({"model": PRIMARY, "choices": [{"finish_reason": "stop",
                        "message": {"role": "assistant", "content": fixture}}],
                        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    result = assess(s, "A1", request, unpack(200, envelope.encode(), PRIMARY))
    if not result["complete"]:
        raise Stop("offline_contract_failed")
    print("OFFLINE SYNTHETIC response translated, validated, executed and replayed")


def pace(ledger: Ledger) -> None:
    rows = ledger.rows()
    if rows:
        if any(row["state"] != "done" for row in rows):
            raise Stop("outstanding_or_uncertain_usage")
        delay = rows[-1]["finished"] + 61 - time.time()
        if delay > 62:
            raise Stop("clock_changed")
        if delay > 0:
            print("Foreground cooldown (seconds)", round(delay, 1), flush=True)
            time.sleep(delay + 0.05)


def run(mode: str, ledger: Ledger, key: str, send: Transport) -> None:
    labels = {r["label"] for r in ledger.rows()}
    todo = [name for name in BASIC if "first/" + name not in labels]
    if mode in ("single", "trials"):
        for name in todo[:1] if mode == "single" else todo:
            pace(ledger)
            decision(scenario(name), name, "first/" + name, PRIMARY, ledger, key, send)
        return
    if todo or ledger.summary()["blocked"]:
        raise Stop("finish_first_trials")
    if mode == "compare":
        pace(ledger)
        decision(scenario("A1"), "A1", "comparison/A1", SECONDARY, ledger, key, send)
        return
    if mode != "episodes":
        raise Stop("unknown_mode")
    for name in EPISODES:
        prefix = f"episode/{name}/"
        if any(label.startswith(prefix) for label in labels):
            print("Preserving existing episode including any partial results", name)
            continue
        s = scenario(name)
        index = 0
        while s.needs_plan:
            index += 1
            label = prefix + str(index) + ("/correction" if s.failures else "")
            pace(ledger)
            decision(s, name, label, PRIMARY, ledger, key, send)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", nargs="?", default="offline",
                        choices=["offline", "summary", "review", "single", "trials",
                                 "episodes", "compare"])
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--confirm-free", action="store_true",
                        help="I confirmed this key belongs to a Free-only organization.")
    parser.add_argument("--confirm-limits", action="store_true",
                        help="I confirmed exclusive quota of at least 1 RPM and these limits.")
    for field, value in vars(Limits()).items():
        parser.add_argument("--" + field.replace("_", "-"), type=int, default=value)
    args = parser.parse_args()
    if args.mode == "offline":
        offline()
        return
    if args.mode in ("summary", "review"):
        if not LEDGER.exists():
            print("No local T03 ledger. No recorded requests.")
            return
        with closing(Ledger(LEDGER, "review")) as ledger:
            if args.mode == "review":
                for row in ledger.rows():
                    print(row["label"], row["model"], row["id"], row["state"],
                          compact(json.loads(row["report"] or "{}")))
            print(compact(ledger.summary()))
        return
    if not args.live or not args.confirm_limits:
        raise Stop("live_and_limits_confirmation_required")
    key = credential(args.confirm_free)
    limits = Limits(**{field: getattr(args, field) for field in vars(Limits())})
    with closing(Ledger(LEDGER, verify(), limits)) as ledger:
        run(args.mode, ledger, key, post)
        print(compact(ledger.summary()))


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        raise SystemExit("STOP " + str(exc)) from None
    except Exception:
        raise SystemExit("STOP local_or_transport_failure") from None
