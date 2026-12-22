"""Draw a table spec over its playfield figure, for the review gate before building.

    python -I overlay_spec.py <spec.json> <work folder> <out.png>

Walls are filled (orange, sling faces red), flippers drawn at rest (blue) and raised (light blue), switches as
green circles with their number, kickers purple (a line shows which way a hole kicks), pops yellow, drop targets red,
spinners blue, gates dark green (a one-way gate has an arrow the way a ball gets through). Parts marked "approx" get a dashed magenta box.
"""
import json, math, os, sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_table import guide_outline   # noqa: E402


def main(spec_path, work_dir, out_png):
    spec = json.load(open(spec_path, encoding='utf-8'))
    if spec['table'].get('lights_file'):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from gen_table import lights_from_figure
        spec['parts'] += lights_from_figure(os.path.join(os.path.dirname(spec_path), spec['table']['lights_file']))
    tb = spec['table']
    im = Image.open(os.path.join(work_dir, tb['playfield_image'])).convert('RGB')
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for p in spec['parts']:
        t = p['type']
        if t == 'wall':
            pts = [tuple(q) for q in (guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points'])]
            d.polygon(pts, fill=(255, 140, 0, 90), outline=(200, 90, 0, 255))
            if p.get('sling'):
                a, b = p['sling']
                d.line([pts[a], pts[b]], fill=(255, 0, 0, 255), width=5)
        elif t == 'flipper':
            for ang, col in ((p['start'], (0, 60, 255, 255)), (p['end'], (120, 170, 255, 200))):
                r = math.radians(ang)
                tip = (p['x'] + p['length'] * math.sin(r), p['y'] - p['length'] * math.cos(r))
                d.line([(p['x'], p['y']), tip], fill=col, width=14)
            d.ellipse([p['x'] - 20, p['y'] - 20, p['x'] + 20, p['y'] + 20], outline=(0, 60, 255, 255), width=3)
        elif t == 'bumper':
            r = p.get('radius', 45)
            d.ellipse([p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r], fill=(255, 230, 0, 110), outline=(160, 140, 0, 255), width=3)
        elif t == 'trigger':
            r = 25
            col = (0, 170, 0, 255) if 'switch' in p else (0, 120, 120, 255)
            d.ellipse([p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r], outline=col, width=4)
            d.text((p['x'] + 27, p['y'] - 8), str(p.get('switch', p.get('role', ''))), fill=col)
        elif t == 'kicker':
            r = 25
            d.ellipse([p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r], fill=(150, 0, 200, 110), outline=(120, 0, 160, 255), width=3)
            d.text((p['x'] - 20, p['y'] + 27), p['name'], fill=(120, 0, 160, 255))
            if p.get('role') == 'vuk':
                r = math.radians(p.get('kick_angle', 180))
                d.line([(p['x'], p['y']), (p['x'] + 90 * math.sin(r), p['y'] - 90 * math.cos(r))], fill=(120, 0, 160, 255), width=4)
        elif t == 'gate':
            r = math.radians(p.get('rotation', 0)); L = p.get('length', 80) / 2; c = (0, 90, 40, 255)
            d.line([(p['x'] - math.cos(r) * L, p['y'] - math.sin(r) * L), (p['x'] + math.cos(r) * L, p['y'] + math.sin(r) * L)], fill=c, width=6)
            if not p.get('two_way'):
                x, y = p['x'] + 40 * math.sin(r), p['y'] - 40 * math.cos(r)
                d.line([(p['x'], p['y']), (x, y)], fill=c, width=3)
                d.polygon([(x + 14 * math.sin(r + a), y - 14 * math.cos(r + a)) for a in (0, 2.4, -2.4)], fill=c)
        elif t in ('target', 'droptarget'):
            r = math.radians(p.get('rot', 0)); nx, ny = -math.sin(r), math.cos(r); tx, ty = ny, -nx
            k = 16 if t == 'target' else p.get('size_x', 32) * 0.55
            a = (p['x'] + tx * k, p['y'] + ty * k); b = (p['x'] - tx * k, p['y'] - ty * k)
            d.line([a, b], fill=(220, 0, 120, 255) if t == 'target' else (220, 0, 0, 255), width=8)
            d.line([(p['x'], p['y']), (p['x'] + nx * 22, p['y'] + ny * 22)], fill=(220, 0, 120, 255), width=2)
            d.text((p['x'] + 18, p['y'] + 10), str(p['switch']), fill=(220, 0, 120, 255))
        elif t == 'spinner':
            r = math.radians(p.get('rotation', 0)); L = p.get('length', 70) / 2
            d.line([(p['x'] - math.cos(r) * L, p['y'] - math.sin(r) * L), (p['x'] + math.cos(r) * L, p['y'] + math.sin(r) * L)], fill=(0, 120, 220, 255), width=6)
            d.text((p['x'] + 10, p['y'] + 8), str(p['switch']), fill=(0, 120, 220, 255))
        elif t == 'light':
            r = p.get('radius', 18); col = p.get('color', 4243711)
            rgb = (col & 255, (col >> 8) & 255, (col >> 16) & 255)
            d.ellipse([p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r], outline=rgb + (255,), width=3)
        if p.get('approx'):
            if t == 'wall' or 'points' in p:   # walls, and ramps (a centreline with no x/y)
                q2 = guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points']; xs = [q[0] for q in q2]; ys = [q[1] for q in q2]
                box = [min(xs) - 4, min(ys) - 4, max(xs) + 4, max(ys) + 4]
            elif 'x' not in p:
                continue
            else:
                box = [p['x'] - 32, p['y'] - 32, p['x'] + 32, p['y'] + 32]
            for i in range(int(box[0]), int(box[2]), 12):
                d.line([(i, box[1]), (min(i + 6, box[2]), box[1])], fill=(255, 0, 255, 255), width=2)
                d.line([(i, box[3]), (min(i + 6, box[2]), box[3])], fill=(255, 0, 255, 255), width=2)
    Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB').save(out_png)
    print('overlay written:', out_png)


if __name__ == '__main__':
    main(*sys.argv[1:4])
