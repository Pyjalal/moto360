import bpy
import bmesh
from mathutils import Matrix, Vector


OUT_DIR = bpy.path.abspath("//")
# A Script Editor run has no __file__. An external script does, even from a
# factory-startup file, so the explicit CLI invocation stays beside the source.
if not bpy.data.filepath:
    OUT_DIR = bpy.path.native_pathsep(
        __file__.replace("\\", "/").rsplit("/", 1)[0] + "/"
        if "/" in globals().get("__file__", "").replace("\\", "/")
        else bpy.path._os.path.expanduser("~") + "/"
    )
OUT_DIR = bpy.path._os.path.normpath(OUT_DIR)
RENDER_PREFIX = "//../renders/" if bpy.path._os.path.basename(OUT_DIR).lower() == "blender" else "//"

CASE = (61.8, 24.7, 14.5)
FILLET, SEAM, SPLIT, WALL, FLOOR = 2.0, 0.2, 13.3, 1.6, 1.2
BAR_SIZE, BAR_XY, BAR_RISE = (15.6, 2.6), (11.5, 3.85), 0.4
MARK_XY, MARK_HEIGHT = (40.0, 12.0), 2.0
NOTCH_WIDTH, NOTCH_X = 7.2, 25.9
MAIN_CABLE_EXIT = (NOTCH_X, -.15, 12.0)
SPEAKER_CABLE_EXIT = (CASE[0], CASE[1] / 2, 6.4)
USB_YZ, USB_SLOT, USB_RECESS, RECESS_DEPTH = (12.35, 9.5), (9.5, 3.9), (12.6, 6.8), 0.9
BUTTON_SIZE, BUTTON_XZ, BUTTON_RISE = (5.6, 2.2), (16.4, 8.9), 0.6
PAD = (40.0, 18.0, 1.6)
PCB, PCB_X, PCB_Z, PCB_RADIUS = (58.0, 20.0, 1.6), 1.9, 6.8, 1.5
RADIO, CAN_LENGTH, ANTENNA_LENGTH = (16.6, 13.2, 2.4), 11.0, 5.4
RECEPTACLE, USB_OVERHANG = (7.3, 8.94, 3.26), 0.5
LED_SIZE, LED_X, LED_Y = (1.6, 0.8, 0.6), (4.0, 10.2, 15.5), 1.5
DISPLAY = (14.85, 16.6, 2.36)
DISPLAY_GLASS, OLED_X = (14.5, 11.6), 5.4
POD_LENGTH, POD_REAR, POD_TAPER, CAP = 52.5, 8.5, 30.0, 1.4
POD_REAR_YZ, POD_TIP_YZ, POD_RADIUS = (18.6, 20.3), (15.9, 15.9), 1.2
COLLAR, FORK, CUBE, CUBE_MIN_X = 18.7, 1.6, 12.7, 39.0
CUBE_X = CUBE_MIN_X + CUBE / 2
LENS_DIAMETER, LENS_THICKNESS, LENS_X = 12.7, 3.2, OLED_X + 27.0
POD_FOOT, PILLAR, PILLAR_HEIGHT = (24.0, 16.0, 2.0), 2.0, 3.0
POD_CABLE_DIAMETER, POD_CABLE_EXIT = 2.5, (0, 0, 0)
SPEAKER = (28.0, 5.5)
BATTERY, TAPE_LENGTH = (33.0, 21.0, 5.4), 5.0
EXPLODED_LIFTS = (0.0, 21.9, 35.6, 48.2, 58.2)
HELMET_WIDTH, HELMET_DEPTH, HELMET_HEIGHT = 260.0, 340.0, 250.0
HELMET_MOUNT = (-46.0, -137.7, 121.5)
HELMET_MOUNT_NORMAL = (.52, .75, .41)
LINER_SEAT = (42.0, 20.0)
LINER_SEAT_CORNER = 2.5
HELMET_EYE = (-30.5, -87.0, 169.5)
HELMET_POD_ORIGIN, HELMET_POD_TILT = (1.0, -120.0, 185.5), .265
OUTPUTS = (
    ("Product", "Cam_Hero", "product-hero.png"),
    ("Exploded", "Cam_Exploded", "product-exploded.png"),
    ("In Helmet", "Cam_Helmet", "product-in-helmet.png"),
    ("Rider View", "Cam_RiderView", "product-rider-view.png"),
)


def clear_scene():
    active = bpy.context.scene
    for scene in list(bpy.data.scenes):
        if scene != active:
            bpy.data.scenes.remove(scene)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for group in list(bpy.data.collections):
        bpy.data.collections.remove(group)
    bpy.data.orphans_purge(do_recursive=True)
    return active


def collection(name, parent=None):
    group = bpy.data.collections.new(name)
    if parent is not None:
        parent.children.link(group)
    return group


def srgb(hex_code):
    rgb = [int(hex_code[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb) + (1,)


def material(name, color, roughness, metallic=0, transmission=0, emission=None,
             strength=0, ior=1.46, grain=None, specular=.5):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = srgb(color)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    for socket, value in {
        "Base Color": mat.diffuse_color, "Roughness": roughness, "Metallic": metallic,
        "Transmission Weight": transmission, "IOR": ior, "Specular IOR Level": specular,
        "Emission Color": srgb(emission or color), "Emission Strength": strength,
    }.items():
        shader.inputs[socket].default_value = value
    if grain:
        scale, amount, distance = grain
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        geometry = nodes.new("ShaderNodeNewGeometry")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = amount
        bump.inputs["Distance"].default_value = distance
        links.new(geometry.outputs["Position"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def palette():
    return {
        "case": material("Graphite PETG · fine matte grain", "2B2F36", 0.43, grain=(6, .17, .018)),
        "button": material("Button · graphite gray", "3A3F47", 0.34, grain=(7, .12, .012)),
        "rubber": material("Black elastomer", "121417", 0.64),
        "pad": material("Black woven hook-and-loop", "161719", 0.77, grain=(4.7, .44, .07)),
        "oled": material("OLED black glass · antireflective coating", "090A0B", .32, specular=.06),
        "polarizer": material("OLED active area · black polarizer", "040405", .54, specular=.025),
        "guide": material("Amber PMMA light guide", "FFB000", .25, transmission=.38, emission="FFB000", strength=2.9),
        "pixel": material("Yellow OLED pixels", "FFC400", .48, emission="FFC400", strength=1.45),
        "led": material("Amber SMD LED package", "F6A530", .28, transmission=.18, emission="FFB000", strength=.24),
        "pcb": material("Dark green solder mask", "1F5A34", .34),
        "antenna": material("Dark green antenna laminate", "173725", .43),
        "gold": material("Gold-plated copper", "C39445", .30, .78),
        "metal": material("USB nickel-plated steel", "DCE2E4", .22, .87),
        "shield": material("Radio can · brushed tin", "CFD2D0", .32, .81),
        "foil": material("Battery pouch · satin aluminum", "D9DDE1", .31, .75),
        "tape": material("Yellow Kapton tape", "E8AD37", .34),
        "red": material("Red insulated battery lead", "A4312B", .4),
        "chip": material("Black epoxy IC", "171819", .47),
        "tan": material("Tan ceramic capacitor", "B09876", .57),
        "gray": material("Gray ceramic resistor", "797D7C", .53),
        "shell": material("Helmet shell · satin chalk gray", "DADBD8", .34),
        "liner": material("Helmet liner · charcoal textile", "222326", .86, grain=(.95, .4, .24)),
        "visor": material("Clear polycarbonate visor", "FDFDFD", .075, transmission=1, ior=1.46),
        "optical": material("Optical glass · IOR 1.52", "FFFFFF", .012, transmission=1, ior=1.52),
        "coating": material("Beamsplitter · partially reflective coating", "E5DFD2", .15, .88),
        "hud": material("Caution image · amber projection", "FFC400", .45, emission="FFC400", strength=2.3),
        "rim": material("Pod collar · satin graphite", "3E434A", .39, .22),
        "cable": material("Insulated black cable jacket", "1C1D1E", .50),
        "socket": material("Four-pin connector · cream nylon", "D2BD9A", .53),
        "speaker_mesh": material("Speaker grille · dark woven wire", "363738", .54, .42),
        "fabric": material("Cheek pad · dark woven textile", "292A2C", .88, grain=(1.5, .3, .16)),
        "stage": material("Studio cyclorama · charcoal", "202022", .31, .18),
        "road": material("Junction asphalt", "484847", .83, emission="343432", strength=.17),
        "ground": material("Dark roadside", "31302C", .94, emission="272724", strength=.15),
        "paint": material("Faded lane paint", "B3AEA0", .81, emission="837D6B", strength=.22),
        "building": material("Junction roadside silhouettes", "222222", .80, emission="222222", strength=.22),
    }


def mesh(name, verts, faces, group, mat=None, recalc=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    if mat is not None:
        data.materials.append(mat)
    return obj


def bevel(obj, width, segments=5, angle=.36):
    mod = obj.modifiers.new("Machined or molded edge radius", "BEVEL")
    mod.width, mod.segments, mod.angle_limit = width, segments, angle
    mod.harden_normals = True
    return mod


def smooth_normals(obj):
    for face in obj.data.polygons:
        face.use_smooth = True
    mod = obj.modifiers.new("Face-weighted normals", "WEIGHTED_NORMAL")
    mod.keep_sharp = True


def box(name, center, size, group, mat=None, radius=0):
    x, y, z = (component / 2 for component in size)
    verts = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
             (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    faces = [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5),
             (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
    obj = mesh(name, verts, faces, group, mat)
    obj.location = center
    if radius:
        bevel(obj, radius)
        smooth_normals(obj)
    return obj


def rounded_profile(width, height, radius):
    circle = Matrix.Rotation(1.5707963267948966 / 10, 2)
    corners = ((1, 1), (-1, 1), (-1, -1), (1, -1))
    profile = []
    for index, (sx, sy) in enumerate(corners):
        vector = Matrix.Rotation(index * 1.5707963267948966, 2) @ Vector((radius, 0))
        for _ in range(11):
            profile.append((sx * (width / 2 - radius) + vector.x,
                            sy * (height / 2 - radius) + vector.y))
            vector = circle @ vector
    return profile


def rounded_prism(name, center, size, radius, group, mat=None, axis="Z", edge=0):
    width, height, depth = size
    profile = rounded_profile(width, height, radius)
    points = [(u, v, w) if axis == "Z" else (w, u, v) for w in (-depth / 2, depth / 2) for u, v in profile]
    count = len(profile)
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)]
    obj = mesh(name, points, faces, group, mat)
    obj.location = center
    if edge:
        bevel(obj, edge, 3)
    for face in obj.data.polygons[2:]:
        face.use_smooth = True
    return obj


def bake(obj):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    data = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), depsgraph=graph)
    old = obj.data
    obj.modifiers.clear()
    obj.data = data
    if not old.users:
        bpy.data.meshes.remove(old)


def cut(obj, tool, operation="DIFFERENCE"):
    mod = obj.modifiers.new("Exact enclosure machining", "BOOLEAN")
    mod.operation, mod.object, mod.solver = operation, tool, "EXACT"
    bake(obj)
    bpy.data.objects.remove(tool, do_unlink=True)


def tube(name, points, radius, group, mat):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions, data.resolution_u = "3D", 16
    data.bevel_depth, data.bevel_resolution = radius, 4
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, location in zip(spline.bezier_points, points):
        point.co = location
        point.handle_left_type = point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    data.materials.append(mat)
    return obj


def lid_mark(lid, group):
    data = bpy.data.curves.new("Built-in MOTO360 lettering", "FONT")
    data.body, data.align_x, data.align_y = "MOTO360", "CENTER", "CENTER"
    data.size, data.extrude = 2.9, .25
    obj = bpy.data.objects.new("MOTO360 deboss cutter", data)
    group.objects.link(obj)
    bpy.context.view_layer.update()
    data.size *= MARK_HEIGHT / obj.dimensions.y
    obj.location = (*MARK_XY, CASE[2] + .10)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    solid = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), depsgraph=graph)
    tool = bpy.data.objects.new("MOTO360 deboss die", solid)
    group.objects.link(tool)
    tool.location = obj.location
    bpy.data.objects.remove(obj, do_unlink=True)
    bm = bmesh.new()
    bm.from_mesh(solid)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.0001)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(solid)
    bm.free()
    cut(lid, tool)


def casing(g, m):
    length, width, height = CASE
    mid = (length / 2, width / 2)
    base = box("Base tub · 1.6 mm walls", (*mid, height / 2), CASE, g, m["case"], FILLET)
    lid = box("Lid · 1.2 mm graphite", (*mid, height / 2), CASE, g, m["case"], FILLET)
    bake(base)
    bake(lid)
    cut(base, box("Base parting plane", (*mid, (SPLIT - SEAM - 2) / 2),
                  (length + 8, width + 8, SPLIT - SEAM + 2), g), "INTERSECT")
    cut(lid, box("Lid parting plane", (*mid, SPLIT + 2), (length + 8, width + 8, 4), g), "INTERSECT")
    floor_to_tool = SPLIT + 3 - FLOOR
    cut(base, rounded_prism("Wall and floor cavity", (*mid, FLOOR + floor_to_tool / 2),
                            (length - 2 * WALL, width - 2 * WALL, floor_to_tool), 1.1, g))
    lip_depth = .45
    lip_z = SPLIT - lip_depth / 2
    lip = rounded_prism("Inner parting register", (*mid, lip_z),
                        (length - 1.4, width - 1.4, lip_depth), 1.45, g)
    cut(lip, rounded_prism("Inner register cavity", (*mid, lip_z),
                           (length - 2 * WALL, width - 2 * WALL, lip_depth + .8), 1.1, g))
    cut(base, lip, "UNION")
    center_y, center_z = USB_YZ
    cut(base, rounded_prism("USB shallow recess die", ((RECESS_DEPTH - 1) / 2, center_y, center_z),
                            (*USB_RECESS, RECESS_DEPTH + 1), 2.0, g, axis="X"))
    cut(base, rounded_prism("USB through slot die", (1.2, center_y, center_z),
                            (*USB_SLOT, 4.4), 1.85, g, axis="X"))
    cut(base, box("Four-wire plug notch die", (NOTCH_X, .3, SPLIT - .7),
                  (NOTCH_WIDTH, 4.1, 3.15), g, radius=.31))
    cut(base, rounded_prism("Speaker lead passage die", (length - .45, width / 2, SPEAKER_CABLE_EXIT[2]),
                            (2.75, 1.8, 4.0), .8, g, axis="X"))
    cut(lid, rounded_prism("Light guide aperture die", (*BAR_XY, SPLIT + .7),
                           (*BAR_SIZE, 3.0), 1.24, g))
    lid_mark(lid, g)
    # Boolean faces retain exact parting and aperture dimensions. A fine bevel
    # catches light at the manufactured edges without rounding over the seam.
    for obj in (base, lid):
        bevel(obj, .055, 3)
        smooth_normals(obj)
    guide = rounded_prism("Translucent amber light guide", (*BAR_XY, height + (BAR_RISE - .75) / 2),
                           (*BAR_SIZE, BAR_RISE + .75), 1.24, g, m["guide"], edge=.15)
    gasket = box("Power button seating gasket", (BUTTON_XZ[0], width + .025, BUTTON_XZ[1]),
                 (6.0, .24, 2.56), g, m["rubber"], .10)
    button = box("Power button cap", (BUTTON_XZ[0], width + .25, BUTTON_XZ[1]),
                 (BUTTON_SIZE[0], .7, BUTTON_SIZE[1]), g, m["button"], .31)
    pad = rounded_prism("Black hook-and-loop mounting pad", (*mid, -PAD[2] / 2),
                        PAD, 1.3, g, m["pad"], edge=.28)
    plug = box("Low-profile four-wire pod plug", (NOTCH_X, .03, MAIN_CABLE_EXIT[2]),
               (6.75, 3.1, 2.29), g, m["cable"], .25)
    grommet = rounded_prism("Two-wire speaker outlet grommet", SPEAKER_CABLE_EXIT,
                             (2.70, 1.75, 1.3), .74, g, m["rubber"], axis="X", edge=.13)
    return [base, pad, gasket, button, plug, grommet], [lid], [guide]


PIXELS = {
    "A": ("0110", "1001", "1001", "1111", "1001", "1001", "1001"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "S": ("0111", "1000", "1000", "0110", "0001", "0001", "1110"),
    ">": ("001000", "000100", "000010", "111111", "000010", "000100", "001000"),
}


def usb_socket(group, m, z):
    near = PCB_X - USB_OVERHANG
    length, width, height = RECEPTACLE
    y = USB_YZ[0]
    shell = rounded_prism("USB-C receptacle · open nickel shell", (near + length / 2, y, z),
                          (width, height, length), 1.56, group, m["metal"], axis="X")
    bore = rounded_prism("USB receptacle bore", (near + 2.5, y, z),
                         (width - .52, height - .52, 6.0), 1.29, group, axis="X")
    cut(shell, bore)
    bevel(shell, .045, 3)
    tongue = rounded_prism("USB-C black contact tongue", (near + 3.64, y, z),
                            (6.25, .72, 5.2), .30, group, m["chip"], axis="X", edge=.03)
    for index in range(12):
        box(f"USB-C plated contact {index + 1:02d}", (near + 2.03, y + (index - 5.5) * .45, z + .37),
            (1.20, .18, .028), group, m["gold"], .012)
    return shell, tongue


def internals(master, m):
    board = collection("PCB · populated assembly", master)
    battery = collection("Battery · pouch and leads", master)
    px, py = PCB_X, (CASE[1] - PCB[1]) / 2
    top = PCB_Z + PCB[2]
    rounded_prism("58 × 20 mm main PCB", (px + PCB[0] / 2, py + PCB[1] / 2, PCB_Z + PCB[2] / 2),
                  PCB, PCB_RADIUS, board, m["pcb"], edge=.08)
    usb_socket(board, m, USB_YZ[1])
    radio_length, radio_width, radio_height = RADIO
    radio_x, radio_y = px + PCB[0] - radio_length, CASE[1] / 2
    box("Radio module · laminate substrate", (radio_x + radio_length / 2, radio_y, top + .21),
        (radio_length, radio_width, .42), board, m["antenna"], .13)
    box("Radio module · stamped metal shield", (radio_x + CAN_LENGTH / 2, radio_y, top + (radio_height + .42) / 2),
        (CAN_LENGTH, radio_width, radio_height - .42), board, m["shield"], .42)
    antenna_start = px + PCB[0] - ANTENNA_LENGTH
    box("Radio module · bare antenna strip", (antenna_start + ANTENNA_LENGTH / 2, radio_y, top + .46),
        (ANTENNA_LENGTH, radio_width, .08), board, m["antenna"], .035)
    trace = [(antenna_start + x, radio_y + y, top + .507)
             for x, y in ((.5, -4.5), (4.2, -4.5), (4.2, -2.4), (1.1, -2.4), (1.1, -.4),
                          (4.2, -.4), (4.2, 1.7), (1.1, 1.7), (1.1, 3.8), (4.2, 3.8))]
    # Straight copper segments give the antenna its etched serpentine profile.
    for index, (a, b) in enumerate(zip(trace, trace[1:])):
        box(f"Antenna trace segment {index + 1}", tuple((u + v) / 2 for u, v in zip(a, b)),
            (abs(a[0] - b[0]) + .20, abs(a[1] - b[1]) + .20, .025), board, m["gold"])
    for index, x in enumerate(LED_X, 1):
        box(f"Amber SMD LED {index} solder lands", (px + x, py + LED_Y, top + .03),
            (2.04, 1.02, .06), board, m["gold"], .026)
        box(f"Amber SMD LED {index}", (px + x, py + LED_Y, top + LED_SIZE[2] / 2),
            LED_SIZE, board, m["led"], .16)
    for index, (x, y, w, h, depth) in enumerate(((11.5, 10.7, 5, 4, 1.5),
                                                  (17, 14, 3, 3, 1), (30, 14, 3, 3, 1)), 1):
        box(f"IC {index} · molded black package", (px + x, py + y, top + depth / 2),
            (w, h, depth), board, m["chip"], .16)
        for side in (-1, 1):
            for pin in range(5):
                box(f"IC {index} lead {side:+d}/{pin + 1}", (px + x + (pin - 2) * w / 6,
                    py + y + side * (h / 2 + .13), top + .10), (w / 10, .62, .16), board, m["metal"], .045)
    passives = ((9, 6), (10.5, 6), (12, 6), (14, 4.2), (16, 5.5), (18, 6), (17, 10.2),
                (10, 15), (11.8, 15), (13.6, 15), (15, 17.5), (20.1, 18.3), (22, 18.3),
                (27, 17.8), (30.4, 5.5), (32, 7.0), (32, 9.3), (33, 15.8))
    for index, (x, y) in enumerate(passives, 1):
        box(f"Passive {index:02d} · terminations", (px + x, py + y, top + .21),
            (1.32, .66, .42), board, m["metal"], .04)
        box(f"Passive {index:02d} · ceramic body", (px + x, py + y, top + .22),
            (.89, .68, .44), board, m["tan" if index % 3 else "gray"], .05)
    for index, (x, y) in enumerate(((3, 3.5), (3, 16.5), (49, 1.4), (49, 18.6)), 1):
        rounded_prism(f"PCB plated test pad {index}", (px + x, py + y, top + .022),
                      (1.25, 1.25, .044), .624, board, m["gold"])
    box("Audio amplifier · 3 mm IC", (px + 36, py + 4, top + .46),
        (3, 3, .92), board, m["chip"], .11)
    for side in (-1, 1):
        for index in range(4):
            box(f"Amplifier lead {side:+d}/{index + 1}", (px + 36 + (index - 1.5) * .53,
                py + 4 + side * 1.56, top + .08), (.22, .47, .12), board, m["metal"], .03)
    connector = box("Four-pin socket · cream nylon housing", (px + 24, py + 1.30, top + 1.05),
                    (6.7, 2.6, 2.1), board, m["socket"], .21)
    cut(connector, box("Four-pin socket opening die", (px + 24, py + .15, top + 1.15),
                       (5.5, 1.4, 1.10), board, radius=.15))
    for index in range(4):
        box(f"Four-pin socket contact {index + 1}", (px + 24 + (index - 1.5) * 1.08, py + .43, top + 1.08),
            (.28, 1.35, .23), board, m["gold"], .045)
    bx, by = 27.0, CASE[1] / 2
    bw, bd, bt = BATTERY
    rounded_prism("Li-polymer cell · sealed foil skirt", (bx, by, FLOOR + .19),
                  (bw, bd, .38), 1.75, battery, m["foil"], edge=.13)
    box("Li-polymer cell · silver pouch", (bx, by, FLOOR + bt / 2),
        (bw - .35, bd - .44, bt), battery, m["foil"], 1.65)
    box("Li-polymer cell · Kapton tape wrap", (bx - (bw - TAPE_LENGTH) / 2 + .12, by, FLOOR + bt / 2),
        (TAPE_LENGTH, bd - .28, bt + .05), battery, m["tape"], 1.07)
    for index, color in enumerate(("red", "rubber")):
        y = by - 1.35 + index * 2.7
        tube(f"Battery {'positive' if index == 0 else 'negative'} lead",
             ((bx - bw / 2 + 1.2, y, FLOOR + 2.35), (bx - bw / 2 - 2.0, y, FLOOR + 2.25),
              (6.9, y - 1.6, FLOOR + 2.6), (5.7, y - 1.6, FLOOR + 4.25)),
             .29, battery, m[color])
    box("Battery lead connector", (5.2, by - 1.6, FLOOR + 4.38),
        (2.5, 4.3, 1.6), battery, m["chip"], .20)
    return board, battery



def mixed_surface(mat, factor_socket, coated_first=False):
    """Mix a Principled surface with a clear path without adding another boundary."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    output = nodes.get("Material Output")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    shaders = (shader, transparent) if coated_first else (transparent, shader)
    for index, source in enumerate(shaders, 1):
        links.new(source.outputs[0], mix.inputs[index])
    links.new(mix.outputs[0], output.inputs["Surface"])
    if isinstance(factor_socket, (int, float)):
        mix.inputs[0].default_value = factor_socket
    else:
        links.new(factor_socket, mix.inputs[0])


def pixel_image(name, group, mat, origin, across, up, width, height):
    glyphs = "AWAS>"
    cols = sum(len(PIXELS[char][0]) for char in glyphs) + 5
    step_x, step_z = width / cols, height / 7
    origin, across, up = Vector(origin), Vector(across), Vector(up)
    verts, faces, cursor = [], [], 0
    for char in glyphs:
        for row, pattern in enumerate(PIXELS[char]):
            for col, on in enumerate(pattern):
                if on == "1":
                    x, z = (cursor + col - cols / 2 + .5) * step_x, (3 - row) * step_z
                    i = len(verts)
                    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                        verts.append(origin + across*(x + sx*.474*step_x) + up*(z + sz*.474*step_z))
                    faces.append((i, i + 1, i + 2, i + 3))
        cursor += len(PIXELS[char][0]) + (2 if char == "S" else 1)
    return mesh(name, verts, faces, group, mat)


def radial_solid(name, profile, group, mat, axis="Z", steps=96, cap=True):
    verts = []
    for axial, radius in profile:
        for i in range(steps):
            u, v = cos_sin(i * 6.283185307179586 / steps)
            verts.append((axial, radius*u, radius*v) if axis == "X" else (radius*u, radius*v, axial))
    faces = []
    ring_count = len(profile)
    for a in range(ring_count - 1 if cap else ring_count):
        b = (a + 1) % ring_count
        for i in range(steps):
            j = (i + 1) % steps
            faces.append((a*steps+i, a*steps+j, b*steps+j, b*steps+i))
    if cap:
        faces += [tuple(reversed(range(steps))), tuple(range((ring_count-1)*steps, ring_count*steps))]
    obj = mesh(name, verts, faces, group, mat, recalc=True)
    for face in obj.data.polygons[:len(faces) - (2 if cap else 0)]:
        face.use_smooth = True
    return obj


def pod_tube(group, mat):
    stations = [(CAP + .06, *POD_REAR_YZ), (POD_REAR, *POD_REAR_YZ)]
    for row in range(1, 13):
        t = row / 12
        q = 3*t*t - 2*t*t*t
        stations.append((POD_REAR + (POD_TAPER - POD_REAR)*t,
                         POD_REAR_YZ[0] + (POD_TIP_YZ[0] - POD_REAR_YZ[0])*q,
                         POD_REAR_YZ[1] + (POD_TIP_YZ[1] - POD_REAR_YZ[1])*q))
    verts = [(x, y, z) for inset in (0, 1.25) for x, w, h in stations
             for y, z in rounded_profile(w - 2*inset, h - 2*inset, max(.50, POD_RADIUS - .55*inset))]
    n = len(verts) // (2*len(stations))
    shell = len(stations)*n
    faces = []
    for offset in (0, shell):
        for ring in range(len(stations) - 1):
            a = offset + ring*n
            for i in range(n):
                j = (i+1) % n
                faces.append((a+i, a+j, a+n+j, a+n+i))
    for a in (0, shell-n):
        for i in range(n):
            j = (i+1) % n
            faces.append((a+i, a+shell+i, a+shell+j, a+j))
    obj = mesh("Graphite optical tube · rounded rear and smooth taper", verts, faces, group, mat, recalc=True)
    bevel(obj, .17, 3)
    smooth_normals(obj)
    return obj


def polyconvex_lens(group, mat):
    radius = LENS_DIAMETER / 2
    back = LENS_X - LENS_THICKNESS / 2
    edge = back + .80
    sag = LENS_THICKNESS - .80
    sphere_r = (radius*radius + sag*sag) / (2*sag)
    profile = [(back, radius - .08), (back + .08, radius), (edge, radius)]
    for index in range(1, 15):
        r = radius * (1 - index/15)
        profile.append((edge + (sphere_r*sphere_r - r*r)**.5 - (sphere_r - sag), r))
    profile.append((back + LENS_THICKNESS, .025))
    return radial_solid("12.7 mm plano-convex optical lens", profile, group, mat, axis="X")


def pod_foot(group, m):
    top = POD_REAR_YZ[1] / 2
    foot_x = 10.8
    for x in (4.4, 10.4):
        box(f"Breakaway 2 mm pillar at x={x}", (x, 0, top - .055 + PILLAR_HEIGHT/2),
            (PILLAR, PILLAR, PILLAR_HEIGHT), group, m["case"], .14)
    foot_z = top + PILLAR_HEIGHT + POD_FOOT[2]/2 - .055
    rounded_prism("24 mm brow mounting foot", (foot_x, 0, foot_z),
                  POD_FOOT, 2.55, group, m["case"], edge=.21)
    rounded_prism("Brow foot · black hook-and-loop pad", (foot_x, 0, foot_z + POD_FOOT[2]/2 + .55),
                  (23.5, 15.5, 1.1), 2.4, group, m["pad"], edge=.18)


def optics(source, m):
    labels = ("Rear cap", "Microdisplay", "Tapered tube", "Plano-convex lens", "Collar and fork", "Beamsplitter cube")
    cap, oled, barrel, lens_group, nose, glass = [collection(label, source) for label in labels]
    cap_body = rounded_prism("Removable 1.4 mm rear cap", (CAP/2, 0, 0),
                             (*POD_REAR_YZ, CAP), POD_RADIUS, cap, m["case"], axis="X", edge=.13)
    cable_well = rounded_prism("Rear cap cable-slot die", (CAP/2, 0, 0),
                               (4.3, 3.15, CAP + 2), 1.05, cap, axis="X")
    cut(cap_body, cable_well)
    rounded_prism("Rear cap · flexible cable strain relief", (-.35, 0, 0),
                  (4.1, 3.05, 2.05), 1.15, cap, m["rubber"], axis="X", edge=.17)
    rounded_prism("Pod microdisplay · black carrier board", (OLED_X - .25 - DISPLAY[2]/2, 0, 0),
                  DISPLAY, .8, oled, m["chip"], axis="X", edge=.11)
    rounded_prism("Microdisplay · 14.5 × 11.6 mm panel", (OLED_X - .125, 0, 0),
                  (*DISPLAY_GLASS, .25), .65, oled, m["oled"], axis="X", edge=.08)
    pixel_image("OLED source · AWAS and arrow", oled, m["pixel"],
                (OLED_X + .014, 0, 0), (0, 1, 0), (0, 0, 1), 9.5, 2.5)
    for index in range(4):
        box(f"Microdisplay contact {index+1}", (3.02, (index-1.5)*1.35, -6.3),
            (.09, .54, 1.6), oled, m["gold"], .04)
    pod_tube(barrel, m["case"])
    pod_foot(barrel, m)
    polyconvex_lens(lens_group, m["optical"])
    collar_end = POD_TAPER + 6
    collar = rounded_prism("18.7 mm graphite nose collar", ((POD_TAPER + collar_end)/2, 0, 0),
                            (COLLAR, COLLAR, 6), 1.65, nose, m["rim"], axis="X", edge=.18)
    bore = radial_solid("Collar bore die", [(POD_TAPER-1, 6.46), (collar_end+1, 6.46)], nose, None, axis="X")
    cut(collar, bore)
    bevel(collar, .11, 3)
    for side in (-1, 1):
        plate_z = side*(CUBE/2 + FORK/2)
        box(f"{'Upper' if side>0 else 'Lower'} 1.6 mm fork plate",
            ((collar_end + POD_LENGTH)/2 - .075, 0, plate_z),
            (POD_LENGTH - collar_end + .15, COLLAR, FORK), nose, m["case"], .18)
        box(f"Fork retaining lip {side:+d}", (POD_LENGTH - .40, 0, side*(CUBE/2 - .20)),
            (.8, COLLAR - .34, .61), nose, m["case"], .12)
    box("12.7 mm optical glass cube", (CUBE_X, 0, 0), (CUBE, CUBE, CUBE), glass, m["optical"], .19)
    half = CUBE/2 - .22
    mesh("Vertical 45° half-mirror", ((CUBE_X-half, half, -half), (CUBE_X+half, -half, -half),
                                     (CUBE_X+half, -half, half), (CUBE_X-half, half, half)),
         ((0, 1, 2, 3),), glass, m["coating"])
    mixed_surface(m["coating"], .115)
    geometry = m["hud"].node_tree.nodes.new("ShaderNodeNewGeometry")
    mixed_surface(m["hud"], geometry.outputs["Backfacing"], coated_first=True)
    # The rendered virtual image represents the relay's collimated output.
    # The glass and partial reflector still transmit and reflect the scene.
    projection = collection("Amber caution · optional when idle", source)
    warning = pixel_image("Virtual image · AWAS and right arrow", projection, m["hud"],
                          (CUBE_X + .35, 1.15, -.1), (1, 0, 0), (0, 0, 1), 8.75, 1.94)
    warning.visible_glossy = False
    return cap, oled, barrel, lens_group, nose, glass, projection


def speaker(group, m):
    diameter, thickness = SPEAKER
    r = diameter/2
    radial_solid("28 mm helmet speaker · molded back",
                 [(0, r-1.0), (.32, r-.36), (.95, r), (4.5, r), (5.1, r-.4)],
                 group, m["case"])
    radial_solid("Speaker face · inset black acoustic cloth",
                 [(4.93, r-1.24), (5.21, r-1.35)], group, m["rubber"])
    radial_solid("Speaker face · beveled round bezel",
                 [(4.48, r-.02), (5.04, r-.13), (thickness, r-.67),
                  (thickness, r-1.17), (5.09, r-1.45), (4.73, r-1.39)], group, m["rim"], cap=False)
    grille_r = r - 1.38
    for axis in (0, 1):
        for index in range(-20, 21):
            v = index * .59
            extent = (grille_r*grille_r - v*v)**.5
            coordinates = ((-extent, v), (extent, v)) if axis == 0 else ((v, -extent), (v, extent))
            tube(f"Fine acoustic grille wire {'XY'[axis]} {index:+d}",
                 [(*xy, 5.28 + .055*axis) for xy in coordinates], .052, group, m["speaker_mesh"])
    box("Speaker · molded lead strain relief", (-r+.8, 0, 2.0), (2.4, 3.6, 2.40),
        group, m["rubber"], .4)


def instance(group, asset, transform, name):
    obj = bpy.data.objects.new(name, None)
    obj.instance_type, obj.instance_collection = "COLLECTION", asset
    obj.empty_display_size = 3
    group.objects.link(obj)
    obj.matrix_world = transform
    return obj


def shifted_layer(parent, name, objects, delta):
    layer = collection(name, parent)
    for obj in objects:
        copy = obj.copy()
        copy.name = f"Exploded · {obj.name}"
        copy.location += Vector(delta)
        layer.objects.link(copy)
    return layer


def speaker_pair(group, m, start, path, end, cross_axis=(0, 1, 0)):
    offset = Vector(cross_axis) * .33
    for side in (-1, 1):
        points = [Vector(start) + side*offset, *[Vector(p) + side*offset for p in path], Vector(end) + side*offset]
        tube(f"Speaker lead · conductor {'A' if side<0 else 'B'}", points, .31, group, m["cable"])


def mount_transform():
    normal = Vector(HELMET_MOUNT_NORMAL).normalized()
    long_axis = Vector((normal.y, -normal.x, 0)).normalized()
    down = normal.cross(long_axis)
    basis = Matrix((long_axis, down, normal)).transposed().to_4x4()
    return Matrix.Translation(HELMET_MOUNT) @ basis @ Matrix.Translation((-CASE[0] / 2, -CASE[1] / 2, PAD[2]))


# The chin, crown and rear use one continuous profile with an open eye port.
# Each tuple gives z, half-width, front reach and rear reach in millimetres.
SHELL_PROFILE = (
    (0, 81, 113, 84), (20, 104, 140, 103), (55, 119, 160, 132),
    (90, 127, 169, HELMET_DEPTH - 169), (112, HELMET_WIDTH / 2, HELMET_DEPTH / 2, 166),
    (135, 128, 169, 158), (159, 123, 151, 151), (184, 113, 142, 138),
    (205, 99, 124, 122), (225, 79, 101, 101), (239, 54, 70, 71),
    (247, 30, 41, 43), (HELMET_HEIGHT, .15, .22, .22),
)


def cos_sin(angle):
    result = Matrix.Rotation(angle, 2) @ Vector((1, 0))
    return result.x, result.y


def section(z):
    for index, ((z0, *a), (z1, *b)) in enumerate(zip(SHELL_PROFILE, SHELL_PROFILE[1:])):
        if z <= z1:
            low, high = SHELL_PROFILE[max(0, index - 1)], SHELL_PROFILE[min(index + 2, len(SHELL_PROFILE) - 1)]
            t = (z - z0) / (z1 - z0)
            out = []
            for j, (v0, v1) in enumerate(zip(a, b), 1):
                d0 = (v1 - low[j]) / (z1 - low[0]) * (z1 - z0)
                d1 = (high[j] - v0) / (high[0] - z0) * (z1 - z0)
                out.append((2*t**3 - 3*t*t + 1)*v0 + (t**3 - 2*t*t + t)*d0
                           + (-2*t**3 + 3*t*t)*v1 + (t**3 - t*t)*d1)
            return out
    return SHELL_PROFILE[-1][1:]


def eye_edges(angle, front):
    blend = min(1.0, abs(angle) / 1.54) ** 4
    return 134 + 13 * blend - 2 * front, 191 - 20 * blend + 5 * front


def envelope(angle, z, inset=0):
    front, side = cos_sin(angle)
    rx, fore, aft = section(z)
    reach = fore if front >= 0 else aft
    # Chest and crown use an elliptical section; the chin is slightly squarer.
    chin = max(0, 1 - abs(z - 104) / 61)
    exponent = 1 - .22 * chin * max(0, front)
    x = max(.12, rx - inset) * (1 if side >= 0 else -1) * abs(side)**exponent
    y = -max(.15, reach - inset) * (1 if front >= 0 else -1) * abs(front)**exponent
    return x, y, z


def helmet_surface(name, group, mat, inset, thickness, lower_raise=0):
    divisions = 192
    band_counts = (31, 12, 46)
    opening_columns = 46
    verts, faces = [], []
    for col in range(divisions):
        angle = (col - divisions / 2) * 6.283185307179586 / divisions
        front, _ = cos_sin(angle)
        bottom = 5 + 17 * max(0, front)**2 + 29 * max(0, -front)**2 + lower_raise
        lo, hi = eye_edges(angle, front)
        cuts = (bottom, lo, hi, HELMET_HEIGHT - inset * .72)
        for segment, count in enumerate(band_counts):
            for row in range(count):
                t = row / count
                verts.append(envelope(angle, cuts[segment] * (1 - t) + cuts[segment + 1] * t, inset))
        verts.append(envelope(angle, cuts[-1], inset))
    height_count = sum(band_counts) + 1
    for col in range(divisions):
        a, b = col * height_count, ((col + 1) % divisions) * height_count
        opening = abs(col + .5 - divisions / 2) < opening_columns
        for row in range(height_count - 1):
            if opening and band_counts[0] <= row < sum(band_counts[:2]):
                continue
            faces.append((a + row, b + row, b + row + 1, a + row + 1))
    faces.append(tuple(i * height_count + height_count - 1 for i in range(divisions)))
    obj = mesh(name, verts, faces, group, mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    wall = obj.modifiers.new("Shell or liner thickness", "SOLIDIFY")
    wall.thickness = thickness
    wall.use_even_offset = True
    bevel(obj, .78, 3, 1.0)
    return obj


def visor(group, m):
    verts = []
    pivot = Vector((0, -1, 171))
    raised = Matrix.Rotation(-.65, 3, "X")
    for column in range(121):
        angle = (column / 120 - .5) * 3.08
        front, _ = cos_sin(angle)
        lo, hi = eye_edges(angle, front)
        for row in range(17):
            t = row / 16
            z = (lo - 3.2) + (hi - lo + 6.4) * t
            _, side = cos_sin(angle)
            point = Vector(((132 - 10*t) * side, -(173 - 26*t) * front - 5, z))
            verts.append(tuple(pivot + raised @ (point - pivot)))
    faces = [(i*17+j, (i+1)*17+j, (i+1)*17+j+1, i*17+j+1)
             for i in range(120) for j in range(16)]
    glass = mesh("Raised clear polycarbonate visor", verts, faces, group, m["visor"])
    for face in glass.data.polygons:
        face.use_smooth = True
    mod = glass.modifiers.new("2 mm polycarbonate", "SOLIDIFY")
    mod.thickness = 2.0
    bevel(glass, .52, 4)
    for side in (-1, 1):
        x = side * 125.0
        rounded_prism(f"Visor pivot {'right' if side > 0 else 'left'}", (x, -12, 165),
                      (25, 25, 5.2), 12.49, group, m["rubber"], axis="X", edge=.6)
        rounded_prism(f"Visor pivot cap {'right' if side > 0 else 'left'}", (x + 2.2 * side, -12, 165),
                      (17, 17, 3.2), 8.49, group, m["shell"], axis="X", edge=.63)


def liner_seat(group, liner, mat, transform, scene):
    outline = rounded_profile(*LINER_SEAT, LINER_SEAT_CORNER)
    contact = [
        transform @ Vector((CASE[0]/2 + x, CASE[1]/2 + y, -PAD[2]))
        for x, y in outline
    ]
    direction = -Vector(HELMET_MOUNT_NORMAL).normalized()
    with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
        graph = bpy.context.evaluated_depsgraph_get()
        surface = liner.evaluated_get(graph)
        attached = []
        for point in contact:
            hit, where, _, _ = surface.ray_cast(point - direction * .4, direction, distance=35)
            if not hit:
                raise RuntimeError("Chin-bar liner does not meet the HUD mounting seat")
            attached.append(where + direction * .45)
    count = len(contact)
    faces = [tuple(range(count)), tuple(reversed(range(count, count*2)))]
    faces.extend((i, count+i, count+(i+1)%count, (i+1)%count) for i in range(count))
    return mesh("Chin liner · flat hook-and-loop seating land", contact + attached, faces, group, mat, recalc=True)



def ellipsoid(name, group, mat, position, radii, tilt):
    sides, belts = 64, 30
    orient = Matrix.Rotation(tilt, 3, "Z")
    verts = []
    for row in range(1, belts):
        v, h = cos_sin(3.141592653589793*row/belts)
        for col in range(sides):
            u, w = cos_sin(6.283185307179586*col/sides)
            verts.append(orient @ Vector((radii[0]*h*u, radii[1]*h*w, radii[2]*v)))
    top, bottom = len(verts), len(verts)+1
    verts += [(0, 0, radii[2]), (0, 0, -radii[2])]
    faces = []
    for i in range(sides):
        j = (i+1) % sides
        faces.extend(((top, i, j), (bottom, (belts-2)*sides+j, (belts-2)*sides+i)))
        for row in range(belts-2):
            a, b = row*sides, (row+1)*sides
            faces.append((a+i, b+i, b+j, a+j))
    obj = mesh(name, verts, faces, group, mat, recalc=True)
    obj.location = position
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def cheek_pads(group, m, scene):
    for side in (-1, 1):
        side_name = "Rider's right" if side < 0 else "Rider's left"
        cushion = ellipsoid(f"{side_name} · sculpted cheek pad", group, m["fabric"],
                            (side*101, -25, 116), (19, 58, 37), side*.16)
        pocket = radial_solid(f"{side_name} ear-pocket die",
                              [(-15, 14.45), (15, 14.45)], group, None, axis="X")
        pocket.location = (side*91, -7, 132)
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            cut(cushion, pocket)
        bevel(cushion, .72, 4, .72)
    return Matrix.Translation((-103, -7, 132)) @ Matrix.Rotation(1.5707963267948966, 4, "Y")


def opening_trim(group, mat):
    points_top, points_bottom = [], []
    for index in range(25):
        angle = (index/24 - .5) * 2.95
        front, _ = cos_sin(angle)
        lo, hi = eye_edges(angle, front)
        points_top.append(envelope(angle, hi + .7, .45))
        points_bottom.append(envelope(angle, lo - .7, .38))
    tube("Upper eye-port · black rubber visor seal", points_top, 1.10, group, mat)
    tube("Chin bar · black rubber visor seal", points_bottom, 1.18, group, mat)


def chin_vent(group, m):
    # A narrow inlet follows the curve of the chin shell.
    profile = rounded_profile(44, 9.3, 3.6)
    ring = [envelope(x*.0065, 77+z, -.38) for x, z in profile]
    center = envelope(0, 77, -.40)
    n = len(ring)
    panel = mesh("Chin shell · curved air-inlet surround", ring+[center],
                 [(i, (i+1)%n, n) for i in range(n)], group, m["rubber"], recalc=True)
    solid = panel.modifiers.new("Rounded vent insert lip", "SOLIDIFY")
    solid.thickness = .62
    bevel(panel, .20, 3)
    for index, z in enumerate((75.0, 77.25, 79.5), 1):
        points = [envelope((u-5)*.0244, z, -1.08) for u in range(11)]
        tube(f"Chin air-inlet louver {index}", points, .47, group, m["case"])


def helmet(group, m, installed, housing, internals_group, pod, speaker_asset):
    helmet_surface("Full-face helmet · graphite-free chalk shell", group, m["shell"], 0, 3.8)
    liner = helmet_surface("Full-face helmet · charcoal padded liner", group, m["liner"], 4.0, 4.0, 3.0)
    chin = mount_transform()
    liner_seat(group, liner, m["liner"], chin, installed)
    visor(group, m)
    opening_trim(group, m["rubber"])
    chin_vent(group, m)
    speaker_pose = cheek_pads(group, m, installed)

    pod_pose = (Matrix.Translation(HELMET_POD_ORIGIN) @ Matrix.Rotation(3.141592653589793, 4, "Z")
                @ Matrix.Rotation(HELMET_POD_TILT, 4, "Y"))
    instance(group, pod, pod_pose, "Brow mount · optical pod and breakaway foot")
    instance(group, housing, chin, "Chin-bar mount · main warning unit")
    instance(group, internals_group, chin, "Chin-bar mount · controller electronics")
    instance(group, speaker_asset, speaker_pose, "Ear-pocket mount · rider's right speaker")
    wire = collection("Helmet · cheek-routed wiring", group)
    a, b = pod_pose @ Vector(POD_CABLE_EXIT), chin @ Vector(MAIN_CABLE_EXIT)
    tube("Four-wire pod cable · under brow and down cheek",
         (a, (9, -119, 183.5), (-11, -107, 199), (-54, -99, 190),
          (-82, -102, 169), (-85, -111, 145), (-72, -128, 133), b),
         POD_CABLE_DIAMETER/2, wire, m["cable"])
    tail = chin @ Vector(SPEAKER_CABLE_EXIT)
    speaker_end = speaker_pose @ Vector((-SPEAKER[0]/2, 0, 2.0))
    speaker_pair(wire, m, tail, ((-20, -131, 93), (-70, -115, 94), (-99, -68, 101),
                                 (-109, -34, 120), (-106, -12, 142)), speaker_end, (0, .65, .75))


def hero_assembly(group, m, housing, internal, pod, speaker_asset):
    pod_pose = Matrix.Translation((-47.5, -23, POD_REAR_YZ[1]/2 + .02))
    chin_pose = Matrix.Translation((-26.5, 10, PAD[2] + .02)) @ Matrix.Rotation(.18, 4, "Z")
    speaker_pose = Matrix.Translation((42, -14.0, 0))
    instance(group, pod, pod_pose, "Assembled optical pod and glass cube")
    instance(group, housing, chin_pose, "Assembled controller enclosure")
    instance(group, internal, chin_pose, "Controller electronics inside the casing")
    instance(group, speaker_asset, speaker_pose, "Assembled helmet speaker")
    a, b = pod_pose @ Vector(POD_CABLE_EXIT), chin_pose @ Vector(MAIN_CABLE_EXIT)
    tube("Four-wire tether · optics pod to main unit",
         (a, (-54, -23, 9.8), (-58, -14, 4.9), (-53, -3, 3.5),
          (-40, 2.8, 3.5), (-18, -3.8, 3.5), (-3, 3, 6.2), b),
         POD_CABLE_DIAMETER/2, group, m["cable"])
    c = chin_pose @ Vector(SPEAKER_CABLE_EXIT)
    d = speaker_pose @ Vector((-SPEAKER[0]/2, 0, 2.0))
    speaker_pair(group, m, c, ((49, 33, 5.3), (59, 21, 2.6), (58, 7, 1.5),
                              (43, 3, 1.3), (30, -3, 1.8), (24.5, -12.8, 2.05)), d)


def exploded_assembly(group, m, controller, pcb, battery, optics_groups, speaker_asset):
    base, lid, guide = controller
    case_z = (0, FLOOR, PCB_Z, SPLIT, CASE[2] - .75)
    labels = ("Tub and mounting pad", "Pouch battery", "58 mm PCB and cable socket", "Graphite lid", "Amber guide")
    for name, row, low, high in zip(labels, (base, battery.objects, pcb.objects, lid, guide), case_z, EXPLODED_LIFTS):
        shifted_layer(group, name, row, (-36, 0, high-low))
    housing = collection("Exploded optics · rear cap to beamsplitter", group)
    for asset, delta_x in zip(optics_groups, (-64, -55, -39, -29, -13, 13)):
        shifted_layer(housing, f"Optics · {asset.name}", asset.objects, (delta_x, 2, 79))
    instance(group, speaker_asset, Matrix.Translation((49, -4, -PAD[2])), "Standalone 28 mm speaker assembly")


def floor(group, mat, z, size):
    s = size / 2
    return mesh("Seamless studio floor", ((-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)),
                ((0, 1, 2, 3),), group, mat)


def junction(group, m):
    box("Junction terrain", (0, -17100, -161), (45000, 44000, 20), group, m["ground"])
    box("Forward carriageway", (0, -17000, -150), (3800, 36000, 4), group, m["road"])
    box("Cross street", (0, -3750, -149), (16000, 2000, 4), group, m["road"])
    for index, y in enumerate((-670, -1390, -2100, -4850, -5600, -6350, -7100, -7850), 1):
        box(f"Broken center line {index}", (290, y, -147.6), (17, 340, 1), group, m["paint"])
    for index, x in enumerate((-1790, 1790), 1):
        box(f"Approach edge line {index}", (x, -1250, -147.6), (14, 2800, 1), group, m["paint"])
        box(f"Far edge line {index}", (x, -7450, -147.6), (14, 5250, 1), group, m["paint"])
    for index, x in enumerate((-980, -730, -480, -230, 20, 270, 520, 770, 1020), 1):
        box(f"Crossing stripe {index}", (x, -2950, -146.5), (76, 170, 1), group, m["paint"])
    for index, (x, y, w, h) in enumerate(((-2540, -6500, 950, 1340), (2550, -5700, 900, 700),
                                           (-3990, -8000, 1300, 1220), (3820, -6800, 1450, 830)), 1):
        box(f"Roadside building silhouette {index}", (x, y, -151 + h/2),
            (w, 720, h), group, m["building"])


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, group, location, target, power, size, width_ratio=1.0):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape, lamp.size, lamp.size_y = "RECTANGLE", size, size * width_ratio
    lamp.energy = power
    obj = bpy.data.objects.new(name, lamp)
    group.objects.link(obj)
    obj.location = location
    aim(obj, target)


def camera(scene, group, name, pos, target, ortho=None, lens=45):
    data = bpy.data.cameras.new(name)
    data.clip_start, data.clip_end = .3, 40000
    data.lens = lens
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.location = pos
    aim(obj, target)
    scene.camera = obj
    return obj


def glow(scene):
    graph = bpy.data.node_groups.new(f"{scene.name} · amber optical bloom", "CompositorNodeTree")
    scene.compositing_node_group = graph
    graph.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    source = graph.nodes.new("CompositorNodeRLayers")
    source.scene = scene
    glare = graph.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Fog Glow"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 1.4
    glare.inputs["Size"].default_value = .265
    glare.inputs["Strength"].default_value = .39
    output = graph.nodes.new("NodeGroupOutput")
    source.location, glare.location, output.location = (-260, 0), (0, 0), (260, 0)
    graph.links.new(source.outputs["Image"], glare.inputs["Image"])
    graph.links.new(glare.outputs["Image"], output.inputs["Image"])


def cycles_device():
    addon = bpy.context.preferences.addons.get("cycles")
    if not addon:
        return None
    pref = addon.preferences
    for api in ("CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            pref.compute_device_type = api
            pref.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        compatible = [device for device in pref.devices if device.type == api]
        if compatible:
            for device in pref.devices:
                device.use = device in compatible
            return "GPU"
    return "CPU"


def setup_scene(scene, device, filename, sky_color, ambient):
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = .001
    scene.render.engine = "CYCLES" if device else "BLENDER_EEVEE"
    if device:
        scene.cycles.device, scene.cycles.samples = device, 128
        scene.cycles.use_denoising = True
        scene.cycles.adaptive_threshold = .016
        scene.cycles.max_bounces = 8
        scene.cycles.transmission_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = RENDER_PREFIX + filename
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new(f"{scene.name} · studio environment")
    world = scene.world.node_tree.nodes["Background"]
    world.inputs["Color"].default_value = srgb(sky_color)
    world.inputs["Strength"].default_value = ambient
    glow(scene)


def dusk_sky(scene):
    tree = scene.world.node_tree
    nodes, links = tree.nodes, tree.links
    direction = nodes.new("ShaderNodeTexCoord")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    gradient = nodes.new("ShaderNodeValToRGB")
    low, high = gradient.color_ramp.elements
    low.position, low.color = 0.0, srgb("ADABA3")
    high.position, high.color = .53, srgb("636566")
    links.new(direction.outputs["Normal"], separate.inputs["Vector"])
    links.new(separate.outputs["Z"], gradient.inputs[0])
    links.new(gradient.outputs["Color"], nodes["Background"].inputs["Color"])


def build():
    hero = clear_scene()
    hero.name = OUTPUTS[0][0]
    scenes = [hero] + [bpy.data.scenes.new(name) for name, _, _ in OUTPUTS[1:]]
    exploded, installed, rider = scenes[1:]
    product = collection("HUD_Unit", hero.collection)
    sources = collection("Editable component sources", hero.collection)
    housing = collection("Main unit · Revision B", sources)
    internal = collection("HUD_Internals", sources)
    pod = collection("Optics pod assembly", sources)
    speaker_asset = collection("28 mm speaker assembly", sources)
    helmet_group = collection("Helmet", installed.collection)
    rider.collection.children.link(helmet_group)
    stages = [collection("Stage" if scene == hero else f"Stage · {scene.name}", scene.collection)
              for scene in scenes]
    materials = palette()
    controller = casing(housing, materials)
    pcb, battery = internals(internal, materials)
    optic_groups = optics(pod, materials)
    speaker(speaker_asset, materials)

    hero_assembly(product, materials, housing, internal, pod, speaker_asset)
    layers = collection("Exploded controller and optics", exploded.collection)
    exploded_assembly(layers, materials, controller, pcb, battery, optic_groups, speaker_asset)
    helmet(helmet_group, materials, installed, housing, internal, pod, speaker_asset)
    hero.collection.children.unlink(sources)
    bpy.data.collections.remove(sources)

    device = cycles_device()
    for scene, (_, _, filename), sky, strength in zip(
        scenes, OUTPUTS, ("797979", "777777", "8B8B8B", "ADABA3"), (.61, .52, .55, .68)
    ):
        setup_scene(scene, device, filename, sky, strength)
        if device:
            scene.cycles.max_bounces = 12
            scene.cycles.transmission_bounces = 10
            scene.cycles.transparent_max_bounces = 10

    for group, mat, z, size in ((stages[0], materials["stage"], -.025, 3000),
                                (stages[1], materials["stage"], -PAD[2] - .02, 3000),
                                (stages[2], materials["stage"], 4.85, 7000)):
        floor(group, mat, z, size)
    junction(stages[3], materials)
    dusk_sky(rider)

    cameras = (
        ((27,-158,89), (-1, 3, 8.4), 146, 50),
        ((102,-257,148), (0, 2, 48), 200, 50),
        ((422,-281,337), (-1, -10, 132), 572, 53),
        (HELMET_EYE, (HELMET_EYE[0], -1600, 94), None, 12.8),
    )
    for scene, group, (_, name, _), (position, target, scale, lens) in zip(scenes, stages, OUTPUTS, cameras):
        camera(scene, group, name, position, target, scale, lens)

    lighting = (
        (((-61, -85, 110), (-8, -7, 11), 76000, 126, .71),
         ((66, 69, 77), (0, -13, 13), 64000, 104, .36)),
        (((-76, -142, 176), (0, 2, 49), 143000, 165, .75),
         ((116, 58, 143), (0, 5, 57), 108000, 128, .34)),
        (((226, -370, 320), (0, -70, 144), 1010000, 398, .76),
         ((-282, 169, 365), (0, -10, 142), 950000, 285, .55)),
        (((-740, -1800, 1100), (0, -2000, -50), 12500000, 1850, .77),
         ((28, -74, 153), (-53, -133, 125), 7800, 108, .72)),
    )
    for group, (key, rim) in zip(stages, lighting):
        area("Large soft key", group, *key)
        area("Strip softbox rim", group, *rim)

    for screen in bpy.data.screens:
        for view in (area for area in screen.areas if area.type == "VIEW_3D"):
            view.spaces.active.region_3d.view_perspective = "CAMERA"
    for scene in reversed(scenes):
        scene.unit_settings.length_unit = "MILLIMETERS"
    return scenes


def main():
    scenes = build()
    blend_path = bpy.path.native_pathsep(OUT_DIR.rstrip("/\\") + "/helmet-hud.blend")
    preferences = bpy.context.preferences.filepaths
    saved_versions = preferences.save_version
    try:
        preferences.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=blend_path, relative_remap=False)
    finally:
        preferences.save_version = saved_versions
    for scene in scenes:
        bpy.ops.render.render(write_still=True, scene=scene.name)
    print("Saved:", blend_path)
    for scene in scenes:
        print("Rendered:", bpy.path._os.path.normpath(bpy.path.abspath(scene.render.filepath)))


if __name__ == "__main__":
    main()


