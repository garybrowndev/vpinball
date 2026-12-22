"""Reads the numbers printed on a manual's playfield figure (switch, lamp and driver labels), drawing or picture alike.

The labels are bold (Arial Black or its twin), the drawing's lines are thin: rubbing out everything thinner than a digit's stroke
leaves the digits. Neighbours on one line form a word, and a word is compared with every number the game really has on that page
(the device list) and every range of them ("79-81"), set in the same font. So a misread digit gives a low score, not a wrong
device. Works in pixels at 1 px = 1 VPX unit. Used by read_figures.py.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = ('ariblk.ttf', 'arialbd.ttf')
H = 24   # words are compared at this height


def render(page, frame, width, margin=0):
    """The page as ink (0 white, 1 black), 1 px = 1 unit, plus the offset of its first pixel."""
    import fitz
    x0, y0, x1, y1 = frame
    k = width / (x1 - x0)
    m = margin / k
    pm = page.get_pixmap(matrix=fitz.Matrix(k, k), clip=fitz.Rect(x0 - m, y0 - m, x1 + m, y1 + m), colorspace=fitz.csGRAY)
    return 1 - np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width].astype(np.float32) / 255, -margin


def shrink(m):
    """One pixel off every edge."""
    o = m.copy()
    o[1:] &= m[:-1]; o[:-1] &= m[1:]; o[:, 1:] &= m[:, :-1]; o[:, :-1] &= m[:, 1:]
    return o


def grow(m):
    o = m.copy()
    o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
    return o


def blobs(m):
    """Connected areas of a mask: [(x0, y0, x1, y1, pixels)], ends exclusive."""
    parent, box = [], []

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    prev = []
    for y in range(m.shape[0]):
        d = np.diff(np.concatenate([[0], m[y].astype(np.int8), [0]]))
        cur = []
        p = 0
        for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
            me = None
            while p < len(prev) and prev[p][1] < a:
                p += 1
            q = p
            while q < len(prev) and prev[q][0] <= b:
                r = root(prev[q][2])
                if me is None:
                    me = r
                elif r != me:
                    parent[r] = me
                    u, v = box[me], box[r]
                    box[me] = [min(u[0], v[0]), min(u[1], v[1]), max(u[2], v[2]), max(u[3], v[3]), u[4] + v[4]]
                q += 1
            if me is None:
                me = len(parent)
                parent.append(me)
                box.append([a, y, b, y + 1, b - a])
            else:
                u = box[me]
                box[me] = [min(u[0], a), min(u[1], y), max(u[2], b), y + 1, u[4] + b - a]
            cur.append((a, b, me))
        prev = cur
    return [tuple(int(v) for v in box[i]) for i in range(len(parent)) if parent[i] == i]


_words = {}


def word(text, font):
    """A word set in this font: ink at height H, tightly cut."""
    if (text, font) not in _words:
        f = ImageFont.truetype(font, 90)
        l, t, r, b = f.getbbox(text)
        im = Image.new('L', (r - l + 8, b - t + 8), 0)
        ImageDraw.Draw(im).text((4 - l, 4 - t), text, fill=255, font=f)
        im = im.crop(im.getbbox())
        _words[(text, font)] = np.asarray(im.resize((max(3, round(im.width * H / im.height)), H), Image.LANCZOS), np.float32) / 255
    return _words[(text, font)]


def likeness(crop, w):
    """-1 to 1: the crop stretched onto the word."""
    a = np.asarray(Image.fromarray((np.clip(crop, 0, 1) * 255).astype(np.uint8)).resize((w.shape[1], H), Image.BILINEAR), np.float32) / 255
    a, b = a - a.mean(), w - w.mean()
    n = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return float((a * b).sum()) / n if n else 0.0


def rows(bs):
    """Digits side by side and about as high as each other: [[blob, ...], ...], left to right. Gaps up to a dash's width stay in."""
    digits = sorted((b for b in bs if 11 <= b[3] - b[1] <= 52 and 4 <= b[2] - b[0] <= 60), key=lambda b: b[0])
    out, used = [], set()
    for i, b in enumerate(digits):
        if i in used:
            continue
        w = [b]
        used.add(i)
        grew = True
        while grew:
            grew = False
            for j, c in enumerate(digits):
                h = w[-1][3] - w[-1][1]
                if j not in used and abs((c[3] - c[1]) - h) <= 0.22 * h and abs((c[1] + c[3]) - (w[-1][1] + w[-1][3])) <= 0.3 * h and -3 <= c[0] - w[-1][2] <= 1.2 * h:
                    w.append(c)
                    used.add(j)
                    grew = True
                    break
        out.append(w)
    return out


def dash_in(ink, x0, x1, y0, y1):
    """Is there a dash, and nothing else, in this gap?"""
    if x1 - x0 < 4:
        return False
    g = ink[y0:y1, x0 + 1:x1 - 1]
    h = y1 - y0
    m = g[round(0.3 * h):round(0.8 * h)].max(0)
    return bool((m > 0.45).mean() > 0.45 and g[:round(0.22 * h)].mean() < 0.3 and g[round(0.85 * h):].mean() < 0.3)


def vocabulary(numbers, groups=()):
    """What can stand on a label: every number, and every range up to 12 long. groups: [[70, 71, 72], ...], one part with several
    numbers (a three-colour lamp): only its range can be a label, never one of them alone."""
    n = sorted(set(numbers))
    inside = {b for g in groups for b in g}
    return ({str(a): [a] for a in n if a not in inside},
            {'%d-%d' % (a, b): list(range(a, b + 1)) for a in n for b in n if a < b <= a + 12 and not {a - 1, a} <= inside - {g[0] for g in groups}})


def best_word(ink, bs, dash, single, ranges):
    """The number these blobs spell: (score, text, the next best [(text, score)], box) or None."""
    x0, x1 = min(b[0] for b in bs), max(b[2] for b in bs)
    y0, y1 = int(np.median([b[1] for b in bs])), int(np.median([b[3] for b in bs]))   # one digit with a line stuck to it doesn't count
    crop, asp = ink[y0:y1, x0:x1], (x1 - x0) / (y1 - y0)
    hits = {}
    for font in FONTS:
        for t in (ranges if dash else single):
            w = word(t, font)
            if 0.8 < asp / (w.shape[1] / H) < 1.25:
                hits[t] = max(hits.get(t, -1), likeness(crop, w))
    if not hits:
        return None
    o = sorted(((s, t) for t, s in hits.items()), reverse=True)
    return o[0][0], o[0][1], [(t, round(s, 3)) for s, t in o[1:6]], [x0, y0, x1, y1]


def read(ink, numbers, groups=(), good=0.62):
    """[{'text', 'numbers', 'x', 'y', 'box', 'score', 'next'}]: every label found. next: the best other readings and their scores."""
    single, ranges = vocabulary(numbers, groups)
    solid = ink > 0.5
    found = []
    for mask in (grow(shrink(solid)), grow(grow(shrink(shrink(solid))))):   # thin digits, then fat ones that touch a line
        for row in rows(blobs(mask)):
            n = len(row)
            cand = []
            for i in range(n):
                for j in range(i + 1, min(n, i + 7) + 1):
                    bs = row[i:j]
                    h = bs[0][3] - bs[0][1]
                    gaps = [(b[0] - a[2], a, b) for a, b in zip(bs, bs[1:])]
                    wide = [g for g in gaps if g[0] > 0.42 * h]
                    dash = False
                    if wide:
                        g, a, b = wide[0]
                        if len(wide) > 1 or not dash_in(ink, a[2], b[0], a[1], a[3]):
                            continue
                        dash = True
                    r = best_word(ink, bs, dash, single, ranges)
                    if r and r[0] >= (good if not dash or not groups or ranges[r[1]] in [list(g) for g in groups] else good + 0.13):   # where parts have fixed ranges, another one has to be plain to see
                        cand.append((i, j, (r[0] - good + 0.05) * len(r[1]) + 0.5 * (len(r[1]) - 1), r))   # digits that stand together are one number
            # the best way to cut the row into numbers
            best = [(0.0, [])] * (n + 1)
            for k in range(1, n + 1):
                best[k] = best[k - 1]
                for i, j, v, r in cand:
                    if j == k and best[i][0] + v > best[k][0]:
                        best[k] = (best[i][0] + v, best[i][1] + [r])
            found += best[n][1]
    out = [{'text': t, 'numbers': {**single, **ranges}[t], 'x': (q[0] + q[2]) / 2, 'y': (q[1] + q[3]) / 2, 'box': q, 'score': round(s, 3), 'next': nx} for s, t, nx, q in found]
    keep = []
    for l in sorted(out, key=lambda l: -l['score'] - 0.06 * len(l['text'])):
        if all(apart(l['box'], k['box']) for k in keep):
            keep.append(l)
    # part numbers and board names are smaller than the labels; only ranges are set as small
    size = [l['box'][3] - l['box'][1] for l in keep if l['score'] > 0.8]
    least = 0.7 * float(np.median(size)) if size else 0
    return [l for l in stacked(keep, ink) if len(l['numbers']) > 1 or l['box'][3] - l['box'][1] >= least]


def dash_after(ink, box):
    """Does a dash follow this number, with nothing above and below it?"""
    x0, y0, x1, y1 = box
    h = y1 - y0
    g = ink[y0:y1, x1 + 1:x1 + 1 + round(0.6 * h)]
    if g.shape[1] < 3:
        return False
    m = g[round(0.35 * h):round(0.8 * h)].max(0) > 0.45
    m &= (g[:round(0.25 * h)].max(0) < 0.3) & (g[round(0.88 * h):].max(0) < 0.3)          # a box's upright edge goes on above and below
    return bool(m.sum() >= 0.2 * h)


def no_dash(labels, ink, numbers):
    """Two numbers over each other in one box and nothing between them: a range when the numbers between are nowhere else."""
    have = {n for l in labels for n in l['numbers']}
    out, gone = [], set()
    for i, a in enumerate(labels):
        for j, b in enumerate(labels):
            if i == j or {i, j} & gone or len(a['numbers']) > 1 or len(b['numbers']) > 1:
                continue
            h, g = a['box'][3] - a['box'][1], b['box'][1] - a['box'][3]
            n, m = sorted((a['numbers'][0], b['numbers'][0]))
            between = set(range(n + 1, m))
            if abs(a['x'] - b['x']) < 0.25 * h and 0.1 * h < g < 1.6 * h and between and m - n <= 12 and between <= set(numbers) and not between & have:
                w = a['box'][2] - a['box'][0]                              # its middle: the box's own lines may touch the digits
                if (ink[a['box'][3] + 2:b['box'][1] - 2, a['box'][0] + w // 6:a['box'][2] - w // 6] > 0.3).mean() < 0.02:
                    gone |= {i, j}
                    q = [min(a['box'][0], b['box'][0]), a['box'][1], max(a['box'][2], b['box'][2]), b['box'][3]]
                    out.append({'text': '%d-%d' % (n, m), 'numbers': list(range(n, m + 1)), 'x': (q[0] + q[2]) / 2, 'y': (q[1] + q[3]) / 2, 'box': q, 'score': min(a['score'], b['score']), 'next': [], 'high': h})
    return [l for i, l in enumerate(labels) if i not in gone] + out


def stacked(labels, ink):
    """A range written in three lines ("41", "-", "39") or in two ("66-", "64") is one label."""
    out, gone = [], set()
    for i, a in enumerate(labels):
        for j, b in enumerate(labels):
            if i == j or i in gone or j in gone or len(a['numbers']) > 1 or len(b['numbers']) > 1:
                continue
            h = a['box'][3] - a['box'][1]
            g = b['box'][1] - a['box'][3]
            n, m = sorted((a['numbers'][0], b['numbers'][0]))
            after = abs(a['x'] - b['x']) < 0.25 * h and 0.1 * h < g < 0.9 * h and 0 < m - n <= 12 and dash_after(ink, a['box'])
            if after or abs(a['x'] - b['x']) < 0.25 * h and 0.3 * h < g < 1.4 * h and 0 < m - n <= 12:
                x, e = int((a['x'] + b['x']) / 2), round(0.35 * h)
                dark = np.sort(ink[a['box'][3] + 2:b['box'][1] - 2, max(0, x - e):x + e + 1], axis=1)[:, -round(0.22 * h):].min(1) > 0.6
                dark &= (ink[a['box'][3] + 2:b['box'][1] - 2, max(0, x - round(0.8 * h)):x + round(0.8 * h)] > 0.4).mean(1) < 0.6      # a box's edge is longer than a dash
                if after or max(0.12 * h, 2) <= dark.sum() < 0.5 * len(dark) and np.diff(np.flatnonzero(dark)).max() == 1:   # one dash between them: thicker than a line, nothing else as dark
                    gone |= {i, j}
                    q = [min(a['box'][0], b['box'][0]), a['box'][1], max(a['box'][2], b['box'][2]), b['box'][3]]
                    out.append({'text': '%d-%d' % (n, m), 'numbers': list(range(n, m + 1)), 'x': (q[0] + q[2]) / 2, 'y': (q[1] + q[3]) / 2, 'box': q,
                                'score': min(a['score'], b['score']), 'next': [], 'high': h})
    return [l for i, l in enumerate(labels) if i not in gone] + out


class Page:
    """A page's ink with its transform and running sums, kept so that many words can be tried on it."""
    def __init__(self, ink, room=(60, 120)):
        self.ink = ink
        self.size = tuple(2 ** math.ceil(math.log2(a + b)) if a + b < 256 else 128 * math.ceil((a + b) / 128) for a, b in zip(ink.shape, room))
        self.F = np.fft.rfft2(ink, self.size)
        self.s1, self.s2 = (np.pad(a.astype(np.float64).cumsum(0).cumsum(1), ((1, 0), (1, 0))) for a in (ink, ink * ink))

    def match(self, w):
        """How well the word w (ink, any size) fits at every place: normalised correlation, by the word's top left pixel."""
        t = w - w.mean()
        n, (h, v), (H_, W_) = w.size, w.shape, self.ink.shape
        c = np.fft.irfft2(self.F * np.conj(np.fft.rfft2(t, self.size)), self.size)[:H_ - h + 1, :W_ - v + 1]
        s, q = (a[h:, v:] - a[:-h, v:] - a[h:, :-v] + a[:-h, :-v] for a in (self.s1, self.s2))
        return c / np.sqrt(np.maximum(q - s ** 2 / n, 0.02 * n) * float((t * t).sum()))


def sized(text, font, h, edge=3):
    """The word at height h with a white rim."""
    w = word(text, font)
    im = Image.fromarray((w * 255).astype(np.uint8)).resize((max(3, round(w.shape[1] * h / H)), h), Image.LANCZOS)
    return np.pad(np.asarray(im, np.float32) / 255, edge)


def apart(p, q):
    return min(p[2], q[2]) - max(p[0], q[0]) < 3 or min(p[3], q[3]) - max(p[1], q[1]) < 3


def spots(page, text, heights, good, most=8):
    """The best places for one word on the page: [(score, box)], best first."""
    out = []
    for font in FONTS:
        for h in heights:
            w = sized(text, font, h)
            m = page.match(w)
            for _ in range(most):
                y, x = np.unravel_index(int(np.argmax(m)), m.shape)
                s = float(m[y, x])
                if s < good:
                    break
                out.append((s, [int(x) + 3, int(y) + 3, int(x) + w.shape[1] - 3, int(y) + w.shape[0] - 3]))
                m[max(0, y - 8):y + 9, max(0, x - 8):x + 9] = -1
    return sorted(out, reverse=True)


def seek(ink, texts, heights, taken, good=0.72):
    """Looks for labels that must be there but were not read ({text: numbers}): the best place for each word. Never on a label that was read.
    Where two words want one place the longer or better one gets it, and the other one takes its next best."""
    page = Page(ink)
    where = {t: spots(page, t, heights, good) for t in texts}
    out, todo = [], list(texts)
    while todo:
        got = []
        for t in todo:
            s = next(((s, q) for s, q in where[t] if all(apart(q, k['box']) for k in taken + out)), None)
            if s:
                got.append((s[0] + 0.06 * len(t), t, *s))
        if not got:
            break
        _, t, s, q = max(got)
        todo.remove(t)
        out.append({'text': t, 'numbers': texts[t], 'x': (q[0] + q[2]) / 2, 'y': (q[1] + q[3]) / 2, 'box': q, 'score': round(s, 3), 'next': [], 'sought': True})
    return out

def below(ink, box, text, good=0.6):
    """Is this word printed right under a number?"""
    x0, y0, x1, y1 = [int(v) for v in box]
    h = y1 - y0
    cut = ink[y1:y1 + round(1.1 * h), max(0, x0 - h // 2):x1 + h // 2]
    for font in FONTS:
        for k in (0.31, 0.35, 0.4, 0.46):
            w = sized(text, font, max(8, round(k * h)), 0)
            if cut.shape[0] >= w.shape[0] and cut.shape[1] >= w.shape[1] and float(Page(cut, w.shape).match(w).max()) > good:
                return True
    return False


def longer(ink, labels, numbers):
    """A label whose last or first digit was lost in the drawing ("17" for "172"): tries every longer number at the same place."""
    for l in labels:
        x0, y0, x1, y1 = l['box']
        h = y1 - y0
        if len(l['numbers']) > 1:
            continue
        best = None
        for n in numbers:
            t = str(n)
            if len(t) != len(l['text']) + 1 or l['text'] not in (t[:-1], t[1:]):
                continue
            for font in FONTS:
                w = sized(t, font, h, 0)
                a = x0 - 2 if t[:-1] == l['text'] else x1 - w.shape[1] - 2
                a = max(0, a)
                cut = ink[max(0, y0 - 2):y1 + 2, a:a + w.shape[1] + 4]
                s = float(Page(cut, w.shape).match(w).max()) if cut.shape[0] >= w.shape[0] and cut.shape[1] >= w.shape[1] else 0
                more = max(3, w.shape[1] - (x1 - x0))                       # the added digit has to be there, not white paper
                here, digit = (cut[:, -more:], w[:, -more:]) if t[:-1] == l['text'] else (cut[:, :more], w[:, :more])
                if here.mean() < 0.4 * digit.mean():
                    continue
                if best is None or s > best[0]:
                    best = (s, t, n, w.shape[1], a)
        if best and best[0] > 0.68:
            s, t, n, w, a = best
            l.update(text=t, numbers=[n], score=round(s, 3), next=[(l['text'], l['score'])], x=a + 2 + w / 2, box=[a + 2, y0, a + 2 + w, y1])
    return labels


def settle(labels, unique):
    """Two labels with one number where the game has one such part: the worse reading takes its runner-up if that number is missing."""
    have = {n for l in labels for n in l['numbers']}
    by = {}
    for l in labels:
        if len(l['numbers']) == 1 and l['numbers'][0] in unique:
            by.setdefault(l['numbers'][0], []).append(l)
    for same in by.values():
        for l in sorted(same, key=lambda l: -l['score'])[1:]:
            for t, s in l['next']:
                if t.isdigit() and int(t) not in have and s > l['score'] - 0.12:
                    l.update(text=t, numbers=[int(t)], next=[(l['text'], l['score'])], score=s)
                    have.add(int(t))
                    break
    return labels


def joined(labels, ink):
    """A range of which only the two numbers were read ("57", "60" with a dash between) is one label."""
    out, gone = [], set()
    for i, a in enumerate(labels):
        for j, b in enumerate(labels):
            h = a['box'][3] - a['box'][1]
            g = b['box'][0] - a['box'][2]
            if i == j or {i, j} & gone or len(a['numbers']) > 1 or len(b['numbers']) > 1 or not 0.2 * h < g < 0.9 * h or abs(a['y'] - b['y']) > 0.2 * h or not 0 < b['numbers'][0] - a['numbers'][0] <= 12:
                continue
            if dash_in(ink, a['box'][2], b['box'][0], b['box'][1], b['box'][3]):
                gone |= {i, j}
                q = [a['box'][0], min(a['box'][1], b['box'][1]), b['box'][2], max(a['box'][3], b['box'][3])]
                n, m = a['numbers'][0], b['numbers'][0]
                out.append({'text': '%d-%d' % (n, m), 'numbers': list(range(n, m + 1)), 'x': (q[0] + q[2]) / 2, 'y': (q[1] + q[3]) / 2, 'box': q, 'score': min(a['score'], b['score']), 'next': []})
    return [l for i, l in enumerate(labels) if i not in gone] + out


def labels(ink, numbers, groups=(), many=(), absent=()):
    """Every label on the page. groups: numbers that share one label. many: numbers that may stand on the page more than once
    (a lamp circuit with several bulbs); any other number read twice is a misreading of a missing one. absent: not looked for when not read."""
    single, _ = vocabulary(numbers, groups)
    inside = {n for g in groups for n in g}
    ls = settle(longer(ink, read(ink, numbers, groups), [int(t) for t in single]), set(numbers) - set(many))
    have = {n for l in ls for n in l['numbers']}
    want = {'%d-%d' % (g[0], g[-1]): list(g) for g in groups if not set(g) & have}
    want.update({str(n): [n] for n in numbers if n not in have and n not in inside and n not in set(absent)})
    one, more = ([l.get('high', l['box'][3] - l['box'][1]) for l in ls if (len(l['numbers']) > 1) == m] for m in (False, True))
    hs = [int(np.median(v)) for v in (one, more) if v]
    ls = stacked(joined(ls + seek(ink, want, sorted(set(hs)), ls, 0.6), ink), ink) if hs else ls
    # a number that was only guessed at beside a range that holds it is part of the drawing
    held = {n for l in ls if len(l['numbers']) > 1 for n in l['numbers']}
    return no_dash([l for l in ls if not (l.get('sought') and len(l['numbers']) == 1 and l['numbers'][0] in held)], ink, numbers)
