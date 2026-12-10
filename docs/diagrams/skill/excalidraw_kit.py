"""excalidraw_kit — generate REAL Excalidraw scenes from Python, laid out by
rules instead of hand-placed coordinates. Distilled from two projects'
diagram engines (ondevice `xkit.py`, embodiedlens `generate.py`) — see
SKILL.md next to this file for the house style the numbers encode.

    from excalidraw_kit import Scene, PASTEL, STROKE
    s = Scene()
    s.title(1200, 40, "Title states the finding", "one-line context")
    geom = s.columns(ZONES, zy=140)          # column zones with boxes
    s.elbow("a", geom["box1"], geom["box2"], via_x=980)
    s.so_what(1200, 760, "the one-line takeaway (numbers from the freeze)")
    s.check()                                 # raises on overlaps
    s.save("01-my-diagram.excalidraw")

Render: open render.html?scene=<file> (real Excalidraw lib → genuine
Virgil) and full-page screenshot; or import the file at excalidraw.com.
"""
import json

CW = 0.62   # Virgil per-char width vs fontSize (0.72 leaves dead width; 0.55 clips)
LH = 1.25   # line height factor
INK, MUTED, FAINT = "#1e1e1e", "#6b7280", "#adb5bd"

# solid box fills (opacity 100) — pick by ROLE, keep the mapping constant
# across a project's whole diagram set
PASTEL = {"blue": "#a5d8ff", "teal": "#c3fae8", "purple": "#d0bfff",
          "yellow": "#fff3bf", "orange": "#ffd8a8", "green": "#d3f9d8",
          "gray": "#e9ecef", "pink": "#eebefa"}
# zone title / caption inks matching each pastel
STROKE = {"blue": "#1971c2", "teal": "#0d9488", "purple": "#8b5cf6",
          "yellow": "#eab308", "orange": "#f59e0b", "green": "#22c55e",
          "gray": "#868e96", "pink": "#ec4899"}
# semantic accents — never decorative
AMBER, CYAN, GREEN_OK, CORAL, GRAY_DASH = ("#f59e0b", "#06b6d4", "#15803d",
                                          "#ef4444", "#868e96")


def _fs(fs):
    """Readability floor: lift body/annotation sizes ~22% (cap 21) so
    diagrams stay legible at column width; display sizes (>=24) unchanged."""
    return fs if fs >= 24 else min(round(fs * 1.22), 21)


def tdim(text, fs):
    fs = _fs(fs)
    lines = text.split("\n")
    return max(len(l) for l in lines) * fs * CW, len(lines) * fs * LH


class Scene:
    def __init__(self, seed=1000):
        self.out = []
        self._seed = seed
        self.geom = {}

    # ---- primitives --------------------------------------------------------
    def _base(self, el):
        self._seed += 7
        d = {"angle": 0, "strokeColor": INK, "backgroundColor": "transparent",
             "fillStyle": "solid", "strokeWidth": 2, "strokeStyle": "solid",
             "roughness": 1, "opacity": 100, "groupIds": [], "frameId": None,
             "roundness": None, "boundElements": None, "link": None,
             "locked": False}
        d.update(el)
        d.update({"seed": self._seed, "version": 1, "versionNonce": self._seed * 3,
                  "isDeleted": False, "updated": 1})
        self.out.append(d)
        return d

    def rect(self, id_, x, y, w, h, bg, stroke=INK, sw=2, dash=False, op=100,
             bound=None):
        self.geom[id_] = (x, y, w, h)
        return self._base({"type": "rectangle", "id": id_, "x": x, "y": y,
                           "width": w, "height": h, "backgroundColor": bg,
                           "strokeColor": stroke, "strokeWidth": sw,
                           "strokeStyle": "dashed" if dash else "solid",
                           "opacity": op, "roundness": {"type": 3},
                           "boundElements": bound})

    def text(self, id_, x, y, s, fs, color=INK, align="left", container=None,
             valign="top"):
        w, h = tdim(s, fs)
        self.geom[id_] = (x, y, w, h)
        return self._base({"type": "text", "id": id_, "x": x, "y": y, "width": w,
                           "height": h, "text": s, "fontSize": _fs(fs),
                           "fontFamily": 1, "textAlign": align,
                           "verticalAlign": valign, "strokeColor": color,
                           "containerId": container, "originalText": s,
                           "lineHeight": LH, "baseline": _fs(fs)})

    def ctext(self, id_, cx, y, s, fs, color=INK):
        w, _ = tdim(s, fs)
        return self.text(id_, cx - w / 2, y, s, fs, color, "center")

    def node(self, id_, x, y, w, h, bg, label, lfs=17, dash=False, stroke=INK):
        """Box with a properly BOUND centered label (the only way labels
        survive an excalidraw.com import). Dashed = future/inactive."""
        lid = id_ + "L"
        self.rect(id_, x, y, w, h, bg, stroke, 2, dash, 100,
                  bound=[{"id": lid, "type": "text"}])
        lw, lh = tdim(label, lfs)
        self.text(lid, x + (w - lw) / 2, y + (h - lh) / 2, label, lfs, INK,
                  "center", id_, "middle")
        del self.geom[lid]  # label lives inside its box; not a collision body

    def auto_node(self, id_, x, y, bg, label, lfs=17, min_w=200, min_h=70,
                  pad_x=20, pad_y=16, **kw):
        """Box sized FROM its text (text can never leak) — preferred."""
        lw, lh = tdim(label, lfs)
        w, h = max(min_w, lw + 2 * pad_x), max(min_h, lh + 2 * pad_y)
        self.node(id_, x, y, w, h, bg, label, lfs, **kw)
        return self.geom[id_]

    def caption(self, id_, under, s, fs=14, color=MUTED, gap=10):
        """Centered annotation under a box (numbers, conditions, row #)."""
        x, y, w, h = self.geom[under]
        return self.ctext(id_, x + w / 2, y + h + gap, s, fs, color)

    def arrow(self, id_, x, y, pts, color=INK, dash=False, sw=2):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        self.geom[id_] = (x + min(xs), y + min(ys), max(xs) - min(xs) or 1,
                          max(ys) - min(ys) or 1)
        return self._base({"type": "arrow", "id": id_, "x": x, "y": y,
                           "width": max(xs) - min(xs), "height": max(ys) - min(ys),
                           "points": pts, "strokeColor": color, "strokeWidth": sw,
                           "strokeStyle": "dashed" if dash else "solid",
                           "startBinding": None, "endBinding": None,
                           "lastCommittedPoint": None, "startArrowhead": None,
                           "endArrowhead": "arrow"})

    def connect(self, id_, a, b, color=INK, dash=False):
        """Straight arrow between the nearest edges of two boxes (use only
        when nothing sits between them; otherwise elbow())."""
        ax, ay, aw, ah = self.geom[a]; bx, by, bw, bh = self.geom[b]
        if bx >= ax + aw:      # b is to the right
            x0, y0, x1, y1 = ax + aw, ay + ah / 2, bx, by + bh / 2
        elif bx + bw <= ax:    # b is to the left
            x0, y0, x1, y1 = ax, ay + ah / 2, bx + bw, by + bh / 2
        elif by >= ay + ah:    # b is below
            x0, y0, x1, y1 = ax + aw / 2, ay + ah, bx + bw / 2, by
        else:                  # b is above
            x0, y0, x1, y1 = ax + aw / 2, ay, bx + bw / 2, by + bh
        return self.arrow(id_, x0, y0, [[0, 0], [x1 - x0, y1 - y0]], color, dash)

    def elbow(self, id_, a, b, via_x=None, via_y=None, color=INK, dash=False):
        """Long-haul arrow routed through a reserved CORRIDOR (a vertical
        x or horizontal y with no text) — never diagonal across content."""
        ax, ay, aw, ah = self.geom[a]; bx, by, bw, bh = self.geom[b]
        if via_x is not None:      # exit a sideways, travel down/up x=via_x, enter b sideways
            x0 = ax + aw if via_x > ax else ax
            y0 = ay + ah / 2
            x1 = bx if via_x < bx else bx + bw
            y1 = by + bh / 2
            pts = [[0, 0], [via_x - x0, 0], [via_x - x0, y1 - y0], [x1 - x0, y1 - y0]]
        else:                      # exit a vertically, travel along y=via_y
            x0 = ax + aw / 2
            y0 = ay + ah if via_y > ay else ay
            x1 = bx + bw / 2
            y1 = by if via_y < by else by + bh
            pts = [[0, 0], [0, via_y - y0], [x1 - x0, via_y - y0], [x1 - x0, y1 - y0]]
        return self.arrow(id_, x0, y0, pts, color, dash)

    def zone(self, id_, members, title, color, pad=40, head=58, op=30):
        """Zone = computed bounding box of its members (never a guessed
        rectangle). Pastel fill at 30% opacity, 1 px stroke, colored title."""
        xs = [self.geom[m][0] for m in members]
        ys = [self.geom[m][1] for m in members]
        x2 = [self.geom[m][0] + self.geom[m][2] for m in members]
        y2 = [self.geom[m][1] + self.geom[m][3] for m in members]
        x, y = min(xs) - pad, min(ys) - head
        w, h = max(x2) - x + pad, max(y2) - y + pad
        self.rect(id_, x, y, w, h, PASTEL[color], STROKE[color], 1, False, op)
        self.text(id_ + "T", x + 20, y + 15, title, 16, STROKE[color])
        del self.geom[id_ + "T"]
        return self.geom[id_]

    def title(self, cx, y, headline, context=None):
        self.ctext("title", cx, y, headline, 30, MUTED)
        if context:
            self.ctext("subtitle", cx, y + 46, context, 16, MUTED)

    def so_what(self, cx, y, s, color=GREEN_OK, fs=16):
        return self.ctext("sowhat", cx, y, s, fs, color)

    # ---- column layout (ondevice xkit engine) -------------------------------
    def columns(self, zones, zy, x0=60, pad=40, zgap=130, head=58, ann_gap=10,
                row_gap=44, ann_fs=14, min_w=200):
        """zones: [{id,title,color,nodes:[(id,label,lfs,box_color,h,ann,dash)]}]
        Every zone becomes a column; boxes stacked, captions centered under
        them and kept inside the zone; leftover height spread evenly."""
        for z in zones:
            lw = max(tdim(n[1], n[2])[0] for n in z["nodes"])
            aw = max((tdim(n[5], ann_fs)[0] for n in z["nodes"] if n[5]), default=0)
            z["bw"] = max(float(min_w), lw + 40)
            z["zw"] = max(z["bw"], aw) + 2 * pad
            ch = head
            for n in z["nodes"]:
                ah = tdim(n[5], ann_fs)[1] if n[5] else 0
                ch += n[4] + (ann_gap + ah if n[5] else 0) + row_gap
            z["ch"] = ch - row_gap
        maxch = max(z["ch"] for z in zones)
        zh = maxch + pad
        x = x0
        for z in zones:
            z["x"] = x
            x += z["zw"] + zgap
        for z in zones:
            zx, zw, bw = z["x"], z["zw"], z["bw"]
            c = z["color"]
            self.rect(z["id"], zx, zy, zw, zh, PASTEL[c], STROKE[c], 1, False, 30)
            self.text(z["id"] + "T", zx + 20, zy + 15, z["title"], 16, STROKE[c])
            del self.geom[z["id"] + "T"]
            extra = (maxch - z["ch"]) / (len(z["nodes"]) + 1)
            bx, cx, y = zx + (zw - bw) / 2, zx + zw / 2, zy + head + extra
            for (nid, lbl, lfs, nc, nh, ann, dash) in z["nodes"]:
                self.node(nid, bx, y, bw, nh, PASTEL[nc], lbl, lfs, dash,
                          AMBER if dash else INK)
                ah = 0
                if ann:
                    self.ctext(nid + "A", cx, y + nh + ann_gap, ann, ann_fs, STROKE[c])
                    ah = ann_gap + tdim(ann, ann_fs)[1]
                y += nh + ah + row_gap + extra
        return self.geom

    # ---- verification + save ------------------------------------------------
    def check(self, ignore_zones=True):
        """Raise if any two TEXT/BOX bodies overlap (zones exempt: they are
        containers). Run before render — collisions are the #1 rejection."""
        items = [(k, v) for k, v in self.geom.items()
                 if not (ignore_zones and any(
                     e["id"] == k and e["type"] == "rectangle" and e["opacity"] < 100
                     for e in self.out))
                 and not any(e["id"] == k and e["type"] == "arrow" for e in self.out)]
        bad = []
        for i, (ka, (ax, ay, aw, ah)) in enumerate(items):
            for kb, (bx, by, bw, bh) in items[i + 1:]:
                if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                    # box vs its own caption touching is fine; real overlap isn't
                    if min(ax + aw, bx + bw) - max(ax, bx) > 2 and \
                       min(ay + ah, by + bh) - max(ay, by) > 2:
                        bad.append((ka, kb))
        if bad:
            raise ValueError(f"overlapping elements: {bad}")
        return True

    def save(self, fname, background="#ffffff"):
        doc = {"type": "excalidraw", "version": 2, "source": "excalidraw_kit",
               "elements": self.out,
               "appState": {"viewBackgroundColor": background or "transparent",
                            "gridSize": None},
               "files": {}}
        with open(fname, "w") as f:
            json.dump(doc, f, separators=(",", ":"), ensure_ascii=False)
        print(f"{fname}: {len(self.out)} elements")
        return fname
