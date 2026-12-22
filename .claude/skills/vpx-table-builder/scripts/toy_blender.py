"""Blender (headless) for a toy's model: a photo's own camera, renders, triangle reduction, unwrapping and baking.
Only for scripts that Blender itself runs:

    blender.exe --background --factory-startup --threads 4 --python <recipe.py> -- <args>

The recipe puts this folder on sys.path and imports this file. VPX's numbers are left handed (x right, y toward the player,
z up); Blender's world here is x, -y, z of them. to_object / from_object convert, so everything else stays in VPX units.
"""
import math
import os
import subprocess
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo_cam
import toy_mesh

FLIP = np.array([1., -1., 1.])


def game_running():
    """a table test is on: it needs the graphics card to itself"""
    try:
        return 'vpinballx' in subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, timeout=30).stdout.lower()
    except Exception:
        return True


def start(samples=24, threads=3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module='cycles')
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.render.threads_mode, s.render.threads = 'FIXED', threads
    s.view_settings.view_transform = 'Standard'
    s.render.film_transparent = True
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'
    s.cycles.device = 'CPU'
    if not game_running():
        pr = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA'):
            try:
                pr.compute_device_type = t
                pr.get_devices()
                if any(d.type == t for d in pr.devices):
                    for d in pr.devices:
                        d.use = d.type == t
                    s.cycles.device = 'GPU'
                    break
            except TypeError:
                pass
    return s


def to_object(V, T, name='toy', smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata((np.asarray(V) * FLIP).tolist(), [], np.asarray(T)[:, ::-1].tolist())
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def from_object(ob, uv=None):
    """V, T (and one texture place per triangle corner, v down) with the modifiers applied"""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', V)
    n = len(me.loop_triangles)
    T, L = np.empty(n * 3, int), np.empty(n * 3, int)
    me.loop_triangles.foreach_get('vertices', T)
    me.loop_triangles.foreach_get('loops', L)
    out = [V.reshape(-1, 3) * FLIP, T.reshape(-1, 3)[:, ::-1]]
    if uv:
        U = np.empty(len(me.loops) * 2)
        me.uv_layers[uv].uv.foreach_get('vector', U)
        U = U.reshape(-1, 2)[L].reshape(-1, 3, 2)[:, ::-1]
        out.append(np.stack([U[..., 0], 1 - U[..., 1]], -1))
    bpy.data.meshes.remove(me)
    return out


def camera(cam, w, h):
    """stand where the photo was taken: cam is a photo_cam.Cam for a picture of w x h pixels"""
    s = bpy.context.scene
    ob = s.camera
    if ob is None:
        ob = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        s.collection.objects.link(ob)
        s.camera = ob
    c = ob.data
    c.sensor_fit, c.sensor_width = 'HORIZONTAL', 36.
    c.lens = cam.q[0] * 36. / w
    c.shift_x, c.shift_y = (w / 2 - cam.q[7]) / w, (cam.q[8] - h / 2) / w
    S = np.diag([1., -1., -1.])
    M = np.eye(4)
    M[:3, :3] = S @ cam.R.T @ S
    M[:3, 3] = cam.centre() * FLIP
    from mathutils import Matrix
    ob.matrix_world = Matrix(M.tolist())
    far = np.linalg.norm(cam.centre()) + 3000
    c.clip_start, c.clip_end = 5., far
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    return ob


def light(suns=(((-.35, .45, .82), 2.2), ((.55, -.1, .83), .9), ((.1, .9, .42), .7)), sky=(.75, .8, 1., .45), angle=20):
    """suns: (direction to the light, strength); sky: colour and strength of light from everywhere"""
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    from mathutils import Vector
    for i, (d, k) in enumerate(suns):
        l = bpy.data.lights.new('sun%d' % i, 'SUN')
        l.energy, l.angle = k, math.radians(angle)
        o = bpy.data.objects.new('sun%d' % i, l)
        o.rotation_euler = Vector(np.array(d) * FLIP).to_track_quat('Z', 'Y').to_euler()
        bpy.context.scene.collection.objects.link(o)
    w = bpy.context.scene.world or bpy.data.worlds.new('sky')
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg is None:
        bg = w.node_tree.nodes.new('ShaderNodeBackground')
        o = w.node_tree.nodes.new('ShaderNodeOutputWorld')
        w.node_tree.links.new(bg.outputs[0], o.inputs[0])
    bg.inputs[0].default_value = (*sky[:3], 1)
    bg.inputs[1].default_value = sky[3]


def material(name, colour=(.5, .5, .5), rough=.55, image=None, metal=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if image is not None:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image
        nt.links.new(t.outputs[0], b.inputs['Base Color'])
    return m


def picture(path):
    """render to a file; returns colour (h, w, 3) 0..255 and the mask of what the toy covers"""
    s = bpy.context.scene
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path, check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(h, w, 4)[::-1]
    return (np.clip(a[..., :3], 0, 1) * 255 + .5).astype(np.uint8), a[..., 3] > .5


def select(ob, also=()):
    bpy.ops.object.select_all(action='DESELECT')
    for o in (*also, ob):
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob


def reduced(ob, triangles, keep=None, factor=1.):
    """a copy with about this many triangles. keep: one weight per vertex, 0..1, high = keep detail there"""
    n = ob.copy()
    n.data = ob.data.copy()
    n.name = ob.name + '_low'
    bpy.context.scene.collection.objects.link(n)
    m = n.modifiers.new('less', 'DECIMATE')
    m.ratio = min(1., triangles / max(len(n.data.polygons), 1))
    m.use_collapse_triangulate = True
    if keep is not None:
        g = n.vertex_groups.new(name='keep')
        k = np.round(1 - .85 * np.clip(keep, 0, 1), 2)  # Blender reduces where the weight is high, and never where it is 0
        for v in np.unique(k):
            g.add(np.nonzero(k == v)[0].tolist(), float(v), 'REPLACE')
        m.vertex_group, m.vertex_group_factor = 'keep', factor
    select(n)
    bpy.ops.object.modifier_apply(modifier='less')
    return n


def unwrap(ob, angle=60, margin=.006):
    select(ob)
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name='uv')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0., correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob.data.uv_layers.active.name


def for_glb(ob, uv):
    """what toy_mesh.write_glb wants: vertices split along texture seams, with one smooth normal per place"""
    V, T, U = from_object(ob, uv)
    key = np.concatenate([T.reshape(-1, 1), np.round(U.reshape(-1, 2) * 65536)], 1).astype(np.int64)
    u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    src = u[:, 0]
    NT = inv.reshape(-1, 3)
    return V[src], NT, U.reshape(-1, 2)[first], toy_mesh.normals(V[src], NT, src)


def from_glb(path, image=None, turn=0., at=(0, 0, 0), scale=1., rough=.55):
    """the finished model as VPX will place it: its own normals and texture, turned like rot_z, moved to `at`"""
    V, T, UV, N = toy_mesh.read_glb(path)
    ob = to_object(photo_cam.turned(V * scale, turn) + np.asarray(at, float), T, os.path.basename(path))
    me = ob.data
    layer = me.uv_layers.new(name='uv')
    order = T[:, ::-1].ravel()
    layer.uv.foreach_set('vector', np.stack([UV[order, 0], 1 - UV[order, 1]], 1).astype(np.float32).ravel())
    me.normals_split_custom_set_from_vertices((photo_cam.turned(N, turn) * FLIP).tolist())
    im = bpy.data.images.load(image) if image else None
    me.materials.append(material(ob.name, rough=rough, image=im))
    return ob