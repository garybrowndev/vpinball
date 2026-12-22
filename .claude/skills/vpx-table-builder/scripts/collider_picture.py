"""The two offline halves of Collider-Picture.ps1: the editor's window layout, and the pictures cut from its window.

    python -I -X utf8 collider_picture.py ini  <base.ini> <out.ini> <spec.json> [x0,y0,x1,y1 ...]
    python -I -X utf8 collider_picture.py cut  <window.png> <out.ini> <vpinball.log> <out folder> <spec.json> [drawing.png]

ini: writes a VPX settings file whose live editor opens with viewports only, side by side, each looking straight down on
one area (the whole table = two panes, upper and lower half). The camera is part of the editor's saved layout
(ViewportPane::SaveSetup), so its scale is known and no mouse is needed for it.
cut: takes the areas out of the captured window at 2 px per VPX unit (whole table: 1), and lays the red colliders over the
drawing (manual p38, drawn without ramps, 1 px per unit) when one is given.
"""
import json
import os
import re
import sys

W, H = 1900, 1040                  # the window: VPX shrinks one that is taller than its screen
TOP, BOTTOM = 52, 30               # menu and header above a pane's image, status bar below it
LEFT_UI, RIGHT_UI, TOP_UI = 46, 116, 26   # tool shelf, view gizmo and the view's name sit on the image: keep the area clear of them


def camera(area, w, h):
    """centre x, y and half the height shown, all in VPX units, for a pane of w x h px"""
    x0, y0, x1, y1 = area
    s = min((w - LEFT_UI - RIGHT_UI) / (x1 - x0), (h - TOP_UI) / (y1 - y0))   # px per unit
    return (x0 + x1) / 2 + (RIGHT_UI - LEFT_UI) / 2 / s, (y0 + y1) / 2 - TOP_UI / 2 / s, h / s / 2

def layout(areas):
    n = len(areas)
    w = W / n
    h = H - TOP - BOTTOM
    panes = []
    for area in areas:
        cx, cy, half = camera(area, w - 5, h)   # 5: the frame around a pane
        a = (w - 5) / h
        panes.append({'data': {'camAspect': a, 'camDist': half, 'camMode': 1,
                               'camProj': [1 / (half * a), 0, 0, 0, 0, 1 / half, 0, 0, 0, 0, -1e-05, 0, 0, 0, 0.5, 1], 'camValid': True,
                               'camView': [1, 0, 0, 0, 0, -1, 0, 0, 0, 0, -1, 0, -cx, cy, -1053.5, 1],
                               'orbitLock': False, 'persp': False, 'predef': 5, 'shade': 1,
                               'sidebar': {'expanded': True, 'open': False, 'tab': 0, 'w': 240.0}, 'spaceAxes': False}, 'editor': 'Viewport'})
    root = panes[-1]
    for i in range(n - 2, -1, -1):
        root = {'children': [panes[i], root], 'fixed': 'first', 'size': round(w), 'split': 'vertical'}
    return root, [camera(a, w - 5, h) for a in areas]


def spec_size(p):
    t = json.load(open(p, encoding='utf-8-sig'))['table']
    return t['width'], t['height']


def main():
    if sys.argv[1] == 'ini':
        base, out, spec = sys.argv[2:5]
        tw, th = spec_size(spec)
        areas = [tuple(float(v) for v in a.split(',')) for a in sys.argv[5:]] or [(0, 0, tw, th * 0.52), (0, th * 0.48, tw, th)]
        shown = len(areas)
        if shown == 1:
            areas.append((0, 0, tw, th))   # a second pane, so the overlays menu always opens at the same place
        t = open(base, encoding='utf-8-sig').read()
        for k, v in (('PlayfieldWidth', W), ('PlayfieldHeight', H), ('PlayfieldWndX', 5), ('PlayfieldWndY', 30),
                     ('NumberOfTimesToShowTouchMessage', 0)):
            t, n = re.subn(r'(?m)^%s = .*$' % k, '%s = %d' % (k, v), t)
            assert n == 1, 'no %s in %s' % (k, base)
        t = re.sub(r'(?ms)^\[LiveEditor\].*?(?=^\[|\Z)', '', t)
        root, cams = layout(areas)
        t += '\n; areas %s\n[LiveEditor]\nLayoutActive = 1\nLayout1 = %s\n' % (
            json.dumps({'areas': areas, 'cams': cams, 'shown': shown}), json.dumps(root, separators=(',', ':')))
        open(out, 'w', encoding='utf-8').write(t)
        print('%d' % (W / len(areas) - 1))   # the first pane's right edge: the overlays button is 76 px in from it
        return

    from PIL import Image, ImageChops
    png, ini, log, folder, spec = sys.argv[2:7]
    drawing = sys.argv[7] if len(sys.argv) > 7 else ''
    tw, th = spec_size(spec)
    meta = json.loads(re.search(r'(?m)^; areas (.*)$', open(ini, encoding='utf-8').read()).group(1))
    areas, cams = meta['areas'], meta['cams']
    win = Image.open(png).convert('RGB')
    if win.size != (W, H):
        raise SystemExit('the window is %dx%d, not %dx%d: is the screen smaller?' % (win.size + (W, H)))
    if win.convert('L').getextrema()[1] < 20:
        raise SystemExit('the picture is black: is the RDP session disconnected?')
    # the panes, from the picture: columns that are black from top to bottom lie between them
    top, bottom = TOP, H - BOTTOM
    strip = win.crop((0, top + 4, W, bottom - 4)).convert('L').resize((W, 60), Image.BOX)
    dark = [strip.crop((x, 0, x + 1, 60)).getextrema()[1] < 6 for x in range(W)] + [True]
    panes, start = [], None
    for x, d in enumerate(dark):
        if not d and start is None:
            start = x
        elif d and start is not None:
            if x - start > 200:
                panes.append((start, x))
            start = None
    if len(panes) != len(areas):
        raise SystemExit('found %d panes (%s), expected %d' % (len(panes), panes, len(areas)))
    # the log names the size every pane was drawn at: a different layout in a newer VPX must not go unseen
    sizes = re.findall(r'View playfield resized to (\d+)x(\d+)', open(log, encoding='utf-8', errors='replace').read())
    if not any(abs(int(b) - (bottom - top)) <= 1 for a, b in sizes):
        raise SystemExit('no pane %d px high in the log (%s): check TOP and BOTTOM' % (bottom - top, sizes[-3:]))
    whole = meta['shown'] == 2 and areas[0][0] == 0 and areas[1][3] == th
    scale = 1 if whole else 2
    parts = []
    red = 0
    for (x0, y0, x1, y1), (cx, cy, half), (l, r) in list(zip(areas, cams, panes))[:meta['shown']]:
        s = (bottom - top) / (2 * half)
        ox, oy = (l + r) / 2 - cx * s, (top + bottom) / 2 - cy * s   # where the table's corner is
        im = win.transform((round((x1 - x0) * scale), round((y1 - y0) * scale)), Image.AFFINE,
                           (s / scale, 0, ox + x0 * s, 0, s / scale, oy + y0 * s), Image.BICUBIC)
        parts.append(im)
        red += ImageChops.subtract(im.getchannel('R'), im.getchannel('G')).getextrema()[1] > 120
        print('area %d,%d - %d,%d: %.2f px per unit in the window' % (x0, y0, x1, y1, s))
    if not red:
        raise SystemExit('no red in the picture: the overlay was not switched on')
    if whole:
        full = Image.new('RGB', (round(tw), round(th)))
        full.paste(parts[1], (0, round(areas[1][1])))
        full.paste(parts[0].crop((0, 0, round(tw), round(th / 2))), (0, 0))
        out = [('table', full, (0, 0, tw, th))]
    else:
        out = [('area-' + '-'.join('%d' % v for v in a), p, a) for a, p in zip(areas, parts)]
    os.makedirs(folder, exist_ok=True)
    for name, im, a in out:
        f = os.path.join(folder, name + '.png')
        im.save(f)
        print(f)
        if drawing:
            d = Image.open(drawing).convert('L')
            k = d.width / tw
            d = d.crop((round(a[0] * k), round(a[1] * k), round(a[2] * k), round(a[3] * k))).resize(im.size, Image.LANCZOS).convert('RGB')
            r, g, b = im.split()
            mask = ImageChops.subtract(r, ImageChops.lighter(g, b)).point(lambda v: min(255, int(v * 1.0)) if v > 12 else 0)
            d.paste((230, 0, 0), (0, 0), mask)
            f = os.path.join(folder, name + '-on-drawing.png')
            d.save(f)
            print(f)


main()
