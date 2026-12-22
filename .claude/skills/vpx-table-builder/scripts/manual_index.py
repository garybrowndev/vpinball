"""First look at a Stern SPIKE 2 manual: where everything is, and whether its numbers are the game's.

    python -I -X utf8 manual_index.py <manual.pdf> <work>\\manual [--devices <set>.csv]

Every manual has the same sections but not the same pages (switch figure: Elvira p17, The Munsters Pro p16), so nothing may
use a page number from another title. This finds them. It writes into the work folder (never into the repo):
  text.txt     all text, one "===== PAGE n =====" line per page
  index.json   the contents list, every figure caption with its page, and the top-view playfield figures under fixed names
               (drivers, switches, lights, rubbers, assemblies_top, assemblies_bottom): page, vector or picture, wood frame
and prints the same, plus:
  the frame    of each vector top view in PDF points, for render_figure.py: the best pair of long side lines with the
               playfield's shape. A picture (raster) has no lines to read: fit it with register_figure.py.
  the check    with --devices (Get-DeviceList.ps1): every ID and board address in the Driver, Switch and Light Reference
               against the game's own list. Exit 1 when an address has another number there.
Checked on Elvira's manual (2026-12-22): see SKILL.md, step 1.
"""
import argparse
import csv
import json
import os
import re
import sys

TOP_VIEWS = {   # caption words -> name
    'drivers': r'playfield driver locations',
    'switches': r'playfield switch locations',
    'lights': r'playfield light locations',
    'rubbers': r'rubber o-?ring part locations',
    'assemblies_top': r'major playfield assemblies,? top',
    'assemblies_bottom': r'major playfield assemblies,? bottom',
}
ADDRESS = re.compile(r'^\d+[A-Z]?-(SW|DR|LP)-\d+$', re.I)
ASPECT = (2.0, 2.4)   # a playfield's length over its width (Elvira 2.213)


def contents(doc):
    """[(number, heading, page)] from the contents page: "5.17" / "Right Ramp Assembly....... 48", on one line or two."""
    out = []
    for n in range(min(6, len(doc))):
        t = doc[n].get_text()
        if 'TABLE OF CONTENTS' not in t.upper():
            continue
        num = None
        for line in t.splitlines():
            line = line.replace('\ufeff', '').strip()
            m = re.match(r'^(\d+(?:\.\d+)?)\.?\s*(.*)$', line)
            if m and (m.group(2) == '' or re.search(r'\.{3,}\s*\d+$', line) and re.match(r'^\d+(\.\d+)?\.?\s', line)):
                num, line = m.group(1), m.group(2)
            m = re.match(r'^(.*?)\s*\.{3,}\s*(\d+)$', line)
            if m and num:
                out.append((num, m.group(1).strip(), int(m.group(2))))
                num = None
    return out


def long_lines(page):
    """(vertical, horizontal) straight lines of 100 pt or more: (length, position, start, end)."""
    v, h = set(), set()
    def add(ax, ay, bx, by):
        if abs(ax - bx) < 0.6 and abs(ay - by) >= 100:
            v.add((round(abs(ay - by), 2), round(ax, 2), round(min(ay, by), 2), round(max(ay, by), 2)))
        elif abs(ay - by) < 0.6 and abs(ax - bx) >= 100:
            h.add((round(abs(ax - bx), 2), round(ay, 2), round(min(ax, bx), 2), round(max(ax, bx), 2)))
    for g in page.get_drawings():
        for it in g['items']:
            if it[0] == 'l':
                add(it[1].x, it[1].y, it[2].x, it[2].y)
            elif it[0] == 're':
                r = it[1]
                for a in ((r.x0, r.y0, r.x0, r.y1), (r.x1, r.y0, r.x1, r.y1), (r.x0, r.y0, r.x1, r.y0), (r.x0, r.y1, r.x1, r.y1)):
                    add(*a)
    return v, h


def wood_frame(page):
    """The playfield's outline in PDF points, or None: two long side lines that start at the same height, closed below by a
    line between them, with a playfield's shape. The widest such pair wins (inner lines run beside the frame)."""
    v, h = long_lines(page)
    best = None
    sides = [q for q in v if q[0] >= 300]
    for a in sides:
        for b in sides:
            w = b[1] - a[1]
            if w < 120 or abs(a[2] - b[2]) > 1:
                continue
            top = min(a[2], b[2])
            for l in h:   # the bottom edge: between the sides, at or under where they end
                if l[2] >= a[1] - 1 and l[3] <= b[1] + 1 and l[0] >= 0.6 * w and l[1] >= max(a[3], b[3]) - 1 and ASPECT[0] <= (l[1] - top) / w <= ASPECT[1]:
                    c = (w * (l[1] - top), [a[1], top, b[1], l[1]])
                    best = max(best, c) if best else c
    return best[1] if best else None


def figures(doc):
    caps, tops = [], {}
    for n, page in enumerate(doc, 1):
        for m in re.finditer(r'Figure\s+(\d+\.\d+\.\d+)\.?\s*([^\n]+)', page.get_text()):
            caps.append((m.group(1), m.group(2).strip(), n))
            for name, pat in TOP_VIEWS.items():
                if name not in tops and re.search(pat, m.group(2), re.I):
                    tops[name] = {'page': n, 'figure': m.group(1)}
    for f in tops.values():
        page = doc[f['page'] - 1]
        paths = len(page.get_drawings())
        f['vector'] = paths > 2000   # a drawn figure has thousands of paths, a page with a picture a few hundred at most
        f['paths'] = paths
        f['pictures'] = [[i[2], i[3]] for i in page.get_images() if i[2] > 300 or i[3] > 300]
        f['frame_pt'] = wood_frame(page) if f['vector'] else None
        if f['frame_pt']:
            x0, y0, x1, y1 = f['frame_pt']
            f['aspect'] = round((y1 - y0) / (x1 - x0), 3)
    return caps, tops


def table_rows(page):
    """The rows of a reference table: (ID, address, name). Words on one line belong to one row."""
    rows = {}
    for x0, y0, x1, y1, w, *_ in page.get_text('words'):
        key = next((k for k in rows if abs(k - y0) < 3), y0)
        rows.setdefault(key, []).append((x0, w))
    for ws in rows.values():
        ws.sort()
        addr = next((w for _, w in ws if ADDRESS.match(w)), None)
        if not addr or not re.match(r'^C?\d+$', ws[0][1]):
            continue
        name = []
        for _, w in ws[1:]:
            if re.match(r'^\d+[A-Z]?$', w) and name and w == re.match(r'^\d+[A-Z]?', addr).group(0):   # the Node column
                break
            name.append(w)
        yield ws[0][1], addr.upper(), ' '.join(name)


def check_numbers(doc, path, toc):
    """The manual's IDs against the game's device list, by board address. Returns the number of real differences."""
    game = {}
    with open(path, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            if r['address']:
                game[r['address'].upper()] = (r['number'] or r['pinmame'], r['name'], r['kind'])
    same, other, absent, seen = 0, [], [], set()
    pages = {num: p for num, _, p in toc}
    first, last = pages.get('3.2', 1), pages.get('4.1', len(doc) + 1) - 1   # the reference tables; the wiring pages after them have rows that look alike
    for n, page in enumerate(doc, 1):
        if not first <= n <= last:
            continue
        for num, addr, name in table_rows(page):
            if addr in seen:
                continue
            seen.add(addr)
            if addr not in game:
                absent.append((n, num, addr, name))
            elif num.startswith('C') or game[addr][0] == num:   # C1-C32: the CPU board, numbered by the game as 101 or 1001 up
                same += 1
            else:
                other.append((n, num, addr, name, game[addr]))
    print('Numbers against %s: %d addresses agree, %d have another number, %d are not in the game\'s list' % (os.path.basename(path), same, len(other), len(absent)))
    for n, num, addr, name, (gnum, gname, kind) in other:
        print('  DIFFERENT p%d %s: manual %s "%s", game %s %s "%s"' % (n, addr, num, name, kind, gnum or '(none)', gname))
    for n, num, addr, name in absent:
        print('  not in the game p%d %s: manual %s "%s"' % (n, addr, num, name))
    left = [(a, g) for a, g in game.items() if a not in seen and g[0] and g[2] != 'lamp' and not a.startswith(('0-', '1-'))]
    for a, (gnum, gname, kind) in left:
        print('  only in the game: %s %s %s "%s"' % (kind, gnum, a, gname))
    return len([o for o in other if o[4][0]])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('pdf')
    ap.add_argument('out', help='the title\'s manual folder on SERVER')
    ap.add_argument('--devices', help='VPMU\'s device list of the set (Get-DeviceList.ps1)')
    a = ap.parse_args()
    import fitz
    doc = fitz.open(a.pdf)
    os.makedirs(a.out, exist_ok=True)
    txt = os.path.join(a.out, 'text.txt')
    if not os.path.exists(txt):
        with open(txt, 'w', encoding='utf-8') as f:
            for n, page in enumerate(doc, 1):
                f.write('\n===== PAGE %d =====\n%s' % (n, page.get_text()))
    toc = contents(doc)
    caps, tops = figures(doc)
    with open(os.path.join(a.out, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump({'pdf': os.path.basename(a.pdf), 'pages': len(doc), 'top_views': tops, 'contents': toc, 'figures': caps}, f, indent=1, ensure_ascii=False)
    print('%s: %d pages, %d headings, %d figure captions -> %s' % (os.path.basename(a.pdf), len(doc), len(toc), len(caps), os.path.join(a.out, 'index.json')))
    for name in TOP_VIEWS:
        f = tops.get(name)
        if not f:
            print('  %-18s NOT FOUND: look for it by hand' % name)
        elif f['vector']:
            print('  %-18s p%d, vector (%d paths), frame %s' % (name, f['page'], f['paths'], '%s, aspect %s' % (f['frame_pt'], f['aspect']) if f['frame_pt'] else 'not recognised: read it from the longest lines'))
        else:
            print('  %-18s p%d, a picture %s: fit it onto the switch figure (register_figure.py)' % (name, f['page'], f['pictures']))
    print('Parts pages (map each one to a milestone in the title\'s README):')
    for num, head, page in toc:
        if num.startswith('5.'):
            print('  %-5s %s, p%d' % (num, head, page))
    return check_numbers(doc, a.devices, toc) if a.devices else 0


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
