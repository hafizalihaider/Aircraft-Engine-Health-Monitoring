import json
import sys
import time

import numpy as np
import sounddevice as sd
from flockspeech import Junco


THREADS = 2
SPEECH_SPEED = 1.4


def emit(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def play_announcement(voice, text):
    synthesis_started = time.perf_counter()
    audio_chunks = iter(voice.stream(text, speed=SPEECH_SPEED))

    first_chunk = next(audio_chunks, None)

    if first_chunk is None:
        emit({"status": "ok"})
        return

    synthesis_ms = (time.perf_counter() - synthesis_started) * 1000

    with sd.OutputStream(
        samplerate=voice.sample_rate,
        channels=1,
        dtype="float32",
    ) as output_stream:

        emit({
            "status": "speaking",
            "synthesis_ms": synthesis_ms,
        })

        first_audio = np.asarray(
            first_chunk,
            dtype=np.float32,
        ).reshape(-1, 1)

        if first_audio.size:
            output_stream.write(first_audio)

        for chunk in audio_chunks:
            audio = np.asarray(
                chunk,
                dtype=np.float32,
            ).reshape(-1, 1)

            if audio.size:
                output_stream.write(audio)

    emit({"status": "ok"})


def main():
    try:
        voice = Junco(threads=THREADS)
    except Exception as error:
        emit({
            "status": "error",
            "message": f"Junco initialization failed: {error}",
        })
        return 1

    emit({"status": "ready"})

    for line in sys.stdin:
        try:
            request = json.loads(line)
            text = str(request.get("text", "")).strip()

            if not text:
                emit({
                    "status": "error",
                    "message": "Speech request text is empty.",
                })
                continue

            play_announcement(voice, text)

        except Exception as error:
            emit({
                "status": "error",
                "message": f"Junco playback failed: {error}",
            })

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

