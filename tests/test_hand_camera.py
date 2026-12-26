
"""
Synthetic tests for HandGestureWorker.

These tests do not require:
- A webcam
- MediaPipe model inference
- VTK rendering

They test the gesture-processing logic using synthetic landmarks.
"""

import sys
import unittest
import time
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.hand_gesture_controller import HandGestureWorker


def make_hand(
    index_x=0.50,
    thumb_x=0.10,
    open_palm=False,
    shift_x=0.0,
):
    """Create 21 synthetic MediaPipe-style landmarks."""

    points = [
        [0.50, 0.50]
        for _ in range(21)
    ]

    # Wrist and palm landmarks.
    points[0] = [0.50, 0.70]
    points[5] = [0.40, 0.45]
    points[9] = [0.45, 0.40]
    points[13] = [0.55, 0.40]
    points[17] = [0.60, 0.45]

    # Thumb.
    points[1] = [0.30, 0.55]
    points[2] = [0.25, 0.45]
    points[3] = [thumb_x, 0.30]
    points[4] = [thumb_x, 0.20]

    # Index finger.
    points[6] = [0.40, 0.35]
    points[7] = [index_x, 0.28]
    points[8] = [
        index_x,
        0.20 if open_palm else 0.20,
    ]

    # Middle finger.
    points[10] = [0.45, 0.35]
    points[11] = [0.45, 0.30]
    points[12] = [
        0.45,
        0.20 if open_palm else 0.50,
    ]

    # Ring finger.
    points[14] = [0.55, 0.35]
    points[15] = [0.55, 0.30]
    points[16] = [
        0.55,
        0.20 if open_palm else 0.50,
    ]

    # Pinky.
    points[18] = [0.60, 0.35]
    points[19] = [0.60, 0.30]
    points[20] = [
        0.60,
        0.20 if open_palm else 0.50,
    ]

    # Shift the complete hand horizontally.
    return [
        SimpleNamespace(
            x=float(x + shift_x),
            y=float(y),
            z=0.0,
        )
        for x, y in points
    ]


class TestHandGestureLogic(unittest.TestCase):

    def setUp(self):

        self.worker = HandGestureWorker(
            model_path=PROJECT_ROOT
            / "assets"
            / "gestures"
            / "hand_landmarker.task",
            preview_enabled=False,
        )

    # --------------------------------------------------
    # PINCH ZOOM
    # --------------------------------------------------

    def test_pinch_activation(self):

        hand = make_hand(
            thumb_x=0.51,
        )

        result = self.worker.process_gestures([hand])

        self.assertTrue(result["pinch_active"])
        self.assertIsNotNone(result["pinch_ratio"])

    def test_pinch_release(self):

        close_hand = make_hand(
            thumb_x=0.51,
        )

        open_hand = make_hand(
            thumb_x=0.75,
        )

        first = self.worker.process_gestures([close_hand])

        self.assertTrue(first["pinch_active"])

        second = self.worker.process_gestures([open_hand])

        self.assertFalse(second["pinch_active"])

    def test_pinch_hysteresis(self):

        # Activate pinch.
        close_hand = make_hand(thumb_x=0.51)

        result = self.worker.process_gestures([close_hand])

        self.assertTrue(result["pinch_active"])

        # A ratio between engage and release thresholds
        # should not deactivate an existing pinch.
        middle_hand = make_hand(thumb_x=0.59)

        result = self.worker.process_gestures([middle_hand])

        self.assertTrue(result["pinch_active"])

    # --------------------------------------------------
    # OPEN PALM PAUSE
    # --------------------------------------------------

    def test_pause_requires_three_frames(self):

        hand = make_hand(open_palm=True)

        first = self.worker.process_gestures([hand])
        second = self.worker.process_gestures([hand])
        third = self.worker.process_gestures([hand])

        self.assertFalse(first["paused"])
        self.assertFalse(second["paused"])
        self.assertTrue(third["paused"])

    def test_pause_release_requires_two_frames(self):

        open_hand = make_hand(open_palm=True)
        closed_hand = make_hand(open_palm=False)

        for _ in range(3):
            result = self.worker.process_gestures([open_hand])

        self.assertTrue(result["paused"])

        first_release = self.worker.process_gestures(
            [closed_hand]
        )

        self.assertTrue(first_release["paused"])

        second_release = self.worker.process_gestures(
            [closed_hand]
        )

        self.assertFalse(second_release["paused"])

    # --------------------------------------------------
    # TWO-HAND EXPLOSION
    # --------------------------------------------------

    def test_two_hand_explosion_output(self):

        left = make_hand(shift_x=0.0)
        right = make_hand(shift_x=0.40)

        result = self.worker.process_gestures(
            [left, right]
        )

        self.assertEqual(result["hand_count"], 2)
        self.assertIsNotNone(result["explosion"])

        self.assertGreaterEqual(
            result["explosion"],
            0.0,
        )

        self.assertLessEqual(
            result["explosion"],
            1.0,
        )

    def test_explosion_smoothing(self):

        close_left = make_hand(shift_x=0.0)
        close_right = make_hand(shift_x=0.20)

        far_left = make_hand(shift_x=0.0)
        far_right = make_hand(shift_x=0.72)

        first = self.worker.process_gestures(
            [close_left, close_right]
        )

        second = self.worker.process_gestures(
            [far_left, far_right]
        )

        self.assertGreater(
            second["explosion"],
            first["explosion"],
        )

        # EMA should prevent an immediate jump to 1.0.
        self.assertLess(
            second["explosion"],
            1.0,
        )

    # --------------------------------------------------
    # INDEX FINGER ROTATION
    # --------------------------------------------------

    def test_rotation_requires_baseline_frame(self):

        hand = make_hand(
            index_x=0.50,
            thumb_x=0.10,
        )

        result = self.worker.process_gestures([hand])

        self.assertFalse(result["rotation_active"])

    def test_index_finger_movement_generates_rotation(self):

        first_hand = make_hand(
            index_x=0.50,
            thumb_x=0.10,
        )

        second_hand = make_hand(
            index_x=0.53,
            thumb_x=0.10,
        )

        self.worker.process_gestures([first_hand])

        result = self.worker.process_gestures([second_hand])

        self.assertTrue(result["rotation_active"])

        self.assertGreater(
            result["rotate_dx"],
            0.0,
        )

    def test_rotation_is_limited(self):

        first_hand = make_hand(
            index_x=0.50,
            thumb_x=0.10,
        )

        second_hand = make_hand(
            index_x=0.95,
            thumb_x=0.10,
        )

        self.worker.process_gestures([first_hand])

        result = self.worker.process_gestures([second_hand])

        self.assertLessEqual(
            abs(result["rotate_dx"]),
            self.worker.rotation_limit,
        )

    # --------------------------------------------------
    # TRACKING LOSS
    # --------------------------------------------------

    def test_tracking_loss_resets_state(self):
        # Simulate an active pinch gesture.
        self.worker._pinch_active = True
        self.worker._smoothed_explosion = 0.75
        self.worker._paused = True
        self.worker._active_mode = "pinch"

        # A recent detection loss must preserve state.
        self.worker._last_hand_seen_at = time.monotonic()

        self.worker.process_gestures([])

        self.assertTrue(self.worker._pinch_active)
        self.assertAlmostEqual(
            self.worker._smoothed_explosion,
            0.75,
        )

        # A prolonged detection loss must reset state.
        self.worker._last_hand_seen_at = (
            time.monotonic()
            - self.worker.tracking_loss_grace_seconds
            - 0.05
        )

        self.worker.process_gestures([])

        self.assertFalse(self.worker._pinch_active)
        self.assertIsNone(self.worker._smoothed_explosion)
        self.assertFalse(self.worker._paused)
        self.assertIsNone(self.worker._active_mode)

if __name__ == "__main__":
    unittest.main(verbosity=2)
