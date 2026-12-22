"""Lamp colours from a rectified playfield photo (1 px = 1 VPX unit, scripts/rectify_photo.py): the sheets to read them
by eye, and a review swatch of the colours a lights file (titles/<set>/lights-*.json) holds.

Why: the manual's light table gives the LED, and on a Stern SPIKE 2 almost every playfield LED is white. What a player
sees is the LED through its insert plastic, and one insert often shows two colours: a coloured ring around a face of
another colour (EXTRA BALL: orange ring, white face). A VPX light has both: `color` is the outer (falloff) colour and
`color2` the centre, so one lamp shows two colours as the real insert does. A lamp may also drive several inserts of
different colours (ehoh 99: the FOR SALE and WILD MARKET VALUE signs): each entry carries its own.

Colours go in each lamp entry's 5th element: {"color": "#rrggbb", "color2": "#rrggbb", "color_src": "LE photo: ..."}.
Entries without one keep gen_table's colour for their kind. RGB LEDs (an 'a-b' range) stay pure R/G/B: the ROM mixes them.

Read them by eye, not by hue sampling. Tried on ehoh (2026-12-21): the most common saturated hue around each lamp got
about a third wrong. Labels sit off their inserts' centres, and the saturated blue playfield art around the inserts wins
the vote (FATE/OF/HAND read blue, not red). A raised light (a house window) is read where the photo shows it: its
entry's "photo": [x, y].

    python scripts/lamp_colors.py --lights titles/ehoh/lights-p22.json --photo <le.png> --sheets <dir>   # close-ups to read
    python scripts/lamp_colors.py --lights titles/ehoh/lights-p22.json --photo <le.png> --swatch <png>   # review
"""
import argparse
import json
import os

from PIL import Image, ImageDraw


def to_vpx(m, x22, y22):
    return m['cx'] + (x22 - m['cx_fig']) * m['scale'], m['cy'] + (y22 - m['cy_fig']) * m['scale']


def lamp_points(doc):
    """(entry, x, y) on the photo for every lamp that is not GI, a flood or an RGB LED."""
    m = doc['map']
    for e in doc['lamps']:
        if '-' in e[0] or e[3] in ('gi', 'flood'):
            continue
        extra = e[4] if len(e) > 4 else {}
        x, y = extra['photo'] if 'photo' in extra else to_vpx(m, e[1], e[2])
        yield e, x, y


def hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lights', required=True)
    ap.add_argument('--photo', required=True)
    ap.add_argument('--sheets', help='folder: write close-up sheets (40 lamps each, 80x80 units per lamp)')
    ap.add_argument('--swatch', help='png: the photo with each lamp ringed in its colour, dot in its centre colour')
    a = ap.parse_args()
    with open(a.lights, encoding='utf-8') as f:
        doc = json.load(f)
    im = Image.open(a.photo).convert('RGB')
    pts = list(lamp_points(doc))
    if a.sheets:
        os.makedirs(a.sheets, exist_ok=True)
        cell, cols, per = 208, 8, 40
        for s in range(0, len(pts), per):
            sub = pts[s:s + per]
            sheet = Image.new('RGB', (cols * cell, ((len(sub) + cols - 1) // cols) * cell))
            for i, (e, x, y) in enumerate(sub):
                c = im.crop((int(x) - 40, int(y) - 40, int(x) + 40, int(y) + 40)).resize((cell, cell))
                d = ImageDraw.Draw(c)
                d.ellipse([cell / 2 - 3, cell / 2 - 3, cell / 2 + 3, cell / 2 + 3], outline=(255, 255, 255))
                d.rectangle([0, 0, 44, 14], fill=(0, 0, 0))
                d.text((2, 1), e[0], fill=(255, 255, 0))
                sheet.paste(c, ((i % cols) * cell, (i // cols) * cell))
            out = os.path.join(a.sheets, 'lamps%d.png' % (s // per))
            sheet.save(out)
            print('wrote', out)
    if a.swatch:
        sw = im.copy()
        d = ImageDraw.Draw(sw)
        for e, x, y in pts:
            extra = e[4] if len(e) > 4 else {}
            if 'color' not in extra:
                continue
            d.ellipse([x - 20, y - 20, x + 20, y + 20], outline=hex2rgb(extra['color']), width=5)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=hex2rgb(extra['color2']), outline=(0, 0, 0))
            d.text((x + 22, y - 6), e[0], fill=(255, 255, 255))
        sw.save(a.swatch)
        print('wrote', a.swatch)


if __name__ == '__main__':
    main()
