"""Manual JSON console and fixed offline transport demonstration only."""
import argparse
from dataclasses import asdict

from .challenge import describe
from .engine import World
from .observation import observe
from .plans import SYSTEM, compact, schema
from .replay import checksum, replay
from .session import Request, Session

EXAMPLE = '{"subgoal":"Examine the workshop","actions":[{"action":"inspect","target":"rail"}]}'


class Offline:
    def submit(self, request: Request) -> None:
        print("OFFLINE OBSERVATION", request.observation)


def contract() -> str:
    return ("## Candidate instruction\n\n" + SYSTEM + "\n\n"
            "## Initial observation\n\n```json\n" + observe(World()) + "\n```\n\n"
            "## Response schema\n\n```json\n" + compact(schema()) + "\n```\n\n"
            "## Offline example\n\n```json\n" + EXAMPLE + "\n```")


def run(manual: bool) -> None:
    # Manual developer typing time is outside the simulated planner clock.
    session = Session(clock=lambda: 0.0)
    fixtures = (
        '{"subgoal":"Check rail","actions":[{"action":"climb","direction":"up"}]}',
        '{"subgoal":"Move","actions":[{"action":"grip"},{"action":"climb","direction":"up"}]}',
        EXAMPLE,
        '{"subgoal":"Look around","actions":[{"action":"inspect","target":"hatch"}]}',
    )
    index = 0
    while session.needs_plan and (manual or index < len(fixtures)):
        request = session.dispatch(Offline())
        if manual:
            try:
                raw = input("OFFLINE MANUAL plan JSON or quit> ")
            except EOFError:
                break
            if raw == "quit":
                break
        else:
            raw = fixtures[index]
            index += 1
            if raw == EXAMPLE:
                change = session.player({"action": "reverse"}, "flip", session.world.revision)
                print("INTERRUPT", change.event.motion, describe(change.world))
            print("OFFLINE FIXTURE RESPONSE", raw)
        failure = session.receive(request.ticket, raw)
        if failure:
            print("REJECTED", compact(asdict(failure)))
        else:
            print("VALIDATED")
            while session.active:
                transition = session.advance()
                print(transition.event, describe(transition.world))
    print("STOP", session.paused or session.world.status)
    recording = session.recording()
    for number in (1, 2):
        print("REPLAY", number, checksum(replay(recording)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["demo", "manual", "contract"], nargs="?", default="demo")
    mode = parser.parse_args().mode
    if mode == "contract":
        print(contract())
    else:
        run(mode == "manual")


if __name__ == "__main__":
    main()
