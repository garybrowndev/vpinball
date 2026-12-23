#!/usr/bin/env python3
# license:GPLv3+
"""Calculates the five sounds of the Ball History trainer. No recordings and no samples: every value comes from
the formulas below, so the sounds are free of other people's rights. Same input, same bytes.

  python trainer_sounds.py [folder]     writes the .wav files, by default next to this script
"""
import math, pathlib, random, struct, sys, wave

RATE = 44100


def silence(seconds):
    return [0.0] * int(RATE * seconds)


def tone(out, start, freq, seconds, level, decay, partials=((1, 1.0),), attack=0.004, glide=1.0):
    """Adds a note that starts at once and dies away. glide: end pitch divided by start pitch."""
    n, first = int(RATE * seconds), int(RATE * start)
    phase = 0.0
    for i in range(min(n, len(out) - first)):
        t = i / RATE
        phase += 2 * math.pi * freq * glide ** (t / seconds) / RATE
        env = min(1.0, t / attack) * math.exp(-t / decay) * min(1.0, (n - i) / (0.012 * RATE))
        out[first + i] += level * env * sum(a * math.sin(phase * k) * math.exp(-t * (k - 1) * 3) for k, a in partials)


def knock(out, start, freq, level, rng):
    """A dry wooden tick: two short resonances and a breath of noise."""
    first, last = int(RATE * start), 0.0
    for i in range(min(int(RATE * 0.07), len(out) - first)):
        t = i / RATE
        last += 0.35 * (rng.uniform(-1, 1) - last)
        out[first + i] += level * min(1.0, t / 0.0008) * (0.75 * math.sin(2 * math.pi * freq * t) * math.exp(-t / 0.011) + 0.35 * math.sin(2 * math.pi * freq * 2.71 * t) * math.exp(-t / 0.005) + 0.5 * last * math.exp(-t / 0.004))


BELL = ((1, 1.0), (2, 0.38), (3, 0.16), (4.2, 0.07))
REED = ((1, 1.0), (2, 0.30), (3, 0.34), (5, 0.12))


def ready_set():
    s = silence(0.6)
    tone(s, 0.0, 523.25, 0.55, 1.0, 0.14, BELL)
    return s, 0.33


def go():
    s = silence(0.95)
    tone(s, 0.0, 1046.5, 0.9, 1.0, 0.26, BELL)
    tone(s, 0.0, 523.25, 0.9, 0.5, 0.30, BELL)
    return s, 0.34


def passed():
    s = silence(1.0)
    for i, f in enumerate((523.25, 659.26, 783.99, 1046.5)):
        tone(s, 0.09 * i, f, 1.0 - 0.09 * i, 0.8, 0.16 if i < 3 else 0.30, BELL)
    return s, 0.50


def failed():
    s = silence(1.0)
    tone(s, 0.0, 311.13, 0.34, 0.9, 0.22, REED, attack=0.012)
    tone(s, 0.28, 207.65, 0.70, 1.0, 0.30, REED, attack=0.012, glide=0.84)
    return s, 0.45


def time_low():
    s, rng = silence(3.92), random.Random(1)
    for i in range(20):
        knock(s, 0.2 * i, 1250 if i % 2 == 0 else 930, 0.75 + 0.25 * i / 19, rng)
    return s, 0.60


def write(path, samples, peak):
    top = max(map(abs, samples))
    data = b"".join(struct.pack("<h", round(v / top * peak * 32767)) for v in samples)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE), w.writeframes(data)


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent
    for name, make in (("countdownreadyset", ready_set), ("countdowngo", go), ("pass", passed), ("fail", failed), ("timelow", time_low)):
        write(folder / f"{name}.wav", *make())
        print("wrote", folder / f"{name}.wav")
