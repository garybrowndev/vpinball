"""A .directb2s backglass for a SPIKE 2 table: the translite upright and undistorted, and beside it the backbox speaker lights, behind a
hexagon grille, in the colours the ROM gives them. The game's LCD is not on it: it has its own screen (Nixie, <table>.nix).

    python -X utf8 backglass.py build   <backglass.json>                       .directb2s and -off.png in <root>/<out>-<hash> (ready.py). Its last
                                                                               line is the .directb2s: a table build asks this way, and it is made if need be
    python -X utf8 backglass.py script  <backglass.json>                       the VBScript that feeds the lights (stdout)
    python -X utf8 backglass.py preview <backglass.json> <lamps.npz> t [t..]   what the screen shows at those seconds of a ROM recording
    python -X utf8 backglass.py rate    <backglass.json> <lamps.npz>           how many calls to B2S the lights need
    python -X utf8 backglass.py check   <backglass.json>                       reads the .directb2s back the way B2S Server does
    (b2s_check.py shows it in B2S Server's own program and compares the picture)

backglass.json (titles/<set>/): "root" (outside the repo), "out", "name", "screen" [w, h],
  "translite": {"file": picture, "box": [x, y, w, h]}                          where the picture lies on the screen
  "strips": [{"box": [x, y, w, h], "lamps": [first channel of each RGB LED, top to bottom]}, ...]
  "look": {"hues": 12, "starts": [.15, .55], "shown": [.37, .94], "white": .35}   the colours a spot can have: so many hues, and white (less
      saturated than "white"); a brightness step starts at "starts" (0..1) and is drawn as bright as "shown". One picture each
  "every_ms": 200, "groups": 2    each LED is looked at every 200 ms, half of them (neighbours: one strip) every 100
  "first_id": 101 (B2S data ids), "lights": true (gen_table.py puts the script in; false: the picture alone)

How the lights work. core.vbs stores each lamp's level (0..1) in Lights(n).State, and Lights() ends at 260: a small object per channel takes
it, so nothing is polled. core.vbs calls LampCallback after every batch of lamp changes; there each LED becomes one number (hue and
brightness), at most every "every_ms", and only a changed number goes to B2S Server: B2SSetData id, number. The LEDs take turns in
"groups" of neighbours: no single frame pays for all of them, and B2S Server repaints one small rectangle (it repaints the rectangle round
everything that changed; a spot on each side would mean nearly the whole glass). The .directb2s holds one small picture
per number (B2SValue). Lamps above 260 only come as on/off in this way of reading, so use LEDs below that.
B2S Server starts by itself: VPMU's own start script calls controller.vbs' LoadController "VPMALT". Without a .directb2s it shows nothing."""
import base64
import colorsys
import io
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as E

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ready   # noqa: E402

LOOK = {'hues': 12, 'starts': [.15, .55], 'shown': [.37, .94], 'white': .35}      # see "look" above


def grille(w, h, seed=1):
    """black powder-coated steel with hexagon holes: the steel, and how much of a hole each pixel is (0..1)"""
    s = 4
    W, H = w * s, h * s
    Y, X = np.mgrid[0:H, 0:W] / s
    pitch, bar, m = 12., 2.2, 7.                         # holes 12 apart, 2.2 steel between them, a closed margin
    dx, dy = pitch, pitch * math.sqrt(3) / 2
    x0, y0 = w / 2, dy / 2 + (h - 2 * m) % dy / 2 + m - dy / 2
    best = np.full((H, W), 99.)
    for row in range(-1, int(h / dy) + 2):
        cy = y0 + row * dy
        q = slice(max(0, int((cy - dy) * s)), max(0, int((cy + dy) * s) + 1))      # the lines this row of holes reaches
        off = dx / 2 if row % 2 else 0.
        cx = x0 + off + np.round((X[q] - x0 - off) / dx) * dx
        ax, ay = np.abs(X[q] - cx), np.abs(Y[q] - cy)
        d = np.maximum(ax, ax / 2 + ay * math.sqrt(3) / 2)      # pointy-top hexagon
        ok = (cx > m + pitch / 2 - 1) & (cx < w - m - pitch / 2 + 1) & (cy > m + dy / 2 - 1) & (cy < h - m - dy / 2 + 1)
        best[q] = np.where(ok, np.minimum(best[q], d), best[q])
    hole = np.clip(((pitch - bar) / 2 - best) * s / 1.5 + .5, 0, 1)
    rim = np.clip(1 - np.abs(best - (pitch - bar) / 2 - .5) / .7, 0, 1)
    down = lambda a: a.reshape(h, s, w, s).mean((1, 3))
    rng = np.random.default_rng(seed)
    grain = rng.normal(0, 1, (h, w))
    steel = np.array([25., 26, 29]) + (2.2 * grain + 13 * down(rim))[..., None]
    return steel, down(hole)


def lit(steel, hole, c=None, v=0):
    """one LED behind the grille: its colour and brightness; none: off"""
    h, w = hole.shape
    if c is None:
        return steel * (1 - hole[..., None]) + np.array([5., 5, 7]) * hole[..., None]
    Y, X = np.mgrid[0:h, 0:w]
    r = np.hypot((X - w / 2 + .5) / (w * .62), (Y - h / 2 + .5) / (h / 2))
    f = np.clip(1 - r * r, 0, 1) ** 1.4
    core = np.clip(1 - (r / .42) ** 2, 0, 1) ** 2        # the LED itself: nearly white in the middle
    glow = 255 * v * (c * (.12 + .88 * f)[..., None] * (1 - .55 * core[..., None]) + .55 * core[..., None])
    return steel * (1 - hole[..., None]) * (1 + 1.6 * v * f[..., None] * c) + np.maximum(glow * f[..., None] ** .6, [5, 5, 7]) * hole[..., None]


class Glass:
    def __init__(self, path, **other):
        """other: values that count in place of the file's (backglass_speed.py)"""
        with open(path, encoding='utf-8-sig') as f:
            self.d = d = {**json.load(f), **other}
        self.root, self.at = d['root'], ''
        k = {**LOOK, **d.get('look', {})}
        self.hues, self.starts, self.shown, self.white, self.groups = k['hues'], k['starts'], k['shown'], k['white'], d.get('groups', 2)
        self.values = (self.hues + 1) * len(self.starts)
        if self.values > 127:
            raise SystemExit('"look": %d values, B2S Server takes one character each: 127 at most' % self.values)
        self.w, self.h = d['screen']
        self.zones, self.steel = [], {}
        for s in d['strips']:
            x, y, w, h = s['box']
            k = len(s['lamps'])
            for i, lamp in enumerate(s['lamps']):
                a, b = round(h * i / k), round(h * (i + 1) / k)
                self.zones.append({'id': d.get('first_id', 101) + len(self.zones), 'lamp': lamp, 'box': (x, y + a, w, b - a), 'strip': (w, h, 1 + x), 'part': slice(a, b)})
                if lamp + 2 > 260:
                    raise SystemExit('lamp %d: core.vbs keeps levels up to 260 only' % lamp)

    def number(self, r, g, b):
        """an LED's level per channel (0..1) -> 0 (off) or 1 .. values"""
        v, k = max(r, g, b), len(self.starts)
        if v < self.starts[0]:
            return 0
        step = sum(v >= s for s in self.starts) - 1
        d = v - min(r, g, b)
        if d < self.white * v:
            return self.hues * k + 1 + step
        h = (g - b) / d if v == r else 2 + (b - r) / d if v == g else 4 + (r - g) / d
        return int(math.floor(h * self.hues / 6 + .5)) % self.hues * k + 1 + step

    def colour(self, n):
        """the colour and brightness a number is drawn with; 0: none"""
        if not n:
            return ()
        k, step = divmod(n - 1, len(self.starts))
        return np.array((1., .96, .9) if k == self.hues else colorsys.hsv_to_rgb(k / self.hues, 1, 1)), self.shown[step]

    def group(self, turn):
        n = len(self.zones)
        return range(turn * n // self.groups, (turn + 1) * n // self.groups)

    def tile(self, z, n):
        if z['strip'] not in self.steel:
            self.steel[z['strip']] = grille(*z['strip'])
        steel, hole = self.steel[z['strip']]
        return Image.fromarray(np.clip(lit(steel[z['part']], hole[z['part']], *self.colour(n)), 0, 255).astype(np.uint8))

    def base(self):
        """everything dark, the translite in its place"""
        im = Image.new('RGB', (self.w, self.h), (8, 8, 9))
        x, y, w, h = self.d['translite']['box']
        with Image.open(self.translite()) as t:
            t = t.convert('RGB').resize((w, h), Image.LANCZOS)
        im.paste(t.filter(ImageFilter.UnsharpMask(1.0, 35, 2)), (x, y))
        for z in self.zones:
            im.paste(self.tile(z, 0), z['box'][:2])
        a = np.asarray(im, float).copy()                 # a narrow black frame on both sides of the glass
        for e, s in ((x, 1), (x + w - 1, -1)):
            if 0 < e < self.w - 1:
                for i, q in enumerate((.0, .0, .35, .75)):
                    a[y:y + h, e + s * i] *= q
                a[:, e - s] = 62
        return Image.fromarray(a.astype(np.uint8))

    def translite(self):
        return ready.check(self.root, self.d['translite']['file'])

    def folder(self):
        """where the files of these values lie; "at" set: there"""
        a, n = os.path.split(self.d['out'])
        return self.at or ready.folder(self.root, a, n, ready.key({k: v for k, v in self.d.items() if k not in ('root', 'out')}, [self.translite()], ('backglass.py',)))

    def file(self, end):
        return os.path.join(self.folder(), os.path.basename(self.d['out']) + end)

    def beside(self, end):
        """pictures to look at: not part of the set"""
        return os.path.join(self.root, self.d['out'] + end)

    def ready(self):
        """the .directb2s of these values, made now if there is none yet"""
        d = self.folder()

        def make(new):
            self.at = new
            try:
                build(self)
            finally:
                self.at = ''
        return os.path.join(ready.get(d, make), os.path.basename(self.d['out']) + '.directb2s')


def b64(im, **kw):
    f = io.BytesIO()
    im.save(f, **kw)
    return base64.b64encode(f.getvalue()).decode('ascii')


def build(g, more=()):
    """more: other sets of spots for the same glass (backglass_speed.py)"""
    base = g.base()
    os.makedirs(g.folder(), exist_ok=True)
    r = E.Element('DirectB2SData', Version='1.26')
    val = lambda tag, v: E.SubElement(r, tag, Value=str(v))
    guid = lambda i: '%08X-0000-4000-8000-%012X' % (sum(map(ord, g.d['name'])) * 7919 + i, i)
    # the same head as the cabinet's other still backglasses (Star Wars LE, Jurassic Park LE): solid state, no DMD, no grill
    val('Name', g.d['name']), val('TableType', 3), val('DMDType', 0)
    E.SubElement(r, 'DMDDefaultLocation', LocX='0', LocY='0')
    val('GrillHeight', 0), val('ProjectGUID', guid(1)), val('ProjectGUID2', guid(2)), val('AssemblyGUID', guid(3))
    val('VSName', g.d['name']), val('DualBackglass', 0), val('Author', 'vpx-table-builder'), val('Artwork', g.d.get('artwork', '')), val('GameName', '')
    val('AddEMDefaults', 0), val('CommType', 2), val('DestType', 1), val('NumberOfPlayers', 4), val('B2SDataCount', 5), val('ReelType', ''), val('UseDream7LEDs', 1)
    val('D7Glow', 0), val('D7Thickness', 0), val('D7Shear', 0), val('ReelRollingDirection', 0), val('ReelRollingInterval', 0), val('ReelIntermediateImageCount', 0)
    E.SubElement(r, 'Animations')
    E.SubElement(r, 'Scores', ReelCountOfIntermediates='0', ReelRollingDirection='Up', ReelRollingInterval='0')
    ill = E.SubElement(r, 'Illumination')
    k = 0
    for s, z in [(s, z) for s in (g, *more) for z in s.zones]:
        x, y, w, h = z['box']
        for n in range(1, s.values + 1):
            k += 1
            im = s.tile(z, n).quantize(128, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            E.SubElement(ill, 'Bulb', Parent='Backglass', ID=str(k), Name='led%d_%d' % (z['lamp'], n), B2SID=str(z['id']), B2SIDType='0', B2SValue=str(n), InitialState='0',
                         DualMode='0', Intensity='1', LightColor='255.255.255', DodgeColor='0.0.0', IlluMode='0', Visible='1', LocX=str(x), LocY=str(y), Width=str(w), Height=str(h),
                         IsImageSnippit='1', Image=b64(im, format='PNG', optimize=True), Text='', TextAlignment='0', FontName='', FontSize='1000', FontStyle='0')
    im = E.SubElement(r, 'Images')
    t = base.copy()
    t.thumbnail((32, 32))
    E.SubElement(im, 'BackglassImage', Value=b64(base, format='JPEG', quality=96, subsampling=0), FileName=os.path.basename(g.d['out']) + '.jpg')
    E.SubElement(im, 'ThumbnailImage', Value=b64(t, format='PNG'))
    for end, save in (('-off.png', lambda f: base.save(f, format='PNG')), ('.directb2s', lambda f: E.ElementTree(r).write(f, encoding='utf-8', xml_declaration=True))):
        save(g.file(end))
    print('%s  %.1f MB, %d spots, %d lamp pictures' % (g.file('.directb2s'), os.path.getsize(g.file('.directb2s')) / 1e6, len(g.zones), k))


def script(g, name='BldBgl'):
    n, k = len(g.zones), len(g.starts)
    if n % g.groups:
        raise SystemExit('%d LEDs do not make %d equal groups' % (n, g.groups))
    steps = '\n'.join('\t\t\t%s v >= %g Then\n\t\t\t\tn = n + %d' % ('If' if s == k - 1 else 'ElseIf', g.starts[s], s) for s in range(k - 1, 0, -1)) + ('\n\t\t\tEnd If' if k > 1 else '')
    lo = min(z['lamp'] for z in g.zones)
    hi = max(z['lamp'] for z in g.zones) + 2
    return ('''
' ---- backglass: the backbox speaker lights (backglass.py; titles' backglass.json). Reads lamps, changes nothing in play
Class BldBglLamp   ' takes a lamp's level from core.vbs, as a light would
	Public State
	Private Sub Class_Initialize : State = 0 : End Sub
End Class
Dim BldBglL(%(span)d), BldBglWas(%(last)d), BldBglFirst, BldBglNext, BldBglTurn
Sub BldBglInit   ' at the end of BuilderInit: B2S Server runs by then
	Dim i, on1 : on1 = False
	On Error Resume Next
	on1 = CBool(B2SOnALT)   ' False: no B2S Server on this machine, or it is switched off
	On Error Goto 0
	If Not on1 Then Exit Sub
	BldBglFirst = Array(%(first)s)   ' the red channel of each LED shown
	For i = 0 To %(span)d
		Set BldBglL(i) = New BldBglLamp
		If IsEmpty(Lights(%(lo)d + i)) Then Set Lights(%(lo)d + i) = BldBglL(i)
	Next
	BldBglNext = 0 : BldBglTurn = 0
	Set LampCallback = GetRef("BldBglShow")
End Sub
Sub BldBglShow   ' core.vbs calls it after each batch of lamp changes
	Dim i, k, r, g, b, v, d, h, n
	If GameTime < BldBglNext Then Exit Sub
	BldBglNext = GameTime + %(every)d
	BldBglTurn = (BldBglTurn + 1) Mod %(passes)d
	For i = BldBglTurn * %(per_pass)d To BldBglTurn * %(per_pass)d + %(per_pass)d - 1   ' a few neighbours each time
		k = BldBglFirst(i) - %(lo)d
		r = BldBglL(k).State : g = BldBglL(k + 1).State : b = BldBglL(k + 2).State
		v = r : d = r
		If g > v Then v = g
		If b > v Then v = b
		If g < d Then d = g
		If b < d Then d = b
		d = v - d
		If v < %(l0)g Then
			n = 0
		Else
			If d < %(white)g * v Then
				n = %(wn)d
			Else
				If v = r Then
					h = (g - b) / d
				ElseIf v = g Then
					h = 2 + (b - r) / d
				Else
					h = 4 + (r - g) / d
				End If
				n = ((Int(h * %(hues)d / 6 + 0.5) + %(hues)d) Mod %(hues)d) * %(k)d + 1
			End If
%(steps)s
		End If
		If n <> BldBglWas(i) Then BldBglWas(i) = n : B2SController.B2SSetData %(id)d + i, n
	Next
End Sub
''' % dict(span=hi - lo, last=n - 1, first=', '.join(str(z['lamp']) for z in g.zones), lo=lo, every=g.d.get('every_ms', 200) // g.groups, passes=g.groups, per_pass=n // g.groups, l0=g.starts[0],
           white=g.white, wn=g.hues * k + 1, hues=g.hues, k=k, steps=steps, id=g.zones[0]['id'])).replace('BldBgl', name)


def wire(path, text):
    """the table's script with the lights in it: the block above behind BuilderInit, its start as BuilderInit's last line"""
    g = Glass(path)
    if not g.d.get('lights', True) or not g.zones:
        return text
    g.ready()
    if 'LampCallback' in text:
        raise SystemExit('backglass: the script uses LampCallback already, and there is only one')
    m = re.search(r'(?ms)^Sub BuilderInit\n.*?(?=^End Sub\n)', text)
    if not m:
        raise SystemExit('backglass: no Sub BuilderInit in the script')
    end = m.end() + len('End Sub\n')
    print('backglass: the speaker lights are in the script (%d LEDs from lamp %d)' % (len(g.zones), g.zones[0]['lamp']))
    return text[:m.end()] + '\tBldBglInit\nEnd Sub\n' + script(g).rstrip('\n') + '\n' + text[end:]


def recording(path):
    """lamps.npz: trace = rows of seconds, level 0..255 per lamp; lamps = their numbers"""
    d = np.load(path)
    return d['trace'][:, 0], d['trace'][:, 1:] / 255., {int(n): i for i, n in enumerate(d['lamps'])}


def numbers(g, V, at, i):
    return [g.number(*V[i, [at[z['lamp']], at[z['lamp'] + 1], at[z['lamp'] + 2]]]) for z in g.zones]


def preview(g, path, times):
    t, V, at = recording(path)
    base = g.base()
    for s in times:
        im = base.copy()
        for z, n in zip(g.zones, numbers(g, V, at, min(len(t) - 1, int(np.searchsorted(t, s))))):
            if n:
                im.paste(g.tile(z, n), z['box'][:2])
        f = g.beside('-%s-%gs.png' % (os.path.basename(path).split('.')[0], s))
        im.save(f)
        print(f)


def calls(g, path, every):
    """[(second, B2S data id, number)]: what the script sends for a recording"""
    t, V, at = recording(path)
    was, out, s, turn = [0] * len(g.zones), [], t[0], 0
    while s < t[-1]:
        now, turn = numbers(g, V, at, int(np.searchsorted(t, s))), (turn + 1) % g.groups
        for i in g.group(turn):
            if was[i] != now[i]:
                out.append((float(s), g.zones[i]['id'], now[i]))
                was[i] = now[i]
        s += every / 1000. / g.groups
    return out, t[-1] - t[0]


def rate(g, path):
    for every in sorted({100, 200, 400, g.d.get('every_ms', 200)}):
        c, sec = calls(g, path, every)
        n = {}
        for s, _, _ in c:
            n[s] = n.get(s, 0) + 1
        print('%s, every %d ms: %.1f calls a second, at most %d at once; %.1f repaints a second' % (os.path.basename(path), every, len(c) / sec, max(n.values()), len(n) / sec))


def check(g):
    """the attributes B2S Server's own loader asks for (formBackglass.vb), every picture opened, every place inside the glass"""
    r = E.parse(g.file('.directb2s')).getroot()
    for tag in ('Name', 'TableType', 'DMDType', 'GrillHeight', 'ProjectGUID', 'AssemblyGUID', 'DualBackglass', 'CommType', 'DestType', 'NumberOfPlayers', 'B2SDataCount', 'UseDream7LEDs'):
        r.find(tag).attrib['Value']
    pic = lambda s: Image.open(io.BytesIO(base64.b64decode(s)))
    b = pic(r.find('Images/BackglassImage').attrib['Value'])
    b.load()
    seen, size = {}, 0
    for q in r.iter('Bulb'):
        a = q.attrib
        for k in ('Parent', 'ID', 'Name', 'Intensity', 'InitialState', 'Visible', 'LocX', 'LocY', 'Width', 'Height', 'Image', 'LightColor', 'DodgeColor', 'Text'):
            a[k]
        i = pic(a['Image'])
        i.load()
        x, y, w, h = (int(a[k]) for k in ('LocX', 'LocY', 'Width', 'Height'))
        assert i.size == (w, h) and x >= 0 and y >= 0 and x + w <= b.width and y + h <= b.height, a['Name']
        assert 0 < int(a['B2SID']) <= 250 and 0 < int(a['B2SValue']) < 256 and (a['B2SID'], a['B2SValue']) not in seen, a['Name']
        seen[a['B2SID'], a['B2SValue']] = 1
        size += w * h * 4
    ids = {k[0] for k in seen}
    assert len(ids) == len(g.zones) and len(seen) == len(g.zones) * g.values
    print('good: glass %dx%d, %d spots with %d pictures each, %.0f MB in memory' % (*b.size, len(ids), len(seen) // len(ids), (size + b.width * b.height * 4) / 1e6))


if __name__ == '__main__':
    what, g = sys.argv[1], Glass(sys.argv[2])
    if what == 'build':
        print(g.ready())
    elif what == 'script':
        print(script(g))
    elif what == 'preview':
        preview(g, sys.argv[3], [float(v) for v in sys.argv[4:]])
    elif what == 'rate':
        rate(g, sys.argv[3])
    elif what == 'check':
        check(g)
    else:
        raise SystemExit(__doc__)
