"""Day 11 reflex demo — SELF-SERVE. Run when you're physically at the robot:

    ssh -t embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day11/reflex_demo.py'

Starts capture + pose detector (frames auto-saved) + the reflex engine, then
tells you when it's live. The robot's behavior IS the interface:

    walk in   -> head rises to your FACE and follows you (eye contact)
    stay off-center -> the BODY slowly swivels to square up under the
                       gaze while the head stays glued to you (v7 —
                       world-frame head pose, worklog day 11 addendum 2)
    wave      -> antennas flutter back at you
    walk out  -> ~2 s later it returns to neutral on its own

Things to judge this run: does the body's lazy follow read as natural?
Does the gaze stay ON you while the body turns (it should — physically
verified)? Envelope-guarded throughout, not dangerous.
Session: 3 minutes (arg overrides). Artifacts land in results-out;
annotated frames in ~/el_debug_frames.
"""

import os
import subprocess
import sys
import time

os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 180.0


def main() -> None:
    # Day 13: the arbiter owns the robot — it must be up before the reflex
    # runner's intents have anywhere to go. Its stderr is captured too.
    arb = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.arbiter",
         "--seconds", str(SECONDS + 20), "--bench"],
        stderr=open("/tmp/arbiter_stderr.log", "w"))
    cap = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.camera",
         "--seconds", str(SECONDS + 25)],
        stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    det = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.detector",
         "--seconds", str(SECONDS + 15), "--model", "pose", "--save-frames"],
        stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    print(__doc__, flush=True)
    print("warming up (~12 s)...", flush=True)
    time.sleep(12)
    print(f"[{time.strftime('%H:%M:%S')}] LIVE for {SECONDS:.0f}s — walk in!",
          flush=True)
    # stderr to a file so a crash traceback SURVIVES the session (two live
    # sessions died at 34.8 s / 23.9 s with the traceback lost to scrollback)
    err_path = "/tmp/reflex_stderr.log"
    reflex = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.reflex",
         "--seconds", str(SECONDS), "--bench"],
        stderr=open(err_path, "w"))
    try:
        reflex.wait()
    except KeyboardInterrupt:
        import signal
        reflex.send_signal(signal.SIGINT)  # its handler neutrals the head
        reflex.wait(timeout=10)
    finally:
        for p in (det, cap, arb):
            p.terminate()
        if reflex.returncode not in (0, None):
            print(f"\n*** reflex runner EXITED {reflex.returncode} — "
                  f"stderr ({err_path}): ***")
            with open(err_path) as f:
                print("".join(f.readlines()[-20:]), flush=True)
        print(f"[{time.strftime('%H:%M:%S')}] demo over", flush=True)


if __name__ == "__main__":
    main()
