import base64
import subprocess
import sys

from PySide6.QtCore import QObject, QRunnable, QSettings, QThreadPool, Signal


class _SpeechSignals(QObject):
    failed = Signal(str)


class _SpeechWorker(QRunnable):
    """Run Windows offline text-to-speech outside the GUI thread."""

    def __init__(self, text):
        super().__init__()
        self.text = text
        self.signals = _SpeechSignals()

    def run(self):
        try:
            if sys.platform != "win32":
                raise RuntimeError(
                    "Offline voice announcements are supported on Windows."
                )

            encoded_text = base64.b64encode(
                self.text.encode("utf-8")
            ).decode("ascii")

            script = f"""
$encodedText = '{encoded_text}'
$text = [System.Text.Encoding]::UTF8.GetString(
    [System.Convert]::FromBase64String($encodedText)
)

Add-Type -AssemblyName System.Speech
$synthesizer = New-Object System.Speech.Synthesis.SpeechSynthesizer

try {{
    $synthesizer.Rate = 0
    $synthesizer.Volume = 100
    $synthesizer.Speak($text)
}}
finally {{
    $synthesizer.Dispose()
}}
"""

            encoded_script = base64.b64encode(
                script.encode("utf-16le")
            ).decode("ascii")

            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-EncodedCommand",
                    encoded_script,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

        except Exception as error:
            self.signals.failed.emit(str(error))


class VoiceManager(QObject):
    """
    Controls persistent voice-announcement settings and offline speech.

    Speech runs in a background thread and does not block the GUI.
    """

    enabledChanged = Signal(bool)
    announcementFailed = Signal(str)

    ORGANIZATION = "AircraftEngineHealthMonitoring"
    APPLICATION = "AircraftEngineHealthMonitoring"
    SETTINGS_KEY = "voice/enabled"

    def __init__(self, parent=None):
        super().__init__(parent)

        self.settings = QSettings(
            self.ORGANIZATION,
            self.APPLICATION,
        )

        self.thread_pool = QThreadPool(self)
        self.thread_pool.setMaxThreadCount(1)
        self.thread_pool.setExpiryTimeout(-1)

        self._enabled = self.settings.value(
            self.SETTINGS_KEY,
            False,
            type=bool,
        )

    def is_enabled(self):
        """Return whether voice announcements are enabled."""
        return self._enabled

    def set_enabled(self, enabled):
        """Change and persist the voice-announcement state."""
        enabled = bool(enabled)

        if self._enabled == enabled:
            return

        self._enabled = enabled

        self.settings.setValue(
            self.SETTINGS_KEY,
            self._enabled,
        )
        self.settings.sync()

        self.enabledChanged.emit(self._enabled)

        if not self._enabled:
            self.thread_pool.clear()

    def toggle(self):
        """Toggle voice announcements and return the new state."""
        self.set_enabled(not self._enabled)
        return self._enabled

    def announce(self, text):
        """
        Queue an announcement when voice is enabled.

        Returns False when disabled or when the text is empty.
        Returns True when the announcement is queued.
        """
        if not self._enabled:
            return False

        text = str(text).strip()

        if not text:
            return False

        worker = _SpeechWorker(text)
        worker.signals.failed.connect(
            self.announcementFailed.emit
        )

        self.thread_pool.start(worker)
        return True

    def shutdown(self):
        """Stop queued announcements during application shutdown."""
        self.thread_pool.clear()
        self.thread_pool.waitForDone(3000)
