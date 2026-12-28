"""Original music and sound effects for Episode 3, synthesized with the standard library.

Run from the workspace folder:  python3 episode-3/soundtrack.py  ->  episode-3/soundtrack.wav
Times match the beats in animate.py.
"""
import array
import math
import os
import random
import wave

RATE = 44100
LENGTH = 25.0
MIX = [0.0] * int(RATE * LENGTH)
RND = random.Random(3)


def add(start, dur, fn, vol):
    """Mix fn(seconds since start) into the track, with a short fade at both ends."""
    first = int(start * RATE)
    n = int(dur * RATE)
    for i in range(n):
        j = first + i
        if 0 <= j < len(MIX):
            x = i / RATE
            fade = min(1.0, x / 0.004, (dur - x) / 0.02)
            MIX[j] += fn(x) * vol * max(0.0, fade)


def hz(note):
    """'C5', 'F#4' -> frequency."""
    semis = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    step = semis[note[0]] + (1 if "#" in note else 0)
    return 440 * 2 ** ((step + 12 * (int(note[-1]) - 4)) / 12)


def bell(start, note, vol=0.16, dur=1.1):
    f = hz(note)
    add(start, dur, lambda x: math.exp(-4 * x) * (math.sin(2 * math.pi * f * x)
        + 0.35 * math.exp(-6 * x) * math.sin(2 * math.pi * f * 3.01 * x)
        + 0.2 * math.sin(2 * math.pi * f * 2 * x)), vol)


def pluck(start, note, vol=0.2, dur=0.45):
    f = hz(note)
    add(start, dur, lambda x: math.exp(-11 * x) * (math.sin(2 * math.pi * f * x)
        + 0.4 * math.sin(2 * math.pi * f * 2 * x) + 0.15 * math.sin(2 * math.pi * f * 3 * x)), vol)


def pad(start, dur, notes, vol=0.05):
    for note in notes:
        f = hz(note)
        add(start, dur, lambda x, f=f: math.sin(2 * math.pi * f * x + 0.8 * math.sin(2 * math.pi * 4.5 * x) * 0.15)
            * min(1.0, x / 0.4, (dur - x) / 0.5), vol)


def glide(start, dur, f0, f1, vol, curve=1.0, wobble=0.0, decay=0.0):
    """A sine whose pitch slides from f0 to f1."""
    phase = [0.0]

    def fn(x):
        u = (x / dur) ** curve
        f = (f0 + (f1 - f0) * u) * (1 + wobble * math.sin(2 * math.pi * 22 * x))
        phase[0] += 2 * math.pi * f / RATE
        return math.sin(phase[0]) * math.exp(-decay * x)

    add(start, dur, fn, vol)


def noise(start, dur, vol, smooth=0.0, decay=8.0, attack=0.0):
    state = [0.0]

    def fn(x):
        state[0] = state[0] * smooth + (RND.random() * 2 - 1) * (1 - smooth)
        rise = min(1.0, x / attack) if attack else 1.0
        return state[0] * math.exp(-decay * max(0.0, x - attack)) * rise

    add(start, dur, fn, vol)


def music():
    # Opening: a gentle music-box circus tune.
    for i, note in enumerate(("E5", "G5", "C6", "G5", "A5", "F5", "D5", "G5")):
        bell(0.05 + i * 0.36, note, 0.07 if 0.4 < i * 0.36 < 1.3 else 0.12)
    for t, chord in ((0.0, ("C3", "E3", "G3")), (3.0, ("F3", "A3", "C4"))):
        pad(t, 3.0, chord)
    for i, note in enumerate(("A5", "C6", "F5", "A5", "G5", "E5")):
        bell(4.3 + i * 0.3, note, 0.09)
    # The shadow: low and creeping.
    pad(6.0, 4.2, ("C3", "D#3", "F#3"), 0.07)
    for i in range(10):
        pluck(6.0 + i * 0.4, ("C2", "C#2")[i % 2], 0.3, 0.35)
    # It was only a mouse: a tiptoeing tune.
    for i, note in enumerate(("C5", "E5", "G5", "E5", "F5", "A5", "G5", "C6")):
        pluck(11.0 + i * 0.25, note)
    pad(13.0, 1.0, ("G3", "B3", "D4"))
    pad(15.0, 1.6, ("A3", "C4", "E4"), 0.04)
    # The job offer: warm and hopeful.
    for i, chord in enumerate((("C3", "E3", "G3"), ("A2", "C3", "E3"), ("F3", "A3", "C4"), ("G3", "B3", "D4"))):
        pad(16.4 + i * 1.05, 1.15, chord, 0.06)
    for i, note in enumerate(("E5", "G5", "C6", "B5", "A5", "C6", "A5", "F5", "G5", "B5", "D6")):
        bell(16.5 + i * 0.36, note, 0.09)
    pad(20.6, 2.4, ("C4", "E4", "G4", "C5"), 0.04)
    # End card.
    for i, note in enumerate(("C5", "E5", "G5", "C6", "E6")):
        bell(23.4 + i * 0.13, note, 0.14, 1.5)
    bell(24.3, "D6", 0.07, 0.7)


def effects():
    # The ringmaster's whistle: two shrill trills.
    for start, dur in ((0.6, 0.18), (0.85, 0.42)):
        glide(start, dur, 2350, 2420, 0.22, wobble=0.035)
        noise(start, dur, 0.05, smooth=0.2, decay=1.0)
    glide(1.08, 0.4, 260, 720, 0.2, curve=0.6, wobble=0.04)    # both jump
    noise(1.7, 0.25, 0.35, smooth=0.97, decay=14)              # landing
    noise(3.3, 0.9, 0.4, smooth=0.9, decay=3, attack=0.45)     # whoosh into the ear
    glide(3.35, 0.8, 420, 1100, 0.1)
    bell(4.2, "C6", 0.1, 0.4)
    t = 4.75
    while t < 13.1:                                            # tiny rain
        f = 1300 + RND.random() * 900
        glide(t, 0.07, f, f * 1.5, 0.055, decay=40)
        t += 0.14 + RND.random() * 0.16
    for i in range(5):                                         # looming footsteps
        noise(6.0 + i * 0.8, 0.3, 0.7, smooth=0.99, decay=13)
        glide(6.0 + i * 0.8, 0.3, 95, 55, 0.3, decay=10)
    glide(9.9, 0.8, 900, 170, 0.18, curve=0.7, wobble=0.02)    # shadow shrinks
    glide(10.58, 0.1, 300, 1500, 0.3)                          # pop
    for i in range(6):                                         # little boots
        noise(11.15 + i * 0.285, 0.06, 0.25, smooth=0.6, decay=60)
    glide(13.82, 0.16, 500, 620, 0.1)                          # "hic..."
    glide(14.0, 0.14, 380, 1250, 0.35, curve=2)                # "...cup!"
    noise(14.06, 0.12, 0.5, smooth=0.1, decay=25)              # crackle
    noise(14.12, 1.6, 1.3, smooth=0.985, decay=2.6, attack=0.08)  # thunder
    for i, note in enumerate(("G5", "C6", "E6")):              # star badge appears
        bell(17.0 + i * 0.08, note, 0.07, 0.8)
    for t in (19.1, 19.5):                                     # nods
        pluck(t, "G4", 0.22)
    noise(20.0, 0.7, 0.2, smooth=0.8, decay=2, attack=0.4)
    for i, note in enumerate(("C6", "E6", "G6", "C7")):        # pinned
        bell(20.65 + i * 0.07, note, 0.09, 0.9)
    for i, note in enumerate(("C5", "D5", "E5", "F5", "G5", "A5", "B5", "C6")):  # rainbow
        pluck(20.85 + i * 0.08, note, 0.12)
    t = 21.6
    while t < 22.4:                                            # drum roll, spotlight
        noise(t, 0.05, 0.12 + 0.4 * (t - 21.6), smooth=0.5, decay=60)
        t += 0.045
    noise(22.42, 0.5, 0.4, smooth=0.7, decay=9)                # cymbal
    glide(22.55, 0.14, 430, 190, 0.35)                         # gulp
    glide(22.72, 0.16, 170, 300, 0.3)
    glide(23.7, 0.12, 600, 1200, 0.15)                         # card pops in


def main():
    music()
    effects()
    peak = max(abs(v) for v in MIX)
    for i in range(int(0.6 * RATE)):                           # fade out
        MIX[-1 - i] *= i / (0.6 * RATE)
    data = array.array("h", (int(v / peak * 0.89 * 32767) for v in MIX))
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "soundtrack.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())
    print(f"{path}: {len(data) / RATE:.1f} s")


if __name__ == "__main__":
    main()
