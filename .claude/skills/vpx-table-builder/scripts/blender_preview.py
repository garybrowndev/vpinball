"""Look at the .glb files plates.py made, lit, from any place on the table (headless Blender, nothing is installed).

    blender.exe --background --factory-startup --python blender_preview.py -- <toy>-parts.json <out.png> [ex,ey,eh] [ax,ay,ah] [lens mm] [turn]

ex,ey,eh = eye and ax,ay,ah = what it looks at, in table units (x, y, height). Default: a player's eye. turn = name:deg,...
turns or tilts parts as the script would ("HouseTurret:rz=45,HouseStairs:rx=10"). Faces are drawn from the outside only, as
VPX does: a hole in the picture is a face that points the wrong way. Blender counts V from the other end than VPX, so the
picture is flipped here. Keeps to 3 threads."""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

U = .0254 * 1.0625 / 50
arg = sys.argv[sys.argv.index('--') + 1:]
P = json.load(open(arg[0], encoding='utf-8'))
beside = lambda f: os.path.join(os.path.dirname(os.path.abspath(arg[0])), f)      # the list names its files as they lie beside it
eye = [float(v) for v in arg[2].split(',')] if len(arg) > 2 else [476, 2500, 1500]
at = [float(v) for v in arg[3].split(',')] if len(arg) > 3 else [410, 260, 160]
lens = float(arg[4]) if len(arg) > 4 else 85
turn = {}
for t in (arg[5].split(',') if len(arg) > 5 else []):
    n, q = t.split(':')
    turn[n] = (q.split('=')[0], float(q.split('=')[1]))
# table (x right, y to the player, h up) -> Blender (x, -y, z up)
B = lambda x, y, h: Vector((x * U, -y * U, h * U))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for n, d in P.items():
    bpy.ops.import_scene.gltf(filepath=beside(d['mesh']))
    o = bpy.context.selected_objects[0]
    for uv in o.data.uv_layers[0].data:
        uv.uv[1] = 1 - uv.uv[1]
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    m.use_backface_culling = True
    N = m.node_tree.nodes
    tex = N.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(beside(d['image']), check_existing=True)
    bs = next(k for k in N if k.type == 'BSDF_PRINCIPLED')
    bs.inputs['Roughness'].default_value = .6
    L = m.node_tree.links
    L.new(tex.outputs[0], bs.inputs['Base Color'])
    if d.get('follows', '').startswith('lamp'):
        L.new(tex.outputs[0], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = 1.
    # Cycles draws both sides: make the back see-through
    out = next(k for k in N if k.type == 'OUTPUT_MATERIAL')
    mix, tr, g = N.new('ShaderNodeMixShader'), N.new('ShaderNodeBsdfTransparent'), N.new('ShaderNodeNewGeometry')
    L.new(g.outputs['Backfacing'], mix.inputs[0])
    L.new(bs.outputs[0], mix.inputs[1])
    L.new(tr.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs[0])
    o.data.materials.clear()
    o.data.materials.append(m)
    k, a = turn.get(n, ('', 0))
    # VPX turns clockwise seen from above for a positive ObjRotZ / RotZ (y points to the player)
    R = Euler((0, 0, -math.radians(d['prim_rot2_z']))).to_matrix() @ (
        Euler((0, 0, -math.radians(a))) if k == 'rz' else Euler((-math.radians(a), 0, 0)) if k == 'rx' else Euler((0, 0, 0))).to_matrix()
    o.rotation_mode = 'QUATERNION'
    o.matrix_world = Matrix.Translation(B(*d['position'])) @ R.to_4x4() @ (o.matrix_world.to_3x3().to_4x4())
bpy.ops.mesh.primitive_plane_add(size=3, location=(B(476, 1000, 0)))
g = bpy.data.materials.new('floor')
g.use_nodes = True
next(k for k in g.node_tree.nodes if k.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.12, .14, .16, 1)
bpy.context.object.data.materials.append(g)
for p, e, s in (((100, 1100, 1400), 6, .6), ((900, 900, 1200), 4, .5), ((476, -200, 900), 2, .5)):
    l = bpy.data.lights.new('l', 'AREA')
    l.energy, l.size = e, s
    o = bpy.data.objects.new('l', l)
    o.location = B(*p)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = (B(*at) - B(*p)).to_track_quat('-Z', 'Y')
    sc.collection.objects.link(o)
c = bpy.data.cameras.new('c')
c.lens, c.clip_start = lens, .01
o = bpy.data.objects.new('c', c)
o.location = B(*eye)
o.rotation_mode = 'QUATERNION'
o.rotation_quaternion = (B(*at) - B(*eye)).to_track_quat('-Z', 'Y')
sc.collection.objects.link(o)
sc.camera = o
w = bpy.data.worlds.new('w')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .5, .55, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .6
sc.world = w
r = sc.render
r.engine = 'CYCLES'
r.threads_mode, r.threads = 'FIXED', 3
sc.cycles.samples = 24
sc.cycles.use_denoising = False
sc.view_settings.view_transform = 'Standard'
r.resolution_x, r.resolution_y = 1300, 1000
r.filepath = arg[1]
bpy.ops.render.render(write_still=True)
print('written', arg[1])
