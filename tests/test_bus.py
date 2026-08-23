"""Bus v1 tests. Integration-flavored by nature (real zmq sockets over ipc,
same process) — they run wherever pyzmq exists (always on the Jetson; on the
Mac only if installed). The cross-process + restart acceptance lives in
scripts/day6/restart_test.py on the robot."""

import time
import unittest

try:
    import zmq  # noqa: F401
    HAVE_ZMQ = True
except ImportError:
    HAVE_ZMQ = False


@unittest.skipUnless(HAVE_ZMQ, "pyzmq not installed")
class TestBusV1(unittest.TestCase):
    def _pair(self, channel, types=None):
        from embodiedlens.events.bus import EventPublisher, EventSubscriber
        pub = EventPublisher(channel)
        sub = EventSubscriber([channel], types=types)
        time.sleep(0.2)  # slow-joiner settle
        return pub, sub

    def test_publish_subscribe_roundtrip(self):
        from embodiedlens.events import Event
        pub, sub = self._pair("t_roundtrip")
        pub.publish(Event(type="WAVE_DETECTED", source="test",
                          payload={"track": 1}))
        e = sub.recv(timeout_ms=2000)
        self.assertIsNotNone(e)
        self.assertEqual(e.type, "WAVE_DETECTED")
        self.assertEqual(e.payload["track"], 1)
        pub.close(); sub.close()

    def test_type_filtering(self):
        from embodiedlens.events import Event
        pub, sub = self._pair("t_filter", types=["WAVE_DETECTED"])
        pub.publish(Event(type="PERSON_ENTERED", source="test"))
        pub.publish(Event(type="WAVE_DETECTED", source="test"))
        e = sub.recv(timeout_ms=2000)
        self.assertEqual(e.type, "WAVE_DETECTED")
        self.assertIsNone(sub.recv(timeout_ms=200))
        pub.close(); sub.close()

    def test_recv_timeout_returns_none(self):
        pub, sub = self._pair("t_timeout")
        self.assertIsNone(sub.recv(timeout_ms=100))
        pub.close(); sub.close()

    def test_fanout_two_subscribers(self):
        from embodiedlens.events import Event
        from embodiedlens.events.bus import EventSubscriber
        pub, sub1 = self._pair("t_fanout")
        sub2 = EventSubscriber(["t_fanout"])
        time.sleep(0.2)
        pub.publish(Event(type="THERMAL_WARNING", source="test"))
        self.assertEqual(sub1.recv(timeout_ms=2000).type, "THERMAL_WARNING")
        self.assertEqual(sub2.recv(timeout_ms=2000).type, "THERMAL_WARNING")
        pub.close(); sub1.close(); sub2.close()


if __name__ == "__main__":
    unittest.main()
