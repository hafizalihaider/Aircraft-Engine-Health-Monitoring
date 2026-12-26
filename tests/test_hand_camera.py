
"""
Synthetic tests for the active HandGestureWorker gesture contract.

These tests do not require a webcam or VTK rendering.
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.hand_gesture_controller import HandGestureWorker



def make_hand(
    index_x=0.50,
    thumb_x=0.30,
    open_palm=False,
    shift_x=0.0,
    thumb_folded=False,
    index_extended=True,
):
    """Create 21 synthetic MediaPipe-style landmarks."""

    points = [[0.50, 0.50] for _ in range(21)]

    # Wrist and palm.
    points[0] = [0.50, 0.70]
    points[5] = [0.40, 0.45]
    points[9] = [0.45, 0.40]
    points[13] = [0.55, 0.40]
    points[17] = [0.60, 0.45]

    # Thumb.
    points[1] = [0.30, 0.55]
    points[2] = [0.30, 0.50]

    if thumb_folded:
        points[3] = [0.49, 0.49]
        points[4] = [0.50, 0.48]
    else:
        points[3] = [thumb_x, 0.35]
        points[4] = [thumb_x, 0.30]

    # Index.
    if index_extended or open_palm:
        points[6] = [0.40, 0.35]
        points[7] = [index_x, 0.28]
        points[8] = [index_x, 0.20]
    else:
        points[6] = [0.45, 0.55]
        points[7] = [0.46, 0.58]
        points[8] = [0.46, 0.60]

    # Middle.
    points[10] = [0.45, 0.35]
    points[11] = [0.45, 0.40]
    points[12] = [0.45, 0.20 if open_palm else 0.50]

    # Ring.
    points[14] = [0.55, 0.35]
    points[15] = [0.55, 0.40]
    points[16] = [0.55, 0.20 if open_palm else 0.50]

    # Pinky.
    points[18] = [0.60, 0.35]
    points[19] = [0.60, 0.40]
    points[20] = [0.60, 0.20 if open_palm else 0.50]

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
            model_path=(
                PROJECT_ROOT
                / "assets"
                / "gestures"
                / "hand_landmarker.task"
            ),
            preview_enabled=False,
        )

    def test_output_contract(self):
        result = self.worker.process_gestures([])

        expected_keys = {
            "hand_count",
            "mode",
            "explosion",
            "zoom_active",
            "zoom_ratio",
            "rotation_active",
            "finger_x",
            "finger_y",
        }

        self.assertEqual(set(result.keys()), expected_keys)

    def test_two_hand_explosion(self):
        left = make_hand(shift_x=0.0)
        right = make_hand(shift_x=0.40)

        result = self.worker.process_gestures([left, right])

        self.assertEqual(result["hand_count"], 2)
        self.assertEqual(result["mode"], "two_hand_explosion")
        self.assertIsNotNone(result["explosion"])
        self.assertGreaterEqual(result["explosion"], 0.0)
        self.assertLessEqual(result["explosion"], 1.0)

    def test_two_hand_explosion_increases_with_separation(self):
        close = self.worker.process_gestures([
            make_hand(shift_x=0.0),
            make_hand(shift_x=0.20),
        ])

        far = self.worker.process_gestures([
            make_hand(shift_x=0.0),
            make_hand(shift_x=0.72),
        ])

        self.assertGreater(
            far["explosion"],
            close["explosion"],
        )

    def test_open_palm_explosion(self):
        hand = make_hand(open_palm=True)

        for _ in range(self.worker.open_palm_frames):
            result = self.worker.process_gestures([hand])

        self.assertEqual(result["mode"], "single_hand_open")
        self.assertEqual(result["explosion"], 1.0)

    def test_fist_explosion_reset(self):
        hand = make_hand(
            open_palm=False,
            index_extended=False,
        )

        for _ in range(self.worker.fist_frames):
            result = self.worker.process_gestures([hand])

        self.assertEqual(result["mode"], "single_hand_fist")
        self.assertEqual(result["explosion"], 0.0)

    def test_zoom_output_contract(self):
        hand = make_hand(
            index_x=0.50,
            thumb_x=0.45,
        )

        result = self.worker.process_gestures([hand])

        self.assertTrue(result["zoom_active"])
        self.assertIsNotNone(result["zoom_ratio"])
        self.assertEqual(result["mode"], "zoom")

    def test_rotation_output_contract(self):
        hand = make_hand(
            index_x=0.50,
            thumb_folded=True,
        )

        result = self.worker.process_gestures([hand])

        self.assertTrue(result["rotation_active"])
        self.assertEqual(result["mode"], "rotation")
        self.assertIsNotNone(result["finger_x"])
        self.assertIsNotNone(result["finger_y"])

    def test_rotation_and_zoom_are_mutually_exclusive(self):
        rotation_hand = make_hand(
            index_x=0.50,
            thumb_folded=True,
        )

        zoom_hand = make_hand(
            index_x=0.50,
            thumb_x=0.45,
        )

        rotation_result = self.worker.process_gestures(
            [rotation_hand]
        )

        zoom_result = self.worker.process_gestures(
            [zoom_hand]
        )

        self.assertTrue(rotation_result["rotation_active"])
        self.assertFalse(rotation_result["zoom_active"])

        self.assertTrue(zoom_result["zoom_active"])
        self.assertFalse(zoom_result["rotation_active"])

    def test_tracking_loss_returns_empty_control_output(self):
        self.worker._last_hand_seen_at = None

        result = self.worker.process_gestures([])

        self.assertEqual(result["hand_count"], 0)
        self.assertIsNone(result["mode"])
        self.assertFalse(result["zoom_active"])
        self.assertFalse(result["rotation_active"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
