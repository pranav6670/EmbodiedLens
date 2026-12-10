"""Generate the diagram scene JSONs with PLANNED layout.

    python3 docs/diagrams/scenes/generate.py

Every box is auto-sized from its text using Virgil-ish metrics
(char ~0.62*fontSize wide, lines 1.25*fontSize tall, padding 20/16), so
text can never leak out of a box. Rows are laid out left-to-right with
enforced gaps; zones are computed as bounding boxes of their members;
long-haul arrows are ELBOWS routed through reserved corridors; arrow
labels sit in whitespace beside their segment. Regenerating overwrites
the scene files — hand edits (excalidraw.com) survive only until then.
"""

import json
import os

CW = 0.62          # char width factor vs fontSize (Virgil is wide)
LH = 1.25          # line height factor
PAD_X, PAD_Y = 20, 16
OUT = os.path.dirname(os.path.abspath(__file__))

FILL = {"blue": ("#a5d8ff", "#1971c2"), "teal": ("#c3fae8", "#0d9488"),
        "purple": ("#d0bfff", "#8b5cf6"), "yellow": ("#fff3bf", "#f59e0b"),
        "green": ("#b2f2bb", "#22c55e"), "orange": ("#ffd8a8", "#f59e0b"),
        "red": ("#ffc9c9", "#ef4444"), "pink": ("#eebefa", "#ec4899"),
        "violet": ("#e5dbff", "#8b5cf6")}


def tsize(text: str, fs: int):
    lines = text.split("\n")
    return (max(len(l) for l in lines) * fs * CW + 2 * PAD_X,
            len(lines) * fs * LH + 2 * PAD_Y)


class Scene:
    def __init__(self):
        self.els = []
        self.boxes = {}  # id -> (x, y, w, h)

    def _base(self, id_, extra):
        e = {"id": id_, "angle": 0, "strokeColor": "#1e1e1e",
             "backgroundColor": "transparent", "fillStyle": "solid",
             "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1,
             "opacity": 100, "groupIds": [], "frameId": None,
             "seed": abs(hash(id_)) % 99991, "version": 1,
             "versionNonce": abs(hash(id_ + "v")) % 99991,
             "isDeleted": False, "boundElements": None, "updated": 1,
             "link": None, "locked": False}
        e.update(extra)
        return e

    def text(self, id_, x, y, text, fs=16, color="#1e1e1e", center_w=None):
        w, h = tsize(text, fs)
        w -= 2 * PAD_X
        h -= 2 * PAD_Y
        if center_w is not None:
            x = x + (center_w - w) / 2
        self.els.append(self._base(id_, {
            "type": "text", "x": x, "y": y, "width": w, "height": h,
            "text": text, "fontSize": fs, "fontFamily": 1,
            "textAlign": "center" if center_w is not None else "left",
            "verticalAlign": "top", "containerId": None,
            "originalText": text, "autoResize": True, "lineHeight": LH,
            "strokeColor": color}))
        return w, h

    def box(self, id_, x, y, text, fs=16, color="blue", dashed=False,
            min_w=0):
        w, h = tsize(text, fs)
        w = max(w, min_w)
        bg, stroke = FILL[color]
        self.els.append(self._base(id_, {
            "type": "rectangle", "x": x, "y": y, "width": w, "height": h,
            "backgroundColor": bg, "strokeColor": stroke,
            "roundness": {"type": 3},
            "strokeStyle": "dashed" if dashed else "solid"}))
        n_lines = len(text.split("\n"))
        ty = y + (h - n_lines * fs * LH) / 2
        self.text(id_ + "_t", x, ty, text, fs, "#1e1e1e", center_w=None)
        # center the label block inside the box
        self.els[-1]["x"] = x + (w - self.els[-1]["width"]) / 2
        self.els[-1]["textAlign"] = "center"
        self.boxes[id_] = (x, y, w, h)
        return x, y, w, h

    def zone(self, id_, members, title, title_color, color, pad=28,
             dashed=False, extra_bottom=0, title_fs=16):
        xs = [self.boxes[m] for m in members]
        x0 = min(b[0] for b in xs) - pad
        y0 = min(b[1] for b in xs) - pad - title_fs * LH - 8
        x1 = max(b[0] + b[2] for b in xs) + pad
        y1 = max(b[1] + b[3] for b in xs) + pad + extra_bottom
        bg, stroke = FILL[color]
        self.els.insert(0, self._base(id_, {
            "type": "rectangle", "x": x0, "y": y0, "width": x1 - x0,
            "height": y1 - y0, "backgroundColor": bg, "strokeColor": stroke,
            "strokeWidth": 1, "opacity": 25, "roundness": {"type": 3},
            "strokeStyle": "dashed" if dashed else "solid"}))
        self.text(id_ + "_t", x0 + 16, y0 + 8, title, title_fs, title_color)
        self.boxes[id_] = (x0, y0, x1 - x0, y1 - y0)
        return x0, y0, x1 - x0, y1 - y0

    def edge(self, box_id, side, frac=0.5):
        x, y, w, h = self.boxes[box_id]
        return {"left": (x, y + h * frac), "right": (x + w, y + h * frac),
                "top": (x + w * frac, y), "bottom": (x + w * frac, y + h)}[side]

    def arrow(self, id_, pts, color="#1e1e1e", dashed=False, width=2):
        x0, y0 = pts[0]
        rel = [[px - x0, py - y0] for px, py in pts]
        xs = [p[0] for p in rel]
        ys = [p[1] for p in rel]
        self.els.append(self._base(id_, {
            "type": "arrow", "x": x0, "y": y0,
            "width": max(xs) - min(xs), "height": max(ys) - min(ys),
            "points": rel, "endArrowhead": "arrow", "startArrowhead": None,
            "strokeColor": color, "strokeWidth": width,
            "strokeStyle": "dashed" if dashed else "solid",
            "startBinding": None, "endBinding": None, "elbowed": False}))

    def hchain(self, ids_texts, x, y, gap, fs=16, colors=None):
        """Place boxes left-to-right with `gap` between; arrows in gaps."""
        prev = None
        for i, (bid, txt) in enumerate(ids_texts):
            c = colors[i] if colors else "blue"
            bx, by, bw, bh = self.box(bid, x, y, txt, fs, c)
            if prev:
                p1 = self.edge(prev, "right")
                p2 = self.edge(bid, "left")
                self.arrow(f"a_{prev}_{bid}", [p1, p2])
            x = bx + bw + gap
            prev = bid
        return x

    def dump(self, name):
        doc = {"type": "excalidraw", "version": 2, "source": "local",
               "appState": {"viewBackgroundColor": "#ffffff"}, "files": {},
               "elements": self.els}
        path = os.path.join(OUT, name)
        json.dump(doc, open(path, "w"), indent=1)
        print(path, len(self.els), "elements")


# --------------------------------------------------------------- 01: HLD ---
def hld():
    s = Scene()
    # left column
    s.box("mac", 60, 150, "Mac (dev)\nedit · 96 tests", 16, "violet")
    s.box("rob", 40, 520, "Reachy Mini Lite\n9 motors · camera · mics", 16, "blue")
    s.box("iph", 40, 660, "iPhone 17 Pro · 240 fps\nexternal truth instrument\n(propped redo owed)", 14, "yellow", dashed=True)
    # real-time row 1
    row1 = [("cap", "capture proc\nV4L2 MJPG 1080p\n60.0 FPS · row #16"),
            ("fst", "FrameStore (shm)\nseqlock · t_mono\nage p50 12 ms · row #17"),
            ("det", "detector proc\nYOLO26n-pose · person gate\nIoU tracker · wave detector\n35 ms p50 · row #25"),
            ("bus", "event bus\nzmq PUB/SUB ipc\n0.27 ms p50 · row #14")]
    s.hchain(row1, 400, 200, 64, 16, ["blue", "teal", "purple", "yellow"])
    # real-time row 2 (flow right-to-left)
    s.box("dmn", 440, 420, "reachy-mini-daemon\n50 Hz loop · systemd\nworld-frame IK", 16, "red")
    s.box("ctl", 810, 420, "ReachyController\n+ envelope clamp\ninvariants #1–#3", 16, "orange")
    s.box("rfx", 1130, 420, "reflex runner\nengine v7: gaze + lazy\nbody follow + wave-back", 16, "green")
    s.arrow("a_rfx_ctl", [s.edge("rfx", "left"), s.edge("ctl", "right")])
    s.arrow("a_ctl_dmn", [s.edge("ctl", "left"), s.edge("dmn", "right")])
    s.text("l_rest", (s.edge("ctl", "left")[0] + s.edge("dmn", "right")[0]) / 2 - 20,
           s.edge("ctl", "left")[1] - 30, "REST", 14, "#757575")
    # bus -> reflex elbow through the gap between rows
    b = s.edge("bus", "bottom", 0.5)
    r = s.edge("rfx", "top", 0.5)
    s.arrow("a_bus_rfx", [b, (b[0], 380), (r[0], 380), r])
    s.zone("rtz", ["cap", "fst", "det", "bus", "dmn", "ctl", "rfx"],
           "REAL-TIME PLANE — live, no model ever blocks it", "#15803d",
           "green")
    # instrumentation row
    s.box("ben", 400, 660, "Bench (streamed)\nlatency.csv · events.jsonl\njtop · kill-safe", 14, "yellow")
    s.box("pol", 750, 660, "StatePoller 50 Hz\nstate_fast.csv\n+3.2 ms p95 · row #28", 14, "teal")
    s.box("cor", 1000, 660, "correlate.py (offline)\nwave deltas · row #30\nxcorr tracking lag", 14, "purple")
    s.box("art", 1290, 660, "docs/results/run_NNNN\nnumbers.md rows #1–#30\nthe freeze table", 14, "green")
    s.arrow("a_cor_art", [s.edge("cor", "right"), s.edge("art", "left")])
    s.zone("inz", ["ben", "pol", "cor", "art"],
           "INSTRUMENTATION — every claim traces to a run artifact",
           "#9d174d", "pink")
    # poller -> daemon dashed elbow through the inter-zone corridor
    p = s.edge("pol", "top", 0.3)
    d = s.edge("dmn", "bottom", 0.6)
    s.arrow("a_pol_dmn", [p, (p[0], 600), (d[0], 600), d],
            color="#0d9488", dashed=True)
    s.text("l_poll", p[0] + 12, 578, "get_state", 14, "#0d9488")
    # cognitive placeholder
    s.box("cog", 400, 830,
          "COGNITIVE PLANE — Week 4+ (local VLM · PersonMemory · consent)\nNOT BUILT — never blocks the real-time plane",
          16, "violet", dashed=True, min_w=1100)
    # jetson zone wraps everything on the right
    s.zone("jz", ["rtz", "inz", "cog"],
           "JETSON ORIN NANO SUPER 8 GB — the robot's sole compute (MAXN, CUDA 13)",
           "#2563eb", "blue", pad=24, title_fs=18)
    jx = s.boxes["jz"][0]
    # mac -> jetson
    m = s.edge("mac", "right")
    s.arrow("a_mac_jz", [m, (jx, m[1])], dashed=True)
    s.text("l_ssh", m[0] + 6, m[1] - 34, "jetson.sh (ssh)", 14, "#757575")
    # robot camera -> capture (elbow up the left corridor)
    rt = s.edge("rob", "top", 0.35)
    cl = s.edge("cap", "left", 0.5)
    s.arrow("a_rob_cap", [rt, (rt[0], cl[1]), cl], color="#1971c2")
    s.text("l_uvc", rt[0] + 12, 380, "UVC camera", 14, "#1971c2")
    # daemon -> robot (elbow down the corridor between column and zone)
    dl = s.edge("dmn", "left", 0.6)
    rr = s.edge("rob", "right", 0.5)
    corridor_x = (s.boxes["rob"][0] + s.boxes["rob"][2] + jx) / 2
    s.arrow("a_dmn_rob", [dl, (corridor_x, dl[1]), (corridor_x, rr[1]), rr],
            color="#ef4444")
    s.text("l_usb", corridor_x + 10, (dl[1] + rr[1]) / 2 - 9, "USB serial", 14, "#ef4444")
    # iphone -> robot
    it = s.edge("iph", "top", 0.5)
    rb = s.edge("rob", "bottom", 0.5)
    s.arrow("a_iph_rob", [it, (rb[0], it[1] - 0.001)] if False else [it, rb],
            color="#f59e0b", dashed=True)
    # title centered over the jetson zone
    zx, _, zw, _ = s.boxes["jz"]
    s.text("ti", zx, 20, "EmbodiedLens — System HLD (Weeks 0–2 built)", 28,
           center_w=zw)
    s.text("ti2", zx, 66,
           "fully local · two-plane target · measured at every seam", 16,
           "#757575", center_w=zw)
    s.dump("01-hld-system.json")


# ------------------------------------------------------------ 02: LLD W1 ---
def lld_w1():
    s = Scene()
    s.box("call", 60, 130, "callers: teleop · reflex engine\nscripts (head_up / head_down)", 16, "blue")
    s.box("abc", 60, 300, "ReachyController (ABC)\ngoto · set_target · stop\nget_state · wake_up · goto_sleep\nset_motor_mode\n+ look_at / nod / neutral_pose", 16, "purple")
    s.arrow("a1", [s.edge("call", "bottom"), s.edge("abc", "top")])
    ax, ay, aw, ah = s.boxes["abc"]
    s.text("inv", ax + aw + 30, ay + 30,
           "the ONLY path to motion (invariant #1);\ntorque transitions are motion too (#2)",
           14, "#b91c1c")
    s.box("mock", 40, 600, "Mock\nrecords calls\n96 tests, robot-free", 16, "green")
    s.box("real", 320, 600, "RealReachyController\nstdlib urllib REST\n(no SDK import tax)", 16, "orange")
    s.arrow("a2", [s.edge("abc", "bottom", 0.25), s.edge("mock", "top", 0.6)])
    s.arrow("a3", [s.edge("abc", "bottom", 0.75), s.edge("real", "top", 0.4)])
    s.box("env", 320, 780, "envelope clamp (every command)\nhead pitch/roll ±40° · yaw ±180°\nbody ±160° · |head−body| ≤ 65°\nearned by real head-body contact", 16, "red")
    s.arrow("a4", [s.edge("real", "bottom"), s.edge("env", "top")])
    s.box("rest", 720, 560, "daemon REST (localhost:8000)\n/move/goto → uuid · p50 5.5 ms\n/move/set_target · p50 4.2 ms\n/move/stop · per-uuid, 500-tolerant\n/state/full · p50 8.7 ms\n/move/play/wake_up · goto_sleep\n/motors/set_mode/{mode}", 16, "yellow")
    s.arrow("a5", [s.edge("real", "right"), s.edge("rest", "left", 0.5)])
    s.box("dmn", 1260, 590, "reachy-mini-daemon (systemd)\n50 Hz control loop\nik(pose, body_yaw): head pose\nis WORLD-frame — body motion\nnever moves the gaze", 16, "red")
    s.arrow("a6", [s.edge("rest", "right"), s.edge("dmn", "left")])
    s.box("mot", 1260, 830, "9 motors — /dev/ttyACM0\nsleep ends LIMP (disabled)", 16, "blue")
    s.arrow("a7", [s.edge("dmn", "bottom"), s.edge("mot", "top")])
    s.text("l_ser", s.edge("dmn", "bottom")[0] + 14,
           (s.edge("dmn", "bottom")[1] + s.edge("mot", "top")[1]) / 2 - 10,
           "serial", 14, "#757575")
    s.box("pub", 720, 130, "EventPublisher\none per channel\nunlink-on-bind", 16, "teal")
    s.box("sub", 1030, 130, "EventSubscriber\ntype-prefix filters\nat-most-once", 16, "teal")
    s.arrow("a8", [s.edge("pub", "right"), s.edge("sub", "left")])
    s.text("l_zmq", (s.edge("pub", "right")[0] + s.edge("sub", "left")[0]) / 2 - 30,
           s.edge("pub", "right")[1] - 32, "zmq ipc", 14, "#757575")
    s.box("tel", 1330, 130, "TelemetryEmitter\nterminal dashboard\n1 Hz windows", 16, "pink")
    s.arrow("a9", [s.edge("sub", "right"), s.edge("tel", "left")], dashed=True)
    s.text("busn", 720, 300,
           "p50 0.27 ms publish→deliver (row #14) · channels: perception, reflex\nper-PID zmq context (fork-safe) · stale-ipc unlink-on-bind", 14, "#757575")
    s.text("note", 720, 390,
           "decision record: zmq ipc chosen by measurement (rows #13–#15, all\ntransports ≤ 0.9 ms); REST over SDK client (uuid returns immediately;\nthe SDK client blocks for the whole motion)", 14, "#757575")
    s.text("ti", 60, 20, "LLD — Week 1: Robot Foundation", 28)
    s.text("ti2", 60, 66, "controller boundary · envelope · REST · event bus · telemetry", 16, "#757575")
    s.dump("02-lld-week1-robot-foundation.json")


# ------------------------------------------------------------ 03: LLD W2 ---
def lld_w2():
    s = Scene()
    s.box("cap", 40, 180, "capture proc\ncap.read() @ 60 Hz\nstamp t_mono\nseqlock write", 16, "blue")
    s.box("fst", 320, 180, "FrameStore (shm)\nlatest() →\n(frame, seq, t_mono)\n0 torn reads", 16, "teal")
    s.arrow("a1", [s.edge("cap", "right"), s.edge("fst", "left")])
    # detector internals
    s.box("yolo", 640, 190, "YOLO26n-pose\n35 ms p50", 16, "purple")
    s.box("gate", 880, 190, "person gate\n≥2 kp ≥ 0.3\nFP#4: jacket", 16, "red")
    s.arrow("a3", [s.edge("yolo", "right"), s.edge("gate", "left", 0.35)])
    s.box("trk", 640, 340, "IoU tracker\nconfirm 3 · coast 15", 16, "purple")
    s.box("wav", 900, 340, "WaveDetector\n≥3 dir changes / 1.2 s\ncooldown 2 s", 16, "purple")
    s.box("evo", 640, 500, "events, ALL with t_frame:\nTRACK_UPDATED{tracks, nose} · ENTERED\nEXITED{t_last_seen} · WAVE_DETECTED", 14, "yellow")
    s.zone("dz", ["yolo", "gate", "trk", "wav", "evo"], "detector proc (GPU)",
           "#6d28d9", "violet")
    s.arrow("a2", [s.edge("fst", "right"), s.edge("dz", "left", 0.35)])
    # runner internals
    s.box("drn", 1330, 190, "drain-to-latest\nevery WAVE handled", 16, "green")
    s.box("arc", 1640, 190, "archival →\nTRACKS · ENTER\nEXIT · WAVE", 16, "green")
    s.box("eng", 1330, 360, "engine v7: err = 0.5 − nose_x\ndeadband .04 = lock · step cap .05\nworld gaze ±1.2 · body follow .02/evt\nwave flutter · grace 2 s → neutral", 14, "green")
    ex, ey, ew, eh = s.boxes["eng"]
    s.text("deg", ex + 20, ey + eh + 16,
           "degrades-not-dies: transient REST\nerrors counted, session survives", 14, "#b91c1c")
    s.zone("rz", ["drn", "arc", "eng"], "reflex runner (--bench)", "#15803d",
           "green", extra_bottom=76)
    # bus between zones
    s.box("bus", 1080, 480, "bus (zmq ipc)\n0.27 ms", 16, "yellow")
    s.arrow("a4", [s.edge("evo", "right"), s.edge("bus", "left")])
    s.arrow("a5", [s.edge("bus", "right"), s.edge("rz", "left", 0.75)])
    # controller/daemon below runner
    s.box("ctl", 1400, 760, "controller +\nenvelope", 16, "orange")
    s.box("dmn", 1680, 760, "daemon 50 Hz\n→ motors", 16, "red")
    ctl_top = s.edge("ctl", "top", 0.5)
    rzx, rzy, rzw, rzh = s.boxes["rz"]
    s.arrow("a6", [(ctl_top[0], rzy + rzh), ctl_top])
    s.arrow("a7", [s.edge("ctl", "right"), s.edge("dmn", "left")])
    s.text("l_rest", (s.edge("ctl", "right")[0] + s.edge("dmn", "left")[0]) / 2 - 24,
           s.edge("ctl", "right")[1] - 32, "REST", 14, "#757575")
    # instrument band
    y = 950
    s.box("pol", 60, y, "StatePoller 50 Hz\nstate_fast.csv\nyaw · pitch · body · antennas\n+3.2 ms p95 disturbance", 14, "teal")
    s.box("ben", 420, y, "Bench (streamed)\nevents.jsonl · latency.csv\njtop · SYNC_FLICK anchor", 14, "yellow")
    s.box("wd", 780, y, "wave_deltas (offline)\nbaseline median + contamination flag\np50 99.9 / p95 108 ms · row #30", 14, "purple")
    s.box("xc", 1180, y, "tracking_lag (offline)\nerr(t) × yaw_rate(t+λ) cross-corr\npeak λ 220–240 ms @ 0.70\nPROVISIONAL until truth", 14, "purple")
    s.box("clk", 1580, y, "clock discipline: ONE monotonic\nclock — t_mono at capture →\nt_frame in every event →\npoller rows (verified)", 14, "green")
    s.zone("iz", ["pol", "ben", "wd", "xc", "clk"],
           "CORRELATION INSTRUMENT (spec 2026-08-26) — both timelines in one run artifact",
           "#9d174d", "pink")
    s.text("ti", 40, 20, "LLD — Week 2: Perception → Reflex", 28)
    s.text("ti2", 40, 66, "three processes, one monotonic clock, every hop measured", 16, "#757575")
    s.dump("03-lld-week2-perception-reflex.json")


hld()
lld_w1()
lld_w2()
