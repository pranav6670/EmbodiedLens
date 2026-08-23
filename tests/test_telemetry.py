"""Telemetry emitter tests (pure, Mac-side — fake publisher)."""

import time
import unittest

from embodiedlens.telemetry import TelemetryEmitter, new_trace


class FakePublisher:
    def __init__(self):
        self.events = []

    def publish(self, event):
        self.events.append(event)


class TestTelemetryEmitter(unittest.TestCase):
    def setUp(self):
        self.pub = FakePublisher()
        self.tel = TelemetryEmitter(self.pub, "perception")

    def test_emit_fields(self):
        self.tel.emit("detect", ms=28.5, queue_ms=1.2, trace_id="abc",
                      frames=10)
        (e,) = self.pub.events
        self.assertEqual(e.type, "TELEMETRY")
        self.assertEqual(e.source, "perception")
        p = e.payload
        self.assertEqual((p["operation"], p["ms"], p["queue_ms"],
                          p["status"], p["trace_id"], p["frames"]),
                         ("detect", 28.5, 1.2, "ok", "abc", 10))

    def test_op_times_the_block(self):
        with self.tel.op("sleepy"):
            time.sleep(0.01)
        (e,) = self.pub.events
        self.assertGreaterEqual(e.payload["ms"], 10.0)
        self.assertEqual(e.payload["status"], "ok")

    def test_op_error_path_emits_and_reraises(self):
        with self.assertRaises(ValueError):
            with self.tel.op("boom", trace_id="t1"):
                raise ValueError("nope")
        (e,) = self.pub.events
        self.assertEqual(e.payload["status"], "error")
        self.assertEqual(e.payload["trace_id"], "t1")

    def test_new_trace_shape(self):
        a, b = new_trace(), new_trace()
        self.assertEqual(len(a), 16)
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()
