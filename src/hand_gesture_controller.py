
"""
Hand Gesture Controller
Aircraft Engine Health Monitoring System

Responsibilities:
- Webcam capture in a dedicated QThread
- MediaPipe Tasks hand detection
- Stable gesture recognition
- Optional hand-landmark preview
- Normalized gesture output

IMPORTANT:
- No VTK operations are performed here.
- All VTK updates must happen in the GUI thread.
- Gesture processing is independent of webcam capture and can
  be tested using synthetic landmarks.
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import cv2
import mediapipe as mp

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from mediapipe.tasks import python
from mediapipe.tasks.python import vision


class HandGestureWorker(QThread):

    status_changed = Signal(str)
    preview_ready = Signal(QImage)
    gesture_ready = Signal(dict)
    error_occurred = Signal(str)

    CONNECTIONS = (
        (0, 1), (1, 2), (2, 3), (3, 4),
        (0, 5), (5, 6), (6, 7), (7, 8),
        (5, 9), (9, 10), (10, 11), (11, 12),
        (9, 13), (13, 14), (14, 15), (15, 16),
        (13, 17), (17, 18), (18, 19), (19, 20),
        (0, 17),
    )

    def __init__(
        self,
        model_path,
        camera_index=0,
        parent=None,
        preview_enabled=True,
    ):
        super().__init__(parent)

        self.model_path = Path(model_path)
        self.camera_index = camera_index
        self.preview_enabled = bool(preview_enabled)

        # --------------------------------------------------
        # EXPLOSION CALIBRATION
        # --------------------------------------------------

        self.explosion_close = 0.20
        self.explosion_far = 0.72

        self.explosion_smoothing = 0.25
        self._smoothed_explosion = None

        # --------------------------------------------------
        # PINCH HYSTERESIS
        # --------------------------------------------------

        # Pinch activates below this value.
        self.pinch_engage_threshold = 0.42

        # Pinch deactivates above this value.
        # The gap prevents rapid state switching.
        self.pinch_release_threshold = 0.56

        self._pinch_active = False

        # --------------------------------------------------
        # OPEN PALM PAUSE
        # --------------------------------------------------

        self.pause_enter_frames = 3
        self.pause_release_frames = 2

        self._open_palm_frames = 0
        self._pause_release_count = 0
        self._paused = False

        # --------------------------------------------------
        # CAMERA ROTATION
        # --------------------------------------------------

        self.rotation_deadband = 0.002
        self.rotation_limit = 0.05

        self.rotation_smoothing = 0.35

        self.previous_index = None
        self._smoothed_dx = 0.0
        self._smoothed_dy = 0.0

        self._active_mode = None

        # --------------------------------------------------
        # CAMERA / WORKER STATE
        # --------------------------------------------------

        self.previous_timestamp_ms = 0

        self.max_consecutive_frame_failures = 30

        self._last_status = None

    # ======================================================
    # STATUS
    # ======================================================

    def _emit_status(self, message):

        if message == self._last_status:
            return

        self._last_status = message
        self.status_changed.emit(message)

    # ======================================================
    # GEOMETRY UTILITIES
    # ======================================================

    @staticmethod
    def distance(point_a, point_b):

        return math.hypot(
            point_a[0] - point_b[0],
            point_a[1] - point_b[1],
        )

    @staticmethod
    def point(landmarks, index):

        landmark = landmarks[index]

        return (
            float(landmark.x),
            float(landmark.y),
        )

    @classmethod
    def palm_center(cls, landmarks):

        indices = (0, 5, 9, 13, 17)

        points = [
            cls.point(landmarks, index)
            for index in indices
        ]

        return (
            sum(point[0] for point in points) / len(points),
            sum(point[1] for point in points) / len(points),
        )

    # ======================================================
    # FINGER RECOGNITION
    # ======================================================

    @staticmethod
    def finger_extended(landmarks, tip, pip):

        return (
            float(landmarks[tip].y)
            < float(landmarks[pip].y) - 0.015
        )

    @classmethod
    def is_open_palm(cls, landmarks):

        fingers = (
            (8, 6),
            (12, 10),
            (16, 14),
            (20, 18),
        )

        return all(
            cls.finger_extended(
                landmarks,
                tip,
                pip,
            )
            for tip, pip in fingers
        )

    @classmethod
    def is_index_pointing(cls, landmarks):

        return (
            cls.finger_extended(landmarks, 8, 6)
            and not cls.finger_extended(landmarks, 12, 10)
            and not cls.finger_extended(landmarks, 16, 14)
            and not cls.finger_extended(landmarks, 20, 18)
        )

    # ======================================================
    # PINCH DETECTION
    # ======================================================

    @classmethod
    def pinch_ratio(cls, landmarks):

        thumb_tip = cls.point(landmarks, 4)
        index_tip = cls.point(landmarks, 8)

        index_mcp = cls.point(landmarks, 5)
        pinky_mcp = cls.point(landmarks, 17)

        palm_width = max(
            cls.distance(index_mcp, pinky_mcp),
            1e-6,
        )

        return (
            cls.distance(thumb_tip, index_tip)
            / palm_width
        )

    def _update_pinch_state(self, ratio):

        if self._pinch_active:

            if ratio >= self.pinch_release_threshold:
                self._pinch_active = False

        else:

            if ratio <= self.pinch_engage_threshold:
                self._pinch_active = True

        return self._pinch_active

    # ======================================================
    # STATE RESET
    # ======================================================

    def _reset_rotation(self):

        self.previous_index = None

        self._smoothed_dx = 0.0
        self._smoothed_dy = 0.0

    def _reset_tracking_state(self):

        self.previous_index = None

        self._smoothed_dx = 0.0
        self._smoothed_dy = 0.0

        self._smoothed_explosion = None

        self._pinch_active = False

        self._open_palm_frames = 0
        self._pause_release_count = 0

        self._paused = False
        self._active_mode = None

    # ======================================================
    # OUTPUT
    # ======================================================

    @staticmethod
    def _empty_output(hand_count):

        return {
            "hand_count": hand_count,
            "paused": False,

            "explosion": None,

            "pinch_active": False,
            "pinch_ratio": None,

            "rotate_dx": 0.0,
            "rotate_dy": 0.0,
            "rotation_active": False,
        }

    # ======================================================
    # EXPLOSION PROCESSING
    # ======================================================

    def _process_explosion(self, hands, output):

        center_a = self.palm_center(hands[0])
        center_b = self.palm_center(hands[1])

        separation = self.distance(
            center_a,
            center_b,
        )

        span = max(
            self.explosion_far - self.explosion_close,
            1e-6,
        )

        raw_value = (
            separation - self.explosion_close
        ) / span

        raw_value = max(
            0.0,
            min(1.0, raw_value),
        )

        if self._smoothed_explosion is None:

            self._smoothed_explosion = raw_value

        else:

            alpha = self.explosion_smoothing

            self._smoothed_explosion += (
                raw_value - self._smoothed_explosion
            ) * alpha

        output["explosion"] = max(
            0.0,
            min(1.0, self._smoothed_explosion),
        )

        self._active_mode = "explosion"

        self._reset_rotation()

        self._pinch_active = False

        self._open_palm_frames = 0
        self._pause_release_count = 0
        self._paused = False

    # ======================================================
    # OPEN PALM PAUSE PROCESSING
    # ======================================================

    def _process_pause(self, landmarks, output):

        open_palm = self.is_open_palm(landmarks)

        # Already paused: require stable release.
        if self._paused:

            if open_palm:

                self._pause_release_count = 0

                output["paused"] = True

                self._reset_rotation()

                return True

            self._pause_release_count += 1

            if (
                self._pause_release_count
                < self.pause_release_frames
            ):

                output["paused"] = True

                self._reset_rotation()

                return True

            # Resume only after the required stable frames.
            self._paused = False

            self._pause_release_count = 0
            self._open_palm_frames = 0

            self._active_mode = None

            self._pinch_active = False

            self._reset_rotation()

            # Do not execute another gesture on the same frame.
            return True

        # Not paused: confirm an open palm over multiple frames.
        if open_palm:

            self._open_palm_frames += 1

            self._reset_rotation()

            self._pinch_active = False

            self._active_mode = "pause_candidate"

            if (
                self._open_palm_frames
                >= self.pause_enter_frames
            ):

                self._paused = True
                self._pause_release_count = 0

            output["paused"] = True

            return True

        self._open_palm_frames = 0

        return False

    # ======================================================
    # ROTATION PROCESSING
    # ======================================================

    def _process_rotation(self, landmarks, output):

        if not self.is_index_pointing(landmarks):

            self._reset_rotation()

            self._active_mode = None

            return

        current = self.point(landmarks, 8)

        # Establish a fresh baseline when entering rotation mode.
        if self._active_mode != "rotation":

            self.previous_index = current

            self._smoothed_dx = 0.0
            self._smoothed_dy = 0.0

            self._active_mode = "rotation"

            return

        if self.previous_index is None:

            self.previous_index = current
            return

        dx = (
            current[0] - self.previous_index[0]
        )

        dy = (
            current[1] - self.previous_index[1]
        )

        self.previous_index = current

        alpha = self.rotation_smoothing

        self._smoothed_dx += (
            dx - self._smoothed_dx
        ) * alpha

        self._smoothed_dy += (
            dy - self._smoothed_dy
        ) * alpha

        smoothed_dx = self._smoothed_dx
        smoothed_dy = self._smoothed_dy

        if abs(smoothed_dx) < self.rotation_deadband:
            smoothed_dx = 0.0

        if abs(smoothed_dy) < self.rotation_deadband:
            smoothed_dy = 0.0

        output["rotate_dx"] = max(
            -self.rotation_limit,
            min(self.rotation_limit, smoothed_dx),
        )

        output["rotate_dy"] = max(
            -self.rotation_limit,
            min(self.rotation_limit, smoothed_dy),
        )

        output["rotation_active"] = True

    # ======================================================
    # MAIN GESTURE PROCESSING
    # ======================================================

    def process_gestures(self, hands):

        hand_count = len(hands)

        output = self._empty_output(hand_count)

        # --------------------------------------------------
        # TWO HANDS: EXPLODED VIEW
        # --------------------------------------------------

        if hand_count >= 2:

            self._process_explosion(
                hands,
                output,
            )

            return output

        # --------------------------------------------------
        # NO HANDS: RESET
        # --------------------------------------------------

        if hand_count == 0:

            self._reset_tracking_state()

            return output

        hand = hands[0]

        # --------------------------------------------------
        # ONE HAND: OPEN PALM PAUSE
        # --------------------------------------------------

        if self._process_pause(hand, output):

            return output

        # --------------------------------------------------
        # ONE HAND: PINCH ZOOM
        # --------------------------------------------------

        ratio = self.pinch_ratio(hand)

        output["pinch_ratio"] = round(
            ratio,
            4,
        )

        pinch_active = self._update_pinch_state(ratio)

        if pinch_active:

            self._active_mode = "pinch"

            self._reset_rotation()

            output["pinch_active"] = True

            return output

        # Reset the zoom baseline when leaving pinch mode.
        if self._active_mode == "pinch":

            self._active_mode = None

            self._reset_rotation()

            return output

        # --------------------------------------------------
        # ONE HAND: INDEX FINGER CAMERA ROTATION
        # --------------------------------------------------

        self._process_rotation(
            hand,
            output,
        )

        return output

    # ======================================================
    # LANDMARK VISUALIZATION
    # ======================================================

    def draw_landmarks(self, frame, hands):

        height, width = frame.shape[:2]

        for hand in hands:

            pixels = [
                (
                    int(point.x * width),
                    int(point.y * height),
                )
                for point in hand
            ]

            for start, end in self.CONNECTIONS:

                cv2.line(
                    frame,
                    pixels[start],
                    pixels[end],
                    (70, 220, 190),
                    2,
                )

            for x, y in pixels:

                cv2.circle(
                    frame,
                    (x, y),
                    3,
                    (255, 230, 100),
                    -1,
                )

    # ======================================================
    # CAMERA PREVIEW
    # ======================================================

    def emit_preview(self, frame):

        if not self.preview_enabled:
            return

        rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB,
        )

        height, width, channels = rgb.shape

        image = QImage(
            rgb.data,
            width,
            height,
            channels * width,
            QImage.Format.Format_RGB888,
        ).copy()

        self.preview_ready.emit(image)

    # ======================================================
    # CAMERA INITIALIZATION
    # ======================================================

    def _open_camera(self):

        capture = cv2.VideoCapture(
            self.camera_index,
            cv2.CAP_DSHOW,
        )

        if not capture.isOpened():

            capture.release()

            capture = cv2.VideoCapture(
                self.camera_index
            )

        if not capture.isOpened():

            capture.release()

            raise RuntimeError(
                "Unable to open webcam. "
                "Check camera permissions or camera index."
            )

        capture.set(
            cv2.CAP_PROP_FRAME_WIDTH,
            960,
        )

        capture.set(
            cv2.CAP_PROP_FRAME_HEIGHT,
            540,
        )

        capture.set(
            cv2.CAP_PROP_FPS,
            30,
        )

        capture.set(
            cv2.CAP_PROP_BUFFERSIZE,
            1,
        )

        return capture

    def _create_landmarker(self):

        options = vision.HandLandmarkerOptions(

            base_options=python.BaseOptions(
                model_asset_path=str(
                    self.model_path
                )
            ),

            running_mode=vision.RunningMode.VIDEO,

            num_hands=2,

            min_hand_detection_confidence=0.55,

            min_hand_presence_confidence=0.55,

            min_tracking_confidence=0.55,
        )

        return (
            vision.HandLandmarker
            .create_from_options(options)
        )

    # ======================================================
    # WORKER THREAD
    # ======================================================

    def run(self):

        capture = None
        landmarker = None

        consecutive_frame_failures = 0

        try:

            if not self.model_path.is_file():

                raise FileNotFoundError(
                    f"MediaPipe model not found: {self.model_path}"
                )

            self._emit_status(
                "CAMERA INITIALIZING"
            )

            capture = self._open_camera()

            landmarker = self._create_landmarker()

            self._emit_status(
                "HAND TRACKING ACTIVE"
            )

            # --------------------------------------------------
            # DETECTION LOOP
            # --------------------------------------------------

            while not self.isInterruptionRequested():

                success, frame = capture.read()

                if not success or frame is None:

                    consecutive_frame_failures += 1

                    self._emit_status(
                        "CAMERA FRAME UNAVAILABLE"
                    )

                    if (
                        consecutive_frame_failures
                        >= self.max_consecutive_frame_failures
                    ):

                        raise RuntimeError(
                            "Camera stopped providing frames. "
                            "Check the webcam connection."
                        )

                    self.msleep(30)

                    continue

                consecutive_frame_failures = 0

                # Mirror the camera for natural interaction.
                frame = cv2.flip(frame, 1)

                rgb = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB,
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb,
                )

                timestamp_ms = (
                    time.monotonic_ns() // 1_000_000
                )

                timestamp_ms = max(
                    int(timestamp_ms),
                    self.previous_timestamp_ms + 1,
                )

                self.previous_timestamp_ms = timestamp_ms

                result = landmarker.detect_for_video(
                    mp_image,
                    timestamp_ms,
                )

                hands = result.hand_landmarks or []

                # Process gestures before optional visualization.
                gestures = self.process_gestures(
                    hands
                )

                self.gesture_ready.emit(
                    gestures
                )

                # Preview is optional. The main application can
                # disable it to avoid unnecessary image processing.
                if self.preview_enabled:

                    self.draw_landmarks(
                        frame,
                        hands,
                    )

                    self.emit_preview(frame)

                if not hands:

                    self._emit_status(
                        "NO HANDS DETECTED"
                    )

                else:

                    self._emit_status(
                        f"TRACKING {len(hands)} HAND(S)"
                    )

        except Exception as error:

            self.error_occurred.emit(
                str(error)
            )

            self._emit_status(
                "HAND TRACKING ERROR"
            )

        finally:

            self._reset_tracking_state()

            if landmarker is not None:

                try:
                    landmarker.close()

                except Exception:
                    pass

            if capture is not None:

                try:
                    capture.release()

                except Exception:
                    pass

            self._emit_status(
                "CAMERA OFF"
            )

    # ======================================================
    # SAFE SHUTDOWN
    # ======================================================

    def stop(self, timeout_ms=3000):

        self.requestInterruption()

        if self.isRunning():

            return self.wait(timeout_ms)

        return True
