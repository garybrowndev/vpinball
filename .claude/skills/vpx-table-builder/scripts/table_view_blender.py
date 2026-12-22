"""The Blender half of table_view.py (which starts it): draws a scene file and answers "what does this ray meet first?".

    blender.exe -b --factory-startup -P table_view_blender.py -- <job.json>

job.json: "scene" (.npz: V<i> points, N<i> normals, U<i> texture places, I<i> triangles of item i, table units), "items" (name, material,
image, solid), "materials" (VPX values), "views" [{"name", "P" 3x4, "size", "out", "samples"}], "env" (.hdr), "rays" (.npz in: E eyes and
D directions; .npz out: which item each ray meets first and how far, once among the solid parts, once among the clear ones), "threads".

A VPX view is no plain camera: Legacy stretches and shears the table. So each view's points are put through its matrix first (P = K [A|b],
points A x + b), and a plain camera with lens K looks at the result. Straight lines stay straight, what hides what stays the same; only
light and shade are a little skewed, like in VPX itself. The light is the pack's own environment
picture and nothing else, as in VPX with all lamps off (its two scene lights reach only the balls), scaled so that a white part shows its
picture as it is."""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

J = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
S = np.load(J['scene'])
U = .001                                                   # table units -> Blender units


def split(P):
    """P = K [A|b]: the lens (f, cx, cy) and A, b"""
    P = np.array(P, float)
    P /= np.linalg.norm(P[2, :3])
    r = P[2, :3]
    cx, cy = P[0, :3] @ r, P[1, :3] @ r
    f = (np.linalg.norm(P[0, :3] - cx * r) + np.linalg.norm(P[1, :3] - cy * r)) / 2
    M = np.linalg.inv([[f, 0, cx], [0, f, cy], [0, 0, 1]]) @ P
    return f, cx, cy, M[:, :3], M[:, 3]


def lin(v):
    c = np.array([v & 255, v >> 8 & 255, v >> 16 & 255]) / 255
    return [*np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4), 1.]


def material(key, it):
    m = J['materials'].get(it['material'], {'base_color': 0xffffff, 'glossy_color': 0x202020, 'type': 0, 'roughness': .3, 'opacity': 1})
    b = bpy.data.materials.new(key)
    b.use_nodes = True
    N, L = b.node_tree.nodes, b.node_tree.links
    N.clear()
    out, bs = N.new('ShaderNodeOutputMaterial'), N.new('ShaderNodeBsdfPrincipled')
    col = lin(m['base_color'])
    bs.inputs['Base Color'].default_value = col
    bs.inputs['Metallic'].default_value = float(m.get('type') == 1)
    bs.inputs['Roughness'].default_value = max(.08, .75 - .6 * m.get('roughness', .3))
    bs.inputs['Specular IOR Level'].default_value = .15 + .5 * (m.get('glossy_color', 0) & 255) / 255
    if 'Coat Weight' in bs.inputs:
        bs.inputs['Coat Weight'].default_value = (m.get('clearcoat_color', 0) & 255) / 255 * .6
    tex = None
    if it['image']:
        tex = N.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(it['image'], check_existing=True)
        mul = N.new('ShaderNodeMix')
        mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
        mul.inputs[0].default_value = 1
        L.new(tex.outputs[0], mul.inputs[6])
        mul.inputs[7].default_value = col
        L.new(mul.outputs[2], bs.inputs['Base Color'])
        L.new(mul.outputs[2], bs.inputs['Emission Color'])
    else:
        bs.inputs['Emission Color'].default_value = col
    bs.inputs['Emission Strength'].default_value = it['own_light']
    if it['solid']:
        L.new(bs.outputs[0], out.inputs[0])
        return b
    # clear: as see-through as the opacity and the image's alpha say, with a shine that grows toward the edge
    mix, tr = N.new('ShaderNodeMixShader'), N.new('ShaderNodeBsdfTransparent')
    fac = N.new('ShaderNodeMath')
    fac.operation = 'MULTIPLY'
    fac.inputs[0].default_value = fac.inputs[1].default_value = m.get('opacity', 1)
    if tex:
        L.new(tex.outputs[1], fac.inputs[0])
    else:
        fac.inputs[0].default_value = 1
    L.new(fac.outputs[0], mix.inputs[0])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(bs.outputs[0], mix.inputs[2])
    gl, fr, m2 = N.new('ShaderNodeBsdfGlossy'), N.new('ShaderNodeFresnel'), N.new('ShaderNodeMixShader')
    gl.inputs['Roughness'].default_value = .12
    geo, ior = N.new('ShaderNodeNewGeometry'), N.new('ShaderNodeMapRange')
    ior.inputs['To Min'].default_value, ior.inputs['To Max'].default_value = 1.4, 1 / 1.4      # a sheet from behind: not the inside of a block
    L.new(geo.outputs['Backfacing'], ior.inputs['Value'])
    L.new(ior.outputs[0], fr.inputs['IOR'])
    L.new(fr.outputs[0], m2.inputs[0])
    L.new(mix.outputs[0], m2.inputs[1])
    L.new(gl.outputs[0], m2.inputs[2])
    L.new(m2.outputs[0], out.inputs[0])
    return b


def draw(v):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    f, cx, cy, A, b = split(v['P'])
    W, H = v['size']
    q, s, r = np.linalg.svd(A)
    R = q @ r                                              # the turn alone, for normals' and the sky's directions
    An = np.linalg.inv(A).T
    F = np.array([1, -1, -1.])                             # picture axes (right, down, away) -> Blender's camera axes
    mats = {}
    for i, it in enumerate(J['items']):
        if it['name'] in v.get('hide', []):
            continue
        P3 = (S['V%d' % i] @ A.T + b) * F * U
        me = bpy.data.meshes.new(it['name'])
        T = S['I%d' % i].copy()
        n = S['N%d' % i] @ An.T * F
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        back = (np.cross(P3[T[:, 1]] - P3[T[:, 0]], P3[T[:, 2]] - P3[T[:, 0]]) * n[T].sum(1)).sum(1) < 0
        T[back] = T[back][:, ::-1]                         # a view turns shapes inside out (left-handed table axes): wind by the normals
        me.from_pydata(P3.tolist(), [], T.tolist())
        uv = me.uv_layers.new()
        t = S['U%d' % i][T.reshape(-1)]
        uv.data.foreach_set('uv', np.c_[t[:, 0], 1 - t[:, 1]].astype(np.float32).ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
        me.normals_split_custom_set_from_vertices(n.tolist())
        key = '%s|%s|%s|%s' % (it['material'], it['image'], it['solid'], it['own_light'])
        if key not in mats:
            mats[key] = material(key, it)
        me.materials.append(mats[key])
        o = bpy.data.objects.new(it['name'], me)
        sc.collection.objects.link(o)
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    bg = next(n for n in N if n.type == 'BACKGROUND')
    bg.inputs[1].default_value = v.get('sky', 1.78)
    if J.get('env'):
        env, mp, co = N.new('ShaderNodeTexEnvironment'), N.new('ShaderNodeMapping'), N.new('ShaderNodeTexCoord')
        env.image = bpy.data.images.load(J['env'])
        # Blender's ray direction d (camera axes) -> table (x, y, h) -> a sky with h up
        C = R.T @ np.diag(F)
        mp.inputs['Rotation'].default_value = Matrix((np.diag([1, -1, 1.]) @ C).tolist()).to_euler()
        L.new(co.outputs['Generated'], mp.inputs[0])
        L.new(mp.outputs[0], env.inputs[0])
        L.new(env.outputs[0], bg.inputs[0])
    else:
        bg.inputs[0].default_value = (.6, .6, .62, 1)
    sc.world = w
    c = bpy.data.cameras.new('c')
    c.sensor_fit, c.sensor_width, c.lens = 'HORIZONTAL', 36., f * 36 / W
    c.shift_x, c.shift_y = (W / 2 - cx) / W, (cy - H / 2) / W
    c.clip_start, c.clip_end = .01, 100
    o = bpy.data.objects.new('c', c)
    sc.collection.objects.link(o)
    sc.camera = o
    r = sc.render
    r.engine = 'CYCLES'
    r.threads_mode, r.threads = 'FIXED', J.get('threads', 3)
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        pr.compute_device_type = 'OPTIX'
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == 'OPTIX'
        sc.cycles.device = 'GPU' if any(d.use for d in pr.devices) else 'CPU'
    except Exception as e:                                 # no graphics card: slower, same picture
        print('CPU:', e)
    sc.cycles.samples, sc.cycles.use_denoising = v.get('samples', 96), True
    sc.cycles.transparent_max_bounces, sc.cycles.max_bounces = 24, 5
    sc.view_settings.view_transform = 'Standard'
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.image_settings.file_format = 'PNG'
    r.filepath = v['out']
    bpy.ops.render.render(write_still=True)
    print('drew', v['name'], v['out'], W, H, sc.cycles.device)


def rays():
    """first hit of every ray, among the solid and among the clear parts"""
    Q = np.load(J['rays'])
    E, D = Q['E'].astype(float), Q['D'].astype(float)
    res = {}
    for kind in ('solid', 'clear'):
        V, T, own, n = [], [], [], 0
        for i, it in enumerate(J['items']):
            if it['solid'] == (kind == 'solid') and not it.get('no_rays'):
                V.append(S['V%d' % i])
                T.append(S['I%d' % i] + n)
                own += [i] * len(T[-1])
                n += len(V[-1])
        item, far = np.full(len(D), -1, np.int32), np.full(len(D), np.inf, np.float32)
        if V:
            tree, own = BVHTree.FromPolygons(np.vstack(V).tolist(), np.vstack(T).tolist(), all_triangles=True), np.array(own)
            one = len(E) == 1
            e0 = Vector(E[0].tolist())
            cast = tree.ray_cast
            for k, d in enumerate(D.tolist()):
                h = cast(e0 if one else Vector(E[k].tolist()), Vector(d))
                if h[2] is not None:
                    item[k], far[k] = own[h[2]], h[3]
        res[kind + '_item'], res[kind + '_far'] = item, far
    np.savez(J['rays_out'], **res)
    print('rays', len(D))


if J.get('rays'):
    rays()
for v in J.get('views', []):
    draw(v)
print('DONE')
