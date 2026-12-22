"""A title's 3D toys (titles/<set>/looks-models.json) for the build: meshes, images, materials and places. Toys never touch play: no
collision, no hit events, `toy` on.

    python -I place_models.py <looks-models.json> <pack folder> <work folder> [--group Layout]      puts them into a pack, to try them

make() gives looks_build.py its lists (looks file: "add": [{"file": "looks-models.json", "by": "place_models"}]). The meshes and images stay
in the work folder on SERVER ("mesh"/"image" are paths inside it): they are models of someone's toys, not for the repo.

A toy on a moving part has a "hinge": its mesh is written in that part's frame (zero = the pivot, RotX 0 = that part's rest pose), so it takes
the same motion table: "states": [[motor, RotX, TransY, TransZ], ...]. VPX moves a primitive (Trans) before it turns it (RotX), so Trans is a slide
on the swinging part. "caps" raise the visible top of a spec wall (a steel bracket) to where the toy stands; the wall itself stays as it is.
"""
import json
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toy_cam
import toy_mesh

AXES = ['RotX', 'TransY', 'TransZ']                         # what the columns of "states" move
KEYS = {'RotX': 'prim_rot1_x', 'TransY': 'prim_trans_y', 'TransZ': 'prim_trans_z'}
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
MATERIAL = {'type': 0, 'wrap_lighting': 0.25, 'roughness': 0.3, 'glossy_image_lerp': 1.0, 'thickness': 0.05, 'edge': 1.0,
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


def turn_x(p, deg):
    """VPX's RotX: positive lifts what lies toward the player"""
    a = np.radians(deg)
    return np.stack([p[:, 0], p[:, 1] * np.cos(a) - p[:, 2] * np.sin(a), p[:, 1] * np.sin(a) + p[:, 2] * np.cos(a)], 1)


def on_hinge(src, dst, p):
    """the mesh in the frame of the part it swings with. p's x, y, z, rot_z say where the toy was measured, hinge.measured_at the RotX of that pose"""
    h = p['hinge']
    V, T, UV, N = toy_mesh.read_glb(src)[:4]
    out = []
    for q, off in ((V, np.array([p['x'], p['y'], p['z']], float) - h['position']), (N, 0)):
        out.append(turn_x(toy_cam.turned(toy_cam.turned(q, p.get('rot_z', 0)) + off, -h['turn']), -h['measured_at']))
    toy_mesh.write_glb(dst, out[0], T, UV, out[1])


def make(path, work, out, spec=None):
    """what looks_build.py takes: walls, meshes, images {name: (file, opaque)}, materials {name: values}. Meshes go to the folder `out`.
    spec: the table's spec (for "caps"), or none"""
    from PIL import Image
    looks = load(path)
    walls, meshes, images, materials = [], [], {}, {}
    os.makedirs(out, exist_ok=True)
    for p in looks['parts']:
        m, n, h = looks['models'][p['model']], p['name'], p.get('hinge')
        src, pic, dst = os.path.join(work, m['mesh']), os.path.join(work, m['image']), os.path.join(out, p['name'] + '.glb')
        toy_mesh.read_glb(src)                              # stops on a file VPX could not read
        if m['image_name'] not in images:
            with Image.open(pic) as im:
                if im.size[0] % 4 or im.size[1] % 4:
                    raise SystemExit(f'{pic}: {im.size}; GPU texture compression wants multiples of 4')
            images[m['image_name']] = (pic, True)
            materials[m['material_name']] = dict(MATERIAL, **m.get('material', {}))
        d = dict(name=n, mesh=dst, image=m['image_name'], material=m['material_name'], lit=float(m.get('lit', 0)), follow=None)
        if h:
            on_hinge(src, dst, p)
            d.update(position=h['position'], turn=h['turn'], follow=[{'mech': h['mech'], 'axis': a, 'at': [[s[0], s[i + 1]] for s in h['states']]} for i, a in enumerate(AXES)])
        else:
            shutil.copy2(src, dst)                          # VPX keeps one mesh file per part
            d.update(position=[p['x'], p['y'], p['z']], turn=p.get('rot_z', 0))
        meshes.append(d)
    for c in looks.get('caps', []) if spec else []:
        of = next(q for q in spec['parts'] if q['name'] == c['of'])
        if of['height'] < c['height']:
            walls.append(dict(name=c['name'], points=[q[:2] for q in of['points']], height_bottom=of['height'], height=c['height'], material=of.get('material', 'Metal'), lit=0.))
    return walls, meshes, images, materials


def pose(follow, motor=None):
    """a part's turn and slide with the motor there, or at its first position"""
    return {KEYS[w['axis']]: float(np.interp(w['at'][0][0] if motor is None else motor, *zip(*w['at']))) for w in follow or []}


def place(pack, path, work, group='Layout'):
    """into a pack that is written already, to try the toys alone"""
    from PIL import Image
    table = load(os.path.join(pack, 'table.json'))
    _, meshes, images, materials = make(path, work, os.path.join(pack, 'meshes'))
    for name, (f, opaque) in images.items():
        ext = os.path.splitext(f)[1]
        os.makedirs(os.path.join(pack, 'images'), exist_ok=True)
        shutil.copy2(f, os.path.join(pack, 'images', name + ext))
        with Image.open(f) as im:
            w, h = im.size
        save(os.path.join(pack, 'images', name + '.json'), {'$type': 'image', 'import_path': name + ext, 'width': w, 'height': h, 'alpha_test': -1.0, 'opaque': opaque})
    for name, m in materials.items():
        save(os.path.join(pack, 'materials', name + '.json'), {'$type': 'material', **m})
    for d in meshes:
        f = os.path.join(pack, 'parts', d['name'] + '.json')
        if d['name'] in table['parts'] or os.path.exists(f):
            raise SystemExit(f'{d["name"]}: the pack already has a part of that name')
        save(f, dict(PRIMITIVE, part_group=group, named_layer=group, image=d['image'], material=d['material'], static_rendering=not d['follow'], disable_lighting_top=d['lit'],
                     mesh='meshes/' + d['name'] + '.glb', position=dict(zip('xyzw', [*map(float, d['position']), 0.0])), size={'x': 1.0, 'y': 1.0, 'z': 1.0, 'w': 0.0},
                     prim_rot2_z=float(d['turn']), **pose(d['follow'])))
    table['materials'] = sorted(set(table['materials']) | set(materials))
    table['parts'] += [d['name'] for d in meshes]
    save(os.path.join(pack, 'table.json'), table)
    return [d['name'] for d in meshes]


if __name__ == '__main__':
    a = sys.argv[1:]
    g = a[a.index('--group') + 1] if '--group' in a else 'Layout'
    print('added: ' + ', '.join(place(a[1], a[0], a[2], g)))
