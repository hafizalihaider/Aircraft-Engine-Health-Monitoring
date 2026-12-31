import heapq
import json
import subprocess
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal


class VoiceManager(QObject):
    """Persistent offline Junco speech manager with a managed queue."""

    enabledChanged = Signal(bool)
    announcementFailed = Signal(str)
    speakingChanged = Signal(bool)

    ORGANIZATION = "AircraftEngineHealthMonitoring"
    APPLICATION = "AircraftEngineHealthMonitoring"
    SETTINGS_KEY = "voice/enabled"

    def __init__(self, parent=None):
        super().__init__(parent)

        self.settings = QSettings(
            self.ORGANIZATION,
            self.APPLICATION,
        )

        self._enabled = True
        self.settings.setValue(self.SETTINGS_KEY, True)
        self.settings.sync()

        root = Path(__file__).resolve().parents[1]

        self._python = root / ".venv_voice_flock" / "Scripts" / "python.exe"
        self._worker_script = root / "src" / "flock_speech_worker.py"

        self._process = None
        self._process_lock = threading.Lock()

        self._condition = threading.Condition()
        self._queue = []
        self._queued_texts = set()
        self._sequence = 0

        self._closing = False
        self._speaking = False
        self._active_text = None
        self._active_priority = 0
        self._interrupt_requested = False

        # Start the speech thread immediately. Junco initialization
        # happens in the background, independently of GUI startup.
        self._thread = threading.Thread(
            target=self._run,
            name="JuncoSpeechManager",
            daemon=True,
        )
        self._thread.start()

    def is_enabled(self):
        return self._enabled

    def set_enabled(self, enabled):
        enabled = bool(enabled)

        if self._enabled == enabled:
            return

        self._enabled = enabled

        self.settings.setValue(self.SETTINGS_KEY, self._enabled)
        self.settings.sync()

        if not self._enabled:
            with self._condition:
                self._queue.clear()
                self._queued_texts.clear()
                self._condition.notify_all()

            # Termination unblocks the manager if it is waiting for
            # synthesis or playback output from the subprocess.
            self._terminate_process()
            self._set_speaking(False)

        self.enabledChanged.emit(self._enabled)

    def toggle(self):
        self.set_enabled(not self._enabled)
        return self._enabled

    def announce(self, text, priority=0):
        if not self._enabled or self._closing:
            return False

        text = str(text).strip()

        if not text:
            return False

        try:
            priority = int(priority)
        except (TypeError, ValueError):
            priority = 0

        with self._condition:
            if self._closing or not self._enabled:
                return False

            if text in self._queued_texts:
                return False

            self._sequence += 1
            self._queued_texts.add(text)

            heapq.heappush(
                self._queue,
                (-priority, self._sequence, time.perf_counter(), text),
            )

            self._condition.notify()

        return True

    def cancel_pending(self, prefixes=None, contains=None):
        """Discard matching routine announcements; preserve critical alerts."""

        if isinstance(prefixes, str):
            prefixes = (prefixes,)
        elif prefixes is not None:
            prefixes = tuple(prefixes)

        if isinstance(contains, str):
            contains = (contains,)
        elif contains is not None:
            contains = tuple(contains)

        with self._condition:
            retained = []
            count = 0
            cancel_all = prefixes is None and contains is None

            for item in self._queue:
                message = item[3]
                matches_prefix = (
                    prefixes is not None
                    and message.startswith(prefixes)
                )
                matches_content = (
                    contains is not None
                    and any(fragment in message for fragment in contains)
                )

                matches = cancel_all or matches_prefix or matches_content
                protected_alert = -item[0] >= 8

                if matches and not protected_alert:
                    count += 1
                else:
                    retained.append(item)

            self._queue = retained
            heapq.heapify(self._queue)
            self._queued_texts = {
                item[3] for item in self._queue
            }

            self._condition.notify_all()

        return count

    def interrupt_current(self, contains=None):
        """Interrupt routine active speech matching the supplied text."""

        with self._condition:
            if self._active_text is None:
                return False

            if contains is not None and contains not in self._active_text:
                return False

            # Priority 8+ contains warnings and failures; never interrupt it.
            if self._active_priority >= 8:
                return False

            self._interrupt_requested = True
            self._condition.notify_all()

        # Termination deliberately does not acquire _process_lock:
        # _speak may be blocked waiting for the subprocess output.
        self._terminate_process()
        return True

    def _take_interrupt_request(self):
        with self._condition:
            requested = self._interrupt_requested
            self._interrupt_requested = False
            return requested

    def _terminate_process(self):
        """Terminate the current Junco process without taking its I/O lock."""

        process = self._process

        if process is None or process.poll() is not None:
            return

        try:
            process.terminate()
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
                process.wait(timeout=2)
            except Exception:
                pass
        except Exception:
            pass

    def _start_process(self):
        if self._process is not None and self._process.poll() is None:
            return

        if not self._python.is_file():
            raise FileNotFoundError(
                f"Isolated Junco environment not found: {self._python}"
            )

        if not self._worker_script.is_file():
            raise FileNotFoundError(
                f"Junco worker script not found: {self._worker_script}"
            )

        process = subprocess.Popen(
            [str(self._python), "-u", str(self._worker_script)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        self._process = process
        response = process.stdout.readline()

        if not response:
            process.terminate()

            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

            self._process = None
            raise RuntimeError(
                "Junco process exited during initialization."
            )

        try:
            result = json.loads(response)
        except json.JSONDecodeError as error:
            process.terminate()

            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

            self._process = None

            raise RuntimeError(
                "Invalid Junco initialization response."
            ) from error

        if result.get("status") != "ready":
            message = result.get(
                "message",
                "Junco initialization failed.",
            )

            process.terminate()

            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

            self._process = None
            raise RuntimeError(message)

    def _speak(self, text, enqueued_at):
        queue_wait_ms = (time.perf_counter() - enqueued_at) * 1000

        with self._process_lock:
            if self._closing or not self._enabled:
                return

            if self._take_interrupt_request():
                return

            self._start_process()

            # Covers interruption racing with Junco process startup.
            if self._take_interrupt_request():
                self._terminate_process()
                return

            process = self._process

            process.stdin.write(
                json.dumps(
                    {"text": text},
                    ensure_ascii=False,
                ) + "\n"
            )
            process.stdin.flush()

            while True:
                response = process.stdout.readline()

                if not response:
                    if self._process is process:
                        self._process = None

                    if self._take_interrupt_request():
                        self._set_speaking(False)
                        return

                    raise RuntimeError(
                        "Junco speech process stopped unexpectedly."
                    )

                try:
                    result = json.loads(response)
                except json.JSONDecodeError as error:
                    raise RuntimeError(
                        "Invalid Junco speech response."
                    ) from error

                status = result.get("status")

                if status == "speaking":
                    synthesis_ms = float(result.get("synthesis_ms", 0))
                    total_ms = (time.perf_counter() - enqueued_at) * 1000

                    print(
                        "[VOICE TIMING] "
                        f"queue={queue_wait_ms:.0f}ms, "
                        f"synthesis={synthesis_ms:.0f}ms, "
                        f"total_to_playback={total_ms:.0f}ms",
                        flush=True,
                    )

                    self._set_speaking(True)
                    continue

                if status == "ok":
                    self._set_speaking(False)
                    return

                if status == "interrupted":
                    self._set_speaking(False)
                    return

                if status == "error":
                    self._set_speaking(False)
                    raise RuntimeError(
                        result.get(
                            "message",
                            "Junco speech failed.",
                        )
                    )

                raise RuntimeError(
                    f"Unexpected Junco worker status: {status}"
                )

    def _set_speaking(self, speaking):
        speaking = bool(speaking)

        if self._speaking == speaking:
            return

        self._speaking = speaking
        self.speakingChanged.emit(speaking)

    def _run(self):
        # Warm the persistent Junco process before the first
        # application announcement is requested.
        try:
            with self._process_lock:
                if not self._closing:
                    self._start_process()
        except Exception:
            # Initialization is retried when an announcement arrives.
            pass

        while True:
            with self._condition:
                while not self._queue and not self._closing:
                    self._condition.wait()

                if self._closing:
                    break

                negative_priority, _, enqueued_at, text = heapq.heappop(
                    self._queue
                )
                self._queued_texts.discard(text)
                self._active_text = text
                self._active_priority = -negative_priority

            if not self._enabled:
                with self._condition:
                    self._active_text = None
                    self._active_priority = 0
                continue

            try:
                self._speak(text, enqueued_at)
            except Exception as error:
                self._set_speaking(False)

                # Disabling voice intentionally terminates the process.
                # Do not report that expected cancellation as a failure.
                if self._enabled and not self._closing:
                    self.announcementFailed.emit(str(error))
            finally:
                with self._condition:
                    self._active_text = None
                    self._active_priority = 0
                    self._interrupt_requested = False

        self._set_speaking(False)

    def shutdown(self):
        with self._condition:
            if self._closing:
                return

            self._closing = True
            self._queue.clear()
            self._condition.notify_all()

        # Termination unblocks a worker waiting for process output.
        self._terminate_process()

        self._thread.join(timeout=3)

        if self._thread.is_alive():
            self._terminate_process()
            self._thread.join(timeout=2)

        process = self._process
        self._process = None

        if process is not None and process.poll() is None:
            try:
                process.kill()
                process.wait(timeout=2)
            except Exception:
                pass
