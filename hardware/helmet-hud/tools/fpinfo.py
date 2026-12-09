"""Print courtyard box and pads of library footprints. Run with KiCad's python:
   python fpinfo.py Lib:Footprint [...]"""
import os, sys
import pcbnew

FPDIR = os.path.expanduser('~/scoop/apps/kicad/current/share/kicad/footprints')


def load(spec):
    lib, name = spec.split(':')
    return pcbnew.FootprintLoad(os.path.join(FPDIR, lib + '.pretty'), name)


if __name__ == '__main__':
    mm = pcbnew.ToMM
    full = '--pads' in sys.argv
    for spec in [a for a in sys.argv[1:] if not a.startswith('--')]:
        fp = load(spec)
        cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        print(spec.split(':')[1][:40], 'crtyd x[%.2f,%.2f] y[%.2f,%.2f]' % (
            mm(cy.GetLeft()), mm(cy.GetRight()), mm(cy.GetTop()), mm(cy.GetBottom())))
        pads = list(fp.Pads())
        for p in (pads if full else pads[:6]):
            print('   pad %-4s at (%.3f,%.3f) size (%.2f,%.2f) rot %g attr %d drill %.2f' % (
                p.GetNumber(), mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize().x),
                mm(p.GetSize().y), p.GetOrientationDegrees(), p.GetAttribute(), mm(p.GetDrillSize().x)))
