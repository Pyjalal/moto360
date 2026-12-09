"""Read symbols out of KiCad .kicad_sym libraries (text level, paren matching)."""
import os, re

SYMDIR = os.path.expanduser('~/scoop/apps/kicad/current/share/kicad/symbols')
_cache = {}

def _lib_text(lib, libdir=None):
    path = os.path.join(libdir or SYMDIR, lib + '.kicad_sym')
    if path not in _cache:
        _cache[path] = open(path, encoding='utf8').read()
    return _cache[path]

def _block(text, start):
    depth = 0; i = start; instr = False
    while i < len(text):
        c = text[i]
        if instr:
            if c == chr(92): i += 1
            elif c == '"': instr = False
        elif c == '"': instr = True
        elif c == '(': depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0: return text[start:i + 1]
        i += 1
    raise ValueError('unbalanced')

def raw_symbol(lib, name, libdir=None):
    t = _lib_text(lib, libdir)
    m = re.search(r'\n\s*(\(symbol "%s"\s)' % re.escape(name), t)
    if not m: raise KeyError(f'{lib}:{name}')
    return _block(t, m.start(1))

def flat_symbol(lib, name, libdir=None):
    """Symbol block renamed to 'lib:name', with 'extends' resolved."""
    b = raw_symbol(lib, name, libdir)
    m = re.search(r'\(extends "([^"]+)"\)', b)
    if m:
        parent = m.group(1)
        pb = flat_symbol(lib, parent, libdir)
        pb = re.sub(r'\(symbol "%s_(\d+_\d+)"' % re.escape(parent), lambda u: f'(symbol "{name}_{u.group(1)}"', pb)
        pb = pb.replace(f'(symbol "{lib}:{parent}"', f'(symbol "{name}"', 1)
        # child properties override parent's
        for pm in re.finditer(r'\(property "([^"]+)"', b):
            key = pm.group(1)
            cb = _block(b, pm.start())
            qm = re.search(r'\(property "%s"' % re.escape(key), pb)
            if qm:
                old = _block(pb, qm.start()); pb = pb.replace(old, cb, 1)
            else:
                at = pb.find('(symbol "', 1)
                pb = pb[:at] + cb + '\n\t\t' + pb[at:]
        b = pb
    return b.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)

def pins(block):
    """[(number, name, x, y, angle, etype, unit)]"""
    out = []
    for um in re.finditer(r'\(symbol "[^"]*_(\d+)_(\d+)"', block):
        ub = _block(block, um.start()); unit = int(um.group(1))
        for pm in re.finditer(r'\(pin (\w+) (\w+)', ub):
            pb = _block(ub, pm.start())
            at = re.search(r'\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', pb)
            nm = re.search(r'\(name "([^"]*)"', pb); nu = re.search(r'\(number "([^"]*)"', pb)
            out.append((nu.group(1), nm.group(1), float(at.group(1)), float(at.group(2)),
                        int(float(at.group(3))), pm.group(1), unit))
    return out

if __name__ == '__main__':
    import sys
    for spec in sys.argv[1:]:
        lib, name = spec.split(':')
        ps = pins(flat_symbol(lib, name))
        print(spec, ' '.join(f'{n}={nm}@{x:g},{y:g},{a}/{t}' for n, nm, x, y, a, t, u in ps))
