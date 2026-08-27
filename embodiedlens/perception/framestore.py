"""Latest-frame shared-memory store — the real-time plane's frame hand-off.

Frames never ride the event bus (1080p BGR ≈ 6.2 MB vs ~300 B events). The
capture process writes each frame into one of two shared-memory slots
guarded by a seqlock; consumers read the newest consistent slot.
Latest-wins by design: the real-time plane wants the freshest frame, never
a backlog (dropped-for-freshness is correct behavior, counted upstream).

Seqlock per slot: seq is bumped to ODD before the payload write and to EVEN
after; a reader copies the payload and validates seq was even and unchanged
around the copy. Two slots alternate so the writer never overwrites the
slot a reader is likely mid-copy on.
"""

import struct
from multiprocessing import shared_memory

_META = struct.Struct("<IIId")  # len, w, h, t_mono
_SEQ = struct.Struct("<Q")
_SLOT_HDR = _SEQ.size + _META.size  # 8 + 20 = 28


class FrameStore:
    """Writer side. Creates (or replaces) the shared-memory segment."""

    def __init__(self, max_bytes: int, name: str = "el_frames"):
        self.slot_bytes = _SLOT_HDR + max_bytes
        try:  # replace a stale segment from an unclean death (cf. bus ipc)
            old = shared_memory.SharedMemory(name=name)
            old.close()
            old.unlink()
        except FileNotFoundError:
            pass
        self.shm = shared_memory.SharedMemory(name=name, create=True,
                                              size=2 * self.slot_bytes)
        self.shm.buf[:] = b"\x00" * len(self.shm.buf)
        self._seq = 0

    def write(self, data, w: int, h: int, t_mono: float) -> None:
        self._seq += 2  # stays even when idle
        base = ((self._seq // 2) % 2) * self.slot_bytes
        buf = self.shm.buf
        _SEQ.pack_into(buf, base, self._seq - 1)  # odd: write in progress
        _META.pack_into(buf, base + _SEQ.size, len(data), w, h, t_mono)
        buf[base + _SLOT_HDR:base + _SLOT_HDR + len(data)] = data
        _SEQ.pack_into(buf, base, self._seq)      # even: complete

    def close(self, unlink: bool = True) -> None:
        self.shm.close()
        if unlink:
            self.shm.unlink()


class FrameView:
    """Reader side. Attaches to an existing segment."""

    def __init__(self, max_bytes: int, name: str = "el_frames"):
        self.slot_bytes = _SLOT_HDR + max_bytes
        self.shm = shared_memory.SharedMemory(name=name)
        # CPython wart (bpo-38119): attaching registers the segment with
        # THIS process's resource tracker as if it owned it, producing a
        # bogus "leaked shared_memory" warning at exit. The writer owns the
        # lifecycle; unregister the reader's claim.
        try:
            from multiprocessing import resource_tracker
            resource_tracker.unregister(self.shm._name, "shared_memory")
        except Exception:  # noqa: BLE001 — cosmetic; never break a consumer
            pass

    def latest(self):
        """Newest consistent frame as (bytes, w, h, seq, t_mono), or None."""
        best = None
        buf = self.shm.buf
        for slot in (0, 1):
            base = slot * self.slot_bytes
            (seq_before,) = _SEQ.unpack_from(buf, base)
            if seq_before == 0 or seq_before % 2:  # empty or mid-write
                continue
            n, w, h, t_mono = _META.unpack_from(buf, base + _SEQ.size)
            data = bytes(buf[base + _SLOT_HDR:base + _SLOT_HDR + n])
            (seq_after,) = _SEQ.unpack_from(buf, base)
            if seq_after != seq_before:  # torn read — writer lapped us
                continue
            if best is None or seq_before > best[3]:
                best = (data, w, h, seq_before, t_mono)
        return best

    def close(self) -> None:
        self.shm.close()
