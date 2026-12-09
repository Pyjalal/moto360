"""Generate the helmet HUD schematic (KiCad 10) from the parts table in parts.py.

Each connected pin gets a short wire stub and a net label; unused pins get a
no-connect flag. Run:  python gen_sch.py
"""
import math, os, uuid
import kisym
from parts import PARTS, CUSTOM_SYMBOLS, TEXTS, FLAGS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'kicad')
PROJECT = 'helmet-hud'
NS = uuid.UUID('6f1f6f0e-0000-4000-8000-000000000026')


def uid(*key):
    return str(uuid.uuid5(NS, '/'.join(str(k) for k in key)))


ROOT = uid('root')
FONT = '(effects (font (size 1.27 1.27)))'


def q(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'


# ---------- custom symbol library ----------
def make_symbol(name, ref, footprint, datasheet, descr, left, right, bottom=(), hidden=()):
    """left/right/bottom: [(number, name, etype)], top to bottom / left to right.
    hidden: [(number, name, etype, stack_on_number)] hidden pins stacked on a visible pin."""
    P = 2.54
    rows = max(len(left), len(right), 1)
    h = (rows + 1) * P
    w = max(20.32, (len(bottom) + 2) * P)
    w = math.ceil(w / (2 * P)) * 2 * P
    x0, x1 = -w / 2, w / 2
    ytop = math.ceil(h / 2 / P) * P
    ybot = -ytop
    pos = {}
    pins = []

    def pin(num, nm, et, x, y, ang, hide=False):
        pos[num] = (x, y, ang)
        hid = ' (hide yes)' if hide else ''
        pins.append(f'(pin {et} line (at {x:g} {y:g} {ang}) (length 2.54){hid} '
                    f'(name {q(nm)} {FONT}) (number {q(num)} {FONT}))')

    for i, (num, nm, et) in enumerate(left):
        pin(num, nm, et, x0 - P, ytop - P * (i + 1), 0)
    for i, (num, nm, et) in enumerate(right):
        pin(num, nm, et, x1 + P, ytop - P * (i + 1), 180)
    for i, (num, nm, et) in enumerate(bottom):
        pin(num, nm, et, x0 + P * (i + 1), ybot - P, 90)
    for num, nm, et, on in hidden:
        x, y, ang = pos[on]
        pin(num, nm, et, x, y, ang, hide=True)

    def prop(k, v, y, hide=True):
        return (f'(property {q(k)} {q(v)} (at 0 {y:g} 0) '
                f'{"(hide yes) " if hide else ""}{FONT})')
    return f'''(symbol {q(name)}
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    {prop("Reference", ref, ytop + 2.54, False)}
    {prop("Value", name, ytop + 5.08, False)}
    {prop("Footprint", footprint, ybot - 5.08)}
    {prop("Datasheet", datasheet, ybot - 7.62)}
    {prop("Description", descr, ybot - 10.16)}
    (symbol {q(name + "_0_1")}
      (rectangle (start {x0:g} {ytop:g}) (end {x1:g} {ybot:g})
        (stroke (width 0.254) (type default)) (fill (type background))))
    (symbol {q(name + "_1_1")}
      {chr(10).join(pins)})
    (embedded_fonts no))'''


def write_custom_lib():
    body = '\n'.join(make_symbol(**s) for s in CUSTOM_SYMBOLS)
    with open(os.path.join(OUT, 'hud.kicad_sym'), 'w', encoding='utf8', newline='\n') as f:
        f.write('(kicad_symbol_lib (version 20251024) (generator "gen_sch") '
                '(generator_version "10.0")\n' + body + '\n)\n')
    with open(os.path.join(OUT, 'sym-lib-table'), 'w', encoding='utf8', newline='\n') as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "hud")(type "KiCad")'
                '(uri "${KIPRJMOD}/hud.kicad_sym")(options "")(descr "Helmet HUD parts"))\n)\n')


def symbol_block(lib, name):
    if lib == 'hud':
        return kisym.flat_symbol('hud', name, OUT)
    return kisym.flat_symbol(lib, name)


# ---------- schematic ----------
def label(net, x, y, dx, dy, key):
    ang, just = {(-1, 0): (180, 'right bottom'), (1, 0): (0, 'left bottom'),
                 (0, -1): (90, 'left bottom'), (0, 1): (270, 'right bottom')}[(dx, dy)]
    return (f'(label {q(net)} (at {x:g} {y:g} {ang}) (effects (font (size 1.27 1.27)) '
            f'(justify {just})) (uuid {q(uid("lbl", key))}))')


def wire(x1, y1, x2, y2, key):
    return (f'(wire (pts (xy {x1:g} {y1:g}) (xy {x2:g} {y2:g})) '
            f'(stroke (width 0) (type default)) (uuid {q(uid("w", key))}))')


def build():
    write_custom_lib()
    libsyms, items, seen = [], [], {}
    for p in PARTS:
        lib, name = p['sym'].split(':')
        if p['sym'] not in seen:
            seen[p['sym']] = symbol_block(lib, name)
            libsyms.append(seen[p['sym']])
        blk = seen[p['sym']]
        ref, x, y = p['ref'], p['x'], p['y']
        pins = kisym.pins(blk)
        nets = p.get('nets', {})
        unknown = set(nets) - {n for n, *_ in pins}
        assert not unknown, f'{ref}: no such pins {unknown}'
        props = [('Reference', ref, x + 2.54, y - 2.54 if len(pins) <= 2 else y - p.get('refdy', 20), False),
                 ('Value', p['value'], x + 2.54, y + 2.54 if len(pins) <= 2 else y - p.get('refdy', 20) + 2.54, False),
                 ('Footprint', p.get('fp', ''), x, y, True),
                 ('Datasheet', p.get('ds', ''), x, y, True),
                 ('Description', p.get('descr', ''), x, y, True),
                 ('MPN', p.get('mpn', ''), x, y, True),
                 ('LCSC', p.get('lcsc', ''), x, y, True)]
        ptxt = '\n'.join(
            f'(property {q(k)} {q(v)} (at {px:g} {py:g} 0) {"(hide yes) " if hide else ""}'
            f'(effects (font (size 1.27 1.27)) (justify left)))' for k, v, px, py, hide in props)
        pintxt = ' '.join(f'(pin {q(n)} (uuid {q(uid(ref, "pin", n))}))' for n in sorted({n for n, *_ in pins}))
        power = ref.startswith('#')
        nobom = power or p.get('fp', '').startswith(('TestPoint:', 'Connector_Wire:'))
        items.append(f'''(symbol (lib_id {q(p["sym"])}) (at {x:g} {y:g} 0) (unit 1)
  (exclude_from_sim no) (in_bom {"no" if nobom else "yes"}) (on_board {"no" if power else "yes"}) (dnp {"yes" if p.get("dnp") else "no"})
  (uuid {q(uid(ref))})
  {ptxt}
  {pintxt}
  (instances (project {q(PROJECT)} (path {q("/" + ROOT)} (reference {q(ref)}) (unit 1)))))''')
        done = set()
        for num, nm, px, py, ang, et, unit in pins:
            ex, ey = round(x + px, 4), round(y - py, 4)
            if (ex, ey) in done:
                continue
            net = nets.get(num)
            if net is None:
                # stacked pins share a position: connected if any of them is
                same = [n for n, _, qx, qy, *_ in pins if (qx, qy) == (px, py) and n in nets]
                if same:
                    net = nets[same[0]]
            done.add((ex, ey))
            if net is None:
                if et != 'no_connect':
                    items.append(f'(no_connect (at {ex:g} {ey:g}) (uuid {q(uid(ref, "nc", num))}))')
                continue
            dx = -round(math.cos(math.radians(ang)))
            dy = round(math.sin(math.radians(ang)))
            L = p.get('stub', 2.54)
            items.append(wire(ex, ey, ex + dx * L, ey + dy * L, (ref, num)))
            items.append(label(net, ex + dx * L, ey + dy * L, dx, dy, (ref, num)))
    for i, (txt, x, y, size) in enumerate(TEXTS):
        items.append(f'(text {q(txt)} (exclude_from_sim no) (at {x:g} {y:g} 0) '
                     f'(effects (font (size {size:g} {size:g})) (justify left bottom)) (uuid {q(uid("t", i))}))')
    sch = f'''(kicad_sch (version 20250610) (generator "eeschema") (generator_version "10.0")
(uuid {q(ROOT)})
(paper "A3")
(title_block (title "MOTO360 Helmet HUD") (date "2026-12-09") (rev "A")
  (company "MOTO360 - proposed concept, unvalidated")
  (comment 1 "Phone-tethered ESP32-C3 heads-up caution display"))
(lib_symbols
{chr(10).join(libsyms)}
)
{chr(10).join(items)}
(sheet_instances (path "/" (page "1")))
(embedded_fonts no)
)
'''
    with open(os.path.join(OUT, PROJECT + '.kicad_sch'), 'w', encoding='utf8', newline='\n') as f:
        f.write(sch)
    pro = os.path.join(OUT, PROJECT + '.kicad_pro')
    if not os.path.exists(pro):
        with open(pro, 'w', encoding='utf8', newline='\n') as f:
            f.write('{\n  "meta": {"filename": "helmet-hud.kicad_pro", "version": 3},\n'
                    '  "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},\n'
                    '  "sheets": [["%s", "Root"]]\n}\n' % ROOT)
    print('wrote', len(PARTS), 'parts')


if __name__ == '__main__':
    build()
