"""Gaze solver — the vendor's own look-at geometry (Day-11, iteration 4).

Iterations 1–3 hand-rolled proportional gaze control and were judged
unnatural live: per-event set_target steps (staircase motion), then a
measured limit cycle (run_0030), then transfer wobble between a fast head
and a slow body. Pollen ships the correct primitive — pixel → undistorted
ray (calibrated K/D) → world ray → head pose — executed as ONE interpolated
move (`look_at_image`, their click demo). This module reuses their
INSTALLED geometry (`reachy_mini.vision.look_at`,
`media.camera_constants`) instead of re-deriving it.

Vendor imports are deferred into methods: this module loads on the Mac
(tests inject a fake solver), computes only on the Jetson.
"""


class GazeSolver:
    def __init__(self, width: int = 1920, height: int = 1080):
        from reachy_mini.media.camera_constants import (
            CameraResolution, ReachyMiniLiteCamSpecs)
        from reachy_mini.media.camera_utils import scale_intrinsics
        ref = CameraResolution.R3840x2592at30fps.value
        ours = CameraResolution.R1920x1080at60fps.value
        spec = ReachyMiniLiteCamSpecs
        self.width, self.height = width, height
        self.K = scale_intrinsics(spec.K, (ref[0], ref[1]), (width, height),
                                  ours[3])  # crop factor 1.115 at 1080p
        self.D = spec.D

    def head_pose_for_pixel(self, u: float, v: float,
                            current_head_pose: dict) -> dict:
        """Head pose (our REST dict form; envelope still applies) that aims
        the gaze at pixel (u, v) of the current camera frame."""
        import numpy as np
        from scipy.spatial.transform import Rotation as R
        from reachy_mini.vision.look_at import look_at_image_pose
        T = np.eye(4)
        T[:3, :3] = R.from_euler(
            "xyz", [current_head_pose.get(k, 0.0)
                    for k in ("roll", "pitch", "yaw")]).as_matrix()
        T[:3, 3] = [current_head_pose.get(k, 0.0) for k in ("x", "y", "z")]
        pose44 = look_at_image_pose(u, v, self.K, self.D, T_world_head=T)
        rpy = R.from_matrix(pose44[:3, :3]).as_euler("xyz")
        return {"x": 0.0, "y": 0.0, "z": 0.0,
                "roll": float(rpy[0]), "pitch": float(rpy[1]),
                "yaw": float(rpy[2])}
