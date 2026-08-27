"""Keypoint-gated personhood: furniture can't produce a skeleton.

Evidence (Day 10): a dark furniture blob passed YOLO11n-pose as "person" at
box conf 0.39–0.52 with EVERY keypoint below 0.19 across 867 frames — and
the visibility indicator built on raw person boxes lied to the subject. A
real person always shows several confident joints. Constants are
invalidated if P2 ever shows real people failing this gate.

Numpy-free on purpose: pure logic stays Mac-testable (R12).
"""

KP_CONF_MIN = 0.3       # per-joint confidence floor (shared with gesture use)
MIN_CONFIDENT_KPS = 2   # joints >= floor required to count as a person


def plausible_person(kp_confs: list[float],
                     min_conf: float = KP_CONF_MIN,
                     min_count: int = MIN_CONFIDENT_KPS) -> bool:
    return sum(1 for c in kp_confs if c >= min_conf) >= min_count
