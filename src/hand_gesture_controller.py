
"""
Hand Gesture Controller
Aircraft Engine Health Monitoring System

Responsibilities:
- Webcam capture
- MediaPipe hand detection
- Gesture recognition
- Hand landmark visualization
- Normalized gesture output

No VTK operations are performed in this module.
All VTK updates must happen in the GUI thread.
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
    ):
        super().__init__(parent)

        self.model_path = Path(model_path)
        self.camera_index = camera_index

        # Initial gesture calibration.
        self.explosion_close = 0.20
        self.explosion_far = 0.72

        self.pinch_threshold = 0.48
        self.rotation_deadband = 0.002
        self.rotation_limit = 0.05

        self.previous_index = None
        self.previous_timestamp_ms = 0

    # --------------------------------------------------
    # Utility functions
    # --------------------------------------------------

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

        points = [
            cls.point(landmarks, index)
            for index in (0, 5, 9, 13, 17)
        ]

        return (
            sum(p[0] for p in points) / len(points),
            sum(p[1] for p in points) / len(points),
        )

    # --------------------------------------------------
    # Finger recognition
    # --------------------------------------------------

    @staticmethod
    def finger_extended(landmarks, tip, pip):

        return (
            landmarks[tip].y
            < landmarks[pip].y - 0.015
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

    # --------------------------------------------------
    # Pinch detection
    # --------------------------------------------------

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

    # --------------------------------------------------
    # Gesture processing
    # --------------------------------------------------

    def process_gestures(self, hands):

        output = {
            "hand_count": len(hands),
            "paused": False,

            # Exploded view: 0.0 to 1.0
            "explosion": None,

            # Pinch zoom
            "pinch_active": False,
            "pinch_ratio": None,

            # Camera rotation
            "rotate_dx": 0.0,
            "rotate_dy": 0.0,
            "rotation_active": False,
        }

        # TWO HANDS: EXPLODED VIEW
        if len(hands) >= 2:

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

            explosion = (
                separation - self.explosion_close
            ) / span

            output["explosion"] = max(
                0.0,
                min(1.0, explosion),
            )

            self.previous_index = None

            return output

        # NO HANDS
        if len(hands) == 0:

            self.previous_index = None

            return output

        hand = hands[0]

        # OPEN PALM: PAUSE GESTURES
        if self.is_open_palm(hand):

            output["paused"] = True
            self.previous_index = None

            return output

        # PINCH: ZOOM MODE
        ratio = self.pinch_ratio(hand)

        output["pinch_ratio"] = round(ratio, 4)

        output["pinch_active"] = (
            ratio < self.pinch_threshold
        )

        if output["pinch_active"]:

            self.previous_index = None

            return output

        # INDEX POINTING: CAMERA ROTATION
        if self.is_index_pointing(hand):

            current = self.point(hand, 8)

            if self.previous_index is not None:

                dx = (
                    current[0]
                    - self.previous_index[0]
                )

                dy = (
                    current[1]
                    - self.previous_index[1]
                )

                if abs(dx) >= self.rotation_deadband:

                    output["rotate_dx"] = max(
                        -self.rotation_limit,
                        min(self.rotation_limit, dx),
                    )

                if abs(dy) >= self.rotation_deadband:

                    output["rotate_dy"] = max(
                        -self.rotation_limit,
                        min(self.rotation_limit, dy),
                    )

                output["rotation_active"] = True

            self.previous_index = current

        else:

            self.previous_index = None

        return output

    # --------------------------------------------------
    # Hand landmark visualization
    # --------------------------------------------------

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

    # --------------------------------------------------
    # Preview signal
    # --------------------------------------------------

    def emit_preview(self, frame):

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

    # --------------------------------------------------
    # Worker thread
    # --------------------------------------------------

    def run(self):

        capture = None
        landmarker = None

        try:

            if not self.model_path.is_file():

                raise FileNotFoundError(
                    f"MediaPipe model not found: {self.model_path}"
                )

            self.status_changed.emit(
                "CAMERA INITIALIZING"
            )

            # Open Windows camera.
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

            # Initialize MediaPipe Hand Landmarker.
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

            landmarker = (
                vision.HandLandmarker
                .create_from_options(options)
            )

            self.status_changed.emit(
                "HAND TRACKING ACTIVE"
            )

            # Main detection loop.
            while not self.isInterruptionRequested():

                success, frame = capture.read()

                if not success or frame is None:

                    self.status_changed.emit(
                        "CAMERA FRAME UNAVAILABLE"
                    )

                    self.msleep(30)

                    continue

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

                self.draw_landmarks(
                    frame,
                    hands,
                )

                gestures = self.process_gestures(
                    hands
                )

                self.gesture_ready.emit(
                    gestures
                )

                self.emit_preview(frame)

                if not hands:

                    self.status_changed.emit(
                        "NO HANDS DETECTED"
                    )

                else:

                    self.status_changed.emit(
                        f"TRACKING {len(hands)} HAND(S)"
                    )

        except Exception as error:

            self.error_occurred.emit(
                str(error)
            )

            self.status_changed.emit(
                "HAND TRACKING ERROR"
            )

        finally:

            self.previous_index = None

            if landmarker is not None:
                landmarker.close()

            if capture is not None:
                capture.release()

            self.status_changed.emit(
                "CAMERA OFF"
            )

    # --------------------------------------------------
    # Safe shutdown
    # --------------------------------------------------

    def stop(self, timeout_ms=3000):

        self.requestInterruption()

        if self.isRunning():

            return self.wait(timeout_ms)

        return True
