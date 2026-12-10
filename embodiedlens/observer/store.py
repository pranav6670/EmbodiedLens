"""A1 — ingest gate, sequence numbers, ring buffer, rotating JSONL
(spec 2026-08-28 decisions 4, 5, 6).

The gate is the disturbance lever (freeze row): safety/arbitration/wave
events pass 100 %; high-rate pose/track streams are downsampled to 5 Hz.
JSONL lines share the shape of docs/results events.jsonl so correlate.py
and the future replay harness read them natively. Timeline truth is
t_mono (decision 6): taken from the payload when the producer stamped
it, else derived from t_unix through this process's own (wall − mono)
offset captured at construction.
"""

import collections
import json
import os
import time

RING_SIZE = 10_000
DOWNSAMPLE_HZ = 5.0
DOWNSAMPLE_TYPES = frozenset({"PERSON_TRACK_UPDATED", "ORIENT", "STATE"})
MAX_BYTES = 2 * 1024 ** 3          # 2 GB across all files (spec decision 5)
MAX_AGE_S = 14 * 24 * 3600         # 14 days
_ROTATE_CHECK_EVERY = 512          # writes between cap checks


class EventStore:
    def __init__(self, jsonl_dir: str, ring_size: int = RING_SIZE,
                 now=time.monotonic, wall=time.time,
                 max_bytes: int = MAX_BYTES, max_age_s: float = MAX_AGE_S):
        self._now = now
        self._wall = wall
        self._offset = wall() - now()      # unix → mono conversion
        self._dir = jsonl_dir
        self._max_bytes = max_bytes
        self._max_age_s = max_age_s
        self._ring = collections.deque(maxlen=ring_size)
        self._seq = 0
        self._last_kept: dict[str, float] = {}   # per-type downsample state
        self._writes = 0
        os.makedirs(jsonl_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(wall()))
        self.active_path = os.path.join(jsonl_dir, f"events-{stamp}.jsonl")
        self._enforce_caps()
        self._f = open(self.active_path, "a")

    # -- ingest ---------------------------------------------------------------

    def ingest(self, channel: str, event) -> dict | None:
        """Gate → stamp → ring + JSONL. Returns the frame, or None if the
        sampling gate dropped it."""
        now = self._now()
        if event.type in DOWNSAMPLE_TYPES:
            last = self._last_kept.get(event.type, -1e18)
            if now - last < 1.0 / DOWNSAMPLE_HZ:
                return None
            self._last_kept[event.type] = now
        payload = event.payload or {}
        t_mono = payload.get("t_mono")
        if not isinstance(t_mono, (int, float)):
            t_mono = event.t_unix - self._offset
        frame = {"seq": self._seq, "t_mono": t_mono, "t_unix": event.t_unix,
                 "channel": channel, "type": event.type,
                 "source": event.source, "payload": payload}
        self._seq += 1
        self._ring.append(frame)
        self._f.write(json.dumps(frame, separators=(",", ":")) + "\n")
        self._writes += 1
        if self._writes % _ROTATE_CHECK_EVERY == 0:
            self._f.flush()
            self._enforce_caps()
        return frame

    def ring(self) -> list[dict]:
        return list(self._ring)

    def close(self) -> None:
        self._f.flush()
        self._f.close()

    # -- retention (adversarial 6: oldest first, never the active file) -------

    def _enforce_caps(self) -> None:
        files = sorted(
            f for f in os.listdir(self._dir)
            if f.startswith("events-") and f.endswith(".jsonl")
            and os.path.join(self._dir, f) != self.active_path)
        # age cap
        cutoff = self._wall() - self._max_age_s
        for f in list(files):
            p = os.path.join(self._dir, f)
            if os.path.getmtime(p) < cutoff:
                os.remove(p)
                files.remove(f)
        # size cap (includes the active file's current size, evicts oldest
        # inactive until under)
        def total() -> int:
            n = sum(os.path.getsize(os.path.join(self._dir, f))
                    for f in files)
            if os.path.exists(self.active_path):
                n += os.path.getsize(self.active_path)
            return n
        while files and total() > self._max_bytes:
            os.remove(os.path.join(self._dir, files.pop(0)))
