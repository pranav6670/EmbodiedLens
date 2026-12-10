"""A4 — SSE fan-out hub, framework-free (spec adversarial items 1–2).

The collector NEVER blocks on a browser: each client owns a bounded
deque; overflow drops the OLDEST frames and counts them (the dashboard
shows the counter — silent truncation reads as completeness). Catch-up
is a ring snapshot at attach; the seq filter makes snapshot-vs-live
races idempotent (a frame seen in the snapshot is skipped when it
arrives again live).
"""

import collections
import threading

CLIENT_QUEUE = 2000


class SseClient:
    def __init__(self, catchup: list[dict]):
        self._q = collections.deque(maxlen=CLIENT_QUEUE)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self.dropped = 0
        self._last_seq = -1
        for f in catchup:
            self._push(f)

    def _push(self, frame: dict) -> None:
        seq = frame.get("seq", -1)
        with self._lock:
            if seq <= self._last_seq:
                return                     # snapshot/live race dupe
            if len(self._q) == self._q.maxlen:
                self._q.popleft()
                self.dropped += 1          # visible, never silent
            self._q.append(frame)
            self._last_seq = max(self._last_seq, seq)
        self._wake.set()

    def drain(self) -> list[dict]:
        with self._lock:
            out = list(self._q)
            self._q.clear()
        self._wake.clear()
        return out

    def wait(self, timeout: float) -> bool:
        return self._wake.wait(timeout)


class SseHub:
    def __init__(self):
        self._clients: list[SseClient] = []
        self._lock = threading.Lock()

    def attach(self, ring_snapshot: list[dict]) -> SseClient:
        c = SseClient(ring_snapshot)
        with self._lock:
            self._clients.append(c)
        return c

    def detach(self, client: SseClient) -> None:
        with self._lock:
            if client in self._clients:
                self._clients.remove(client)

    def broadcast(self, frame: dict) -> None:
        with self._lock:
            clients = list(self._clients)
        for c in clients:
            c._push(frame)
