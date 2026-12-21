"""Draw the ball paths an AUTOTEST run logged (templates/autotest.vbs, TrackTimer) and list what each one did.

    python -X utf8 plot_tracks.py <vpinball.log> <background.png> <out stem>

background: a playfield picture at 1 px per VPX unit (the rectified photo, review/photo/le.png, or the figure).
Writes <stem>_shots.png, <stem>_flipL.png, <stem>_flipR.png (one colour per path, start dot, end cross, label) and
prints one line per path: where it started and ended, its highest point (lowest y), and the switches it closed.
Only the last run in the log counts: a log can hold several runs (each starts with 'AT 0.00s start').
"""
import re
import sys

from PIL import Image, ImageDraw

AT = re.compile(r"AT (\d+\.\d+)s (.*?)'?\s*$")
COLORS = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 240, 240),
          (240, 50, 230), (210, 245, 60), (250, 190, 212), (0, 128, 128), (170, 110, 40), (128, 0, 0)]


def parse(log):
    lines = open(log, encoding='utf-8', errors='replace').read().splitlines()
    start = max((i for i, l in enumerate(lines) if 'AT 0.00s start' in l or 'AT 0.0s start' in l), default=0)
    tracks, cur, cradle = [], None, {}
    for l in lines[start:]:
        m = AT.search(l)
        if not m:
            continue
        msg = m.group(2)
        if msg.startswith('track on '):
            cur = {'name': msg[9:], 'pts': [], 'sw': [], 'cradle': cradle.pop('last', None)}
        elif msg.startswith('track off ') and cur:
            tracks.append(cur)
            cur = None
        elif msg.startswith('cradle '):
            cradle['last'] = msg[7:]
        elif cur is not None:
            t = re.match(r'TR (-?\d+),(-?\d+)', msg)
            if t:
                cur['pts'].append((int(t.group(1)), int(t.group(2))))
            else:
                s = re.match(r'sw (\d+)', msg)
                if s and s.group(1) not in cur['sw']:
                    cur['sw'].append(s.group(1))
    return tracks


def draw(tracks, bg, path):
    im = Image.open(bg).convert('RGB')
    im = Image.blend(im, Image.new('RGB', im.size, 'white'), 0.45)
    d = ImageDraw.Draw(im)
    for k, t in enumerate(tracks):
        c = COLORS[k % len(COLORS)]
        if len(t['pts']) > 1:
            d.line(t['pts'], fill=c, width=4)
        if t['pts']:
            (x0, y0), (x1, y1) = t['pts'][0], t['pts'][-1]
            d.ellipse([x0 - 8, y0 - 8, x0 + 8, y0 + 8], outline=c, width=3)
            d.line([x1 - 9, y1 - 9, x1 + 9, y1 + 9], fill=c, width=4)
            d.line([x1 - 9, y1 + 9, x1 + 9, y1 - 9], fill=c, width=4)
            top = min(t['pts'], key=lambda q: q[1])
            d.text((top[0] + 10, top[1] - 6), t['name'].split(':', 1)[1], fill=c)
    im.save(path)


def main(log, bg, stem):
    tracks = parse(log)
    groups = {'shots': [t for t in tracks if t['name'].startswith('shot:')],
              'flipL': [t for t in tracks if t['name'].startswith('flip:L')],
              'flipR': [t for t in tracks if t['name'].startswith('flip:R')]}
    for g, ts in groups.items():
        if ts:
            draw(ts, bg, '%s_%s.png' % (stem, g))
    for t in tracks:
        p = t['pts']
        if not p:
            print('%-16s no movement logged' % t['name'])
            continue
        top = min(p, key=lambda q: q[1])
        print('%-16s start %4d,%-4d end %4d,%-4d highest %4d,%-4d switches %s%s' % (
            t['name'], p[0][0], p[0][1], p[-1][0], p[-1][1], top[0], top[1], ' '.join(t['sw']) or '-',
            ('   (cradle: %s)' % t['cradle']) if t['cradle'] else ''))
    print('%d paths' % len(tracks))


if __name__ == '__main__':
    main(*sys.argv[1:4])
