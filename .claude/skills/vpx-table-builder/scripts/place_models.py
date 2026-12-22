"""Put a title's 3D toys (titles/<set>/looks-models.json) into a generated VPZ folder pack: mesh, image, material and one primitive
per toy. Toys never touch play: no collision, no hit events, `toy` on.

    python -I place_models.py <looks-models.json> <pack folder> <work folder> [--group Layout]

gen_table.py can call place(pack, looks, work_dir) right after it has written table.json; it returns the part names added. The meshes and
images stay in the work folder on SERVER ("mesh"/"image" are paths inside it): they are models of someone's toys, not for the repo. They come out
of Blender by hand, so each has its content in its name (ready.py keep): a new one gets a new name, and older builds keep theirs.
A model's "lit" (0..1) is how much of its own colour shows without light, as at the plates (looks_build.py, LIT).
"reshape" on a model, or on one of its parts, corrects its shape by measured numbers, without a new file: see reshape().
A toy that swings with a moving part ("hinge") is not static: its mesh is written in that part's frame, and script_lines(looks) gives the
VBScript that turns and slides it with the motor.
"""
import json
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ready
import toy_cam
import toy_mesh

# every key a primitive carries (src/parts/primitive.h; a part file of exampleTable.vpz has the same set), with a toy's values
PRIMITIVE = {
    '$type': 'primitive', 'ui_locked': False, 'ui_visible': True, 'legacy_layer': 0, 'named_layer': '', 'part_group': '', 'add_blend': False,
    'collidable': False, 'color': 16777215, 'collision_reduction_factor': 0.0, 'disable_lighting_below': 0.0, 'disable_lighting_top': 0.0,
    'display_texture': True, 'draw_textures_inside': False, 'backfaces_enabled': False, 'ui_edge_factor': 0.25, 'elasticity': 0.3,
    'elasticity_falloff': 0.0, 'alpha': 100.0, 'hitEvent': False, 'image': '', 'toy': True, 'lightmap': '', 'mesh_file': '',
    'physics_material': '', 'material': '', 'normal_map': '', 'object_space_normal_map': False, 'overwrite_physics': True, 'depth_bias': 0.0,
    'reflection_enabled': True, 'reflection_probe': '', 'refraction_probe': '', 'friction': 0.3, 'scatter': 0.0, 'reflection_strength': 1.0,
    'refraction_thickness': 10.0, 'prim_rot1_x': 0.0, 'prim_rot1_y': 0.0, 'prim_rot1_z': 0.0, 'prim_trans_x': 0.0, 'prim_trans_y': 0.0,
    'prim_trans_z': 0.0, 'prim_rot2_x': 0.0, 'prim_rot2_y': 0.0, 'prim_rot2_z': 0.0, 'side_color': 9868950, 'sides': 4, 'state_src_link': '',
    'static_rendering': True, 'threshold': 2.0, 'visible': True, 'use_mesh': True, 'position': None, 'size': None, 'use_depth_mask': True,
    'mesh': ''}
# the image is the colour (the shader multiplies it by base_color, so that stays white)
MATERIAL = {'$type': 'material', 'type': 0, 'wrap_lighting': 0.25, 'roughness': 0.3, 'glossy_image_lerp': 1.0, 'thickness': 0.05, 'edge': 1.0,
            'edge_alpha': 1.0, 'opacity': 1.0, 'base_color': 16777215, 'glossy_color': 2105376, 'clearcoat_color': 0, 'refraction_tint': 16777215,
            'is_opacity_active': False, 'elasticity': 0.0, 'elasticity_falloff': 0.0, 'friction': 0.0, 'scatter_angle': 0.0}


def load(path):
    with open(path, encoding='utf-8-sig') as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write('\n')


def reshape(V, steps):
    """moves regions of a mesh (its own zero and axes, VPX units). Each step: "box": [[x0, y0, z0], [x1, y1, z1]] moves whole, null = no limit there;
    "soft": [x, y, z] the way from there to where nothing moves (or [below, above]); "by": [dx, dy, dz]"""
    V = V.copy()
    for q in steps:
        w = np.ones(len(V))
        for i, (lo, hi, soft) in enumerate(zip(*q['box'], q['soft'])):
            a, b = soft if isinstance(soft, list) else (soft, soft)
            out = np.maximum(0 if lo is None else (lo - V[:, i]) / max(a, 1e-6), 0 if hi is None else (V[:, i] - hi) / max(b, 1e-6))
            t = 1 - np.clip(out, 0, 1)
            w *= t * t * (3 - 2 * t)
        V += w[:, None] * q['by']
    return V


def place(pack, looks, work_dir, group='Layout'):
    from PIL import Image
    table = load(os.path.join(pack, 'table.json'))
    used, names = {p['model'] for p in looks['parts']}, []
    for name in sorted(used):
        m = looks['models'][name]
        toy_mesh.read_glb(ready.check(work_dir, m['mesh']))        # stops on a file VPX could not read
        src = ready.check(work_dir, m['image'])
        image, mat = m.get('image_name', 'Toy_' + name), m.get('material_name', 'Toy ' + name)
        ext = os.path.splitext(src)[1]
        os.makedirs(os.path.join(pack, 'images'), exist_ok=True)
        shutil.copy2(src, os.path.join(pack, 'images', image + ext))
        with Image.open(src) as im:
            w, h = im.size
        if w % 4 or h % 4:
            raise SystemExit(f'{src}: {w}x{h}; GPU texture compression wants multiples of 4')
        save(os.path.join(pack, 'images', image + '.json'), {'$type': 'image', 'import_path': os.path.basename(src), 'width': w, 'height': h,
                                                             'alpha_test': -1.0, 'opaque': True})
        save(os.path.join(pack, 'materials', mat + '.json'), dict(MATERIAL, **m.get('material', {})))
        if mat not in table['materials']:
            table['materials'] = sorted(table['materials'] + [mat])
    os.makedirs(os.path.join(pack, 'meshes'), exist_ok=True)
    for p in looks['parts']:
        m, n = looks['models'][p['model']], p['name']
        if n in table['parts'] or os.path.exists(os.path.join(pack, 'parts', n + '.json')):
            raise SystemExit(f'{n}: the pack already has a part of that name')
        src, dst, h = os.path.join(work_dir, m['mesh']), os.path.join(pack, 'meshes', n + '.glb'), p.get('hinge')     # VPX keeps one mesh file per part
        k, at = float(p.get('scale', 1)), [p['x'], p['y'], p['z']]
        turns = {'prim_rot1_z': float(p.get('rot_z', 0))}
        fix = m.get('reshape', []) + p.get('reshape', [])
        if fix and h:
            raise SystemExit(f'{n}: "reshape" is not made for a toy on a hinge')
        if h:
            on_hinge(src, dst, p)
            k, at = 1., h['position']
            s = next((s for s in h['states'] if s[0] == h.get('start', 0)), h['states'][0])
            turns = {'prim_rot1_x': float(s[1]), 'prim_trans_y': float(s[2]), 'prim_trans_z': float(s[3]), 'prim_rot2_z': float(h['turn'])}
        elif fix:
            V, T, UV, N = toy_mesh.read_glb(src)[:4]
            toy_mesh.write_glb(dst, reshape(V, fix), T, UV, N)
        else:
            shutil.copy2(src, dst)
        save(os.path.join(pack, 'parts', n + '.json'),
             dict(PRIMITIVE, part_group=group, named_layer=group, image=m.get('image_name', 'Toy_' + p['model']), material=m.get('material_name', 'Toy ' + p['model']),
                  disable_lighting_top=float(m.get('lit', 0)), static_rendering=not h, mesh='meshes/' + n + '.glb', position=dict(zip('xyzw', [*map(float, at), 0.0])),
                  size={'x': k, 'y': k, 'z': k, 'w': 0.0}, **turns))
        names.append(n)
    table['parts'] += names
    save(os.path.join(pack, 'table.json'), table)
    return names


def turn_x(p, deg):
    """VPX's RotX: positive lifts what lies toward the player"""
    a = np.radians(deg)
    return np.stack([p[:, 0], p[:, 1] * np.cos(a) - p[:, 2] * np.sin(a), p[:, 1] * np.sin(a) + p[:, 2] * np.cos(a)], 1)


def on_hinge(src, dst, p):
    """Write the toy's mesh in the frame of the part it swings with: zero = the pivot, RotX 0 = that part's own rest pose.
    p's x, y, z, rot_z say where the toy was measured, hinge.measured_at the RotX of that pose."""
    h, k = p['hinge'], float(p.get('scale', 1))
    V, T, UV, N = toy_mesh.read_glb(src)[:4]
    out = []
    for q, off in ((V * k, np.array([p['x'], p['y'], p['z']], float) - h['position']), (N, 0)):
        out.append(turn_x(toy_cam.turned(toy_cam.turned(q, p.get('rot_z', 0)) + off, -h['turn']), -h['measured_at']))
    toy_mesh.write_glb(dst, out[0], T, UV, out[1])


def script_lines(looks, pos='bldP'):
    """VBScript per motor: {mech number: [lines]}, for the motor timer after it has read the position into `pos`: straight lines between
    hinge.states [[motor, RotX, TransY, TransZ], ...]. VPX moves the toy (Trans) before it turns it (RotX), so Trans is a slide on the swinging part."""
    out = {}
    for p in looks['parts']:
        h = p.get('hinge')
        if not h:
            continue
        st, what = sorted(h['states']), ('RotX', 'TransY', 'TransZ')
        rest = lambda s: [f'\t{p["name"]}.{w} = {v:g}' for w, v in zip(what, s[1:])]
        lines = [f'If {pos} <= {st[0][0]:g} Then', *rest(st[0])]
        for a, b in zip(st, st[1:]):
            lines.append(f'ElseIf {pos} < {b[0]:g} Then')
            for w, u, v in zip(what, a[1:], b[1:]):
                lines.append(f'\t{p["name"]}.{w} = {u:g}' + (f' + ({pos} - {a[0]:g}) * ({(v - u) / (b[0] - a[0]):.6g})' if v != u else ''))
        out.setdefault(int(h['mech']), []).extend(lines + ['Else', *rest(st[-1]), 'End If'])
    return out

if __name__ == '__main__':
    a = sys.argv[1:]
    g = a[a.index('--group') + 1] if '--group' in a else 'Layout'
    L = load(a[0])
    print('added: ' + ', '.join(place(a[1], L, a[2], g)))
    for m, lines in script_lines(L).items():
        print('motor %d:\n\t' % m + '\n\t'.join(lines))
