"""Day 13 slice-B CONDUCTOR — the whole live session, cued. Run when you
are physically at the robot, one terminal, and follow the prompts:

    ssh -t embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day13/slice_b_session.py'

Sequences every open slice-B checkbox (plan 2026-08-27) and TELLS YOU
when to walk in, wave, hold still, and what to judge at each step:

    P0 pre-flight   daemon up, camera free
    P1 wake         head_up.py — runs only on your Enter (invariant #3)
    P2 launch       arbiter + camera + detector + reflex (Day-13 topology)
    P3 feel         walk in, judge tracking through the arbiter
    P4 waves        wave until 15 are DETECTED (live count off the bus)
    P5 stare        hold dead still; idle_contender attacks (adversarial 11)
    P6 stop demo    scripted estop stop -> status -> release — WATCH it
    P7 kill-test    arbiter SIGKILLed mid-motion (adversarial 6), restart
    P8 wind-down    reflex neutrals, stack torn down
    P9 p99          automated 100 stop/release cycles (no human needed)
    P11 verdicts    back at the keyboard: y/n on what you just watched
    P10 sleep       head_down.py — on your Enter

HANDS-FREE between P1 and P11: after the wake Enter, leave the laptop in
earshot and just follow the cues — every phase announces itself with a
bell and a banner, watch-closely moments ring TWICE, and all judgments
are queued and asked in one batch at the end (you answer about things you
watched minutes earlier). Keyboard needed only at launch, wake, verdicts,
sleep. Measurements land arbiter/reflex-side in results-out (bench); this
script only sequences, cues, and records your verdicts to
results-out/day13_slice_b_session.txt. Ctrl-C anywhere tears down safely
(reflex SIGINT neutrals the head); estop.py works from any terminal.
"""

import os
import signal
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from embodiedlens.events.bus import EventSubscriber  # noqa: E402

PY = sys.executable
LOG_PATH = os.path.join("results-out", "day13_slice_b_session.txt")
_log = None
verdicts: list[tuple[str, str]] = []


def log(line: str) -> None:
    stamped = f"[{time.strftime('%H:%M:%S')}] {line}"
    print(stamped, flush=True)
    _log.write(stamped + "\n")
    _log.flush()


def banner(text: str) -> None:
    log("")
    log("=" * 64)
    for ln in text.splitlines():
        log(f"  {ln}")
    log("=" * 64)
    print("\a", end="", flush=True)  # terminal bell


def countdown(n: int, msg: str) -> None:
    for i in range(n, 0, -1):
        log(f"{msg} in {i}...")
        time.sleep(1)


pending: list[str] = []


def watch(what: str) -> None:
    """Cue a judgment to make NOW by eye; the y/n is asked at the end."""
    print("\a\a", end="", flush=True)  # double bell = watch closely
    log(f"WATCH: {what}")
    pending.append(what)


def collect_verdicts() -> None:
    for q in pending:
        print("\a", end="", flush=True)
        ans = input(f">>> {q} (y/n): ").strip().lower()
        ok = ans.startswith("y")
        verdicts.append((q, "YES" if ok else "NO"))
        _log.write(f"VERDICT: {q} -> {'YES' if ok else 'NO'}\n")
        _log.flush()
    pending.clear()


def pause(prompt: str) -> None:
    print("\a", end="", flush=True)
    input(f">>> {prompt} — press Enter: ")


def run_tool(*args: str) -> int:
    """Run a vetted script/tool to completion, output inherited."""
    log(f"$ {' '.join(args)}")
    return subprocess.call(list(args))


def spawn(mod: str, *args: str, err: str) -> subprocess.Popen:
    return subprocess.Popen([PY, "-m", mod, *args],
                            stdout=subprocess.DEVNULL,
                            stderr=open(err, "w"))


def drain(sub, seconds: float, on_event=None) -> None:
    t_end = time.time() + seconds
    while time.time() < t_end:
        e = sub.recv(timeout_ms=200)
        if e is not None and on_event:
            on_event(e)


def flush(sub) -> None:
    """Discard queued events so a phase counts only its own."""
    while sub.recv(timeout_ms=0) is not None:
        pass


def wait_ready(sub, timeout_s: float = 40.0) -> bool:
    # READY is a one-shot the zmq slow-joiner can eat (3 × 40 s dead waits,
    # 2026-08-28) — the 1 Hz ARBITER_ALIVE heartbeat (amendment A4) is the
    # reliable signal
    t_end = time.time() + timeout_s
    while time.time() < t_end:
        e = sub.recv(timeout_ms=200)
        if e is not None and e.type in ("ARBITER_READY", "ARBITER_ALIVE"):
            log(f"arbiter up ({e.type})")
            return True
    log(f"WARNING: no ARBITER_READY/ALIVE within {timeout_s:.0f}s")
    return False


def daemon_state() -> dict:
    with urllib.request.urlopen(
            "http://localhost:8000/api/state/full", timeout=3) as r:
        import json
        return json.load(r)


def main() -> None:
    procs: dict[str, subprocess.Popen] = {}
    reflex = None
    per_sub = EventSubscriber(
        ["perception"], types=["WAVE_DETECTED", "PERSON_ENTERED"])
    arb_sub = EventSubscriber(["arbiter"],
                              types=["ARBITER_READY", "ARBITER_ALIVE"])
    try:
        # ---- P0 pre-flight -------------------------------------------------
        banner("P0  PRE-FLIGHT")
        try:
            with urllib.request.urlopen(
                    "http://localhost:8000/api/daemon/status", timeout=3) as r:
                import json
                state = json.load(r).get("state")
        except Exception as exc:  # noqa: BLE001
            raise SystemExit(f"daemon unreachable ({exc}) — check power/USB, "
                             "sudo systemctl restart reachy-mini-daemon")
        if state != "running":
            raise SystemExit(f"daemon state={state!r}, want 'running'")
        log("daemon: running")
        if subprocess.call(["lsof", "/dev/video0"],
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL) == 0:
            raise SystemExit("something already holds /dev/video0 "
                             "(vendor app? stray capture) — clear it first")
        log("camera: free")

        # ---- P1 wake (invariant #3: your go, you at the robot) ------------
        banner("P1  WAKE — hold-in-place enable via head_up.py.\n"
               "Stand CLEAR of the head; it will rise to neutral.")
        if daemon_state().get("control_mode") == "enabled":
            log("motors already enabled — skipping wake")
        else:
            pause("Your go to enable torque + wake")
            if run_tool(PY, "scripts/head_up.py") != 0:
                raise SystemExit("head_up.py failed — not proceeding")

        # ---- P2 launch the Day-13 stack ------------------------------------
        banner("P2  LAUNCHING: arbiter, camera, detector, reflex (~15 s)")
        procs["arbiter"] = spawn("embodiedlens.arbiter",
                                 "--seconds", "1800", "--bench",
                                 err="/tmp/arbiter_stderr.log")
        procs["camera"] = spawn("embodiedlens.perception.camera",
                                "--seconds", "1800",
                                err="/tmp/camera_stderr.log")
        procs["detector"] = spawn("embodiedlens.perception.detector",
                                  "--seconds", "1800", "--model", "pose",
                                  "--save-frames",
                                  err="/tmp/detector_stderr.log")
        wait_ready(arb_sub)
        log("warming up camera + detector (~12 s)...")
        time.sleep(12)
        reflex = subprocess.Popen(
            [PY, "-m", "embodiedlens.reflex", "--seconds", "1800", "--bench"],
            stderr=open("/tmp/reflex_stderr.log", "w"))
        procs["reflex"] = reflex
        time.sleep(3)

        # ---- P3 feel --------------------------------------------------------
        banner("P3  WALK IN — 45 s. Move around; judge:\n"
               "  - head finds your face and follows\n"
               "  - body lazily squares up under a glued gaze\n"
               "  - feel INDISTINGUISHABLE from Day 11")
        watch("Feel: tracking through the arbiter indistinguishable "
              "from Day 11")
        flush(per_sub)
        seen = {"n": False}

        def _enter(e):
            if e.type == "PERSON_ENTERED" and not seen["n"]:
                seen["n"] = True
                log("bus: PERSON_ENTERED — it sees you")
        drain(per_sub, 45, on_event=_enter)
        if not seen["n"]:
            log("WARNING: no PERSON_ENTERED seen on the bus in 45 s")

        # ---- P4 waves -------------------------------------------------------
        banner("P4  WAVE at the robot — antennas flutter back each time.\n"
               "Need 15 DETECTED waves (live count below, ~2 s cooldown\n"
               "between waves). Max 3 minutes.")
        flush(per_sub)
        count = {"n": 0}

        def _wave(e):
            if e.type == "WAVE_DETECTED":
                count["n"] += 1
                log(f"wave {count['n']}/15")
        t_end = time.time() + 180
        while count["n"] < 15 and time.time() < t_end:
            drain(per_sub, 1, on_event=_wave)
        log(f"waves detected: {count['n']} "
            f"({'enough' if count['n'] >= 15 else 'UNDER 15 — row will say so'})")

        # ---- P5 stare + idle contender (adversarial 11) ---------------------
        banner("P5  STAND DEAD CENTER and HOLD STILL — locked stare.\n"
               "In 5 s an IDLE-priority contender attacks the HEAD lease\n"
               "for 30 s. The stare must NOT flinch.")
        time.sleep(5)
        watch("Adversarial-11: the stare holds rock-steady for the whole "
              "30 s attack (no snap toward neutral)")
        rc = run_tool(PY, "scripts/day13/idle_contender.py", "30")
        verdicts.append(("adversarial-11 contender script",
                         "PASS" if rc == 0 else "FAIL"))

        # ---- P6 stop / release demo -----------------------------------------
        banner("P6  STOP DEMO — keep MOVING so it's mid-track when the\n"
               "stop lands. It must freeze instantly and IGNORE you.")
        countdown(5, "SAFETY STOP")
        watch("Stop: froze mid-pose instantly and IGNORED you while "
              "latched (~10 s)")
        run_tool(PY, "scripts/estop.py", "stop")
        log("latched. Keep moving — it must not follow you.")
        time.sleep(6)
        run_tool(PY, "scripts/estop.py", "status")
        watch("Release: tracking resumed smoothly, no snap")
        run_tool(PY, "scripts/estop.py", "release")
        time.sleep(6)

        # ---- P7 kill-test (adversarial 6) ------------------------------------
        banner("P7  KILL-TEST — keep it tracking you. The arbiter gets\n"
               "SIGKILLed mid-motion: the robot must STATUE (hold pose,\n"
               "no fall, no snap), then a restart must land SAFE.")
        countdown(5, "SIGKILL arbiter")
        watch("Kill: robot STATUED — held its last pose, no fall/snap "
              "(~8 s window)")
        procs["arbiter"].kill()
        log("arbiter killed — robot should be a statue now")
        time.sleep(8)
        log("restarting arbiter...")
        flush(arb_sub)
        watch("Restart: tracking resumed with NO snap (re-seed from "
              "measured pose)")
        procs["arbiter"] = spawn("embodiedlens.arbiter",
                                 "--seconds", "600", "--bench",
                                 err="/tmp/arbiter2_stderr.log")
        wait_ready(arb_sub)
        time.sleep(8)

        # ---- P8 wind-down -----------------------------------------------------
        banner("P8  WIND-DOWN — you can step away now.")
        reflex.send_signal(signal.SIGINT)  # its handler neutrals the head
        try:
            reflex.wait(timeout=15)
        except subprocess.TimeoutExpired:
            reflex.kill()
        for name in ("detector", "camera", "arbiter"):
            procs[name].terminate()
        time.sleep(3)

        # ---- P9 p99 stop loop (automated) --------------------------------------
        banner("P9  SAFETY-STOP p99 — fresh arbiter, 100 automated\n"
               "stop/release cycles (~2 min). No human needed.")
        flush(arb_sub)
        arb = subprocess.Popen(
            [PY, "-m", "embodiedlens.arbiter", "--seconds", "600", "--bench"],
            stdout=subprocess.DEVNULL,
            stderr=open("/tmp/arbiter_p99_stderr.log", "w"))
        procs["arbiter-p99"] = arb
        wait_ready(arb_sub)
        rc = run_tool(PY, "scripts/day13/stop_latency_session.py", "100")
        verdicts.append(("p99 loop 100/100 confirmed",
                         "PASS" if rc == 0 else "FAIL"))
        arb.send_signal(signal.SIGINT)  # finalize its bench run
        try:
            arb.wait(timeout=15)
        except subprocess.TimeoutExpired:
            arb.kill()

        # ---- P11 verdicts (you're back at the keyboard) --------------------
        banner("P11  VERDICTS — y/n on what you watched.")
        collect_verdicts()

        # ---- P10 sleep ------------------------------------------------------
        banner("P10  SLEEP — head_down.py on your Enter.")
        pause("Your go to put the robot to sleep")
        run_tool(PY, "scripts/head_down.py")

    except KeyboardInterrupt:
        log("INTERRUPTED — tearing down")
    finally:
        if reflex is not None and reflex.poll() is None:
            reflex.send_signal(signal.SIGINT)
            try:
                reflex.wait(timeout=10)
            except subprocess.TimeoutExpired:
                reflex.kill()
        for p in procs.values():
            if p.poll() is None:
                p.terminate()
        per_sub.close()
        arb_sub.close()
        banner("SESSION SUMMARY")
        for q, v in verdicts:
            log(f"  [{v}] {q}")
        for q in pending:  # interrupted before P11 — record the gap
            log(f"  [UNANSWERED] {q}")
        log(f"verdict transcript: {LOG_PATH}")
        log("bench runs are in results-out/run_NNNN — from the Mac:")
        log("    ./scripts/jetson.sh pull-results")
        log("stderr logs: /tmp/{arbiter,arbiter2,arbiter_p99,camera,"
            "detector,reflex}_stderr.log")


if __name__ == "__main__":
    os.makedirs("results-out", exist_ok=True)
    _log = open(LOG_PATH, "a")
    _log.write(f"\n===== slice-B session {time.strftime('%Y-%m-%d %H:%M:%S')}"
               f" =====\n")
    print(__doc__, flush=True)
    main()
    _log.close()
