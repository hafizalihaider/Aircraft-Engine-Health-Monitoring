import time
import wave
import inspect
from pathlib import Path

import numpy as np
from flockspeech import Goldfinch, Junco

OUTPUT = Path("assets/voice_flock")
OUTPUT.mkdir(parents=True, exist_ok=True)

TEXT = (
    "Aircraft engine analysis is complete. "
    "The predicted remaining useful life is one hundred and twenty-five cycles. "
    "Engine health is normal."
)

def benchmark(name, voice_class):
    print(f"\n{'=' * 60}")
    print(f"VOICE: {name}")
    print("=" * 60)

    start = time.perf_counter()
    tts = voice_class()
    load_time = time.perf_counter() - start

    print(f"Model load time: {load_time:.3f}s")

    warmup = np.asarray(tts("System online."), dtype=np.float32)

    if warmup.size == 0:
        raise RuntimeError(f"{name}: warm-up produced empty audio.")

    print("Warm-up: PASS")

    timings = []
    final_audio = None

    for iteration in range(3):
        start = time.perf_counter()
        audio = np.asarray(tts(TEXT), dtype=np.float32)
        elapsed = time.perf_counter() - start

        if audio.size == 0 or not np.isfinite(audio).all():
            raise RuntimeError(f"{name}: invalid audio on iteration {iteration + 1}")

        timings.append(elapsed)
        final_audio = audio

        duration = audio.size / 24000
        print(
            f"Run {iteration + 1}: "
            f"{elapsed:.3f}s | Audio: {duration:.2f}s | "
            f"RTF: {elapsed / duration:.3f}x"
        )

    median_time = float(np.median(timings))
    duration = final_audio.size / 24000
    rtf = median_time / duration

    output_file = OUTPUT / f"{name.lower()}_benchmark.wav"

    pcm = np.clip(final_audio, -1.0, 1.0)
    pcm = (pcm * 32767).astype("<i2")

    with wave.open(str(output_file), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(pcm.tobytes())

    print("\nRESULT")
    print(f"Median synthesis: {median_time:.3f}s")
    print(f"Audio duration: {duration:.2f}s")
    print(f"RTF: {rtf:.3f}x")
    print(f"Output: {output_file.resolve()}")

    return median_time, load_time

print("FLOCK SPEECH — CPU BENCHMARK")
print("Python:", __import__("sys").version)
print("NumPy:", np.__version__)
print("Text:", TEXT)

results = {}

for name, voice_class in [
    ("Goldfinch", Goldfinch),
    ("Junco", Junco),
]:
    results[name] = benchmark(name, voice_class)

print("\n" + "=" * 60)
print("FINAL COMPARISON")
print("=" * 60)

for name, (synthesis, load) in results.items():
    print(f"{name}: load={load:.3f}s, median synthesis={synthesis:.3f}s")

print("\nBoth voice benchmarks completed successfully.")
