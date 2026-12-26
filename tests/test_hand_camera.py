
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.hand_gesture_controller import HandGestureWorker


# --------------------------------------------------
# Application
# --------------------------------------------------

app = QApplication(sys.argv)

window = QWidget()
window.setWindowTitle("Hand Gesture Camera Test")
window.resize(1000, 650)

layout = QVBoxLayout(window)

preview = QLabel("WAITING FOR CAMERA")
preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
preview.setMinimumSize(800, 450)

preview.setStyleSheet("""
    QLabel {
        background-color: #17212B;
        color: white;
        border: 1px solid #34495E;
        border-radius: 10px;
        font-size: 18px;
    }
""")

status = QLabel("INITIALIZING")
gesture = QLabel("NO GESTURE DETECTED")

status.setAlignment(Qt.AlignmentFlag.AlignCenter)
gesture.setAlignment(Qt.AlignmentFlag.AlignCenter)

layout.addWidget(preview)
layout.addWidget(status)
layout.addWidget(gesture)


# --------------------------------------------------
# Model and camera
# --------------------------------------------------

MODEL_PATH = (
    PROJECT_ROOT
    / "assets"
    / "gestures"
    / "hand_landmarker.task"
)

if not MODEL_PATH.is_file():
    raise FileNotFoundError(
        f"Hand Landmarker model not found: {MODEL_PATH}"
    )

worker = HandGestureWorker(
    model_path=MODEL_PATH,
    camera_index=0,
)


# --------------------------------------------------
# Signal handlers
# --------------------------------------------------

def update_preview(image):

    preview.setPixmap(
        QPixmap.fromImage(image).scaled(
            preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    )


def update_gesture(data):

    gesture.setText(
        f"Gesture Data: {data}"
    )


def update_status(message):

    status.setText(message)

    print("[STATUS]", message)


def show_error(message):

    status.setText(f"ERROR: {message}")

    print("[ERROR]", message)


worker.preview_ready.connect(update_preview)
worker.status_changed.connect(update_status)
worker.gesture_ready.connect(update_gesture)
worker.error_occurred.connect(show_error)


# --------------------------------------------------
# Shutdown
# --------------------------------------------------

def shutdown():

    print("[TEST] Stopping camera worker...")

    if not worker.stop(3000):
        print("[ERROR] Worker did not stop within 3 seconds.")

    else:
        print("[TEST] Camera worker stopped.")


app.aboutToQuit.connect(shutdown)


# --------------------------------------------------
# Start
# --------------------------------------------------

window.show()

print("[TEST] Starting hand gesture controller...")

worker.start()

sys.exit(app.exec())
