# Detail pass for the revision B product model: a shaped helmet with trim and vents,
# a populated circuit board read from the KiCad position file, a dressed street scene
# with the junction camera and roadside sign, and price call-outs on the exploded view.
# This file is exec'd by build_hud_revb.py after its own definitions; it overrides
# helmet(), junction(), unit() and build().
import csv
import random as _random

FAB_POS = os.path.join(os.path.dirname(HERE), 'kicad', 'fab', 'positions.csv')


def boxes(name, items, c, m, r=0.0):
    """Many axis-aligned boxes as one mesh (keeps the object count sane)."""
    verts, faces = [], []
    for lo, hi in items:
        n = len(verts)
        verts += [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        faces += [tuple(n + i for i in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    o = obj_from(name, verts, faces, c, m)
    if r > 0:
        b = o.modifiers.new('bevel', 'BEVEL'); b.width = r; b.segments = 2; b.limit_method = 'ANGLE'
    return o


# ---------------------------------------------------------------- helmet
def _shape(p, R):
    """Turn an ellipsoid point (relative to the helmet centre) into a full-face helmet profile."""
    x, y, z = p
    nz, ny = z / R[2], y / R[1]
    if nz < 0:
        k = min(1.0, -nz) ** 1.6
        x *= 1 - 0.27 * k                      # narrows toward the neck
        if ny < 0:
            y *= 1 - 0.14 * k                  # tucks in at the nape
        else:
            y *= 1 + 0.05 * k * min(1.0, ny * 2)   # chin bar pushes forward a little
    if nz > 0.55 and ny < -0.2:
        z *= 1 - 0.04 * (nz - 0.55) / 0.45     # slightly flatter rear crown
    x *= 0.94 + 0.04 * max(0.0, nz)            # flatter sides
    return Vector((x, y, z))


def hshell(name, R, c, m, thickness, offset=-1):
    o = ellipsoid(name, (0, 0, 0), R, c, m, 128, 64)
    for v in o.data.vertices:
        v.co = _shape(v.co, R) + HELMET_C
    md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = thickness; md.offset = offset; apply_mods(o)
    return o


def surf(direction, R):
    d = Vector(direction).normalized()
    t = 1 / math.sqrt(sum((d[i] / R[i]) ** 2 for i in range(3)))
    p = d * t
    n = Vector((p.x / R[0] ** 2, p.y / R[1] ** 2, p.z / R[2] ** 2)).normalized()
    return _shape(p, R) + HELMET_C, n


def on_surface(name, direction, R, w, h, t, c, m, r=1.0, lift=0.0):
    p, n = surf(direction, R)
    up = Vector((0, 0, 1)); xa = up.cross(n).normalized(); ya = n.cross(xa)
    o = box(name, (-w / 2, -h / 2, -t), (w / 2, h / 2, t), c, m, r, 3)
    o.matrix_world = frame(xa, ya, n, p + n * lift)
    return o


def ring(name, z, R, radius, c, m, inset=0.0):
    pts = []
    for i in range(48):
        a = 2 * math.pi * i / 48
        nz = (z - HELMET_C.z) / R[2]
        s = math.sqrt(max(0.0, 1 - nz * nz))
        pts.append(_shape(Vector(((R[0] - inset) * s * math.cos(a), (R[1] - inset) * s * math.sin(a), z - HELMET_C.z)), R) + HELMET_C)
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 6
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts): q.co = (*p, 1)
    sp.use_cyclic_u = True; sp.order_u = 4; cu.resolution_u = 8
    o = link(bpy.data.objects.new(name, cu), c); cu.materials.append(m)
    return o


def helmet(c, M):
    R = (125, 165, 138)
    port = box('_port', (-108, 55, -30), (108, 260, 46), c, None, 30, 10); apply_mods(port)
    port_big = box('_portbig', (-116, 55, -38), (116, 260, 54), c, None, 34, 10); apply_mods(port_big)
    neck = box('_neck', (-300, -300, -400), (300, 300, -104), c, None)
    out = []
    shell = hshell('helmet shell', R, c, M['shell'], 5)
    cut(shell, port); cut(shell, neck); out.append(shell)
    # rubber seal around the eye port
    trim = hshell('eye port seal', tuple(r + 0.8 for r in R), c, M['rubber'], 7)
    cut(trim, port_big, 'INTERSECT'); cut(trim, port); cut(trim, neck); out.append(trim)
    liner = hshell('helmet liner', tuple(r - 5 for r in R), c, M['eps'], 14)
    for tool in (port, neck):                         # the thick liner needs the manifold solver to cut cleanly
        md = liner.modifiers.new('bool', 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = tool
        try:
            md.solver = 'MANIFOLD'
        except TypeError:
            md.solver = 'EXACT'
        apply_mods(liner)
    out.append(liner)
    crown = hshell('crown pad', tuple(r - 24 for r in R), c, M['fabric'], 6)
    keep = box('_keep', (-300, -300, 34), (300, 300, 400), c, None); cut(crown, keep, 'INTERSECT'); out.append(crown)
    for sx in (-1, 1):                               # cheek pads: flat cushions, not balls
        pad = ellipsoid('cheek pad', (sx * 74, 40, -60), (7, 30, 24), c, M['fabric'], 48, 24)
        out.append(pad)
    out.append(ring('neck roll', -100, tuple(r - 12 for r in R), 11, c, M['fabric']))
    out.append(ring('base trim', -104, R, 3.2, c, M['rubber']))
    # vents, spoiler and badge-free details on the shell
    for sx in (-1, 0, 1):
        out.append(on_surface('chin vent', (sx * 0.22, 1, -0.62), R, 26, 7, 1.4, c, M['rubber'], 2.0))
    for sx in (-1, 1):
        out.append(on_surface('brow vent', (sx * 0.25, 0.72, 0.72), R, 30, 8, 1.6, c, M['rubber'], 2.5))
        out.append(on_surface('brow vent slider', (sx * 0.25, 0.70, 0.745), R, 14, 5, 2.4, c, M['case'], 1.5))
    out.append(on_surface('rear spoiler', (0, -0.82, 0.55), R, 120, 34, 5, c, M['shell'], 5.0))
    out.append(on_surface('rear exhaust vent', (0, -0.9, 0.28), R, 70, 9, 1.5, c, M['rubber'], 2.5))
    # visor, raised, with a pivot cover and a lift tab
    Rv = tuple(r + 2.5 for r in R)
    vis = hshell('visor', Rv, c, M['visor'], 2, 1)
    band = box('_band', (-140, 36, -40), (140, 260, 56), c, None, 22, 6); apply_mods(band); cut(vis, band, 'INTERSECT')
    piv = Vector((0, 38, 24))
    rot = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(54), 4, 'X') @ Matrix.Translation(-piv)
    vis.matrix_world = rot
    out.append(vis)
    tab = on_surface('visor tab', (-0.3, 1, -0.22), Rv, 16, 6, 2.5, c, M['rubber'], 1.5); tab.matrix_world = rot @ tab.matrix_world; out.append(tab)
    for sx in (-1, 1):
        out.append(cyl('visor pivot', (sx * 119, 38, 24), (sx * 129.5, 38, 24), 15, c, M['rubber'], 48))
        out.append(cyl('visor pivot cap', (sx * 129, 38, 24), (sx * 131.5, 38, 24), 9, c, M['case'], 48))
    for t in (port, port_big, neck, keep, band): bpy.data.objects.remove(t)
    for o in (shell, trim, crown, vis):          # clean shading across the boolean cuts
        md = o.modifiers.new('split', 'EDGE_SPLIT'); md.split_angle = math.radians(38)
    return out


# ---------------------------------------------------------------- populated board
_PKG = (('ESP32', (13.2, 16.6, 2.4), 'metal'), ('USB_C', (7.4, 8.9, 3.2), 'metal'), ('JST', (6.0, 4.3, 3.0), 'cream'),
        ('LED', (1.6, 0.8, 0.6), 'amber'), ('C_0', (1.6, 0.8, 0.8), 'tan'), ('R_0', (1.6, 0.8, 0.45), 'chip'),
        ('SOP-8', (4.9, 3.9, 1.5), 'chip'), ('SOIC', (4.9, 3.9, 1.5), 'chip'), ('TSSOP', (3.0, 4.4, 1.0), 'chip'),
        ('QFN', (3.0, 3.0, 0.8), 'chip'), ('SOT-23', (2.9, 1.5, 1.1), 'chip'), ('SOD', (1.7, 1.25, 0.9), 'chip'),
        ('SW', (4.5, 3.4, 1.6), 'metal'), ('SK', (4.5, 3.4, 1.6), 'metal'))


def board_parts(px, py, t, c, M):
    groups = {}
    try:
        rows = list(csv.DictReader(open(FAB_POS)))
    except OSError:
        return []
    for r in rows:
        if r['Side'] != 'top':
            continue
        hit = next((p for p in _PKG if p[0] in r['Package'] or p[0] in r['Val']), None)
        if hit is None:
            hit = ('x', (1.6, 0.8, 0.5), 'chip')
        w, d, h = hit[1]
        if abs(round(float(r['Rot']))) % 180 == 90:
            w, d = d, w
        x, y = float(r['PosX']) - 100 + px, -float(r['PosY']) - 100 + py
        groups.setdefault(hit[2], []).append(((x - w / 2, y - d / 2, t), (x + w / 2, y + d / 2, t + h)))
        if hit[0] in ('SOP-8', 'SOIC', 'TSSOP', 'SOT-23'):            # leads
            groups.setdefault('metal', []).append(((x - w / 2 - 0.5, y - d / 2 + 0.2, t), (x + w / 2 + 0.5, y + d / 2 - 0.2, t + 0.25)))
    out = [boxes('board %s parts' % k, v, c, M[k], 0.08) for k, v in groups.items()]
    # antenna end of the radio module is bare board, and the gold pads show at the edges
    out.append(box('radio antenna', (px + 54.0, py + 3.5, t + 0.02), (px + 58.0, py + 16.5, t + 0.9), c, M['pcb']))
    out.append(boxes('board copper', [((px + 3 + i * 2.6, py + 18.6, t), (px + 4.6 + i * 2.6, py + 19.4, t + 0.05)) for i in range(3)], c, M['gold']))
    return out


def unit(c, M, e=0.0):
    o = []
    base = box('unit base', (0, 0, 0), (UNIT.x, UNIT.y, 13.3), c, M['case'], 2.0, 6)
    if e > 0:                                        # open tub so the inside reads in the exploded view
        apply_mods(base)
        tool = box('_tub', (1.6, 1.6, 1.2), (UNIT.x - 1.6, UNIT.y - 1.6, 20), c, None); cut(base, tool); bpy.data.objects.remove(tool)
        for (x, y) in ((4, 4), (UNIT.x - 4, 4), (4, UNIT.y - 4), (UNIT.x - 4, UNIT.y - 4)):
            o.append(cyl('board post', (x, y, 1.2), (x, y, 7.0), 1.6, c, M['case'], 16))
    o.append(base)
    lz = 13.3 + 3 * e
    o.append(box('unit lid', (0.15, 0.15, lz), (UNIT.x - 0.15, UNIT.y - 0.15, lz + 1.2), c, M['case2'], 0.6))
    o.append(box('amber bar', (3.7, 2.55, lz + 1.0), (19.3, 5.15, lz + 1.6), c, M['amber'], 0.25, 3))
    o.append(text('unit mark', 'MOTO360', 2.6, c, M['case'], Matrix.Translation((40, 12.35, lz + 1.21))))
    o.append(box('usb slot', (-0.05, 7.6, 7.55), (0.6, 17.1, 11.45), c, M['pad'], 0.2, 2))
    o.append(box('usb shell', (0.2, 8.0, 7.9), (0.7, 16.7, 11.1), c, M['metal']))
    o.append(box('button', (14.4, UNIT.y - 0.3, 7.4), (18.4, UNIT.y + 0.7, 10.4), c, M['case2'], 0.3, 2))
    o.append(box('cable notch', (22.3, -0.05, 9.4), (29.5, 0.5, 13.0), c, M['pad']))
    if e == 0:
        o.append(box('cable plug', (23.4, -1.6, 9.8), (28.4, 0.4, 12.6), c, M['cream'], 0.3, 2))
    if e > 0:
        pz = 7.0 + 2 * e; px, py = 1.9, 2.35
        o.append(box('board', (px, py, pz), (px + 58, py + 20, pz + 1.6), c, M['pcb'], 0.3, 2))
        o += board_parts(px, py, pz + 1.6, c, M)
        o.append(box('light pipe', (3.9, 2.75, lz - 5.0), (19.1, 4.95, lz - 0.3), c, M['lightpipe'], 0.2, 2))
        bz = 1.3 + 1 * e
        o.append(box('battery', (14, 1.85, bz), (47, 22.85, bz + 5.4), c, M['cell'], 0.8))
        o.append(box('battery label', (17, 4.5, bz + 5.4), (44, 20, bz + 5.45), c, M['celllabel']))
        o.append(box('battery tape', (44.5, 1.85, bz), (47.05, 22.85, bz + 5.45), c, M['tape'], 0.4, 2))
        o.append(wire('battery lead +', [(47, 9, bz + 2.7), (51, 9, bz + 4), (53, 10, bz + 9)], 0.45, c, M['red']))
        o.append(wire('battery lead -', [(47, 15, bz + 2.7), (51, 15, bz + 4), (53, 14, bz + 9)], 0.45, c, M['pad']))
    return o


# ---------------------------------------------------------------- street scene
def _building(x, y, w, d, h, c, M, wall, rng, shop=True):
    gz = -1150.0
    box('building', (x, y, gz), (x + w, y + d, gz + h), c, M[wall])
    box('parapet', (x - 150, y - 150, gz + h), (x + w + 150, y + d + 150, gz + h + 350), c, M['trimc'])
    lit, dark, frames = [], [], []
    floor_h = 3300.0
    n_fl = max(1, int((h - (4200 if shop else 600)) // floor_h))
    z0 = gz + (4200 if shop else 900)
    for face in ('front', 'side_l', 'side_r'):
        span = w if face == 'front' else d
        n = max(2, int(span // 2600))
        for f in range(n_fl):
            for i in range(n):
                a = (i + 0.5) * span / n
                zl, zh = z0 + f * floor_h + 500, z0 + f * floor_h + 2300
                if face == 'front':
                    lo, hi = (x + a - 750, y - 60, zl), (x + a + 750, y + 40, zh)
                    fr = ((x + a - 850, y - 30, zl - 100), (x + a + 850, y + 20, zh + 100))
                elif face == 'side_l':
                    lo, hi = (x - 60, y + a - 750, zl), (x + 40, y + a + 750, zh)
                    fr = ((x - 30, y + a - 850, zl - 100), (x + 20, y + a + 850, zh + 100))
                else:
                    lo, hi = (x + w - 40, y + a - 750, zl), (x + w + 60, y + a + 750, zh)
                    fr = ((x + w - 20, y + a - 850, zl - 100), (x + w + 30, y + a + 850, zh + 100))
                (lit if rng.random() < 0.28 else dark).append((lo, hi)); frames.append(fr)
    if frames: boxes('window frames', frames, c, M['trimc'])
    if dark: boxes('windows', dark, c, M['window'])
    if lit: boxes('windows lit', lit, c, M['windowlit'])
    if shop:                                          # shopfront, awning and five-foot-way columns
        boxes('shopfront', [((x + 400, y - 70, gz + 200), (x + w - 400, y + 30, gz + 3000))], c, M['window'])
        box('awning', (x - 100, y - 1900, gz + 3300), (x + w + 100, y + 50, gz + 3500), c, M[rng.choice(('awn1', 'awn2', 'awn3'))])
        boxes('columns', [((x + i * w / 3 - 150, y - 1850, gz), (x + i * w / 3 + 150, y - 1550, gz + 3300)) for i in range(4)], c, M['trimc'])
        box('sign board', (x + 600, y - 1950, gz + 3500), (x + w - 600, y - 1850, gz + 4150), c, M[rng.choice(('sign1', 'sign2'))])


def _tree(x, y, c, M, s=1.0):
    gz = -1150.0
    cyl('tree trunk', (x, y, gz), (x, y, gz + 2600 * s), 130 * s, c, M['trunk'], 12)
    ellipsoid('tree crown', (x, y, gz + 4000 * s), (1700 * s, 1700 * s, 1900 * s), c, M['leaf'], 20, 12)
    ellipsoid('tree crown', (x + 600 * s, y - 300 * s, gz + 4900 * s), (1100 * s, 1100 * s, 1200 * s), c, M['leaf'], 16, 10)


def _lamp(x, y, c, M, arm=-1):
    gz = -1150.0
    cyl('lamp post', (x, y, gz), (x, y, gz + 8000), 90, c, M['pole'], 12)
    cyl('lamp arm', (x, y, gz + 7900), (x + arm * 1800, y, gz + 8100), 60, c, M['pole'], 8)
    box('lamp head', (x + arm * 1500 - 350, y - 160, gz + 8020), (x + arm * 1500 + 350, y + 160, gz + 8120), c, M['lamp'])


def _car(x, y, c, M, body, along_x=True, length=4400, width=1800):
    gz = -1150.0
    L, W = (length, width) if along_x else (width, length)
    box('car body', (x, y, gz + 300), (x + L, y + W, gz + 950), c, M[body], 160, 4)
    if along_x:
        box('car cabin', (x + L * 0.22, y + 80, gz + 950), (x + L * 0.78, y + W - 80, gz + 1500), c, M[body], 220, 4)
        box('car glass', (x + L * 0.24, y - 5, gz + 1010), (x + L * 0.76, y + W + 5, gz + 1420), c, M['window'], 60, 2)
        boxes('car lights', [((x - 15, y + 150, gz + 640), (x + 40, y + 520, gz + 800)), ((x - 15, y + W - 520, gz + 640), (x + 40, y + W - 150, gz + 800))], c, M['headlight'])
        for wx in (0.2, 0.8):
            for wy in (y - 20, y + W - 200):
                cyl('wheel', (x + L * wx, wy, gz + 330), (x + L * wx, wy + 220, gz + 330), 330, c, M['tyre'], 20)
    else:
        box('car cabin', (x + 80, y + L * 0 + W * 0.22, gz + 950), (x + L - 80, y + W * 0.78, gz + 1500), c, M[body], 220, 4)
        box('car glass', (x - 5, y + W * 0.24, gz + 1010), (x + L + 5, y + W * 0.76, gz + 1420), c, M['window'], 60, 2)
        for wy in (0.2, 0.8):
            for wx in (x - 20, x + L - 200):
                cyl('wheel', (wx, y + W * wy, gz + 330), (wx + 220, y + W * wy, gz + 330), 330, c, M['tyre'], 20)


def junction(c, M):
    gz = -1150.0
    rng = _random.Random(360)
    box('verge', (-200000, -20000, gz - 20), (200000, 400000, gz - 5), c, M['ground'])
    box('road ahead', (-3600, -20000, gz - 4), (3600, 400000, gz), c, M['road'])
    box('road cross', (-200000, 22000, gz - 4), (200000, 29200, gz + 1), c, M['road'])
    marks = [((-60, y, gz), (60, y + 1500, gz + 3)) for y in range(2000, 20000, 3000)]
    marks += [((-60, y, gz), (60, y + 1500, gz + 3)) for y in range(31000, 120000, 3000)]
    marks += [((x, 25540, gz + 1), (x + 1500, 25660, gz + 4)) for x in range(-60000, 60000, 3000) if abs(x + 750) > 4200]
    marks += [((sx * 3400 - 50, -20000, gz), (sx * 3400 + 50, 21500, gz + 3)) for sx in (-1, 1)]
    marks += [((-3300, 21000, gz), (0, 21350, gz + 3))]                                  # stop line, rider's lane
    marks += [((x, 19300, gz), (x + 450, 20700, gz + 3)) for x in range(-3300, 3300, 900)]  # zebra crossing
    boxes('road paint', marks, c, M['paint'])
    kerbs = []
    for sx in (-1, 1):                                # pavements with kerbs, broken at the junction
        for (y0, y1) in ((-20000, 21500), (29700, 200000)):
            xa, xb = sorted((sx * 3650, sx * 7200))
            kerbs.append(((xa, y0, gz - 5), (xb, y1, gz + 150)))
    boxes('pavement', kerbs, c, M['pave'], 30)
    # shophouse rows on both sides of the approach, taller blocks beyond the junction
    walls = ('wall1', 'wall2', 'wall3', 'wall4')
    for sx in (-1, 1):
        y = -4000
        while y < 19000:
            d = rng.choice((5500, 6000, 6500)); h = rng.choice((9500, 10500, 12800))
            x = -7200 - 11000 if sx < 0 else 7200
            # shophouses face the road: build facing -Y then they would face away, so place slabs with the long side on the road
            _row_house(x, y, 11000, d, h, c, M, rng.choice(walls), rng, sx)
            y += d + 80
    for (x, y, w, d, h, wl) in ((-26000, 33500, 17000, 12000, 21000, 'wall2'), (-7000, 34500, 9500, 9000, 13500, 'wall4'), (4500, 33800, 14000, 11000, 26000, 'wall1'),
                                (21000, 35000, 16000, 12000, 17000, 'wall3'), (-48000, 36000, 18000, 14000, 30000, 'wall4'), (40000, 38000, 20000, 15000, 34000, 'wall2'),
                                (-14000, 62000, 24000, 16000, 44000, 'wall1'), (16000, 70000, 22000, 16000, 52000, 'wall3')):
        _building(x, y, w, d, h, c, M, wl, rng, shop=h < 22000)
    for sx in (-1, 1):
        for y in (-2000, 6500, 15000):
            _tree(sx * 5600, y + (900 if sx > 0 else 0), c, M, rng.uniform(0.8, 1.05))
        for y in (2500, 17500):
            _lamp(sx * 4000, y, c, M, arm=-sx)
    for x in (-15000, 13000, 24000): _tree(x, 31500, c, M, 1.1)
    # the junction camera on a mast arm over the approach: the thing that sees the rider
    cyl('camera pole', (4100, 21800, gz), (4100, 21800, gz + 6500), 110, c, M['pole'], 14)
    cyl('camera arm', (4100, 21800, gz + 6300), (900, 21800, gz + 6500), 70, c, M['pole'], 10)
    box('camera housing', (700, 21500, gz + 6100), (1100, 22350, gz + 6420), c, M['camwhite'], 60, 3)
    cyl('camera lens', (900, 21430, gz + 6260), (900, 21510, gz + 6260), 110, c, M['window'], 20)
    box('camera sunshade', (660, 21380, gz + 6420), (1140, 22300, gz + 6460), c, M['camwhite'])
    # roadside warning sign for the turning driver: one amber message
    cyl('sign pole', (-4300, 30300, gz), (-4300, 30300, gz + 3600), 90, c, M['pole'], 12)
    sign = box('sign panel', (-1500, -80, -520), (1500, 80, 520), c, M['signbody'], 40, 2)
    face = box('sign face', (-1400, -95, -430), (1400, -80, 430), c, M['signface'])
    txt = text('sign text', 'AWAS MOTOSIKAL', 330, c, M['amber'], frame((1, 0, 0), (0, 0, 1), (0, -1, 0), (0, -100, 0)))
    group('roadside sign', [sign, face, txt], c, Matrix.Translation((-4300, 30300, gz + 4100)) @ Matrix.Rotation(math.radians(-18), 4, 'Z'))
    # the car turning across the rider's path, and ordinary traffic
    car = []
    _car(2600, 23300, c, M, 'car', along_x=True)
    _car(-22000, 26400, c, M, 'car2', along_x=True)
    _car(-5450, 9000, c, M, 'car3', along_x=False)
    _car(5200, 300, c, M, 'car2', along_x=False)


def _row_house(x, y, w, d, h, c, M, wall, rng, sx):
    """A shophouse whose shopfront faces the approach road (the +X or -X face)."""
    gz = -1150.0
    box('shophouse', (x, y, gz), (x + w, y + d, gz + h), c, M[wall])
    box('parapet', (x - 120, y - 40, gz + h), (x + w + 120, y + d + 40, gz + h + 400), c, M['trimc'])
    fx = x + w if sx < 0 else x                      # the face on the road side
    o = 1 if sx < 0 else -1                          # outward direction along X
    dark, lit, frames = [], [], []
    n = max(2, int(d // 2000)); n_fl = int((h - 4200) // 3200)
    for f in range(n_fl):
        for i in range(n):
            a = y + (i + 0.5) * d / n
            zl, zh = gz + 4700 + f * 3200, gz + 4700 + f * 3200 + 1900
            lo = (min(fx, fx + o * 60), a - 550, zl); hi = (max(fx, fx + o * 60), a + 550, zh)
            (lit if rng.random() < 0.3 else dark).append((lo, hi))
            frames.append(((min(fx, fx + o * 30), a - 650, zl - 90), (max(fx, fx + o * 30), a + 650, zh + 90)))
    boxes('window frames', frames, c, M['trimc'])
    if dark: boxes('windows', dark, c, M['window'])
    if lit: boxes('windows lit', lit, c, M['windowlit'])
    boxes('shopfront', [((min(fx, fx + o * 70), y + 350, gz + 200), (max(fx, fx + o * 70), y + d - 350, gz + 3000))], c, M['window'])
    xa, xb = sorted((fx, fx + o * 2000))
    box('awning', (xa, y - 30, gz + 3300), (xb, y + d + 30, gz + 3480), c, M[rng.choice(('awn1', 'awn2', 'awn3'))])
    boxes('columns', [((min(fx + o * 1700, fx + o * 1950), y + k * (d - 300), gz), (max(fx + o * 1700, fx + o * 1950), y + k * (d - 300) + 300, gz + 3300)) for k in (0, 1)], c, M['trimc'])
    xa, xb = sorted((fx + o * 2000, fx + o * 2090))
    box('sign board', (xa, y + 500, gz + 3480), (xb, y + d - 500, gz + 4150), c, M[rng.choice(('sign1', 'sign2'))])


# ---------------------------------------------------------------- materials + build wrapper
_materials0 = materials


def materials():
    M = _materials0()
    M['shell'] = mat('helmet shell', (0.86, 0.87, 0.89, 1), 0.22)
    try:
        M['shell'].node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = 1.0
    except KeyError:
        pass
    M['tan'] = mat('capacitor', (0.45, 0.33, 0.2, 1), 0.5)
    M['gold'] = mat('gold pads', (0.9, 0.68, 0.25, 1), 0.3, 1.0)
    M['lightpipe'] = clear_mat('light pipe', tint=(1.0, 0.85, 0.6, 1), gloss=0.2, rough=0.3)
    M['celllabel'] = mat('cell label', (0.9, 0.9, 0.86, 1), 0.6)
    M['tape'] = mat('kapton', (0.75, 0.45, 0.08, 1), 0.35)
    M['red'] = mat('red lead', (0.6, 0.03, 0.03, 1), 0.5)
    M['label'] = mat('label', (1, 1, 1, 1), 0.5, emit=(1, 1, 1, 1), strength=2.2)
    M['price'] = mat('price', AMBER, 0.5, emit=AMBER, strength=3.0)
    for k, col in (('wall1', (0.62, 0.56, 0.47)), ('wall2', (0.50, 0.53, 0.56)), ('wall3', (0.66, 0.48, 0.38)), ('wall4', (0.72, 0.69, 0.60))):
        M[k] = mat(k, (*col, 1), 0.85)
    M['trimc'] = mat('trim concrete', (0.78, 0.77, 0.74, 1), 0.8)
    M['window'] = mat('window glass', (0.03, 0.045, 0.06, 1), 0.08, 0.6)
    M['windowlit'] = mat('window lit', (1.0, 0.82, 0.55, 1), 0.4, emit=(1.0, 0.78, 0.5, 1), strength=2.5)
    for k, col in (('awn1', (0.55, 0.12, 0.10)), ('awn2', (0.10, 0.25, 0.42)), ('awn3', (0.75, 0.62, 0.30)), ('sign1', (0.85, 0.83, 0.78)), ('sign2', (0.16, 0.18, 0.22))):
        M[k] = mat(k, (*col, 1), 0.7)
    M['pave'] = mat('pavement', (0.42, 0.42, 0.41, 1), 0.9)
    M['trunk'] = mat('trunk', (0.2, 0.14, 0.09, 1), 0.9)
    M['leaf'] = mat('foliage', (0.09, 0.2, 0.07, 1), 0.9)
    M['pole'] = mat('pole', (0.3, 0.31, 0.33, 1), 0.5, 0.7)
    M['lamp'] = mat('lamp', (1, 0.9, 0.75, 1), 0.4, emit=(1, 0.86, 0.65, 1), strength=6)
    M['camwhite'] = mat('camera white', (0.88, 0.88, 0.86, 1), 0.4)
    M['signbody'] = mat('sign body', (0.05, 0.05, 0.055, 1), 0.5)
    M['signface'] = mat('sign face', (0.008, 0.008, 0.008, 1), 0.3)
    M['headlight'] = mat('headlight', (1, 0.96, 0.85, 1), 0.2, emit=(1, 0.95, 0.85, 1), strength=12)
    M['tyre'] = mat('tyre', (0.012, 0.012, 0.012, 1), 0.85)
    M['car2'] = mat('car 2', (0.55, 0.08, 0.07, 1), 0.3, 0.3)
    M['car3'] = mat('car 3', (0.75, 0.76, 0.78, 1), 0.3, 0.5)
    M['road'] = mat('asphalt', (0.035, 0.035, 0.04, 1), 0.8)
    M['ground'] = mat('verge', (0.13, 0.17, 0.10, 1), 0.95)
    return M


LABELS_POD = (((-18.5, 0, 10.5), 'Rear cap', 'printed', 30), ((-4.5, 0, 8.5), 'Yellow OLED 0.49"', '~USD 3', 54), ((16, 0, 16.5), 'Pod body + breakaway mount', 'printed', 74),
              ((43.4, 0, 6.6), 'Lens f = 30 mm', '~USD 3', 30), ((54, 0, 9.6), 'Nose fork', 'printed', 54), ((77.5, 0, 6.6), '50/50 beamsplitter cube', '~USD 15-21', 78))
LABELS_UNIT = (((40, 12, 54.5), 'Lid + amber light bar', '', (0, 76)), ((48, 22, 36.5), 'ESP32-C3 radio module', '~USD 2.20', (66, 60)), ((36, 4, 35.5), 'Audio amplifier', 'with speaker ~USD 4.90', (66, 43)),
               ((26, 3, 37.5), 'Display cable socket', '', (66, 29)), ((40, 22.85, 18), 'LiPo cell 250 mAh', '~USD 2.50', (66, 15)), ((30, 24.7, 6), 'Base tub', 'printed', (66, 2)))


def _label(c, M, anchor, title, sub, at, rot):
    anchor, at = Vector(anchor), Vector(at)
    m = Matrix.Translation(at) @ rot
    text('label', title, 4.2, c, M['label'], m)
    if sub:
        text('label price', sub, 3.4, c, M['price'], Matrix.Translation(at + rot.to_3x3() @ Vector((0, -5.2, 0))) @ rot)
    tip = at + rot.to_3x3() @ Vector((0, -9.0 if sub else -3.6, 0))
    cyl('leader', anchor, tip, 0.16, c, M['label'], 8)
    ellipsoid('leader dot', anchor, (0.7, 0.7, 0.7), c, M['label'], 12, 6)


_build0 = build


def build():
    sc, C = _build0()
    c, M = C['exploded'], {m.name: m for m in bpy.data.materials}
    MM = {'label': M['label'], 'price': M['price']}
    camo = bpy.data.objects['cam exploded']
    E = EXPL_O
    P, U = E + Vector((-150, 0, 34)), E + Vector((20, -12, 6))
    bpy.data.objects['pod (exploded)'].matrix_world = Matrix.Translation(P)
    bpy.data.objects['main unit (exploded)'].matrix_world = Matrix.Translation(U)
    camo.location = E + Vector((0, -640, 330)); aim(camo, E + Vector((-22, 0, 42))); camo.data.lens = 70
    rot = camo.rotation_euler.to_matrix().to_4x4()
    for a, t, s, up in LABELS_POD:
        _label(c, MM, P + Vector(a), t, s, P + Vector((a[0], 0, a[2])) + Vector((0, 0, up)), rot)
    for a, t, s, (dx, dz) in LABELS_UNIT:
        _label(c, MM, U + Vector(a), t, s, U + Vector((31 + dx * 1.2, 12, dz)), rot)
    text('title', 'Optics pod', 6.5, c, M['price'], Matrix.Translation(P + Vector((30, 0, 100))) @ rot)
    text('title', 'Main unit (chin bar)', 6.5, c, M['price'], Matrix.Translation(U + Vector((31, 12, 96))) @ rot)
    # speaker joins the exploded set
    group('speaker (exploded)', speaker(c, {m.name.split()[0] if False else k: v for k, v in _MAT.items()}), c, Matrix.Translation(E + Vector((-120, -75, 0))))
    _label(c, MM, E + Vector((-120, -75, 6)), 'Speaker 28 mm, 8 ohm', 'in the ear pocket', E + Vector((-70, -75, 14)), rot)
    return sc, C


def materials_capture():
    global _MAT
    _MAT = _materials1()
    return _MAT


_materials1 = materials
materials = materials_capture
