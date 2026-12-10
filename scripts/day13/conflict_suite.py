"""Day 13 slice-A gate artifact: the blueprint §13 five-way deliberate
conflict, run twice, transcripts compared, printed for human review.

    python3 scripts/day13/conflict_suite.py

Robot-free and deterministic by construction (injected clock/pose). The
saved transcript is the record Pranav gates slice A on:
docs/results/day13_conflict_transcript.txt
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.arbiter.core import PRIORITY, Arbiter  # noqa: E402

STEPS = [
    ("tracker  (SOCIAL_REFLEX 50)  wants LOOK_LEFT: HEAD+BODY",
     lambda a: a.request("tracker", PRIORITY["SOCIAL_REFLEX"], ["HEAD", "BODY"])),
    ("idle     (IDLE 20)           wants TILT: HEAD",
     lambda a: a.request("idle", PRIORITY["IDLE"], ["HEAD"])),
    ("vlm      (CONVERSATION 60)   wants NOD: HEAD",
     lambda a: a.request("vlm", PRIORITY["CONVERSATION"], ["HEAD"])),
    ("remote   (REMOTE_MANUAL 80)  wants LOOK_RIGHT: HEAD",
     lambda a: a.request("remote", PRIORITY["REMOTE_MANUAL"], ["HEAD"])),
    ("safety   (100)               STOP",
     lambda a: a.stop("safety", "conflict-suite")),
    ("tracker  re-requests HEAD while latched",
     lambda a: a.request("tracker", PRIORITY["SOCIAL_REFLEX"], ["HEAD"])),
    ("pranav   RELEASE",
     lambda a: a.release("pranav")),
    ("tracker  re-requests HEAD after release",
     lambda a: a.request("tracker", PRIORITY["SOCIAL_REFLEX"], ["HEAD"])),
]


def run_once():
    t = [1000.0]
    pose = {"yaw": 0.0, "pitch": 0.0, "body": 0.0}
    log = []
    a = Arbiter(state_reader=lambda: dict(pose),
                on_event=lambda ty, p: log.append(f"    event {ty}: {p}"),
                now=lambda: t[0])
    for desc, action in STEPS:
        outcome, info = action(a)
        log.append(f"{desc}\n    -> {outcome} {info}")
        t[0] += 0.1
    return log


def main() -> None:
    run1, run2 = run_once(), run_once()
    identical = run1 == run2
    lines = ["Day 13 slice A — five-way conflict transcript (run 1 of 2)",
             "=" * 66, *run1, "=" * 66,
             f"run 2 transcript bit-identical to run 1: {identical}"]
    out = "\n".join(lines)
    print(out)
    path = os.path.join("docs", "results", "day13_conflict_transcript.txt")
    with open(path, "w") as f:
        f.write(out + "\n")
    print(f"\nsaved: {path}")
    if not identical:
        raise SystemExit("NON-DETERMINISTIC — gate must fail")


if __name__ == "__main__":
    main()
