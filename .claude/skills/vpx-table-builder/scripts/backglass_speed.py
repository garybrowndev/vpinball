"""What does a backglass with speaker lights cost? A test copy of a built table that shows all cases in one run, for Measure-Speed.ps1 -Plan.

    python -X utf8 backglass_speed.py make   <backglass.json> <build folder> <new build folder> <lamps.npz> [--other '{"look": {...}, ...}'] [--block 6900]
    python -X utf8 backglass_speed.py report <speed-<Tag> folder>

Four cases: "none" no backglass, "still" the picture with its spots dark, "lights" with backglass.json's values, "other" with --other's
values in their place (the way it was before, a cheaper way). Why in one run: the 99 % mark of one and the same table moves by up to 0.5 ms
from one 25 s stretch to the next (VPMU's 60 LCD pictures a second drift against the 144 frames), so two runs compared show mostly that.
Here the scene stands still (speed_pack.py's base: all lamps lit, one ball on a circle), the cases take turns, and a recording of the ROM's
speaker lamps feeds the script the real changes. "none" comes last: B2S Server can be stopped once, and not started again.
make: copies the build's pack (new folder only) with the lights taken out if they are in, adds both scripts and the turns, and writes a
.directb2s with both sets of spots. Convert it, copy the .ini and .nix beside it, then a plan with "backglass": true.
report: mean and 99 % mark of the GPU time per frame of each case (speed_report.py's way of counting), the difference to "still", and how
sure that is: the blocks drawn again at random 2000 times, middle 90 % of the results."""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

import numpy as np

import backglass as B

ORDER = ['still', 'lights', 'other', 'other', 'lights', 'still', 'still', 'other', 'lights', 'lights', 'other', 'still']
CASES = ('none', 'still', 'lights', 'other')


def levels(g, path, sec=10, rate=25):
    """rows of the LEDs' levels as hex, two digits each, from the liveliest stretch of the recording"""
    t, V, at = B.recording(path)
    lo, hi = min(z['lamp'] for z in g.zones), max(z['lamp'] for z in g.zones) + 2
    X = V[np.searchsorted(t, np.arange(t[0], t[-1], 1 / rate))][:, [at[n] for n in range(lo, hi + 1)]]
    n = sec * rate
    c = np.r_[0, np.cumsum(np.abs(np.diff(X, axis=0)).sum(1))]
    i = max(range(0, len(X) - n, rate), key=lambda i: c[i + n - 1] - c[i])
    return [''.join('%02X' % round(v * 255) for v in r) for r in X[i:i + n]], rate, lo


def make(a):
    import speed_pack as sp
    g = B.Glass(a.config, out='speed')
    other = {'first_id': g.zones[0]['id'] + 20, **json.loads(a.other)}
    h = B.Glass(a.config, **other)
    if set(z['id'] for z in g.zones) & set(z['id'] for z in h.zones):
        raise SystemExit('both sets use the same B2S ids')
    if os.path.exists(a.new):
        raise SystemExit('exists (new folders only): %s' % a.new)
    pack = os.path.join(a.build, 'pack')
    t = json.load(open(os.path.join(pack, 'table.json'), encoding='utf-8'))
    ns = argparse.Namespace(pack=pack, steps=[], hold=3000, step=a.block, x=476, y=1480, radius=100, speed=1852, ssr=int(t['enable_SSR']), ao=int(t['enable_AO']),
                            bloom=round(t['bloom_strength'], 4), refl=int(t['playfield_reflection_strength']))
    base = sp.script(sp.read(pack), ns)
    base = base[:base.index('Sub SpdNext')]                  # its scene, not its steps
    f = '\tspdBall.VelX ='
    assert base.count(f) == 1
    base = base.replace(f, '\tSpdFeed\n' + f)
    f = "\tSpdLamps 1\n"
    assert base.count(f) == 1
    base = base.replace(f, '\tLampCallback = Empty\n' + f)       # the ROM no longer reaches the lights either
    rows, rate, lo = levels(g, a.recording)
    order = ORDER + ['none'] * (ORDER.count('still'))
    text = [B.script(g), B.script(h, 'BldBgo'), base, 'Dim spdRows(%d), spdRow, spdCase, spdN : spdRow = -1 : spdN = -1' % (len(rows) - 1)]
    text += ['spdRows(%d) = "%s"' % (i, r) for i, r in enumerate(rows)]
    text.append('''Sub SpdFeed   ' every frame: the recording's levels, then the script under test, as core.vbs does it
	Dim i, k, s, v : i = Int((GameTime - spdT0) * %(rate)d / 1000) Mod %(n)d
	If i <> spdRow Then
		spdRow = i : s = spdRows(i)
		For k = 0 To %(last)d
			v = CLng("&H" & Mid(s, 2 * k + 1, 2)) / 255 : BldBglL(k).State = v : BldBgoL(k).State = v
		Next
	End If
	If spdCase = "lights" Then BldBglShow
	If spdCase = "other" Then BldBgoShow
End Sub
Sub SpdDark   ' every spot of both sets off
	Dim i
	For i = 0 To %(leds)d
		If BldBglWas(i) <> 0 Then BldBglWas(i) = 0 : B2SController.B2SSetData %(a)d + i, 0
		If BldBgoWas(i) <> 0 Then BldBgoWas(i) = 0 : B2SController.B2SSetData %(b)d + i, 0
	Next
End Sub
Sub SpdNext
	Dim l, w : l = Split("%(order)s", " ")
	spdN = spdN + 1 : w = 0
	If spdN > UBound(l) Then Debug.Print "SPD phase end" : Exit Sub
	If spdCase <> l(spdN) Then
		spdCase = l(spdN)
		On Error Resume Next
		SpdDark
		If Err Then Debug.Print "SPD error dark: " & Err.Description : Err.Clear
		If spdCase = "none" Then B2SController.Stop : w = 1500
		If Err Then Debug.Print "SPD error stop: " & Err.Description : Err.Clear
		On Error Goto 0
	End If
	If w Then Debug.Print "SPD phase stopping" Else Debug.Print "SPD phase " & spdCase
	If w Then vpmTimer.AddTimer w, "Debug.Print ""SPD phase none"" '"
	vpmTimer.AddTimer %(block)d + w, "SpdNext '"
End Sub''' % dict(rate=rate, n=len(rows), last=len(rows[0]) // 2 - 1, leds=len(g.zones) - 1, a=g.zones[0]['id'], b=h.zones[0]['id'], order=' '.join(order), block=a.block))
    src = open(os.path.join(pack, 'script.vbs'), encoding='utf-8', newline='').read().replace('\r\n', '\n')
    if 'BldBglInit' in src:
        raise SystemExit('this build has its lights in the script already: take one with "lights": false')
    m = re.search(r'^\tBuilderInit$', src, re.M)
    if not m or re.search(r'Sub L11_Timer', src, re.I):
        raise SystemExit('script.vbs: no "BuilderInit" call to hook onto, or L11 has a timer already')
    src = src[:m.end()] + "\n\tBldBglInit : BldBgoInit : If Not IsObject(BldBgoL(0)) Then Debug.Print \"SPD error no B2S Server\"\n\tvpmTimer.AddTimer %d, \"SpdStart '\"" % a.boot + src[m.end():]
    os.makedirs(a.new)
    shutil.copytree(pack, os.path.join(a.new, 'pack'))
    with open(os.path.join(a.new, 'pack', 'script.vbs'), 'w', encoding='utf-8', newline='\r\n') as o:
        o.write(src.rstrip() + '\n' + '\n'.join(text) + '\n')
    g.root = os.path.abspath(a.new)
    g.d['translite'] = {**g.d['translite'], 'file': os.path.join(h.root, g.d['translite']['file'])}
    B.build(g, [h])
    print('%d blocks of %.1f s: %s\nplan: "seconds": %d' % (len(order), a.block / 1000, ' '.join(order), (a.boot + 3000 + 1500 + len(order) * a.block) / 1000 + 14))


def report(root):
    import speed_report as sr
    blocks = []
    for run in sorted(os.listdir(root)):
        d = os.path.join(root, run)
        if not os.path.exists(os.path.join(d, 'presentmon.csv')):
            continue
        rows, _ = sr.load(os.path.join(d, 'presentmon.csv'))
        f, _ = sr.frames(rows)
        log = os.path.join(d, 'vpinball.log')
        shift = round((sr.marks(log)['last'] - f[-1]['t']) / 3600) * 3600
        t, gpu, gap = np.array([x['t'] for x in f]) + shift, np.array([x['gpu'] for x in f]), np.array([x['gap'] or 0 for x in f])
        ph = []
        for line in open(log, encoding='utf-8', errors='replace'):
            m = sr.LOG.match(line)
            if m and 'SPD ' in m.group(8):
                q = m.group(8).split('SPD phase ')
                if len(q) > 1:
                    ph.append((dt.datetime(*map(int, m.groups()[:6])).timestamp() + int(m.group(7)) / 1000, q[1].strip(' \'"')))
                elif 'SPD error' in line:
                    print(run, m.group(8).strip())
        ph.append((t[-1] - .2, ''))
        for (a, n), (b, _) in zip(ph, ph[1:]):
            w = (t > a + .8) & (t < b - .05)
            if n in CASES and w.sum() > 150:
                blocks.append((run, n, gpu[w], gap[w]))
    get = lambda n: [b for b in blocks if b[1] == n]
    p99 = lambda l: np.percentile(np.concatenate(l), 99)
    mean = lambda l: np.concatenate(l).mean()
    rng = np.random.default_rng(1)
    still = [b[2] for b in get('still')]
    out = ['| Case | Blocks | Frames | Mean ms | against still | 99 % ms | against still | Late frames |', '|:--|--:|--:|--:|--:|--:|--:|--:|']
    for n in CASES:
        l = [b[2] for b in get(n)]
        if not l:
            continue
        c = []
        for k in (mean, p99):
            r = sorted(k([l[i] for i in rng.integers(len(l), size=len(l))]) - k([still[i] for i in rng.integers(len(still), size=len(still))]) for _ in range(2000))
            c.append('-' if n == 'still' else '%+.3f (%+.2f to %+.2f)' % (k(l) - k(still), r[100], r[1900]))
        out.append('| %s | %d | %d | %.3f | %s | %.3f | %s | %d |' % (n, len(l), sum(map(len, l)), mean(l), c[0], p99(l), c[1], sum((b[3] > 10.4).sum() for b in get(n))))
    out += ['', 'Each block, mean / 99 %:'] + ['- %s: %s' % (r, ', '.join('%s %.2f / %.2f' % (b[1], b[2].mean(), np.percentile(b[2], 99)) for b in blocks if b[0] == r)) for r in dict.fromkeys(b[0] for b in blocks)]
    print('\n'.join(out))
    with open(os.path.join(root, 'backglass.md'), 'w', encoding='utf-8') as o:
        o.write('\n'.join(out) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='what', required=True)
    q = s.add_parser('make')
    for n in ('config', 'build', 'new', 'recording'):
        q.add_argument(n)
    q.add_argument('--other', default='{"look": {"hues": 12, "starts": [0.10, 0.38, 0.72], "shown": [0.30, 0.62, 1.0], "white": 0.35}, "groups": 4, "every_ms": 100}')
    q.add_argument('--block', type=int, default=6900)
    q.add_argument('--boot', type=int, default=14000)
    s.add_parser('report').add_argument('folder')
    a = p.parse_args()
    make(a) if a.what == 'make' else report(a.folder)
