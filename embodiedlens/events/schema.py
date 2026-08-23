"""Typed Event (blueprint §6), versioned, JSON on the wire.

JSON was chosen for v1 deliberately: debuggable, stdlib-only, and the
transport bench measures serialization inside the publish→deliver path — if
a frozen row ever shows encoding dominating the budget, swapping the codec
is a contained change (`v` exists for exactly that).

from_json tolerates unknown fields (forward compatibility: an old process
must survive events from a newer one).
"""

import json
import time
import uuid
from dataclasses import asdict, dataclass, field

# Blueprint §6's event vocabulary. Not enforced at construction (payload
# experiments must be cheap) — validation policy belongs to consumers.
EVENT_TYPES = frozenset({
    "PERSON_ENTERED", "PERSON_EXITED", "PERSON_TRACK_UPDATED",
    "UNKNOWN_PERSON_DETECTED", "KNOWN_PERSON_DETECTED",
    "WAVE_DETECTED", "THUMBS_UP_DETECTED",
    "SPEECH_STARTED", "SPEECH_ENDED", "WAKE_WORD", "USER_QUERY",
    "OBJECT_APPEARED", "OBJECT_DISAPPEARED", "OBJECT_MOVED",
    "VLM_REQUESTED", "VLM_COMPLETED",
    "MEMORY_RETRIEVED", "MEMORY_CREATED",
    "SOCIAL_STATE_CHANGED",
    "ACTION_REQUESTED", "ACTION_STARTED", "ACTION_COMPLETED", "ACTION_REJECTED",
    "THERMAL_WARNING",
    "REMOTE_SESSION_STARTED", "REMOTE_SESSION_ENDED",
})

_FIELDS = ("v", "id", "t_unix", "type", "source", "confidence", "priority",
           "payload")


@dataclass
class Event:
    type: str
    source: str
    payload: dict = field(default_factory=dict)
    confidence: float | None = None
    priority: int = 0
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    t_unix: float = field(default_factory=time.time)
    v: int = 1

    def to_json(self) -> bytes:
        return json.dumps(asdict(self), separators=(",", ":")).encode()

    @classmethod
    def from_json(cls, data: bytes) -> "Event":
        raw = json.loads(data)
        return cls(**{k: raw[k] for k in _FIELDS if k in raw})
