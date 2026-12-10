"""Demo + acceptance test for excalidraw_kit: three column zones, elbow
arrows through a corridor, captions with row-cited numbers, a title that
states the finding, one so-what line. Run, then render with render.html."""
from excalidraw_kit import Scene, AMBER, CYAN, GRAY_DASH

s = Scene()
ZONES = [
    {"id": "zs", "title": "SENSORS", "color": "blue", "nodes": [
        ("cam", "camera 1080p60\nV4L2 MJPG", 17, "blue", 78, "capture p50 10.8 ms · row #2", False),
        ("mic", "mic array (4×)\nXVF3800 AEC", 17, "blue", 78, "DoA 180° · linear geometry", False)]},
    {"id": "zr", "title": "REAL-TIME PLANE", "color": "teal", "nodes": [
        ("det", "YOLO pose detector\nGPU, 5 Hz gate", 17, "teal", 78, "detect p50 28.6 ms · row #3", False),
        ("arb", "arbiter\nleases · ladder · latch", 17, "teal", 78, "stop p99 25.8 ms · row #31", False),
        ("vlm", "VLM (Week 4)", 17, "gray", 70, "not built — placeholder", True)]},
    {"id": "zo", "title": "ROBOT", "color": "orange", "nodes": [
        ("dmn", "daemon · 50 Hz loop", 17, "orange", 78, "set_target p50 4.2 ms · row #12", False),
        ("rob", "Reachy Mini Lite", 17, "yellow", 78, "envelope: pitch/roll ±40°", False)]},
]
s.title(1000, 40, "One choke point owns motion: every behavior speaks intents",
        "system HLD · numbers from the freeze table (row # in each caption)")
geom = s.columns(ZONES, zy=140)
s.connect("a1", "cam", "det")
s.connect("a2", "det", "arb")
s.connect("a3", "arb", "dmn")
s.connect("a4", "dmn", "rob")
# control accent: dashed amber from the future VLM into the arbiter
s.elbow("a5", "vlm", "arb", via_x=geom["arb"][0] - 30, color=AMBER, dash=True)
# observe accent: dashed cyan read-back from daemon to detector zone edge
s.so_what(1000, geom["zr"][1] + geom["zr"][3] + 30, "reflex chain publish→antenna p95 129.1 ms (row #33) · budget ≤150 ms held")
s.check()
s.save("demo.excalidraw")
