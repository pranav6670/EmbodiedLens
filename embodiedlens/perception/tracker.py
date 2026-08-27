"""IoU tracker with stable IDs and a confirm/coast lifecycle (plan Day 9).

Deliberately Kalman-free v1 (coasting holds the last box): greedy IoU
association is enough until a measured ID-stability number says otherwise —
the eval that would justify a motion model doesn't exist yet (R13).

Constants carry their evidence notes; all are borrowed priors until the
tracking eval protocol produces measured replacements:
- IOU_THRESHOLD 0.3 — standard SORT-family prior; invalidated by measured
  ID-swap/fragmentation rates once the protocol exists.
- CONFIRM_HITS 3 — at ~15-30 Hz detection, 3 consecutive hits ≈ 100-200 ms
  debounce against one-frame false positives.
- MAX_MISSES 15 — ≈ 0.5-1 s coast at 15-30 Hz before a confirmed track is
  declared gone (occlusion tolerance vs exit latency trade).
"""

from dataclasses import dataclass, field

IOU_THRESHOLD = 0.3
CONFIRM_HITS = 3
MAX_MISSES = 15

Box = tuple[float, float, float, float]  # x1, y1, x2, y2 (normalized)


def iou(a: Box, b: Box) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter == 0.0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


@dataclass
class Track:
    id: int
    bbox: Box
    conf: float
    hits: int = 1
    misses: int = 0
    confirmed: bool = False


@dataclass
class TrackerUpdate:
    tracks: list[Track] = field(default_factory=list)  # confirmed only
    entered: list[int] = field(default_factory=list)   # newly confirmed ids
    exited: list[int] = field(default_factory=list)    # confirmed ids gone
    matches: dict[int, int] = field(default_factory=dict)  # det index -> track id
    # matches covers ALL matched tracks (incl. tentative) so per-detection
    # attributes (keypoints) can follow a track from its first frame


class IouTracker:
    def __init__(self, iou_threshold: float = IOU_THRESHOLD,
                 confirm_hits: int = CONFIRM_HITS,
                 max_misses: int = MAX_MISSES):
        self.iou_threshold = iou_threshold
        self.confirm_hits = confirm_hits
        self.max_misses = max_misses
        self._tracks: list[Track] = []
        self._next_id = 1  # never reused

    def update(self, detections: list[tuple[Box, float]]) -> TrackerUpdate:
        out = TrackerUpdate()
        # greedy unique assignment by descending IoU
        pairs = sorted(
            ((iou(t.bbox, d[0]), ti, di)
             for ti, t in enumerate(self._tracks)
             for di, d in enumerate(detections)),
            reverse=True)
        used_t: set[int] = set()
        used_d: set[int] = set()
        for score, ti, di in pairs:
            if score < self.iou_threshold or ti in used_t or di in used_d:
                continue
            used_t.add(ti)
            used_d.add(di)
            t = self._tracks[ti]
            out.matches[di] = t.id
            t.bbox, t.conf = detections[di]
            t.hits += 1
            t.misses = 0
            if not t.confirmed and t.hits >= self.confirm_hits:
                t.confirmed = True
                out.entered.append(t.id)

        survivors: list[Track] = []
        for ti, t in enumerate(self._tracks):
            if ti in used_t:
                survivors.append(t)
                continue
            t.misses += 1
            if t.misses > self.max_misses:
                if t.confirmed:
                    out.exited.append(t.id)
            else:
                survivors.append(t)  # coast on last bbox
        self._tracks = survivors

        for di, (bbox, conf) in enumerate(detections):
            if di not in used_d:
                self._tracks.append(Track(self._next_id, bbox, conf))
                out.matches[di] = self._next_id
                self._next_id += 1

        out.tracks = [t for t in self._tracks if t.confirmed]
        return out
