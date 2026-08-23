"""Event schema tests (pure, Mac-side)."""

import unittest

from embodiedlens.events import EVENT_TYPES, Event


class TestEventSchema(unittest.TestCase):
    def test_roundtrip(self):
        e = Event(type="WAVE_DETECTED", source="gesture", confidence=0.92,
                  priority=50, payload={"track": 3, "bbox": [0.1, 0.2, 0.3, 0.4]})
        d = Event.from_json(e.to_json())
        self.assertEqual(d, e)

    def test_unknown_fields_tolerated(self):
        # Forward compatibility: an old process must survive events from a
        # newer one that added fields.
        import json
        e = Event(type="PERSON_ENTERED", source="tracker")
        blob = json.loads(e.to_json())
        blob["future_field"] = 123
        d = Event.from_json(json.dumps(blob).encode())
        self.assertEqual(d.id, e.id)
        self.assertEqual(d.type, "PERSON_ENTERED")

    def test_defaults(self):
        e = Event(type="THERMAL_WARNING", source="scheduler")
        self.assertEqual(e.v, 1)
        self.assertEqual(e.priority, 0)
        self.assertIsNone(e.confidence)
        self.assertEqual(len(e.id), 32)

    def test_blueprint_vocabulary_present(self):
        for t in ("WAVE_DETECTED", "VLM_COMPLETED", "ACTION_REJECTED",
                  "REMOTE_SESSION_ENDED"):
            self.assertIn(t, EVENT_TYPES)

    def test_wire_size_is_sane(self):
        e = Event(type="PERSON_TRACK_UPDATED", source="tracker",
                  confidence=0.87, priority=40,
                  payload={"track": 7, "bbox": [0.11, 0.22, 0.33, 0.44],
                           "vel": [0.01, -0.02]})
        self.assertLess(len(e.to_json()), 400)


if __name__ == "__main__":
    unittest.main()
