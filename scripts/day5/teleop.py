"""Day 5 teleop v2: keyboard drives Reachy while robot state prints live (§9 gate).

v2 after the first hands-on run ("so much jerky movements"): keys no longer
fire individual gotos — they move a TARGET, and a 50 Hz streamer thread
chases it with exponential smoothing via set_target (the daemon's documented
high-frequency path, measured p50 ~4 ms). Motion is continuous by
construction; rapid keypresses just move the target further.

Run interactively from a real terminal (not the Claude Code `!` prefix):
    ssh -t embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day5/teleop.py'

Keys:
    arrows      head yaw (←/→) and pitch (↑/↓)
    a / d       body yaw left / right
    q / e       antennas out / in
    n           nod        h   shake head   (pause streaming, run, resume)
    0           target = neutral (glides back)
    SPACE       STOP: cancel moves + freeze target where the head is
    x or ESC    quit (returns to neutral first)

Steps are clamped to conservative ranges; real safety limits are Day 13's
arbitration layer, not this script.
"""

import sys
import termios
import threading
import time
import tty

from embodiedlens.reachy import RealReachyController

STEP_HEAD, LIM_YAW, LIM_PITCH = 0.08, 0.60, 0.35
STEP_BODY, LIM_BODY = 0.15, 1.40
STEP_ANT, LIM_ANT = 0.25, 1.50
TICK_S = 0.02          # 50 Hz streamer
ALPHA = 0.15           # per-tick smoothing (~125 ms time constant)


def clamp(v, lim):
    return max(-lim, min(lim, v))


def main() -> None:
    if not sys.stdin.isatty():
        sys.exit("teleop needs a real terminal: run from a normal terminal "
                 "window (ssh -t ...). Non-interactive shells (pipes, the "
                 "Claude Code `!` prefix) have no TTY for keyboard input.")
    c = RealReachyController()
    tgt = {"yaw": 0.0, "pitch": 0.0, "body": 0.0, "ant": 0.0}
    cur = dict(tgt)
    last_cmd = ["-"]
    quit_flag = threading.Event()
    stream_paused = threading.Event()
    stream_errors = [0]

    def resync_from_robot():
        s = c.get_state()
        cur["yaw"] = s.head_pose.get("yaw", 0.0)
        cur["pitch"] = s.head_pose.get("pitch", 0.0)
        cur["body"] = s.body_yaw
        cur["ant"] = s.antennas[0] if s.antennas else 0.0
        tgt.update(cur)

    def streamer():
        while not quit_flag.is_set():
            time.sleep(TICK_S)
            if stream_paused.is_set():
                continue
            for k in cur:
                cur[k] += (tgt[k] - cur[k]) * ALPHA
            try:
                c.set_target(
                    head_pose={"x": 0, "y": 0, "z": 0, "roll": 0,
                               "pitch": cur["pitch"], "yaw": cur["yaw"]},
                    antennas=(cur["ant"], -cur["ant"]),
                    body_yaw=cur["body"])
            except Exception:  # noqa: BLE001 — teleop keeps streaming
                stream_errors[0] += 1

    def state_printer():
        while not quit_flag.is_set():
            try:
                s = c.get_state()
                line = (f"\rhead yaw {s.head_pose.get('yaw', 0):+.2f} "
                        f"pitch {s.head_pose.get('pitch', 0):+.2f} | "
                        f"body {s.body_yaw:+.2f} | "
                        f"ant [{s.antennas[0]:+.2f} {s.antennas[1]:+.2f}] | "
                        f"mode {s.control_mode} | "
                        f"errs {stream_errors[0]} | "
                        f"last: {last_cmd[0]:<12}")
            except Exception as e:  # noqa: BLE001 — teleop shows, never dies
                line = f"\rstate read failed: {e}"
            sys.stdout.write(line.ljust(110))
            sys.stdout.flush()
            time.sleep(0.2)

    def paused_move(name, fn):
        stream_paused.set()
        last_cmd[0] = name
        try:
            fn()
        finally:
            resync_from_robot()
            stream_paused.clear()

    print(__doc__)
    resync_from_robot()
    threading.Thread(target=streamer, daemon=True).start()
    threading.Thread(target=state_printer, daemon=True).start()
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    try:
        while True:
            ch = sys.stdin.read(1)
            if ch == "\x1b":  # arrow keys arrive as ESC [ A/B/C/D
                rest = sys.stdin.read(1)
                if rest != "[":
                    break  # bare ESC -> quit
                arrow = sys.stdin.read(1)
                if arrow == "A":
                    tgt["pitch"] = clamp(tgt["pitch"] - STEP_HEAD, LIM_PITCH)
                elif arrow == "B":
                    tgt["pitch"] = clamp(tgt["pitch"] + STEP_HEAD, LIM_PITCH)
                elif arrow == "C":
                    tgt["yaw"] = clamp(tgt["yaw"] - STEP_HEAD, LIM_YAW)
                elif arrow == "D":
                    tgt["yaw"] = clamp(tgt["yaw"] + STEP_HEAD, LIM_YAW)
                last_cmd[0] = f"head {arrow}"
            elif ch in ("a", "d"):
                tgt["body"] = clamp(
                    tgt["body"] + (STEP_BODY if ch == "a" else -STEP_BODY), LIM_BODY)
                last_cmd[0] = f"body {ch}"
            elif ch in ("q", "e"):
                tgt["ant"] = clamp(
                    tgt["ant"] + (STEP_ANT if ch == "q" else -STEP_ANT), LIM_ANT)
                last_cmd[0] = f"antennas {ch}"
            elif ch == "n":
                paused_move("nod", c.nod)
            elif ch == "h":
                paused_move("shake", c.shake_head)
            elif ch == "0":
                tgt.update({"yaw": 0.0, "pitch": 0.0, "body": 0.0, "ant": 0.0})
                last_cmd[0] = "neutral"
            elif ch == " ":
                n = c.stop()
                tgt.update(cur)  # freeze where we are
                last_cmd[0] = f"STOP ({n})"
            elif ch == "x":
                break
    finally:
        quit_flag.set()
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        time.sleep(0.1)
        c.neutral_pose()
        print(f"\nneutral, bye (stream errors: {stream_errors[0]})")


if __name__ == "__main__":
    main()
