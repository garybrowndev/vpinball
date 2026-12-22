"""Finds the known looks faults in a build before anybody looks at a picture. Offline, about 20 seconds.

    python -I -X utf8 looks_lint.py <build folder>

Each rule is a fault a finished table really had (references/looks-runbook.md, "Traps"). FAULT = wrong in every title, exit 1.
LOOK = often wrong: a person decides.
  FAULT  blank print      no large face of a whole toy (all parts with its picture) has more than one colour: its artwork was not laid on, or was
                          copied half made. One blank sign on a toy with other prints is not found
  FAULT  missing file     a part names an image, material, mesh or light the pack does not have
  FAULT  zero normal      a mesh point without a direction: a black dot on the screen
  FAULT  beam as a wire   a drawn rollover wire where the spec says light beam (opto), or a trigger that is only a helper (no switch)
  FAULT  steel over print a plain block's flat top lies over a printed plate, higher or at the same height
  FAULT  hides light      a clear mesh that writes depth: the glow of lamps under it is not drawn
  LOOK   mirror metal     VPX's metal (material type 1) mirrors the surroundings, and those are dark: steel comes out black
  LOOK   template look    parts still in the example table's plain white, red or metal
  LOOK   redrawn          a mesh that neither moves, glows nor is clear, but is not static: drawn again every frame
"""
import collections
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

RULES = ['FAULT blank print', 'FAULT missing file', 'FAULT zero normal', 'FAULT beam as a wire', 'FAULT steel over print', 'FAULT hides light',
         'LOOK mirror metal', 'LOOK template look', 'LOOK redrawn']
STEP = 2.                                                   # units per pixel of the plan masks
COVERED = .15                                               # a print may lie this far under a plain top (it tucks in at the edge)
PLAIN = {'Plastic White', 'Rubber White', 'Red Rubber', 'Metal', 'Plastic', 'Plastic Cobalt Blue', 'Metal0.2', 'Metal0.8'}   # the example table's


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def glb(path):
    """points, normals, picture places, triangles of a plain .glb"""
    d = open(path, 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    J, b = json.loads(d[20:20 + n]), 28 + n

    def array(i):
        a = J['accessors'][i]
        v = J['bufferViews'][a['bufferView']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        return np.frombuffer(d, {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}[a['componentType']], a['count'] * k, b + v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)
    q = J['meshes'][0]['primitives'][0]
    at = q['attributes']
    return array(at['POSITION']), array(at['NORMAL']), array(at['TEXCOORD_0']) if 'TEXCOORD_0' in at else None, array(q['indices']).reshape(-1, 3).astype(int)


def large_faces(V, T):
    """the triangles of each flat face at least half as large as the largest"""
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]).astype(float)
    a = np.linalg.norm(c, axis=1)
    ok = a > a.max() * 1e-6
    n = c[ok] / a[ok, None]
    size = np.ptp(V, 0).max()
    key = np.c_[(n * 20).round(), ((n * V[T[ok, 0]]).sum(1) / size * 200).round()].astype(int)
    which = np.unique(key, axis=0, return_inverse=True)[1].ravel()
    area = np.bincount(which, a[ok])
    return [T[ok][which == k] for k in np.nonzero(area >= area.max() / 2)[0]]


def spread(im, uv, tri):
    """how much the picture varies on these triangles (0 = one colour). MeshGLTF.cpp turns V over, so a .glb counts it from the bottom"""
    p = np.c_[uv[:, 0], 1 - uv[:, 1]] * im.size
    m = Image.new('L', im.size)
    d = ImageDraw.Draw(m)
    for t in tri:
        d.polygon([tuple(q) for q in p[t]], fill=255)
    c = np.asarray(im, float)[np.asarray(m) > 0]
    return float(c.std(0).max()) if len(c) > 20 else None                # too small on the picture to tell


def check(build):
    pack = os.path.join(build, 'pack')
    spec = {p['name']: p for p in load(os.path.join(build, 'spec.json'))['parts']}
    P = {f[:-5]: load(os.path.join(pack, 'parts', f)) for f in sorted(os.listdir(os.path.join(pack, 'parts')))}
    M = {f[:-5]: load(os.path.join(pack, 'materials', f)) for f in os.listdir(os.path.join(pack, 'materials'))}
    I = {}
    for f in os.listdir(os.path.join(pack, 'images')):
        if f.endswith('.json'):
            src = load(os.path.join(pack, 'images', f)).get('import_path') or '.png'
            at = [os.path.join(pack, 'images', q) for q in (f[:-5] + os.path.splitext(src)[1], os.path.basename(src))]      # VPX names the file after the image
            I[f[:-5]] = next((q for q in at if os.path.exists(q)), at[0])
    with open(os.path.join(pack, 'script.vbs'), encoding='utf-8') as f:
        script = f.read()
    out = {r: [] for r in RULES}
    kind = lambda n: P[n]['$type']
    seen = {n: p.get('visible', True) for n, p in P.items()}

    # what a part names must be there
    for n, p in P.items():
        for k, v in p.items():
            if not v or not isinstance(v, str):
                continue
            if (k == 'image' or k.endswith('_image')) and v not in I or (k == 'material' or k.endswith('_material')) and k != 'physics_material' and v not in M \
                    or k == 'mesh' and not os.path.exists(os.path.join(pack, v)) or k == 'lightmap' and v not in P:
                out['FAULT missing file'].append('%s.%s = %s' % (n, k, v))
    for n, f in I.items():
        if not os.path.exists(f):
            out['FAULT missing file'].append('image %s: %s' % (n, os.path.basename(f)))

    # meshes
    pic, faces = {}, collections.defaultdict(list)
    named = set(re.findall(r'\w+', script))                 # the script has something to do with it
    for n, p in P.items():
        if kind(n) != 'primitive' or not seen[n] or not p.get('mesh') or not os.path.exists(os.path.join(pack, p['mesh'])):
            continue
        V, N, uv, T = glb(os.path.join(pack, p['mesh']))
        bad = int((~(np.linalg.norm(N, axis=1) > 1e-3)).sum())
        if bad:
            out['FAULT zero normal'].append('%s (%d)' % (n, bad))
        if p.get('image', '').startswith('Toy_') and uv is not None and p['image'] in I and os.path.exists(I[p['image']]):
            im = pic.setdefault(p['image'], Image.open(I[p['image']]).convert('RGB'))
            faces[p['image']].append((n, [s for s in (spread(im, uv, f) for f in large_faces(V, T)) if s is not None]))
        clear = M.get(p.get('material'), {}).get('is_opacity_active')
        if clear and p.get('use_depth_mask') and not p.get('add_blend'):
            out['FAULT hides light'].append(n)
        if not p.get('static_rendering') and not clear and not p.get('add_blend') and n not in named:
            out['LOOK redrawn'].append(n)

    for i, q in faces.items():
        s = [v for _, f in q for v in f]
        if s and max(s) < 3:
            out['FAULT blank print'].append('%s (%s)' % (i, ', '.join(n for n, f in q if f)))

    # flat tops over prints
    W, H = (float(load(os.path.join(pack, 'table.json'))[k]) for k in ('right', 'bottom'))
    size = (int(W / STEP) + 1, int(H / STEP) + 1)

    def mask(p):
        m = Image.new('1', size)
        ImageDraw.Draw(m).polygon([(q['center']['x'] / STEP, q['center']['y'] / STEP) for q in p['dragpoints']], fill=1)
        return np.asarray(m)
    walls = {n: p for n, p in P.items() if kind(n) == 'surface' and seen[n]}
    plain = {n: mask(p) for n, p in walls.items() if not p.get('image') and not M.get(p['top_material'], {}).get('is_opacity_active')}
    for n, p in walls.items():
        if not p.get('image') or M.get(p['top_material'], {}).get('is_opacity_active'):
            continue
        m = mask(p)
        for w, k in plain.items():
            if walls[w]['height_top'] >= p['height_top'] and m.any() and (m & k).sum() > COVERED * m.sum():
                out['FAULT steel over print'].append('%s (%g) over %s (%g): %.0f %%' % (w, walls[w]['height_top'], n, p['height_top'], 100 * (m & k).sum() / m.sum()))

    # rollover wires
    for n, p in P.items():
        s = spec.get(n)
        if kind(n) == 'trigger' and seen[n] and s:
            if 'switch' not in s:
                out['FAULT beam as a wire'].append('%s (no switch)' % n)
            elif re.search(r'\bopto\b|light beam|\bemitter\b', '%s %s' % (s.get('label', ''), s.get('src', '')), re.I):
                out['FAULT beam as a wire'].append(n)

    # materials
    metal, white = collections.defaultdict(list), collections.defaultdict(list)
    for n, p in P.items():
        for k in ('top_material', 'side_material', 'material', 'rubber_material', 'cap_material', 'base_material', 'skirt_material'):
            shown = p.get({'side_material': 'side_visible', 'cap_material': 'cap_visible', 'base_material': 'base_visible', 'skirt_material': 'skirt_visible'}.get(k, 'visible'), True)
            m = p.get(k)
            if not m or not shown or p.get('image') and k != 'side_material':
                continue
            if M.get(m, {}).get('type') == 1 and not M[m].get('is_opacity_active'):
                metal[m].append(n)
            if m in PLAIN:
                white[m].append(n)
    for (what, d) in (('LOOK mirror metal', metal), ('LOOK template look', white)):
        for m, ns in sorted(d.items(), key=lambda q: -len(set(q[1]))):
            ns = sorted(set(ns))
            out[what].append('%s: %d parts (%s%s)' % (m, len(ns), ', '.join(ns[:8]), ' ...' if len(ns) > 8 else ''))
    return out


def main():
    build = sys.argv[1]
    out = check(build)
    say = []
    for name in RULES:
        hit = out.get(name, [])
        say.append('%-24s %s' % (name, 'none' if not hit else '%d: %s' % (len(hit), '; '.join(hit))))
    faults = sum(1 for v in say if v.startswith('FAULT') and not v.endswith(' none'))
    say.append('looks lint: %s' % ('%d kinds of fault' % faults if faults else 'no fault'))
    print('\n'.join(say))
    with open(os.path.join(build, 'looks-lint.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(say) + '\n')
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
