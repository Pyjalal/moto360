# MOTO360 helmet HUD, revision B product model. Proposed concept, unvalidated.
# See-through optics pod + chin-bar main unit + speaker in a stand-in full-face helmet.
# Units: 1 Blender unit = 1 mm.
#
#   blender -b --python build_hud_revb.py -- --render      build, save .blend, render 4 PNGs
#   (inside Blender)  exec(open(path).read())               build only
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else bpy.path.abspath('//')
RENDERS = os.path.join(os.path.dirname(HERE), 'renders')
AMBER = (1.0, 0.50, 0.03, 1)
YELLOW = (1.0, 0.78, 0.08, 1)

HELMET_C = Vector((0, 10, 10))            # centre of the helmet ellipsoids
EYE = Vector((32, 85, 0))                 # rider's right eye (rider faces +Y, right is +X)
CUBE_C = Vector((38, 121, 17))            # beamsplitter cube centre: about 30 mm in front of the eye, a little high
HERO_O = Vector((1500, 0, 0))
EXPL_O = Vector((3000, 0, 0))


# ---------------------------------------------------------------- helpers
def reset():
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
        for d in list(blk): blk.remove(d)
    sc.unit_settings.system = 'METRIC'; sc.unit_settings.scale_length = 0.001; sc.unit_settings.length_unit = 'MILLIMETERS'
    return sc


def coll(name):
    c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); return c


def mat(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = color
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = emit
        b.inputs['Emission Strength'].default_value = strength
    return m


def clear_mat(name, tint=(1, 1, 1, 1), gloss=0.08, rough=0.02):
    """Thin clear glass: mostly transparent with a little mirror reflection. Renders clean, no caustics."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); mix = nt.nodes.new('ShaderNodeMixShader')
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); gl = nt.nodes.new('ShaderNodeBsdfGlossy')
    tr.inputs['Color'].default_value = tint; gl.inputs['Roughness'].default_value = rough
    mix.inputs[0].default_value = gloss
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(gl.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def link(o, c):
    c.objects.link(o); return o


def obj_from(name, verts, faces, c, m=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = link(bpy.data.objects.new(name, me), c)
    if m: me.materials.append(m)
    return o


def box(name, lo, hi, c, m, r=0.0, seg=4):
    lo, hi = Vector(lo), Vector(hi)
    v = [(x, y, z) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = obj_from(name, v, f, c, m)
    if r > 0:
        b = o.modifiers.new('bevel', 'BEVEL'); b.width = r; b.segments = seg; b.limit_method = 'ANGLE'
        for p in o.data.polygons: p.use_smooth = True
    return o


def loft(name, x0, hy0, hz0, x1, hy1, hz1, c, m, r=1.0):
    v = [(x0, -hy0, -hz0), (x0, -hy0, hz0), (x0, hy0, -hz0), (x0, hy0, hz0), (x1, -hy1, -hz1), (x1, -hy1, hz1), (x1, hy1, -hz1), (x1, hy1, hz1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = obj_from(name, v, f, c, m)
    b = o.modifiers.new('bevel', 'BEVEL'); b.width = r; b.segments = 4; b.limit_method = 'ANGLE'
    for p in o.data.polygons: p.use_smooth = True
    return o


def cyl(name, p0, p1, radius, c, m, seg=48):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=radius, radius2=radius, depth=d.length)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), c); me.materials.append(m)
    o.matrix_world = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    for p in me.polygons: p.use_smooth = True
    return o


def ellipsoid(name, centre, radii, c, m, seg=96, rings=48):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=bm.verts); bmesh.ops.translate(bm, vec=centre, verts=bm.verts)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), c)
    if m: me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return o


def apply_mods(o):
    bpy.context.view_layer.objects.active = o
    for md in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)


def cut(o, tool, op='DIFFERENCE'):
    md = o.modifiers.new('bool', 'BOOLEAN'); md.operation = op; md.object = tool; md.solver = 'EXACT'
    apply_mods(o)


def wire(name, pts, radius, c, m):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 4
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    sp.use_endpoint_u = True; sp.order_u = 3; cu.resolution_u = 16
    o = link(bpy.data.objects.new(name, cu), c); cu.materials.append(m); return o


def group(name, objs, c, world=None):
    e = link(bpy.data.objects.new(name, None), c); e.empty_display_size = 5
    for o in objs: o.parent = e
    if world is not None: e.matrix_world = world
    return e


def frame(xaxis, yaxis, zaxis, origin):
    m = Matrix.Identity(4)
    for i, a in enumerate((xaxis, yaxis, zaxis)):
        a = Vector(a).normalized(); m[0][i], m[1][i], m[2][i] = a
    m.translation = Vector(origin); return m


def text(name, body, size, c, m, local):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    cu.extrude = 0.02; cu.materials.append(m)
    o = link(bpy.data.objects.new(name, cu), c); o.matrix_local = local; return o


# ---------------------------------------------------------------- materials
def materials():
    M = {}
    M['case'] = mat('case graphite', (0.035, 0.038, 0.045, 1), 0.55)
    M['case2'] = mat('case dark', (0.018, 0.02, 0.024, 1), 0.65)
    M['pad'] = mat('hook pad', (0.005, 0.005, 0.005, 1), 0.95)
    M['amber'] = mat('amber light', AMBER, 0.3, emit=AMBER, strength=18)
    M['yellow'] = mat('yellow image', YELLOW, 0.3, emit=YELLOW, strength=30)
    M['glass'] = clear_mat('cube glass', gloss=0.10)
    M['splitter'] = clear_mat('half mirror', tint=(0.9, 0.94, 1, 1), gloss=0.10, rough=0.15)
    M['lens'] = clear_mat('lens glass', tint=(0.8, 0.9, 1, 1), gloss=0.30)
    M['visor'] = clear_mat('visor', tint=(0.96, 0.98, 1, 1), gloss=0.10)
    M['pcb'] = mat('pcb', (0.02, 0.16, 0.07, 1), 0.45)
    M['metal'] = mat('metal', (0.75, 0.76, 0.78, 1), 0.3, 1.0)
    M['chip'] = mat('chip', (0.02, 0.02, 0.02, 1), 0.4)
    M['cream'] = mat('connector', (0.85, 0.8, 0.65, 1), 0.5)
    M['cell'] = mat('battery', (0.55, 0.57, 0.6, 1), 0.35, 0.8)
    M['oled'] = mat('display glass', (0.01, 0.01, 0.012, 1), 0.08)
    M['shell'] = mat('helmet shell', (0.82, 0.83, 0.85, 1), 0.28)
    M['eps'] = mat('liner eps', (0.07, 0.07, 0.075, 1), 0.9)
    M['fabric'] = mat('liner fabric', (0.035, 0.035, 0.04, 1), 1.0)
    M['rubber'] = mat('trim', (0.01, 0.01, 0.01, 1), 0.6)
    M['mesh'] = mat('speaker mesh', (0.06, 0.06, 0.065, 1), 0.45, 0.6)
    M['floor'] = mat('studio floor', (0.16, 0.165, 0.175, 1), 0.55)
    M['road'] = mat('asphalt', (0.045, 0.045, 0.05, 1), 0.85)
    M['paint'] = mat('road paint', (0.8, 0.8, 0.76, 1), 0.7)
    M['ground'] = mat('verge', (0.16, 0.2, 0.12, 1), 0.9)
    M['bldg'] = mat('building', (0.42, 0.4, 0.38, 1), 0.8)
    M['car'] = mat('car', (0.25, 0.27, 0.32, 1), 0.35, 0.3)
    return M


# ---------------------------------------------------------------- optics pod
# Pod frame: X from the rear cap toward the cube, Z up, the eye on the +Y side.
POD_CUBE_X = 45.35

def pod(c, M, e=0.0, lit=True):
    """e = explode distance step. Returns the list of objects (pod frame)."""
    o = []
    cap = box('pod cap', (0 - 1.2 * e, -9.3, -10.15), (1.4 - 1.2 * e, 9.3, 10.15), c, M['case2'], 1.0); o.append(cap)
    o.append(box('pod cable slot', (-0.05 - 1.2 * e, -3.2, 5.0), (0.3 - 1.2 * e, 3.2, 7.6), c, M['pad']))
    o.append(box('pod rear', (1.4, -9.3, -10.15), (8.5, 9.3, 10.15), c, M['case'], 1.2))
    o.append(loft('pod taper', 8.5, 9.3, 10.15, 30.0, 7.95, 7.95, c, M['case'], 1.2))
    n = 1.2 * e
    o.append(box('pod collar', (30 + n, -9.35, -9.35), (36 + n, 9.35, 9.35), c, M['case2'], 1.0))
    for s in (-1, 1):
        z0, z1 = (6.55, 8.15) if s > 0 else (-8.15, -6.55)
        o.append(box('pod fork', (35.5 + n, -9.35, z0), (52.5 + n, 9.35, z1), c, M['case2'], 0.4))
        o.append(box('pod lip', (51.9 + n, -9.35, 5.75 if s > 0 else -6.55), (52.5 + n, 9.35, 6.55 if s > 0 else -5.75), c, M['case2']))
    # mount foot on two breakaway pillars, hook pad on top
    o.append(box('pod foot', (1, -8, 13.15), (25, 8, 15.15), c, M['case'], 0.8))
    o.append(box('pod foot pad', (2, -7, 15.15), (24, 7, 16.0), c, M['pad']))
    for x in (7, 20): o.append(box('pod pillar', (x - 1, -1, 9.9), (x + 1, 1, 13.2), c, M['case']))
    # glass cube with its diagonal half-mirror
    g = 2.0 * e
    x0 = 39.0 + g
    o.append(box('cube glass', (x0, -6.35, -6.35), (x0 + 12.7, 6.35, 6.35), c, M['glass'], 0.25, 2))
    o.append(obj_from('cube half mirror', [(x0 + .1, -6.25, -6.25), (x0 + 12.6, 6.25, -6.25), (x0 + 12.6, 6.25, 6.25), (x0 + .1, -6.25, 6.25)], [(0, 1, 2, 3)], c, M['splitter']))
    if lit:   # the floating image, facing the eye (+Y in this frame)
        loc = frame((-1, 0, 0), (0, 0, 1), (0, 1, 0), (x0 + 6.35 + 1.5, 0.2, 0))
        o.append(text('image AWAS', 'AWAS', 2.5, c, M['yellow'], loc))
        ax = x0 + 6.35 - 3.3
        o.append(obj_from('image arrow', [(ax + 1.2, 0.2, -0.28), (ax + 1.2, 0.2, 0.28), (ax - 0.2, 0.2, 0.28), (ax - 0.2, 0.2, 0.85), (ax - 1.5, 0.2, 0), (ax - 0.2, 0.2, -0.85), (ax - 0.2, 0.2, -0.28)],
                          [(0, 1, 2, 3, 4, 5, 6)], c, M['yellow']))
    if e > 0:   # internals, shown only in the exploded view
        d = -0.6 * e
        o.append(box('display board', (4.6 + d, -7.42, -9.3), (5.7 + d, 7.42, 7.3), c, M['pcb']))
        o.append(box('display glass', (5.7 + d, -7.25, -7.3), (6.96 + d, 7.25, 4.3), c, M['oled'], 0.1, 2))
        o.append(box('display lit area', (6.97 + d, -5.59, -2.79), (7.0 + d, 5.59, 2.79), c, M['yellow']))
        lx = 33.8 + 0.6 * e
        ln = ellipsoid('lens', (lx, 0, 0), (3.2, 6.35, 6.35), c, M['lens'], 48, 24)
        bm = bmesh.new(); bm.from_mesh(ln.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(lx, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
        bm.to_mesh(ln.data); bm.free(); o.append(ln)
    return o


def pod_world(cube_centre):
    """Pod along the brow: pod X -> world -X (toward the rider's nose), eye side (+Y pod) -> world -Y."""
    m = frame((-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, 0))
    m.translation = Vector(cube_centre) - m.to_3x3() @ Vector((POD_CUBE_X, 0, 0))
    return m


# ---------------------------------------------------------------- main unit
# Unit frame: X from the USB end, Y from the upper long edge, Z up through the lid.
UNIT = Vector((61.8, 24.7, 14.5))

def unit(c, M, e=0.0):
    o = []
    o.append(box('unit base', (0, 0, 0), (UNIT.x, UNIT.y, 13.3), c, M['case'], 2.0, 6))
    lz = 13.3 + 3 * e
    o.append(box('unit lid', (0.15, 0.15, lz), (UNIT.x - 0.15, UNIT.y - 0.15, lz + 1.2), c, M['case2'], 0.6))
    o.append(box('amber bar', (3.7, 2.55, lz + 1.0), (19.3, 5.15, lz + 1.6), c, M['amber'], 0.25, 3))
    o.append(text('unit mark', 'MOTO360', 2.6, c, M['case'], Matrix.Translation((40, 12.35, lz + 1.21))))
    o.append(box('usb slot', (-0.05, 7.6, 7.55), (0.6, 17.1, 11.45), c, M['pad'], 0.2, 2))
    o.append(box('usb shell', (0.2, 8.0, 7.9), (0.7, 16.7, 11.1), c, M['metal']))
    o.append(box('button', (14.4, UNIT.y - 0.3, 7.4), (18.4, UNIT.y + 0.7, 10.4), c, M['case2'], 0.3, 2))
    o.append(box('cable notch', (22.3, -0.05, 9.4), (29.5, 0.5, 13.0), c, M['pad']))
    o.append(box('cable plug', (23.4, -1.6, 9.8), (28.4, 0.4, 12.6), c, M['cream'], 0.3, 2))
    if e > 0:
        pz = 7.0 + 2 * e; px, py = 1.9, 2.35
        o.append(box('board', (px, py, pz), (px + 58, py + 20, pz + 1.6), c, M['pcb'], 0.3, 2))
        t = pz + 1.6
        o.append(box('radio module', (px + 41.4, py + 3.4, t), (px + 58, py + 16.6, t + 2.4), c, M['metal'], 0.2, 2))
        o.append(box('usb socket', (px - 1.2, py + 5.5, t), (px + 6.2, py + 14.5, t + 3.2), c, M['metal'], 0.4, 2))
        o.append(box('charger', (px + 9.8, py + 5.5, t), (px + 14.8, py + 9.5, t + 1.5), c, M['chip']))
        o.append(box('protection', (px + 24.5, py + 12.8, t), (px + 30.5, py + 15.8, t + 1.1), c, M['chip']))
        o.append(box('amplifier', (px + 34.5, py + 2.7, t), (px + 37.5, py + 5.7, t + 0.8), c, M['chip']))
        o.append(box('cable socket', (px + 21, py + 1.3, t), (px + 27, py + 5.6, t + 3.0), c, M['cream'], 0.2, 2))
        for x in (4.0, 10.2, 15.5): o.append(box('led', (px + x - 0.8, py + 1.1, t), (px + x + 0.8, py + 1.9, t + 0.6), c, M['amber']))
        bz = 1.0 + 1 * e
        o.append(box('battery', (14, 1.85, bz), (47, 22.85, bz + 5.4), c, M['cell'], 0.8))
    return o


def speaker(c, M):
    """28 x 5.5 mm, axis along local Z, face up."""
    o = [cyl('speaker body', (0, 0, 0), (0, 0, 5.0), 14, c, M['case2'], 64), cyl('speaker face', (0, 0, 5.0), (0, 0, 5.5), 12.6, c, M['mesh'], 64)]
    for r in (4, 8, 11.3): o.append(cyl('speaker ring', (0, 0, 5.5), (0, 0, 5.62), r, c, M['case2'], 64)); o.append(cyl('speaker ring gap', (0, 0, 5.5), (0, 0, 5.64), r - 0.8, c, M['mesh'], 64))
    return o


# ---------------------------------------------------------------- helmet stand-in
def helmet(c, M):
    C = HELMET_C
    port = box('_port', (-112, 55, -34), (112, 260, 44), c, None, 26, 8); apply_mods(port)
    neck = box('_neck', (-300, -300, -400), (300, 300, -104), c, None)
    out = []
    shell = ellipsoid('helmet shell', C, (125, 165, 138), c, M['shell'])
    md = shell.modifiers.new('s', 'SOLIDIFY'); md.thickness = 5; md.offset = -1; apply_mods(shell)
    cut(shell, port); cut(shell, neck); out.append(shell)
    liner = ellipsoid('helmet liner', C, (120, 160, 133), c, M['eps'])
    md = liner.modifiers.new('s', 'SOLIDIFY'); md.thickness = 18; md.offset = -1; apply_mods(liner)
    cut(liner, port); cut(liner, neck); out.append(liner)
    # comfort padding: crown and cheek pads
    for sx in (-1, 1):
        out.append(ellipsoid('cheek pad', (sx * 66, 58, -60), (18, 40, 28), c, M['fabric'], 48, 24))
    crown = ellipsoid('crown pad', C, (101, 141, 114), c, M['fabric'])
    md = crown.modifiers.new('s', 'SOLIDIFY'); md.thickness = 6; md.offset = -1; apply_mods(crown)
    keep = box('_keep', (-300, -300, 40), (300, 300, 400), c, None); cut(crown, keep, 'INTERSECT'); out.append(crown)
    # visor, raised
    vis = ellipsoid('visor', C, (127.5, 168, 140.5), c, M['visor'])
    md = vis.modifiers.new('s', 'SOLIDIFY'); md.thickness = 2; md.offset = 1; apply_mods(vis)
    band = box('_band', (-135, 40, -42), (135, 260, 52), c, None, 20, 6); apply_mods(band); cut(vis, band, 'INTERSECT')
    piv = Vector((0, 40, 22))
    vis.matrix_world = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(52), 4, 'X') @ Matrix.Translation(-piv)
    out.append(vis)
    for sx in (-1, 1): out.append(cyl('visor pivot', (sx * 122, 40, 22), (sx * 130, 40, 22), 11, c, M['rubber']))
    for t in (port, neck, keep, band): bpy.data.objects.remove(t)
    return out


def unit_world():
    """Lid toward the rider and tilted up, on the inner face of the chin bar, right of centre."""
    th = math.radians(58)
    z = Vector((0, -math.sin(th), math.cos(th))); x = Vector((-1, 0, 0)); y = z.cross(x)
    m = frame(x, y, z, (0, 0, 0))
    m.translation = Vector((26, 119, -52)) - m.to_3x3() @ (UNIT / 2)
    return m


# ---------------------------------------------------------------- scene dressing
def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def area(name, c, loc, target, power, size):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = power * 0.06; l.size = size
    o = link(bpy.data.objects.new(name, l), c); o.location = loc; aim(o, target); return o


def cam(name, c, loc, target, lens=50):
    d = bpy.data.cameras.new(name); d.lens = lens; d.clip_start = 1; d.clip_end = 500000
    o = link(bpy.data.objects.new(name, d), c); o.location = loc; aim(o, target); return o


def floor(c, M, origin, z):
    o = box('floor', (origin[0] - 4000, origin[1] - 4000, z - 1), (origin[0] + 4000, origin[1] + 4000, z), c, M['floor']); return o


def junction(c, M):
    gz = -1150.0   # eye height above the road
    box('verge', (-200000, -20000, gz - 20), (200000, 400000, gz - 5), c, M['ground'])
    box('road ahead', (-3600, -20000, gz - 4), (3600, 400000, gz), c, M['road'])
    box('road cross', (-200000, 22000, gz - 4), (200000, 29200, gz + 1), c, M['road'])
    for y in range(2000, 21000, 3000): box('lane dash', (-60, y, gz), (60, y + 1500, gz + 3), c, M['paint'])
    for x in range(-3200, 3300, 900): box('stop bar', (x, 20800, gz), (x + 500, 21300, gz + 3), c, M['paint'])
    for sx in (-1, 1): box('edge line', (sx * 3400 - 50, -20000, gz), (sx * 3400 + 50, 21500, gz + 3), c, M['paint'])
    for (x, y, w, d, h) in ((-16000, 36000, 14000, 10000, 9000), (9000, 38000, 18000, 9000, 13000), (-30000, 60000, 20000, 15000, 16000), (30000, 70000, 22000, 15000, 11000), (-14000, 8000, 7000, 9000, 6000)):
        box('building', (x, y, gz), (x + w, y + d, gz + h), c, M['bldg'])
    # a car waiting to turn across the rider's path
    box('car body', (5200, 24000, gz + 300), (9600, 25800, gz + 950), c, M['car'], 150, 4)
    box('car cabin', (6200, 24100, gz + 950), (8700, 25700, gz + 1500), c, M['car'], 200, 4)


def build():
    sc = reset(); M = materials()
    C = {n: coll(n) for n in ('helmet', 'hero', 'exploded', 'studio_helmet', 'studio_hero', 'studio_exploded', 'junction')}

    # ---- fitted in the helmet
    helmet(C['helmet'], M)
    pw = pod_world(CUBE_C); group('pod (in helmet)', pod(C['helmet'], M), C['helmet'], pw)
    uw = unit_world(); group('main unit (in helmet)', unit(C['helmet'], M), C['helmet'], uw)
    sp = frame((0, 1, 0), (0, 0, 1), (1, 0, 0), (-100.5, 12, -8)); group('speaker (in helmet)', speaker(C['helmet'], M), C['helmet'], sp)
    a = pw @ Vector((0, 0, 6.3)); b = uw @ Vector((25.9, -1.6, 11.2))
    wire('pod cable', [a, a + Vector((7, -4, 0)), (97, 100, 4), (98, 84, -28), (88, 100, -46), (62, 121, -40), b + Vector((6, 2, 6)), b], 1.25, C['helmet'], M['pad'])
    s0 = uw @ Vector((UNIT.x, 12, 6))
    wire('speaker lead', [s0, s0 + Vector((-10, 0, -2)), (-70, 108, -50), (-92, 70, -40), (-97, 30, -20), (-99, 12, -8)], 0.8, C['helmet'], M['pad'])
    amber = bpy.data.lights.new('amber spill', 'POINT'); amber.energy = 3500; amber.color = AMBER[:3]; amber.shadow_soft_size = 6
    link(bpy.data.objects.new('amber spill', amber), C['helmet']).location = uw @ Vector((11.5, 3.8, 22))

    # ---- hero group on a studio floor
    H = HERO_O
    hp = Matrix.Translation(H + Vector((30, -58, 10.2))) @ Matrix.Rotation(math.radians(205), 4, 'Z')
    group('pod (hero)', pod(C['hero'], M), C['hero'], hp)
    hu = Matrix.Translation(H + Vector((-30, 22, 0))) @ Matrix.Rotation(math.radians(8), 4, 'Z')
    group('main unit (hero)', unit(C['hero'], M), C['hero'], hu)
    group('speaker (hero)', speaker(C['hero'], M), C['hero'], Matrix.Translation(H + Vector((62, -6, 0))))
    a = hp @ Vector((0, 0, 6.3)); b = hu @ Vector((25.9, -1.6, 11.2))
    wire('pod cable (hero)', [a, a + (a - hp @ Vector((6, 0, 6.3))).normalized() * 12, a + Vector((22, 14, -4)), b + Vector((6, -22, -9)), b + Vector((0, -9, 0)), b], 1.25, C['hero'], M['pad'])
    s0 = hu @ Vector((UNIT.x, 12, 6))
    wire('speaker lead (hero)', [s0, s0 + Vector((10, 2, -4)), H + Vector((50, 16, 1)), H + Vector((62, 4, 1)), H + Vector((62, -6, 2.5))], 0.8, C['hero'], M['pad'])
    la = bpy.data.lights.new('amber spill hero', 'POINT'); la.energy = 2500; la.color = AMBER[:3]; la.shadow_soft_size = 6
    link(bpy.data.objects.new('amber spill hero', la), C['hero']).location = hu @ Vector((11.5, 3.8, 22))
    floor(C['studio_hero'], M, H, 0)
    area('key hero', C['studio_hero'], H + Vector((-160, -220, 260)), H, 9e6, 220)
    area('fill hero', C['studio_hero'], H + Vector((260, -60, 160)), H, 3e6, 260)
    area('rim hero', C['studio_hero'], H + Vector((40, 260, 180)), H, 6e6, 160)
    cam('cam hero', C['studio_hero'], H + Vector((150, -330, 190)), H + Vector((22, -14, 6)), 84)

    # ---- exploded
    E = EXPL_O
    group('pod (exploded)', pod(C['exploded'], M, e=16, lit=False), C['exploded'], Matrix.Translation(E + Vector((-128, 0, 34))))
    group('main unit (exploded)', unit(C['exploded'], M, e=13), C['exploded'], Matrix.Translation(E + Vector((5, -12, 6))))
    floor(C['studio_exploded'], M, E, 0)
    area('key exploded', C['studio_exploded'], E + Vector((-200, -260, 320)), E + Vector((0, 0, 50)), 1.4e7, 260)
    area('fill exploded', C['studio_exploded'], E + Vector((280, -120, 200)), E + Vector((0, 0, 50)), 5e6, 300)
    area('rim exploded', C['studio_exploded'], E + Vector((0, 300, 240)), E + Vector((0, 0, 50)), 8e6, 200)
    cam('cam exploded', C['studio_exploded'], E + Vector((40, -540, 300)), E + Vector((-30, 0, 26)), 84)

    # ---- helmet studio
    floor(C['studio_helmet'], M, (0, 0, 0), -128)
    area('key helmet', C['studio_helmet'], (-380, 520, 420), (0, 60, 0), 4.5e7, 400)
    area('fill helmet', C['studio_helmet'], (480, 380, 120), (0, 60, 0), 1.6e7, 500)
    area('port light', C['studio_helmet'], (-80, 430, 0), (30, 110, -10), 9e7, 200)   # reaches into the eye port
    area('rim helmet', C['studio_helmet'], (150, -420, 380), (0, 0, 40), 3e7, 300)
    cam('cam in-helmet', C['studio_helmet'], (-330, 600, 70), (-14, 60, 2), 50)

    # ---- rider's-eye view
    junction(C['junction'], M)
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.0; sun.angle = math.radians(3); sun.color = (1.0, 0.86, 0.7)
    so = link(bpy.data.objects.new('sun', sun), C['junction']); so.rotation_euler = (math.radians(62), 0, math.radians(-125))
    rc = cam('cam rider', C['junction'], EYE, EYE + Vector((0.07, 1, -0.16)), 13.5)
    rc.data.clip_start = 2

    sc.world = bpy.data.worlds.new('world'); sc.world.use_nodes = True
    sc.camera = bpy.data.objects['cam hero']
    return sc, C


exec(compile(open(os.path.join(HERE, 'revb_detail.py'), encoding='utf8').read(), os.path.join(HERE, 'revb_detail.py'), 'exec'))

SHOTS = {
    'hud-hero.png': ('cam hero', ('hero', 'studio_hero'), (0.012, 0.013, 0.016), 1.0),
    'hud-exploded.png': ('cam exploded', ('exploded', 'studio_exploded'), (0.012, 0.013, 0.016), 1.0),
    'hud-in-helmet.png': ('cam in-helmet', ('helmet', 'studio_helmet'), (0.012, 0.013, 0.016), 1.0),
    'hud-rider-view.png': ('cam rider', ('helmet', 'junction'), (0.50, 0.56, 0.72), 1.1),
}


def select_shot(sc, C, name):
    camname, visible, sky, strength = SHOTS[name]
    for n, c in C.items(): c.hide_render = n not in visible; c.hide_viewport = n not in visible
    bg = sc.world.node_tree.nodes['Background']; bg.inputs[0].default_value = (*sky, 1); bg.inputs[1].default_value = strength
    sc.camera = bpy.data.objects[camname]


def render_all(sc, C, samples=128, only=None, scale=100):
    sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, scale
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                prefs.compute_device_type = kind; prefs.get_devices()
                if any(d.type == kind for d in prefs.devices):
                    for d in prefs.devices: d.use = True
                    sc.cycles.device = 'GPU'; break
            except Exception:
                pass
    except Exception:
        pass
    for name in SHOTS:
        if only and name not in only: continue
        select_shot(sc, C, name)
        sc.render.filepath = os.path.join(RENDERS, name)
        bpy.ops.render.render(write_still=True)
        print('rendered', name, flush=True)


if __name__ == '__main__' or bpy.app.background is False:
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    sc, C = build()
    select_shot(sc, C, 'hud-in-helmet.png')
    if '--render' in args:
        scale = 50 if '--draft' in args else 100
        only = [a for a in args if a.endswith('.png')] or None
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'helmet-hud-revB.blend'))
        render_all(sc, C, samples=48 if '--draft' in args else 160, only=only, scale=scale)
