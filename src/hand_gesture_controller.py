
"""
Hand Gesture Controller
Aircraft Engine Health Monitoring System

Responsibilities:
- Webcam capture in a dedicated QThread.
- MediaPipe Tasks hand detection.
- Gesture recognition with temporal stabilization.
- Optional hand-landmark preview.
- Normalized gesture output.

No VTK operations belong in this module.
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


# ==========================================================
# ADAPTIVE LANDMARK FILTER
# ==========================================================

class OneEuroFilter:
    """
    Adaptive low-pass filter.

    Reduces landmark jitter when the hand is stationary while
    remaining responsive when the hand moves quickly.
    """
    def __init__(
        self,
        min_cutoff=1.0,
        beta=0.025,
        derivative_cutoff=1.0,
    ):

        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.derivative_cutoff = float(derivative_cutoff)

        self.last_time = None
        self.last_raw = None
        self.last_filtered = None
        self.last_derivative = 0.0

    @staticmethod
    def _alpha(cutoff, delta_time):

        tau = 1.0 / (2.0 * math.pi * cutoff)

        return 1.0 / (
            1.0 + tau / max(delta_time, 1e-6)
        )

    def filter(self, value, timestamp):

        value = float(value)
        timestamp = float(timestamp)

        if self.last_time is None:

            self.last_time = timestamp
            self.last_raw = value
            self.last_filtered = value

            return value

        delta_time = max(
            timestamp - self.last_time,
            1e-4,
        )

        derivative = (
            value - self.last_raw
        ) / delta_time

        derivative_alpha = self._alpha(
            self.derivative_cutoff,
            delta_time,
        )

        filtered_derivative = (
            derivative_alpha * derivative
            + (1.0 - derivative_alpha)
            * self.last_derivative
        )

        cutoff = (
            self.min_cutoff
            + self.beta * abs(filtered_derivative)
        )

        alpha = self._alpha(
            cutoff,
            delta_time,
        )

        filtered = (
            alpha * value
            + (1.0 - alpha) * self.last_filtered
        )

        self.last_time = timestamp
        self.last_raw = value
        self.last_filtered = filtered
        self.last_derivative = filtered_derivative

        return filtered


# ==========================================================
# HAND GESTURE WORKER
# ==========================================================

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
        # GESTURE STATE MACHINE
        # --------------------------------------------------

        self._active_mode = None
        self._candidate_mode = None
        self._candidate_mode_frames = 0

        # A gesture must be recognized consistently before
        # it can activate or replace the current mode.
        self.mode_confirmation_frames = 4

        # --------------------------------------------------
        # EXPLODED VIEW
        # --------------------------------------------------

        self.explosion_close = 1.5
        self.explosion_far = 4.0
        self.explosion_smoothing = 0.30

        self._smoothed_explosion = None
        self._palm_openness_filter = None

        # --------------------------------------------------
        # ZOOM
        # --------------------------------------------------

        self._previous_zoom_ratio = None
        self.zoom_max_ratio = 2.5

        # --------------------------------------------------
        # ROTATION
        # --------------------------------------------------

        self._rotation_x_filter = None
        self._rotation_y_filter = None

        # --------------------------------------------------
        # SINGLE-HAND EXPLOSION STABILITY
        # --------------------------------------------------

        self.open_palm_frames = 3
        self.fist_frames = 3

        self._open_palm_count = 0
        self._fist_count = 0

        # --------------------------------------------------
        # TRACKING STABILITY
        # --------------------------------------------------

        self.tracking_loss_grace_seconds = 0.18
        self._last_hand_seen_at = None
        self._tracking_was_lost = False

    # ======================================================
    # STATUS
    # ======================================================

    def _emit_status(self, message):

        if message == self._last_status:
            return

        self._last_status = message
        self.status_changed.emit(message)

    # ======================================================
    # GEOMETRY
    # ======================================================


    @staticmethod
    def distance(point_a, point_b):
        return math.sqrt(
            sum(
                (a - b) ** 2
                for a, b in zip(point_a, point_b)
            )
        )

    @staticmethod
    def point(landmarks, index):
        landmark = landmarks[index]
        return (
            float(landmark.x),
            float(landmark.y),
            float(landmark.z),
        )

    @classmethod
    def palm_center(cls, landmarks):
        indices = (0, 5, 9, 13, 17)
        points = [
            cls.point(landmarks, index)
            for index in indices
        ]

        return tuple(
            sum(point[axis] for point in points) / len(points)
            for axis in range(3)
        )

    @classmethod
    def palm_width(cls, landmarks):
        return max(
            cls.distance(
                cls.point(landmarks, 5),
                cls.point(landmarks, 17),
            ),
            1e-6,
        )

    @classmethod
    def finger_extended(cls, landmarks, tip, pip):
        wrist = cls.point(landmarks, 0)

        tip_distance = cls.distance(
            cls.point(landmarks, tip),
            wrist,
        )

        pip_distance = cls.distance(
            cls.point(landmarks, pip),
            wrist,
        )

        return tip_distance > pip_distance * 1.12


    @staticmethod
    def joint_angle(point_a, point_b, point_c):
        """Return the 3D angle at point_b in degrees."""
        vector_a = tuple(
            a - b for a, b in zip(point_a, point_b)
        )
        vector_c = tuple(
            c - b for c, b in zip(point_c, point_b)
        )

        magnitude_a = math.sqrt(
            sum(value * value for value in vector_a)
        )
        magnitude_c = math.sqrt(
            sum(value * value for value in vector_c)
        )

        if magnitude_a < 1e-6 or magnitude_c < 1e-6:
            return 0.0

        dot_product = sum(
            a * c for a, c in zip(vector_a, vector_c)
        )

        cosine = dot_product / (
            magnitude_a * magnitude_c
        )

        cosine = max(-1.0, min(1.0, cosine))

        return math.degrees(math.acos(cosine))


    @classmethod
    def palm_openness(cls, landmarks):
        """
        Estimate hand openness from 0.0 (closed) to 1.0 (open).
        Uses four finger joint angles and thumb separation.
        """

        finger_joints = (
            (5, 6, 7),       # Index
            (9, 10, 11),     # Middle
            (13, 14, 15),    # Ring
            (17, 18, 19),    # Little
        )

        finger_scores = []

        for proximal, joint, distal in finger_joints:
            angle = cls.joint_angle(
                cls.point(landmarks, proximal),
                cls.point(landmarks, joint),
                cls.point(landmarks, distal),
            )

            score = (angle - 75.0) / 90.0
            score = max(0.0, min(1.0, score))

            finger_scores.append(score)

        finger_openness = (
            sum(finger_scores) / len(finger_scores)
        )

        thumb_tip = cls.point(landmarks, 4)
        index_mcp = cls.point(landmarks, 5)
        pinky_mcp = cls.point(landmarks, 17)

        palm_width = cls.distance(index_mcp, pinky_mcp)

        if palm_width < 1e-6:
            return finger_openness

        thumb_separation = cls.distance(
            thumb_tip,
            index_mcp,
        )

        thumb_openness = max(
            0.0,
            min(
                1.0,
                thumb_separation / (palm_width * 1.5),
            ),
        )

        return (
            finger_openness * 0.85
            + thumb_openness * 0.15
        )

    
    def filtered_palm_openness(self, landmarks):
        """Return a smoothed palm-openness score from 0.0 to 1.0."""

        if self._palm_openness_filter is None:
            self._palm_openness_filter = OneEuroFilter(
                min_cutoff=1.2,
                beta=0.05,
                derivative_cutoff=1.0,
            )

        raw_openness = self.palm_openness(landmarks)

        filtered_openness = self._palm_openness_filter.filter(
            raw_openness,
            time.monotonic(),
        )

        return max(0.0, min(1.0, filtered_openness))

    @classmethod
    def is_open_palm(cls, landmarks):
        fingers = (
            (8, 6),
            (12, 10),
            (16, 14),
            (20, 18),
        )

        return all(
            cls.finger_extended(landmarks, tip, pip)
            for tip, pip in fingers
        )

    @classmethod
    def is_fist(cls, landmarks):
        fingers = (
            (8, 6),
            (12, 10),
            (16, 14),
            (20, 18),
        )

        return not any(
            cls.finger_extended(landmarks, tip, pip)
            for tip, pip in fingers
        )


    @classmethod
    def is_thumb_folded(cls, landmarks):
        """Estimate whether the thumb is folded toward the palm."""

        thumb_tip = cls.point(landmarks, 4)
        palm = cls.palm_center(landmarks)

        normalized_distance = (
            cls.distance(thumb_tip, palm)
            / cls.palm_width(landmarks)
        )

        return normalized_distance <= 0.85

    @classmethod
    def is_index_pointing(cls, landmarks):
        return (
            cls.finger_extended(landmarks, 8, 6)
            and not cls.finger_extended(landmarks, 12, 10)
            and not cls.finger_extended(landmarks, 16, 14)
            and not cls.finger_extended(landmarks, 20, 18)
        )


    @classmethod
    def is_index_pointing(cls, landmarks):
        """Recognize index-only pointing with the thumb folded."""

        index_extended = cls.finger_extended(
            landmarks, 8, 6
        )

        middle_folded = not cls.finger_extended(
            landmarks, 12, 10
        )

        ring_folded = not cls.finger_extended(
            landmarks, 16, 14
        )

        pinky_folded = not cls.finger_extended(
            landmarks, 20, 18
        )

        thumb_folded = cls.is_thumb_folded(landmarks)

        return (
            index_extended
            and middle_folded
            and ring_folded
            and pinky_folded
            and thumb_folded
        )

    @classmethod
    def is_pinch_control(cls, landmarks):
        """Recognize thumb-index zoom with the other fingers folded."""

        index_extended = cls.finger_extended(
            landmarks, 8, 6
        )

        thumb_extended = not cls.is_thumb_folded(landmarks)

        middle_folded = not cls.finger_extended(
            landmarks, 12, 10
        )

        ring_folded = not cls.finger_extended(
            landmarks, 16, 14
        )

        pinky_folded = not cls.finger_extended(
            landmarks, 20, 18
        )

        return (
            index_extended
            and thumb_extended
            and middle_folded
            and ring_folded
            and pinky_folded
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
                self._pinch_release_count += 1

                if (
                    self._pinch_release_count
                    >= self.pinch_release_frames
                ):
                    self._pinch_active = False
                    self._pinch_release_count = 0
                    self._pinch_candidate_count = 0
            else:
                self._pinch_release_count = 0

        elif ratio <= self.pinch_engage_threshold:

            self._pinch_candidate_count += 1

            if (
                self._pinch_candidate_count
                >= self.pinch_enter_frames
            ):
                self._pinch_active = True
                self._pinch_release_count = 0

        else:
            self._pinch_candidate_count = 0

        return self._pinch_active

    def _reset_pinch_state(self):

        self._pinch_active = False
        self._pinch_candidate_count = 0
        self._pinch_release_count = 0

    # ======================================================
    # STATE RESET
    # ======================================================


    def _reset_rotation(self):
        self._rotation_x_filter = None
        self._rotation_y_filter = None

    def _reset_tracking_state(self):
        """Reset all gesture state after tracking is lost."""

        self._reset_rotation()

        self._palm_openness_filter = None
        self._smoothed_explosion = None

        self._previous_zoom_ratio = None

        self._open_palm_count = 0
        self._fist_count = 0

        self._active_mode = None
        self._candidate_mode = None
        self._candidate_mode_frames = 0

    @staticmethod
    def _empty_output(hand_count):
        return {
            "hand_count": hand_count,
            "mode": None,
            "explosion": None,
            "zoom_active": False,
            "zoom_ratio": None,
            "rotation_active": False,
            "finger_x": None,
            "finger_y": None,
        }

    # ======================================================
    # EXPLOSION PROCESSING
    # ======================================================


    def _process_explosion(self, hands, output):
        center_a = self.palm_center(hands[0])
        center_b = self.palm_center(hands[1])

        separation = self.distance(center_a, center_b)

        average_width = (
            self.palm_width(hands[0])
            + self.palm_width(hands[1])
        ) / 2.0

        normalized_separation = separation / max(
            average_width, 1e-6
        )

        span = max(
            self.explosion_far - self.explosion_close,
            1e-6,
        )

        raw_value = (
            normalized_separation - self.explosion_close
        ) / span

        raw_value = max(0.0, min(1.0, raw_value))

        if self._smoothed_explosion is None:
            self._smoothed_explosion = raw_value
        else:
            alpha = self.explosion_smoothing
            self._smoothed_explosion += (
                raw_value - self._smoothed_explosion
            ) * alpha

        output["explosion"] = self._smoothed_explosion
        output["mode"] = "two_hand_explosion"

        self._active_mode = "two_hand_explosion"
        self._previous_zoom_ratio = None
        self._reset_rotation()

        self._open_palm_count = 0
        self._fist_count = 0


    # ======================================================
    # OPEN PALM PAUSE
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

            # Confirmed release.
            self._paused = False

            self._pause_release_count = 0
            self._open_palm_frames = 0

            self._active_mode = None
            self._reset_pinch_state()

            self._reset_rotation()

            # Do not activate another gesture on this frame.
            output["paused"] = False

            return True

        # Pause candidate: suppress other gestures
        # immediately, but do not report paused until confirmed.
        if open_palm:

            self._open_palm_frames += 1

            self._reset_rotation()
            self._reset_pinch_state()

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

        if self._active_mode == "pause_candidate":
            self._active_mode = None

        return False

    # ======================================================
    # ROTATION
    # ======================================================

    def _process_rotation(self, landmarks, output):

        if not self.is_index_pointing(landmarks):

            self._reset_rotation()
            self._active_mode = None

            return

        raw_current = self.point(landmarks, 8)
        now = time.monotonic()

        # Establish a fresh baseline when entering rotation.
        if self._active_mode != "rotation":

            self._rotation_x_filter = OneEuroFilter()
            self._rotation_y_filter = OneEuroFilter()

            self.previous_index = raw_current

            self._smoothed_dx = 0.0
            self._smoothed_dy = 0.0

            self._active_mode = "rotation"

            return

        if (
            self._rotation_x_filter is None
            or self._rotation_y_filter is None
            or self.previous_index is None
        ):

            self._rotation_x_filter = OneEuroFilter()
            self._rotation_y_filter = OneEuroFilter()

            self.previous_index = raw_current

            return

        # Filter absolute landmark coordinates before
        # calculating movement.
        current = (
            self._rotation_x_filter.filter(
                raw_current[0],
                now,
            ),
            self._rotation_y_filter.filter(
                raw_current[1],
                now,
            ),
        )

        dx = current[0] - self.previous_index[0]
        dy = current[1] - self.previous_index[1]

        self.previous_index = current

        # Retain the existing secondary smoothing stage.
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
        """
        Select and execute exactly one gesture mode.

        Modes:
            rotation
            zoom
            single_hand_openness
            two_hand_explosion

        Uncertain transitions produce no control command.
        """

        hand_count = len(hands)
        now = time.monotonic()

        output = self._empty_output(hand_count)

        # --------------------------------------------------
        # NO HAND DETECTED
        # --------------------------------------------------

        if hand_count == 0:

            if self._last_hand_seen_at is None:
                return output

            missing_for = (
                now - self._last_hand_seen_at
            )

            if (
                missing_for
                <= self.tracking_loss_grace_seconds
            ):
                self._tracking_was_lost = True
                return output

            self._reset_tracking_state()

            self._last_hand_seen_at = None
            self._tracking_was_lost = True

            return output

        # --------------------------------------------------
        # HAND REACQUISITION
        # --------------------------------------------------

        if self._tracking_was_lost:

            self._reset_tracking_state()

            self._tracking_was_lost = False

        self._last_hand_seen_at = now

        # --------------------------------------------------
        # CLASSIFY THE INTENDED MODE
        # --------------------------------------------------

        if hand_count >= 2:

            desired_mode = "two_hand_explosion"

        else:

            hand = hands[0]

            if self.is_index_pointing(hand):

                desired_mode = "rotation"

            elif self.is_pinch_control(hand):

                desired_mode = "zoom"

            else:

                desired_mode = "single_hand_openness"

        # --------------------------------------------------
        # TEMPORAL MODE CONFIRMATION
        # --------------------------------------------------

        if desired_mode != self._active_mode:

            if desired_mode == self._candidate_mode:

                self._candidate_mode_frames += 1

            else:

                self._candidate_mode = desired_mode
                self._candidate_mode_frames = 1

            # Do not execute the previous or new action while
            # the system is uncertain about the transition.
            if (
                self._candidate_mode_frames
                < self.mode_confirmation_frames
            ):
                return output

            # --------------------------------------------------
            # CONFIRMED MODE TRANSITION
            # --------------------------------------------------

            self._active_mode = desired_mode

            self._candidate_mode = None
            self._candidate_mode_frames = 0

            # Every new mode starts with fresh references.
            self._reset_rotation()

            self._previous_zoom_ratio = None

            self._palm_openness_filter = None
            self._smoothed_explosion = None

        else:

            self._candidate_mode = None
            self._candidate_mode_frames = 0

        # --------------------------------------------------
        # ROTATION
        # --------------------------------------------------

        if self._active_mode == "rotation":

            hand = hands[0]

            if (
                self._rotation_x_filter is None
                or self._rotation_y_filter is None
            ):

                self._rotation_x_filter = OneEuroFilter(
                    min_cutoff=1.2,
                    beta=0.035,
                    derivative_cutoff=1.0,
                )

                self._rotation_y_filter = OneEuroFilter(
                    min_cutoff=1.2,
                    beta=0.035,
                    derivative_cutoff=1.0,
                )

            finger_x = self._rotation_x_filter.filter(
                float(hand[8].x),
                now,
            )

            finger_y = self._rotation_y_filter.filter(
                float(hand[8].y),
                now,
            )

            output["mode"] = "rotation"
            output["rotation_active"] = True

            output["finger_x"] = finger_x
            output["finger_y"] = finger_y

            return output

        # --------------------------------------------------
        # ZOOM
        # --------------------------------------------------

        if self._active_mode == "zoom":

            hand = hands[0]

            ratio = self.pinch_ratio(hand)

            output["mode"] = "zoom"
            output["zoom_active"] = True

            output["zoom_ratio"] = max(
                0.0,
                min(self.zoom_max_ratio, ratio),
            )

            return output

        # --------------------------------------------------
        # SINGLE-HAND EXPLOSION
        # --------------------------------------------------

        if self._active_mode == "single_hand_openness":

            hand = hands[0]

            openness = self.filtered_palm_openness(
                hand
            )

            output["mode"] = "single_hand_openness"

            output["explosion"] = max(
                0.0,
                min(1.0, openness),
            )

            return output

        # --------------------------------------------------
        # TWO-HAND EXPLOSION
        # --------------------------------------------------

        if self._active_mode == "two_hand_explosion":

            self._process_explosion(
                hands[:2],
                output,
            )

            return output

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
    # OPTIONAL CAMERA PREVIEW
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

        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
        capture.set(cv2.CAP_PROP_FPS, 30)
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        return capture

    def _create_landmarker(self):

        options = vision.HandLandmarkerOptions(

            base_options=python.BaseOptions(
                model_asset_path=str(self.model_path)
            ),

            running_mode=vision.RunningMode.VIDEO,

            num_hands=2,

            min_hand_detection_confidence=0.55,
            min_hand_presence_confidence=0.55,
            min_tracking_confidence=0.55,
        )

        return vision.HandLandmarker.create_from_options(
            options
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

            self._emit_status("CAMERA INITIALIZING")

            capture = self._open_camera()
            landmarker = self._create_landmarker()

            self._emit_status("HAND TRACKING ACTIVE")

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

                gestures = self.process_gestures(hands)

                self.gesture_ready.emit(gestures)

                if self.preview_enabled:

                    self.draw_landmarks(frame, hands)
                    self.emit_preview(frame)

                if not hands:

                    self._emit_status("NO HANDS DETECTED")

                else:

                    self._emit_status(
                        f"TRACKING {len(hands)} HAND(S)"
                    )

        except Exception as error:

            self.error_occurred.emit(str(error))

            self._emit_status("HAND TRACKING ERROR")

        finally:

            self._reset_tracking_state()

            self._last_hand_seen_at = None
            self._tracking_was_lost = False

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

            self._emit_status("CAMERA OFF")

    # ======================================================
    # SHUTDOWN
    # ======================================================

    def stop(self, timeout_ms=3000):

        self.requestInterruption()

        if self.isRunning():
            return self.wait(timeout_ms)

        return True
