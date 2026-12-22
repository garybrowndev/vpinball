"""Put a title's 3D toys (titles/<set>/looks-models.json) into a generated VPZ folder pack: mesh, image, material and one primitive
per toy. Toys never touch play: no collision, no hit events, `toy` on.

    python -I place_models.py <looks-models.json> <pack folder> <work folder> [--group Layout]

gen_table.py can call place(pack, looks, work_dir) right after it has written table.json; it returns the part names added. The meshes and
images stay in the work folder on SERVER ("mesh"/"image" are paths inside it): they are models of someone's toys, not for the repo.
A toy that follows a motor ("follows") is not static; script_lines(looks) gives the VBScript that shows, hides and slides it.
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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


def place(pack, looks, work_dir, group='Layout'):
    from PIL import Image
    table = load(os.path.join(pack, 'table.json'))
    used, names = {p['model'] for p in looks['parts']}, []
    for name in sorted(used):
        m = looks['models'][name]
        toy_mesh.read_glb(os.path.join(work_dir, m['mesh']))        # stops on a file VPX could not read
        src = os.path.join(work_dir, m['image'])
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
        shutil.copy2(os.path.join(work_dir, m['mesh']), os.path.join(pack, 'meshes', n + '.glb'))     # VPX keeps one mesh file per part
        k = float(p.get('scale', 1))
        save(os.path.join(pack, 'parts', n + '.json'),
             dict(PRIMITIVE, part_group=group, named_layer=group, image=m.get('image_name', 'Toy_' + p['model']), material=m.get('material_name', 'Toy ' + p['model']),
                  static_rendering='follows' not in p, visible='follows' not in p, mesh='meshes/' + n + '.glb', prim_rot1_z=float(p.get('rot_z', 0)),
                  position={'x': float(p['x']), 'y': float(p['y']), 'z': float(p['z']), 'w': 0.0}, size={'x': k, 'y': k, 'z': k, 'w': 0.0}))
        names.append(n)
    table['parts'] += names
    save(os.path.join(pack, 'table.json'), table)
    return names


def script_lines(looks, pos='bldP'):
    """VBScript per motor: {mech number: [lines]}, for the motor timer after it has read the position into `pos`.
    follows: {"mech": n, "from": a, "to": b, "lift": h}: hidden up to a, then sliding down from h above its place, there at b"""
    out = {}
    for p in looks['parts']:
        f = p.get('follows')
        if not f:
            continue
        n, a, b = p['name'], float(f['from']), float(f['to'])
        out.setdefault(int(f['mech']), []).extend([
            f'{n}.Visible = ({pos} > {a:g})',
            f'If {pos} >= {b:g} Then',
            f'\t{n}.TransZ = 0',
            f'ElseIf {pos} > {a:g} Then',
            f'\t{n}.TransZ = {float(f.get("lift", 0)):g} * ({b:g} - {pos}) / {b - a:g}',
            'End If'])
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    g = a[a.index('--group') + 1] if '--group' in a else 'Layout'
    L = load(a[0])
    print('added: ' + ', '.join(place(a[1], L, a[2], g)))
    for m, lines in script_lines(L).items():
        print('motor %d:\n\t' % m + '\n\t'.join(lines))
