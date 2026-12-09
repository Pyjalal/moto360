"""Two-layer grid maze router.

Works on a uniform grid. For every width class it keeps, per layer, an
"owner" map: 0 = free, n > 0 = only net n may put a track centre here,
-1 = nobody may. Copper is stamped into the maps inflated by
(clearance + half track width + margin), so a legal centre-line cell is
always at least `clearance` away from foreign copper.
"""
import heapq
import math
import numpy as np

SQ2 = math.sqrt(2)


class Router:
    def __init__(self, w_mm, h_mm, pitch=0.1, clearance=0.15, classes=(0.15, 0.3),
                 via_d=0.6, via_drill=0.3, margin=0.06, edge=0.3):
        self.p = pitch
        self.nx = int(round(w_mm / pitch)) + 1
        self.ny = int(round(h_mm / pitch)) + 1
        self.clear = clearance
        self.classes = classes
        self.via_d = via_d
        self.via_drill = via_drill
        self.margin = margin
        # owner[class][layer], viaown[layer]
        self.own = [[np.zeros((self.nx, self.ny), np.int32) for _ in range(2)] for _ in classes]
        self.viaown = [np.zeros((self.nx, self.ny), np.int32) for _ in range(2)]
        self.novia = np.zeros((self.nx, self.ny), bool)       # pads: no via-in-pad
        self.pen = [np.zeros((self.nx, self.ny), np.float32) for _ in range(2)]  # keep-away cost near pads
        self.copper = [np.zeros((self.nx, self.ny), np.int32) for _ in range(2)]  # exact copper owner
        self.tmap = [np.zeros((self.nx, self.ny), np.int32) for _ in range(2)]   # track centre-line owner
        self.emap = [np.zeros((self.nx, self.ny), np.int32) for _ in range(2)]   # routed-connection id
        self.base_own = None; self.base_via = None   # snapshot after pads only (set by snapshot())
        self.tracks = []   # (net, layer, x1, y1, x2, y2, width)
        self.vias = []     # (net, x, y)
        for arrs, half in [(self.own[ci], w / 2) for ci, w in enumerate(classes)] + [(self.viaown, via_d / 2)]:
            e = int(math.ceil((edge + half) / pitch + 1e-6)) + 1      # copper edge must clear the outline
            for a in arrs:
                a[:e, :] = -1; a[-e:, :] = -1; a[:, :e] = -1; a[:, -e:] = -1

    # ---- stamping ----
    def _claim(self, a, sl, mask, net):
        sub = a[sl]
        conflict = mask & (sub != 0) & (sub != net)
        free = mask & (sub == 0)
        sub[free] = net
        sub[conflict] = -1

    def _rect_slices(self, x0, y0, x1, y1, grow):
        """Cells whose centre is within `grow` of the rectangle (rounded corners)."""
        p = self.p
        i0 = max(0, int(math.floor((x0 - grow) / p))); i1 = min(self.nx - 1, int(math.ceil((x1 + grow) / p)))
        j0 = max(0, int(math.floor((y0 - grow) / p))); j1 = min(self.ny - 1, int(math.ceil((y1 + grow) / p)))
        if i1 < i0 or j1 < j0:
            return None, None
        xs = np.arange(i0, i1 + 1)[:, None] * p
        ys = np.arange(j0, j1 + 1)[None, :] * p
        dx = np.maximum(np.maximum(x0 - xs, xs - x1), 0)
        dy = np.maximum(np.maximum(y0 - ys, ys - y1), 0)
        mask = dx * dx + dy * dy <= grow * grow + 1e-9
        return (slice(i0, i1 + 1), slice(j0, j1 + 1)), mask

    def add_copper(self, layers, x0, y0, x1, y1, net):
        """Register a copper rectangle (pad or track piece). net=-1 blocks everyone."""
        for l in layers:
            for ci, w in enumerate(self.classes):
                sl, m = self._rect_slices(x0, y0, x1, y1, self.clear + w / 2 + self.margin)
                if sl: self._claim(self.own[ci][l], sl, m, net)
            sl, m = self._rect_slices(x0, y0, x1, y1, self.clear + self.via_d / 2 + self.margin)
            if sl: self._claim(self.viaown[l], sl, m, net)
            sl, m = self._rect_slices(x0, y0, x1, y1, 0.0)
            if sl and net > 0:
                sub = self.copper[l][sl]; sub[m] = net

    def add_pad(self, layers, x0, y0, x1, y1, net, hole=False):
        self.add_copper(layers, x0, y0, x1, y1, net if net > 0 else -1)
        sl, m = self._rect_slices(x0, y0, x1, y1, 0.25)
        if sl: self.novia[sl] |= m
        sl, m = self._rect_slices(x0, y0, x1, y1, 0.75)
        if sl:
            for l in layers:
                self.pen[l][sl][m] = 2.0

    def block(self, layers, x0, y0, x1, y1, vias=True):
        for l in layers:
            for ci in range(len(self.classes)):
                sl, m = self._rect_slices(x0, y0, x1, y1, 0.0)
                if sl: self.own[ci][l][sl][m] = -1
            if vias:
                sl, m = self._rect_slices(x0, y0, x1, y1, 0.0)
                if sl: self.viaown[l][sl][m] = -1

    def snapshot(self):
        self.base_own = [[a.copy() for a in cl] for cl in self.own]
        self.base_via = [a.copy() for a in self.viaown]

    def victims(self, net, path, radius=6):
        """Nets whose tracks stand in the way of a soft path."""
        out = set()
        viapts = {(p[1], p[2]) for p, q in zip(path, path[1:]) if p[0] != q[0]}
        cells = list(path)
        for p, q in zip(path, path[1:]):      # diagonal steps also need their two corner cells
            if p[0] == q[0] and p[1] != q[1] and p[2] != q[2]:
                cells += [(p[0], q[1], p[2]), (p[0], p[1], q[2])]
        for l, i, j in cells:
            v = self.own[0][l][i, j]
            blocked = not (v == 0 or v == net)
            if (i, j) in viapts:
                for ll in (0, 1):
                    w = self.viaown[ll][i, j]
                    if not (w == 0 or w == net): blocked = True
            if not blocked: continue
            for ll in (0, 1):
                sl = (slice(max(0, i - radius), i + radius + 1), slice(max(0, j - radius), j + radius + 1))
                w = self.emap[ll][sl][(self.tmap[ll][sl] > 0) & (self.tmap[ll][sl] != net)]
                out |= set(int(x) for x in np.unique(w))
        return out

    # ---- search ----
    def _ok(self, ci, l, i, j, net):
        v = self.own[ci][l][i, j]
        return v == 0 or v == net

    def _via_ok(self, i, j, net):
        if self.novia[i, j]: return False
        a, b = self.viaown[0][i, j], self.viaown[1][i, j]
        return (a == 0 or a == net) and (b == 0 or b == net)

    def route(self, net, sources, targets, ci, via_cost=25.0, layer_cost=(1.0, 1.0), soft=False, soft_cost=30.0):
        """sources/targets: sets of (layer, i, j). Returns list of (layer, i, j) or None."""
        if not targets or not sources: return None
        tl = np.array([(i, j) for _, i, j in targets])
        ti0, tj0 = tl.min(0); ti1, tj1 = tl.max(0)

        def h(i, j):
            dx = max(ti0 - i, 0, i - ti1); dy = max(tj0 - j, 0, j - tj1)
            return 0.8 * (max(dx, dy) + (SQ2 - 1) * min(dx, dy))   # slightly greedy: faster, near-optimal
        tset = set(targets)
        best = {}; prev = {}; pq = []
        for s in sources:
            best[s] = 0.0; heapq.heappush(pq, (h(s[1], s[2]), 0.0, s))
        nb = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
              (1, 1, SQ2), (1, -1, SQ2), (-1, 1, SQ2), (-1, -1, SQ2)]
        own = self.own[ci]
        base = self.base_own[ci] if soft else None
        bvia = self.base_via if soft else None
        while pq:
            f, g, s = heapq.heappop(pq)
            if g > best.get(s, 1e18): continue
            if s in tset:
                path = [s]
                while s in prev:
                    s = prev[s]; path.append(s)
                return path[::-1]
            l, i, j = s
            a = own[l]; pen = self.pen[l]; tm = self.tmap[l]
            for di, dj, c in nb:
                ii, jj = i + di, j + dj
                if not (0 <= ii < self.nx and 0 <= jj < self.ny): continue
                v = a[ii, jj]
                extra = 0.0
                if v != 0 and v != net:
                    if not soft: continue
                    bv = base[l][ii, jj]
                    if bv != 0 and bv != net: continue
                    extra = soft_cost
                if di and dj:  # diagonal: do not cut corners
                    v1 = a[ii, j]; v2 = a[i, jj]
                    if (v1 != 0 and v1 != net) or (v2 != 0 and v2 != net):
                        if not soft: continue
                        b1 = base[l][ii, j]; b2 = base[l][i, jj]
                        if (b1 != 0 and b1 != net) or (b2 != 0 and b2 != net): continue
                if tm[ii, jj] == net:
                    ng = g + c * 0.25 + extra            # ride along this net's existing track
                else:
                    ng = g + c * (layer_cost[l] + pen[ii, jj]) + extra
                t = (l, ii, jj)
                if ng < best.get(t, 1e18):
                    best[t] = ng; prev[t] = s
                    heapq.heappush(pq, (ng + h(ii, jj), ng, t))
            ol = 1 - l
            vok = self._ok(ci, ol, i, j, net) and self._via_ok(i, j, net)
            vextra = 0.0
            if not vok and soft and not self.novia[i, j]:
                b0 = base[ol][i, j]; c0 = bvia[0][i, j]; c1 = bvia[1][i, j]
                if (b0 == 0 or b0 == net) and (c0 == 0 or c0 == net) and (c1 == 0 or c1 == net):
                    vok = True; vextra = soft_cost * 3
            if vok:
                ng = g + via_cost + vextra
                t = (ol, i, j)
                if ng < best.get(t, 1e18):
                    best[t] = ng; prev[t] = s
                    heapq.heappush(pq, (ng + h(i, j), ng, t))
        return None

    def commit(self, net, path, ci, eid=0):
        """Turn a cell path into tracks/vias and stamp them."""
        w = self.classes[ci]; p = self.p
        segs = []
        start = path[0]; last = path[0]; d = None
        for s in path[1:]:
            if s[0] != last[0]:  # via
                if last != start: segs.append((start, last))
                self.vias.append((net, last[1] * p, last[2] * p))
                r = self.via_d / 2
                self._stamp_disc(last[1] * p, last[2] * p, r, net)
                start = s; last = s; d = None
                continue
            nd = (s[1] - last[1], s[2] - last[2])
            if d is not None and nd != d:
                segs.append((start, last)); start = last
            d = nd; last = s
        if last != start: segs.append((start, last))
        for a, b in segs:
            self.tracks.append((net, a[0], a[1] * p, a[2] * p, b[1] * p, b[2] * p, w))
        for l, i, j in path:
            self._stamp_point(l, i * p, j * p, w / 2, net)
            self.tmap[l][i, j] = net
            self.emap[l][i, j] = eid

    def _stamp_point(self, l, x, y, r, net):
        for ci, w in enumerate(self.classes):
            sl, m = self._rect_slices(x, y, x, y, r + self.clear + w / 2 + self.margin)
            if sl: self._claim(self.own[ci][l], sl, m, net)
        sl, m = self._rect_slices(x, y, x, y, r + self.clear + self.via_d / 2 + self.margin)
        if sl: self._claim(self.viaown[l], sl, m, net)
        sl, m = self._rect_slices(x, y, x, y, r)
        if sl: self.copper[l][sl][m] = net

    def _stamp_disc(self, x, y, r, net):
        for l in (0, 1):
            self._stamp_point(l, x, y, r, net)
        # hole-to-hole spacing: keep other vias a little further away
        sl, m = self._rect_slices(x, y, x, y, self.via_d + 0.25)
        if sl:
            for l in (0, 1):
                self.viaown[l][sl][m & (self.viaown[l][sl] == 0)] = net

    def cells_in(self, layers, x0, y0, x1, y1, net, ci=0, shrink=0.0):
        """Routable cells of `net` inside a rectangle (pad)."""
        p = self.p; out = set()
        i0 = int(math.ceil((x0 + shrink) / p - 1e-6)); i1 = int(math.floor((x1 - shrink) / p + 1e-6))
        j0 = int(math.ceil((y0 + shrink) / p - 1e-6)); j1 = int(math.floor((y1 - shrink) / p + 1e-6))
        for l in layers:
            for i in range(max(i0, 0), min(i1, self.nx - 1) + 1):
                for j in range(max(j0, 0), min(j1, self.ny - 1) + 1):
                    if self.own[ci][l][i, j] == net:
                        out.add((l, i, j))
        return out
