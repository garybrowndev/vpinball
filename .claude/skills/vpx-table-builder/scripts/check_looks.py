"""Is the art where the table's parts are? Checks the playfield image inside a finished build (its round-trip pack) against the drawing.

    python -I -X utf8 check_looks.py <spec.json> <work folder> <build folder> [--tol 6]

- every insert's outline (lights_file): how far the printed insert sits from it, found by shifting the outline over the built image until
  the picture is the same all the way round it (looks_camera.py). An insert the photo can't show ("hidden" in the looks file) is listed,
  not counted; one whose missing part was copied from a twin is measured and marked.
- the hand-read flat points of the photo ("points"): where the camera puts each reading, against its drawn place. A point that is an
  insert's centre is measured in the image too: hand readings turned out to be the weaker of the two (Elvira: 7.6 units against 0.9).
- every insert light in the build uses the playfield's own image (an insert with another image is drawn twice and never dark).
Writes looks-check.txt and looks-check.png (every insert: drawn outline white, measured place magenta) into the build folder.
Exit 1 when a measured insert or point is more than --tol units off, or a light has the wrong image.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import looks_camera as lc   # noqa: E402


def main():
    lc.easy()
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    spec_path, build = a[0], a[2]
    tol = float(sys.argv[sys.argv.index('--tol') + 1]) if '--tol' in sys.argv else 6.
    here = os.path.dirname(os.path.abspath(spec_path))
    tb = lc.load(spec_path)['table']
    looks = lc.load(os.path.join(here, tb['looks_file']))
    ph = looks['photos'][looks['playfield']['photo']]
    ins = lc.inserts(lc.load(os.path.join(here, tb['lights_file'])))
    pack = os.path.join(build, 'roundtrip')
    f = [p for p in glob.glob(os.path.join(pack, 'images', 'Playfield.*')) if not p.endswith('.json')][0]
    im = Image.open(f).convert('RGB')
    H = np.diag([im.size[0] / float(tb['width']), im.size[1] / float(tb['height']), 1.])   # table -> built image
    out, bad = [], []
    say = out.append
    say('playfield image %s, %dx%d' % (os.path.relpath(f, build), *im.size))
    twins = {c['insert'] for c in looks['playfield'].get('copies', [])}
    got, off = {}, {}
    hidden = {n: w for n, w in ph.get('hidden', {}).items() if n not in twins}
    for i in ins:
        if i[0] in hidden:
            continue
        d, _ = lc.measure(im, H, i, colour=True)   # colours for all of them: a red insert on pink has no edge in brightness (lamp 40: 8.7 off by brightness, 0.4 by colour)
        off[i[0]] = float(np.hypot(*d))
        got[i[0]] = lc.apply(H, i[1] + d)[0]
        if off[i[0]] > tol:
            bad.append('insert %s: %.1f units off (%.1f,%.1f)' % (i[0], off[i[0]], *d))
    own = {n: v for n, v in off.items() if n not in twins}
    w = max(own, key=own.get)
    say('inserts: %d of %d measured in the photo part of the image: %.2f units off on average, worst %.2f (%s)' % (len(own), len(ins), np.mean(list(own.values())), own[w], w))
    say('  the five worst: ' + ', '.join('%s %.2f' % (n, own[n]) for n in sorted(own, key=own.get)[:-6:-1]))
    for n in sorted(twins & set(off)):
        say('  %s: %.2f units off; the part a raised part covers is copied from a twin, so this proves only the copy' % (n, off[n]))
    for n, why in hidden.items():
        say('  %s: not measured: %s' % (n, why))
    back = np.linalg.inv(lc.flat_of(ph))
    pts = lc.load(os.path.join(here, ph['points']))
    hand, new = [], []
    names = pts.get('notes', [''] * len(pts['pairs']))
    for (uv, xy), n in zip(pts['pairs'], names):
        h = float(np.hypot(*(lc.apply(back, uv)[0] - xy)))
        near = min(ins, key=lambda i: np.hypot(*(i[1] - xy)))
        k = near[0] if np.hypot(*(near[1] - xy)) < 3 and near[0] in off else None
        hand.append(h)
        new.append((off[k] if k else h, n, k))
    say('the %d flat points as read by hand: %.1f off on average, worst %.1f, %d over %g' % (len(hand), np.mean(hand), max(hand), sum(h > tol for h in hand), tol))
    m = max(new)
    say('the same points, the %d insert centres among them measured in the image instead: %.1f off on average, worst %.1f (%s)' % (sum(1 for v in new if v[2]), np.mean([v[0] for v in new]), m[0], m[1]))
    if m[0] > tol:
        bad.append('flat point %s: %.1f units off' % (m[1], m[0]))
    n, wrong = 0, []
    for p in glob.glob(os.path.join(pack, 'parts', '*.json')):
        j = lc.load(p)
        if j.get('$type') == 'light' and not j.get('bulb_light'):
            n += 1
            if j.get('image') != 'Playfield':
                wrong.append(os.path.basename(p)[:-5])
    say('insert lights that use the playfield image: %d of %d' % (n - len(wrong), n))
    if wrong:
        bad.append('lights without the playfield image: ' + ' '.join(wrong))
    for b in bad:
        say('FAIL ' + b)
    say('looks: ' + ('FAIL' if bad else 'PASS') + ' (limit %g units)' % tol)
    print('\n'.join(out))
    with open(os.path.join(build, 'looks-check.txt'), 'w', encoding='utf-8') as g:
        g.write('\n'.join(out) + '\n')
    lc.sheet(im, H, ins, got, os.path.join(build, 'looks-check.png'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
