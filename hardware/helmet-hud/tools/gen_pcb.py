"""Generate the helmet HUD PCB. Run with KiCad's bundled python:

    <kicad>/bin/python.exe gen_pcb.py

Reads the netlist exported from the schematic, places footprints from
placement.py, routes with router.py, pours ground and saves the board.
"""
import json, math, os, re, subprocess, sys, time
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router import Router
from placement import BOARD_W, BOARD_H, CORNER_R, PLACE, POWER_NETS, NET_ORDER_FIRST
from gen_sch import uid

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.normpath(os.path.join(HERE, '..', 'kicad'))
FPDIR = os.path.expanduser('~/scoop/apps/kicad/current/share/kicad/footprints')
OX, OY = 100.0, 100.0          # board origin on the sheet
TRACK, POWER_TRACK, CLEAR = 0.15, 0.3, 0.15
VIA_D, VIA_DRILL = 0.6, 0.3
LAYER_COST = (1.15, 1.0)     # prefer the bottom layer for travel
MAX_PASSES = 40


RAWNAME = {}


def read_netlist():
    net_path = os.path.join(KDIR, 'helmet-hud.net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', net_path,
                    os.path.join(KDIR, 'helmet-hud.kicad_sch')], check=True, capture_output=True, shell=True)
    t = open(net_path, encoding='utf8').read()
    comps = {}
    for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)\s*\(footprint "([^"]*)"\)', t):
        comps[m.group(1)] = (m.group(2), m.group(3))
    nets = {}
    for m in re.finditer(r'\(net\s*\(code "?\d+"?\)\s*\(name "([^"]*)"\)', t):
        name = m.group(1).lstrip('/')
        RAWNAME[name] = m.group(1)
        end = t.find('(net ', m.end())
        chunk = t[m.end(): end if end > 0 else len(t)]
        nodes = re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', chunk)
        nets[name] = nodes
    return comps, nets


def pad_box(pad):
    bb = pad.GetBoundingBox()
    return (ToMM(bb.GetLeft()) - OX, ToMM(bb.GetTop()) - OY, ToMM(bb.GetRight()) - OX, ToMM(bb.GetBottom()) - OY)


def build(route=True):
    comps, nets = read_netlist()
    rawname = RAWNAME
    short = {v: k for k, v in RAWNAME.items()}
    from parts import PARTS
    pinfo = {p['ref']: p for p in PARTS}
    board = pcbnew.BOARD()
    bds = board.GetDesignSettings()
    bds.SetCopperLayerCount(2)
    netinfo = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, rawname[name])
        board.Add(ni); netinfo[name] = ni
    pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}

    # ---- footprints ----
    fps = {}
    for ref, (value, fpname) in sorted(comps.items()):
        if ref not in PLACE:
            if '--autoplace' not in sys.argv:
                raise SystemExit(f'no placement for {ref}')
            k = len(fps); PLACE[ref] = (3 + 5.5 * (k % 6), 3 + 4.5 * (k // 6), 0)
        lib, name = fpname.split(':')
        fp = pcbnew.FootprintLoad(os.path.join(KDIR if lib == 'hud' else FPDIR, lib + '.pretty'), name)
        if fp is None:
            raise SystemExit(f'footprint not found: {fpname}')
        x, y, rot = PLACE[ref][:3]
        fp.SetReference(ref); fp.SetValue(value)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        board.Add(fp)
        if len(PLACE[ref]) > 3 and PLACE[ref][3] == 'B':
            fp.Flip(fp.GetPosition(), False)
        fp.SetPosition(VECTOR2I(FromMM(OX + x), FromMM(OY + y)))
        fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH('/' + uid(ref)))
        if pinfo[ref].get('ds'):
            fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(pinfo[ref]['ds'])
        for key in ('MPN', 'LCSC'):
            f = pcbnew.PCB_FIELD(fp, pcbnew.FIELD_T_USER, key)
            f.SetText(pinfo[ref].get(key.lower(), '')); f.SetVisible(False)
            f.SetLayer(pcbnew.F_Fab); fp.Add(f)
        for pad in fp.Pads():
            n = pin_net.get((ref, pad.GetNumber()))
            if n: pad.SetNet(netinfo[n])
        # dense board: reference designators live on the fab layer, not on silk
        fp.Reference().SetLayer(pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab)
        for item in list(fp.GraphicalItems()):
            if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                bb = item.GetBoundingBox()
                x0, y0, x1, y1 = (ToMM(bb.GetLeft()) - OX, ToMM(bb.GetTop()) - OY, ToMM(bb.GetRight()) - OX, ToMM(bb.GetBottom()) - OY)
                if x0 < 0.25 or y0 < 0.25 or x1 > BOARD_W - 0.25 or y1 > BOARD_H - 0.25:
                    fp.Remove(item)
        fps[ref] = fp

    # ---- outline ----
    def edge(shape):
        shape.SetLayer(pcbnew.Edge_Cuts); shape.SetWidth(FromMM(0.1)); board.Add(shape)

    def P(x, y): return VECTOR2I(FromMM(OX + x), FromMM(OY + y))
    r = CORNER_R; W, H = BOARD_W, BOARD_H
    for a, b in [((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))]:
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b)); edge(s)
    for cx, cy, sx, sy in [(r, r, 0, r), (W - r, r, W - r, 0), (W - r, H - r, W, H - r), (r, H - r, r, H)]:
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(P(cx, cy)); s.SetStart(P(sx, sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True); edge(s)

    # ---- router setup ----
    netid = {n: i + 1 for i, n in enumerate(sorted(nets))}

    def fresh_router():
        rt = Router(BOARD_W, BOARD_H, pitch=0.1, clearance=CLEAR, classes=(TRACK, POWER_TRACK),
                    via_d=VIA_D, via_drill=VIA_DRILL, edge=0.32)
        padinfo = {}    # net -> [(ref, pad, layers, box)]
        for ref, fp in fps.items():
            for pad in fp.Pads():
                box = pad_box(pad)
                attr = pad.GetAttribute()
                through = attr in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
                lay = (0, 1) if through else ((0,) if pad.IsOnLayer(pcbnew.F_Cu) else (1,))
                nname = short.get(pad.GetNetname(), '')
                if attr == pcbnew.PAD_ATTRIB_NPTH:
                    g = 0.12
                    rt.add_pad((0, 1), box[0] - g, box[1] - g, box[2] + g, box[3] + g, -1)
                    continue
                if not (pad.IsOnLayer(pcbnew.F_Cu) or pad.IsOnLayer(pcbnew.B_Cu)):
                    continue
                rt.add_pad(lay, *box, netid.get(nname, -1))
                if nname:
                    w, h = box[2] - box[0], box[3] - box[1]
                    if pad.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL):
                        s = min(w, h) * 0.5 * (1 - 0.707) + 0.05      # inscribed square
                    else:
                        s = min(0.1, 0.25 * min(w, h))
                    padinfo.setdefault(nname, []).append((ref, pad.GetNumber(), lay, box, s))
            for z in fp.Zones():        # keep-out rule areas (antenna)
                if z.GetIsRuleArea():
                    o = z.Outline()
                    xs = [ToMM(o.CVertex(i).x) - OX for i in range(o.TotalVertices())]
                    ys = [ToMM(o.CVertex(i).y) - OY for i in range(o.TotalVertices())]
                    rt.block((0, 1), min(xs), min(ys), max(xs), max(ys))
        return rt, padinfo

    def mst_edges(padinfo):
        edges = []
        cx = lambda pd: ((pd[3][0] + pd[3][2]) / 2, (pd[3][1] + pd[3][3]) / 2)
        for n, pads in padinfo.items():
            if len(pads) < 2: continue
            intree = [0]; rest = list(range(1, len(pads)))
            while rest:
                d, a, b = min((math.dist(cx(pads[a]), cx(pads[b])), a, b) for a in intree for b in rest)
                edges.append((d, n, a, b)); intree.append(b); rest.remove(b)
        return edges

    # ---- route: shortest connections first, with rip-up and reroute ----
    rt, padinfo = fresh_router()
    rt.snapshot()
    failed = []
    if route:
        idnet0 = {v: k for k, v in netid.items()}
        paths = {}          # edge -> (path, ci)
        rips = {}           # connection -> times ripped
        eids = {}; byid = {}

        def eid(e):
            if e not in eids:
                eids[e] = len(eids) + 1; byid[eids[e]] = e
            return eids[e]
        t0 = time.time()

        def pad_cells(n, k, ci):
            pd = padinfo[n][k]
            return rt.cells_in(pd[2], *pd[3], netid[n], ci, shrink=pd[4])

        def comp_cells(n, k, ci):
            # cells of everything already connected to pad k of net n
            seen = {k}; stack = [k]; cells = set()
            while stack:
                u = stack.pop(); cells |= pad_cells(n, u, ci)
                for e, (path, _) in paths.items():
                    if e[1] != n: continue
                    if e[2] == u or e[3] == u:
                        cells |= set(path)
                        o = e[3] if e[2] == u else e[2]
                        if o not in seen: seen.add(o); stack.append(o)
            return cells, seen

        def attempt(e, soft=False):
            d, n, a, b = e
            for ci in ((1, 0) if n in POWER_NETS else (0,)):
                src = pad_cells(n, a, ci)
                tgt = pad_cells(n, b, ci)
                if len(src) > len(tgt): src, tgt = tgt, src
                if not src or not tgt: continue
                if src & tgt: return [], ci
                path = rt.route(netid[n], src, tgt, ci, layer_cost=LAYER_COST, soft=soft)
                if path: return path, ci
            return None, None

        def rebuild():
            nonlocal rt
            rt, _ = fresh_router(); rt.snapshot()
            for e, (path, ci) in paths.items():
                if path: rt.commit(netid[e[1]], path, ci, eid(e))

        queue = sorted(mst_edges(padinfo), key=lambda e: (0 if e[1] in ('USB_DP', 'USB_DM') else 1, e))   # long USB pair first
        rip_budget = 900
        for outer in range(8):
            while queue:
                e = queue.pop(0)
                path, ci = attempt(e)
                if path is not None:
                    paths[e] = (path, ci)
                    if path: rt.commit(netid[e[1]], path, ci, eid(e))
                    continue
                # blocked: rip up whoever is in the way, up to three rounds
                done = False; redo_all = []
                for rnd in range(3):
                    spath, sci = attempt(e, soft=True)
                    if not spath or rip_budget <= 0:
                        print('    no soft path for %s (round %d)' % (e[1], rnd), flush=True); break
                    allv = {byid[v] for v in rt.victims(netid[e[1]], spath, radius=9)}
                    vict = {v for v in allv if rips.get(v, 0) < 12 and v in paths}
                    if not vict:
                        nb = sum(1 for l, i, j in spath if rt.own[0][l][i, j] not in (0, netid[e[1]]))
                        print('    no rippable victims for %s (round %d): %d blocked cells, candidates %s' % (
                            e[1], rnd, nb, sorted((v[1], rips.get(v, 0)) for v in allv)), flush=True); break
                    rip_budget -= 1
                    redo = list(vict)
                    for x in redo: del paths[x]
                    redo_all += redo
                    for v in vict: rips[v] = rips.get(v, 0) + 1
                    rebuild()
                    print('  rip %s for %s-%s' % (sorted({v[1] for v in vict}), e[1], padinfo[e[1]][e[3]][0]), flush=True)
                    path, ci = attempt(e)
                    if path is not None:
                        paths[e] = (path, ci)
                        if path: rt.commit(netid[e[1]], path, ci, eid(e))
                        done = True; break
                if not done:
                    print('  gave up on %s-%s' % (e[1], padinfo[e[1]][e[3]][0]), flush=True)
                    failed.append(e)
                queue = sorted(redo_all) + queue
            if not failed or outer == 7: break
            print('retry round %d: %d open connections %s' % (outer + 1, len(failed), [(e[1], padinfo[e[1]][e[2]][0], padinfo[e[1]][e[3]][0]) for e in failed]), flush=True)
            queue = sorted(failed); failed = []; rips.clear(); rip_budget = 300
        # one more try for the failures on the final board
        still = []
        for e in failed:
            path, ci = attempt(e)
            if path is not None:
                paths[e] = (path, ci)
                if path: rt.commit(netid[e[1]], path, ci, eid(e))
            else:
                still.append(e)
        failed = [(e[1], padinfo[e[1]][e[2]][0] + '.' + padinfo[e[1]][e[2]][1],
                   padinfo[e[1]][e[3]][0] + '.' + padinfo[e[1]][e[3]][1]) for e in still]
        print('routed in %.0fs: %d tracks, %d vias, %d failed' % (time.time() - t0, len(rt.tracks), len(rt.vias), len(failed)))
        for f in failed: print('  FAILED', f)

    idnet = {v: k for k, v in netid.items()}
    for nid, l, x1, y1, x2, y2, w in rt.tracks:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(FromMM(w))
        t.SetLayer(pcbnew.F_Cu if l == 0 else pcbnew.B_Cu); t.SetNet(netinfo[idnet[nid]]); board.Add(t)
    for nid, x, y in rt.vias:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(x, y)); v.SetDrill(FromMM(VIA_DRILL))
        try: v.SetWidth(pcbnew.F_Cu, FromMM(VIA_D))
        except TypeError: v.SetWidth(FromMM(VIA_D))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(netinfo[idnet[nid]]); board.Add(v)

    # ---- ground pours ----
    if 'GND' in netinfo:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(board)
            z.SetLayer(layer); z.SetNet(netinfo['GND'])
            z.SetLocalClearance(FromMM(0.2)); z.SetMinThickness(FromMM(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(FromMM(0.2)); z.SetThermalReliefSpokeWidth(FromMM(0.25))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            o = z.Outline(); o.NewOutline()
            for x, y in [(0, 0), (W, 0), (W, H), (0, H)]:
                o.Append(FromMM(OX + x), FromMM(OY + y))
            board.Add(z)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())

    # ---- text ----
    def silk(txt, x, y, size=0.8, layer=pcbnew.F_SilkS, rot=0):
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(size * 0.15))
        t.SetTextAngleDegrees(rot)
        if layer == pcbnew.B_SilkS: t.SetMirrored(True)
        board.Add(t)
    from placement import SILK
    for item in SILK:
        silk(*item[:3], **(item[3] if len(item) > 3 else {}))

    out = os.path.join(KDIR, 'helmet-hud.kicad_pcb')
    pcbnew.SaveBoard(out, board)
    print('saved', out)
    return failed


if __name__ == '__main__':
    failed = build(route='--noroute' not in sys.argv)
    sys.exit(1 if failed else 0)
