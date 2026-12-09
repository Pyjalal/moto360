"""Write the bill of materials from parts.py (JLCPCB-style CSV).  python gen_bom.py"""
import csv, os
from parts import PARTS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'kicad', 'fab')
os.makedirs(OUT, exist_ok=True)

groups = {}
for p in PARTS:
    if p['ref'].startswith('#') or p['ref'].startswith('TP'):
        continue          # power flags and bare test pads are not parts
    key = (p['value'], p['fp'].split(':')[-1], p['mpn'], p['lcsc'])
    groups.setdefault(key, []).append(p['ref'])


def refkey(r):
    head = r.rstrip('0123456789')
    return head, int(r[len(head):] or 0)


rows = sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0]))
with open(os.path.join(OUT, 'bom.csv'), 'w', newline='', encoding='utf8') as f:
    w = csv.writer(f)
    w.writerow(['Comment', 'Designator', 'Footprint', 'MPN', 'LCSC Part #', 'Qty'])
    for (value, fp, mpn, lcsc), refs in rows:
        refs = sorted(refs, key=refkey)
        w.writerow([value, ','.join(refs), fp, mpn, lcsc, len(refs)])
print('wrote %d BOM lines, %d parts' % (len(rows), sum(len(r) for r in groups.values())))
