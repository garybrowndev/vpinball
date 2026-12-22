"""The sounds of moving parts, made by calculation: no recording is used, so the files are our own and may go anywhere.

    python make_motor_sounds.py            writes sound-sets/made/*.wav (the same bytes every time)
    python make_motor_sounds.py --check    the files are what this script makes, loop without a click and have the level they should

The files, and what sound-sets/made.json calls them:
    motor_run / _start / _stop              a 24 V gear motor, 12 turns a minute behind its gears: a crypt door, a ramp lift, a diverter
    motor_small_run / _start / _stop        a 5 V mini gear motor: a turret, a small figure
    clunk_on / clunk_off                    a coil pulls a lid or a flap against its stop, and lets it fall back

How a gear motor is made here. The motor turns with r(t), 1 = full speed. What is heard comes in step with it:
    shaft       its unbalance, at the shaft's turns per second
    commutator  the current's ripple, a whole number of pulses per turn
    gears       a tone at teeth x turns for each pair of wheels, with overtones, swelling once per turn of the slower wheel (no wheel is quite round)
    brushes     noise, stronger where the wheels mesh
and the sheet metal it hangs on makes some of it louder. The running sound is a loop: every tone fits it a whole number of times and the noise is made on a
circle, so its end runs into its start. Start and stop are the same motor with r(t) going up or down, plus the tick of the gears taking up their play.
A clunk is a hammer blow on a few ringing parts: steel (short, high), the playfield's wood (low, a little longer), and one small bounce.

All numbers are estimates: typical small motors, not a measurement of a machine. To change a voice, change its numbers and run the script again.
"""
import os
import sys
import wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'sound-sets', 'made')
HZ = 22050
LOOP = 2.0                       # seconds: every tone below is a multiple of 1/LOOP = 0.5 Hz
PEAK = {'run': -6.0, 'clunk_on': -3.0, 'clunk_off': -6.0}   # dB, the file's highest point; how loud it plays is made.json's "volume"

VOICES = {
    # turns per second of the motor; pulses per turn; pairs of wheels: teeth, the turns of the wheel that has them, strength; noise: band (Hz) and strength;
    # body: what the bracket and the wood make louder: (Hz, how wide, times)
    'motor': {'shaft': 62, 'shaft_level': .35, 'pulses': 10, 'pulse_level': .30,
              'gears': [(14, 62, .55), (12, 15.5, .60), (11, 4, .25)], 'noise': (350, 4200, .22), 'body': [(210, 90, 2.2), (430, 160, 1.6), (900, 300, 1.3)],
              'swell': [(15.5, .22), (4, .18)], 'up': .045, 'down': .055},
    'motor_small': {'shaft': 150, 'shaft_level': .15, 'pulses': 6, 'pulse_level': .40,
                    'gears': [(10, 150, .60), (12, 37.5, .35), (12, 9.5, .15)], 'noise': (1200, 7500, .30), 'body': [(700, 300, 1.4), (1600, 500, 1.5)],
                    'swell': [(37.5, .20), (9.5, .22)], 'up': .025, 'down': .035},
}
STEEL = [(412, .030, .8), (985, .022, .9), (1730, .015, .7), (2660, .010, .55), (4110, .006, .4)]    # Hz, seconds to 1/e, strength
WOOD = [(92, .070, 1.0), (163, .055, .9), (241, .040, .6)]


def db(v):
    return 20 * np.log10(max(float(v), 1e-9))


def body(f, v):
    return 1 + sum((g - 1) * np.exp(-((f - c) / w) ** 2) for c, w, g in v['body'])


def tones(v, rng):
    """[(turns per second of the source x multiple = Hz, strength, phase)]"""
    out = [(v['shaft'] * k, v['shaft_level'] / k ** 1.5) for k in (1, 2, 3)]
    out += [(v['shaft'] * v['pulses'] * k, v['pulse_level'] / k ** 1.3) for k in (1, 2, 3)]
    for teeth, turns, s in v['gears']:
        out += [(teeth * turns * k, s / k ** 1.2) for k in (1, 2, 3, 4)]
    return [(f, s * body(f, v), rng.uniform(0, 2 * np.pi)) for f, s in out if f < HZ * .45]


def noise(n, band, rng):
    """noise on a circle: its end runs into its start"""
    f = np.fft.rfftfreq(n, 1 / HZ)
    lo, hi = band
    a = 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / hi) ** 4)
    a[0] = 0
    x = np.fft.irfft(a * np.exp(2j * np.pi * rng.random(len(f))) * np.sqrt(np.maximum(f, 1) / lo) ** -1, n)
    return x / x.std()


def turning(v, r, seed):
    """the motor while it turns with r(t), 1 = full speed. For the loop r is 1 all the way"""
    rng = np.random.default_rng(seed)
    n = len(r)
    turned = np.cumsum(r) / HZ - r[0] / HZ                        # seconds at full speed so far: what every wheel's angle goes by
    x = np.zeros(n)
    wob = .35 * np.sin(2 * np.pi * v['swell'][1][0] * turned)     # the tones waver a little with the slow wheel
    for f, s, p in tones(v, rng):
        x += s * np.sin(2 * np.pi * f * turned + p + wob * f / 800)
    sw = 1 + sum(d * np.sin(2 * np.pi * f * turned + rng.uniform(0, 6)) for f, d in v['swell'])
    teeth, turns, _ = v['gears'][0]
    mesh = 1 + .5 * np.sin(2 * np.pi * teeth * turns / 7 * turned) if (teeth * turns / 7 * LOOP) % 1 == 0 else 1
    lo, hi, s = v['noise']
    return (x * sw + s * 2.2 * noise(n, (lo, hi), rng) * sw * mesh) * r ** 1.2


def tick(n, at, strength, seed):
    """the gears take up their play: a small hard click"""
    rng, t = np.random.default_rng(seed), (np.arange(n) - int(at * HZ)) / HZ
    on = t >= 0
    x = sum(s * np.sin(2 * np.pi * f * t) * np.exp(-np.maximum(t, 0) / d) for f, d, s in ((940, .009, .8), (2150, .006, 1.), (3700, .003, .6)))
    return on * (x + rng.normal(0, .5, n) * np.exp(-np.maximum(t, 0) / .0015)) * strength


def motor(name):
    v, seed = VOICES[name], sum(map(ord, name))
    run = turning(v, np.ones(int(LOOP * HZ)), seed)
    scale = 10 ** (PEAK['run'] / 20) / np.abs(run).max()
    # start: up to speed, then it fades while the script fades the loop in (spike2-sounds.vbs BldSndMotor: 60 to 160 ms)
    n = int(.22 * HZ); t = np.arange(n) / HZ
    r = 1 - .85 * np.exp(-t / v['up'])
    start = turning(v, r, seed + 1) * scale * np.clip((.20 - t) / .12, 0, 1) * np.clip(t / .004, 0, 1)
    start += tick(n, .004, .55 * 10 ** (PEAK['run'] / 20), seed + 2)
    # stop: from full speed to nothing, and the gears settle
    n = int(.34 * HZ); t = np.arange(n) / HZ
    r = np.exp(-(t / (v['down'] * 1.6)) ** 1.4)
    stop = turning(v, np.maximum(r, 1e-3), seed + 3) * scale * np.clip(t / .012, 0, 1)
    stop += tick(n, v['down'] * 2.6, .28 * 10 ** (PEAK['run'] / 20), seed + 4)
    return {'run': run * scale, 'start': start * fade(start), 'stop': stop * fade(stop)}


def fade(x, s=.02):
    return np.clip((len(x) - 1 - np.arange(len(x))) / (s * HZ), 0, 1)


def blow(t, hard, steel, wood, rng):
    q = np.maximum(t, 0)
    x = sum(steel * s * np.sin(2 * np.pi * f * q) * np.exp(-q / d) for f, d, s in STEEL)
    x = x + sum(wood * s * np.sin(2 * np.pi * f * q) * np.exp(-q / d) for f, d, s in WOOD)
    x = x + hard * rng.normal(0, 1, len(t)) * np.exp(-q / .0018)
    return (t >= 0) * x * np.clip(q / .0004, 0, 1)


def clunk(name):
    rng = np.random.default_rng(len(name) * 97)
    n = int(.38 * HZ); t = np.arange(n) / HZ
    if name == 'clunk_on':      # the coil's plunger hits its stop, bounces once
        x = blow(t - .001, .9, .75, 1.3, rng) + .28 * blow(t - .031, .5, .6, .9, rng)
    else:                       # nothing pulls any more: a spring or its weight brings it back, softer and in two taps
        x = blow(t - .001, .3, .35, 1.2, rng) + .45 * blow(t - .046, .25, .4, 1., rng)
    x = np.tanh(x / np.abs(x).max() * 1.4)                        # the wood gives a little: no needle at the start
    return x / np.abs(x).max() * 10 ** (PEAK[name] / 20) * fade(x, .06)


def make():
    out = {f'{m}_{k}': x for m in VOICES for k, x in motor(m).items()}
    out.update({k: clunk(k) for k in ('clunk_on', 'clunk_off')})
    return {k: np.round(np.clip(x, -1, 1) * 32767).astype('<i2') for k, x in out.items()}


def read(path):
    with wave.open(path, 'rb') as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, HZ), path
        return np.frombuffer(w.readframes(w.getnframes()), '<i2')


def check(files):
    bad = []
    for k, x in files.items():
        p = os.path.join(OUT, k + '.wav')
        same = os.path.isfile(p) and len(read(p)) == len(x) and np.abs(read(p).astype(int) - x).max() <= 1
        y, say = x / 32767., []
        if not same:
            say.append('the file is not what this script makes: run it without --check')
        if k.endswith('_run'):   # the step from the last sample to the first is no bigger than the steps inside
            jump, inside = abs(y[0] - y[-1]), np.abs(np.diff(y)).max()
            if jump > inside:
                say.append('the loop clicks: step %.3f, inside at most %.3f' % (jump, inside))
        elif max(abs(y[0]), abs(y[-1])) > .01:
            say.append('starts or ends with a click')
        rms = np.sqrt((y ** 2).mean())
        print('%-4s %-18s %.2f s  peak %5.1f dB  mean %5.1f dB  %6d bytes  %s' % ('BAD' if say else 'ok', k, len(y) / HZ, db(np.abs(y).max()), db(rms), 2 * len(y) + 44, '; '.join(say)))
        bad += say
    return bad


if __name__ == '__main__':
    files = make()
    if sys.argv[1:] == []:
        os.makedirs(OUT, exist_ok=True)
        for k, x in files.items():
            with wave.open(os.path.join(OUT, k + '.wav'), 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(HZ); w.writeframes(x.tobytes())
        print('wrote', OUT)
    elif sys.argv[1:] != ['--check']:
        raise SystemExit(__doc__)
    sys.exit(1 if check(files) else 0)
