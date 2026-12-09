"""Merge same-net vias that the router placed on top of, or right beside, each other.

Run with KiCad's Python after gen_pcb.py:   <kicad>/bin/python.exe fix_vias.py
A duplicate via is removed; if it was offset from the one kept, a short track on each
copper layer joins the two positions so nothing is left hanging.
"""
import os, math, pcbnew
from pcbnew import FromMM, ToMM

BOARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad', 'helmet-hud.kicad_pcb')
MIN_CENTRE = 0.56      # 0.3 mm holes need 0.25 mm between them
TRACK = 0.3


def main():
    board = pcbnew.LoadBoard(BOARD)
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    kept, removed = [], 0
    for v in vias:
        p = v.GetPosition(); twin = None
        for k in kept:
            q = k.GetPosition()
            if k.GetNetCode() == v.GetNetCode() and math.hypot(ToMM(p.x - q.x), ToMM(p.y - q.y)) < MIN_CENTRE:
                twin = k; break
        if twin is None:
            kept.append(v); continue
        q = twin.GetPosition()
        if (p.x, p.y) != (q.x, q.y):
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                t = pcbnew.PCB_TRACK(board); t.SetStart(p); t.SetEnd(q); t.SetWidth(FromMM(TRACK))
                t.SetLayer(layer); t.SetNet(v.GetNet()); board.Add(t)
        board.Remove(v); removed += 1
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(BOARD, board)
    print('removed %d duplicate vias, %d left' % (removed, len(kept)))


if __name__ == '__main__':
    main()
