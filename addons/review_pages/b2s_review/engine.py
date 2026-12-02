"""Diagram layout in the style of a data-modelling tool: boxes on a 2D grid, orthogonal connectors in channels.

1. Placement puts each box in a grid cell.
   - grid mode (entity and relationship diagrams): boxes that are linked sit next to each other, in rows and
     columns, not in one long line; a local search shortens the links.
   - layered mode (process, mapping): a column per step or per layer, optional swimlanes.
2. Routing runs every connector through the gutters between rows and columns (or straight across empty cells),
   with right angles only. Connectors in the same gutter get their own track, so no two lines run on top of each
   other. Each connector ends square to the side of its box, so the crow's-foot ends read clearly.
3. Labels go next to a free part of their connector; they never cover a box or another label. A gutter grows when
   a label does not fit.

Everything is deterministic: the same input gives the same picture.
"""
from __future__ import annotations

import heapq
import math
from collections import defaultdict

M = 24.0          # free space at each side of a gutter (room for the line end symbol)
T = 10.0          # distance between two tracks in a gutter
SLOT = 12.0       # distance between two connector ends on one box side
BEND = 70.0       # routing cost of one corner, in pixels of length
MARGIN = 28.0     # space around the whole diagram
LABEL_GAP = 4.0


# =================================================================================================== placement
def place_grid(ids: list[str], pairs: list[tuple[str, str]], *, directed: bool = False,
               groups: dict[str, str] | None = None) -> dict[str, tuple[int, int]]:
    """{id: (column, row)}. Linked boxes close together; boxes without links in rows below."""
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}
    weight: dict[tuple[str, str], float] = defaultdict(float)
    nbr: dict[str, set] = {i: set() for i in ids}
    outs: dict[str, list] = defaultdict(list)
    ins: dict[str, list] = defaultdict(list)
    for a, b in pairs:
        if a == b or a not in nbr or b not in nbr:
            continue
        weight[_key(a, b)] += 1.0
        nbr[a].add(b)
        nbr[b].add(a)
        if directed:
            outs[a].append(b)
            ins[b].append(a)
    linked = [i for i in ids if nbr[i]]
    alone = [i for i in ids if not nbr[i]]
    groups = groups or {}
    members: dict[str, list] = defaultdict(list)
    for i in linked:
        if groups.get(i):
            members[groups[i]].append(i)

    def _one(linked):
        pos: dict[str, tuple[int, int]] = {}
        if linked:
            n = len(linked)
            cols = max(2, math.ceil(math.sqrt(n * 1.8)))
            rows = max(2, math.ceil(n / cols) + 1)
            cells = [(c, r) for r in range(rows) for c in range(cols)]
            occ: dict[tuple[int, int], str] = {}
            cx, cy = (cols - 1) / 2, (rows - 1) / 2

            def cost(u: str, p: tuple[int, int]) -> float:
                total = 0.03 * (abs(p[0] - cx) + abs(p[1] - cy))
                for v in nbr[u]:
                    q = pos.get(v)
                    if q is None:
                        continue
                    dc, dr = abs(p[0] - q[0]), abs(p[1] - q[1])
                    d = dc + 1.3 * dr + (0.7 if dc and dr else 0.0)
                    if dc == 0 and dr == 0:
                        d = 50.0
                    elif dr == 0 and dc > 1:
                        d += 0.8 * sum(1 for c in range(min(p[0], q[0]) + 1, max(p[0], q[0]))
                                       if occ.get((c, p[1])) not in (None, u, v))
                    elif dc == 0 and dr > 1:
                        d += 0.8 * sum(1 for r in range(min(p[1], q[1]) + 1, max(p[1], q[1]))
                                       if occ.get((p[0], r)) not in (None, u, v))
                    total += weight[_key(u, v)] * d
                for v in outs.get(u, ()):
                    if v in pos and pos[v][0] <= p[0]:
                        total += 1.2
                for v in ins.get(u, ()):
                    if v in pos and pos[v][0] >= p[0]:
                        total += 1.2
                g = groups.get(u)
                if g and len(members[g]) > 1:
                    ds = [abs(p[0] - pos[v][0]) + abs(p[1] - pos[v][1]) for v in members[g] if v != u and v in pos]
                    if ds:
                        total += 0.6 * sum(ds) / len(ds)
                return total

            order_idx = {i: k for k, i in enumerate(ids)}
            start = max(linked, key=lambda i: (len(nbr[i]), -order_idx[i]))
            first = (cols // 2, rows // 2)
            pos[start], occ[first] = first, start
            while len(pos) < n:
                u = max((i for i in linked if i not in pos),
                        key=lambda i: (sum(1 for v in nbr[i] if v in pos), len(nbr[i]), -order_idx[i]))
                best = min((c for c in cells if c not in occ), key=lambda c: (cost(u, c), c[1], c[0]))
                pos[u], occ[best] = best, u

            for _ in range(25):                       # local search: move to a free cell or swap two boxes
                better = False
                for u in linked:
                    pu = pos[u]
                    base = cost(u, pu)
                    best_delta, best_move = -1e-9, None
                    for c in cells:
                        if c == pu:
                            continue
                        v = occ.get(c)
                        if v is None:
                            del occ[pu]
                            occ[c] = u
                            pos[u] = c
                            delta = cost(u, c) - base
                            pos[u] = pu
                            del occ[c]
                            occ[pu] = u
                        else:
                            before = base + cost(v, c)
                            pos[u], pos[v], occ[c], occ[pu] = c, pu, u, v
                            delta = cost(u, c) + cost(v, pu) - before
                            pos[u], pos[v], occ[pu], occ[c] = pu, c, u, v
                        if delta < best_delta:
                            best_delta, best_move = delta, c
                    if best_move is not None:
                        c = best_move
                        v = occ.get(c)
                        if v is None:
                            del occ[pu]
                            occ[c], pos[u] = u, c
                        else:
                            pos[u], pos[v], occ[c], occ[pu] = c, pu, u, v
                        better = True
                if not better:
                    break
            pos = _compact(pos)
        return pos

    comps = _components(linked, nbr)
    placed = [_one(c) for c in comps]
    pos = _pack(placed)

    if alone:
        width = max([c for c, _ in pos.values()], default=-1) + 1
        width = max(width, min(len(alone), max(3, math.ceil(math.sqrt(len(alone))))))
        top = max([r for _, r in pos.values()], default=-1) + 1
        for k, i in enumerate(alone):
            pos[i] = (k % width, top + k // width)
    return pos


def _components(linked, nbr):
    seen, out = set(), []
    for i in linked:
        if i in seen:
            continue
        comp, stack = [], [i]
        seen.add(i)
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in sorted(nbr[u]):
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        order = {x: k for k, x in enumerate(linked)}
        out.append(sorted(comp, key=order.get))
    return sorted(out, key=lambda c: -len(c))


def _pack(placed):
    """Groups that are not linked to each other side by side (one empty column between), in shelves."""
    if not placed:
        return {}
    dims = [(max(c for c, _ in p.values()) + 1, max(r for _, r in p.values()) + 1) for p in placed]
    area = sum(w * h for w, h in dims)
    width = max(max(w for w, _ in dims), math.ceil(math.sqrt(area * 1.8)))
    out, x, y, shelf = {}, 0, 0, 0
    for p, (w, h) in zip(placed, dims):
        if x and x + w > width:
            x, y, shelf = 0, y + shelf, 0
        for i, (c, r) in p.items():
            out[i] = (x + c, y + r)
        x += w + 1
        shelf = max(shelf, h)
    return out


def place_layered(ids: list[str], pairs: list[tuple[str, str]], *, fixed: dict[str, int] | None = None,
                  lanes: dict[str, str] | None = None, lane_order: list[str] | None = None) -> dict:
    """{"cells": {id: (column, row)}, "lanes": [(lane, first_row, last_row)]}. Columns are layers (left to right)."""
    ids = list(dict.fromkeys(ids))
    layer = dict(fixed) if fixed else _longest_path_layers(ids, pairs)
    nbr: dict[str, set] = {i: set() for i in ids}
    for a, b in pairs:
        if a in nbr and b in nbr and a != b:
            nbr[a].add(b)
            nbr[b].add(a)
    lanes = lanes or {}
    lane_order = lane_order or sorted({lanes[i] for i in ids if i in lanes})
    lane_idx = {l: k for k, l in enumerate(lane_order)}
    n_layers = max(layer.values(), default=0) + 1
    cols = [[i for i in ids if layer[i] == c] for c in range(n_layers)]
    for sweep in range(8):                        # barycentre sweeps reduce crossings
        rng = range(1, n_layers) if sweep % 2 == 0 else range(n_layers - 2, -1, -1)
        for c in rng:
            ref = cols[c - 1] if sweep % 2 == 0 else cols[c + 1]
            pref = {i: k for k, i in enumerate(ref)}
            cur = {i: k for k, i in enumerate(cols[c])}

            def bary(i):
                ps = [pref[j] for j in nbr[i] if j in pref]
                return sum(ps) / len(ps) if ps else cur[i]
            cols[c].sort(key=lambda i: (lane_idx.get(lanes.get(i), 0), bary(i), cur[i]))
    cells: dict[str, tuple[int, int]] = {}
    lane_rows: list[tuple[str, int, int]] = []
    if lanes:
        row = 0
        for l in lane_order:
            depth = max([sum(1 for i in col if lanes.get(i) == l) for col in cols] + [1])
            for c, col in enumerate(cols):
                k = 0
                for i in col:
                    if lanes.get(i) == l:
                        cells[i] = (c, row + k)
                        k += 1
            lane_rows.append((l, row, row + depth - 1))
            row += depth
        extra = [i for i in ids if i not in cells]
        for k, i in enumerate(extra):
            cells[i] = (layer[i], row + k)
    else:
        for c, col in enumerate(cols):
            for k, i in enumerate(col):
                cells[i] = (c, k)
    return {"cells": cells, "lanes": lane_rows}


def _longest_path_layers(ids, pairs):
    out = {i: [] for i in ids}
    for a, b in pairs:
        if a in out and b in out and a != b:
            out[a].append(b)
    state, dag = {}, {i: [] for i in ids}

    def dfs(u):
        stack = [(u, iter(out[u]))]
        state[u] = 1
        while stack:
            node, it = stack[-1]
            for v in it:
                if state.get(v) == 1:
                    continue                      # back edge: drop it (breaks the cycle)
                dag[node].append(v)
                if v not in state:
                    state[v] = 1
                    stack.append((v, iter(out[v])))
                    break
            else:
                state[node] = 2
                stack.pop()
    for i in ids:
        if i not in state:
            dfs(i)
    indeg = {i: 0 for i in ids}
    for u in ids:
        for v in dag[u]:
            indeg[v] += 1
    layer = {i: 0 for i in ids}
    queue = [i for i in ids if indeg[i] == 0]
    while queue:
        u = queue.pop(0)
        for v in dag[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    return layer


def _compact(pos):
    cs = {c: k for k, c in enumerate(sorted({c for c, _ in pos.values()}))}
    rs = {r: k for k, r in enumerate(sorted({r for _, r in pos.values()}))}
    return {i: (cs[c], rs[r]) for i, (c, r) in pos.items()}


def _key(a, b):
    return (a, b) if a < b else (b, a)


# =================================================================================================== routing
class _Geo:
    """Coordinates of columns, rows and gutters for given gutter sizes."""

    def __init__(self, cw, rh, gw, gh, left, top):
        self.cw, self.rh, self.gw, self.gh = cw, rh, gw, gh
        self.gx, self.colx, x = [], [], left
        for c in range(len(cw)):
            self.gx.append(x)
            x += gw[c]
            self.colx.append(x)
            x += cw[c]
        self.gx.append(x)
        x += gw[len(cw)]
        self.right = x
        self.gy, self.rowy, y = [], [], top
        for r in range(len(rh)):
            self.gy.append(y)
            y += gh[r]
            self.rowy.append(y)
            y += rh[r]
        self.gy.append(y)
        y += gh[len(rh)]
        self.bottom = y

    def jx(self, v):
        return self.gx[v] + self.gw[v] / 2

    def jy(self, h):
        return self.gy[h] + self.gh[h] / 2


def layout(cells: dict[str, tuple[int, int]], sizes: dict[str, tuple[float, float]],
           edges: list[tuple[str, str]], *, labels: dict[int, tuple[float, float]] | None = None,
           port_top: dict[str, float] | None = None, left: float = MARGIN, top: float = MARGIN,
           min_gutter: float = 2 * M, min_cw: float = 60.0) -> dict:
    """Box positions, orthogonal connector polylines and label boxes.

    cells: grid cell per box; sizes: (w, h) per box; edges: (from, to) per connector (index = edge id);
    labels: (w, h) per edge id that has a label; port_top: no connector ends above this offset (a table header).
    Returns {"nodes": {id: {x,y,w,h,cell}}, "edges": [{edge, points, ends}], "labels": [{edge,x,y,w,h}],
             "width", "height", "rows": [(y, h)], "cols": [(x, w)]}.
    """
    labels = labels or {}
    port_top = port_top or {}
    ids = [i for i in cells if i in sizes]
    if not ids:
        return {"nodes": {}, "edges": [], "labels": [], "width": 2 * left, "height": 2 * top, "rows": [], "cols": []}
    C = max(cells[i][0] for i in ids) + 1
    R = max(cells[i][1] for i in ids) + 1
    cw = [max([sizes[i][0] for i in ids if cells[i][0] == c] + [min_cw]) for c in range(C)]
    rh = [max([sizes[i][1] for i in ids if cells[i][1] == r] + [30.0]) for r in range(R)]
    occ = {cells[i]: i for i in ids}
    E = [(k, a, b) for k, (a, b) in enumerate(edges) if a in cells and b in cells]

    base_g = max(min_gutter, 2 * M)
    pre = _Geo(cw, rh, [base_g] * (C + 1), [base_g] * (R + 1), left, top)

    def box(i, g):
        c, r = cells[i]
        w, h = sizes[i]
        return g.colx[c] + (cw[c] - w) / 2, g.rowy[r], w, h

    # ---- 1. paths in the gutter graph (Dijkstra with a cost per corner and per shared gutter)
    usage: dict[tuple, int] = defaultdict(int)
    order = sorted(E, key=lambda e: (_dist(cells[e[1]], cells[e[2]]), e[0]))
    paths: dict[int, dict] = {}
    for k, a, b in order:
        p = _search(a, b, cells, sizes, port_top, occ, pre, box, usage, C, R)
        p["_a"], p["_b"] = a, b
        paths[k] = p
        for leg in p["legs"]:
            if leg[0] in ("V", "H"):
                for s in range(leg[2], leg[3] + 1):
                    usage[(leg[0], leg[1], s)] += 1

    # ---- 2. tracks per gutter (interval colouring in coarse units)
    by_gutter: dict[tuple, list] = defaultdict(list)
    for k, p in paths.items():
        for j, leg in enumerate(p["legs"]):
            if leg[0] in ("V", "H"):
                by_gutter[(leg[0], leg[1])].append((leg[2], leg[3], k, j))
    track: dict[tuple[int, int], int] = {}
    n_tracks: dict[tuple, int] = {}
    for g, legs in by_gutter.items():
        ends: list[int] = []
        for lo, hi, k, j in sorted(legs):
            t = next((t for t, e in enumerate(ends) if e < lo), None)
            if t is None:
                t = len(ends)
                ends.append(hi)
            else:
                ends[t] = hi
            track[(k, j)] = t
        n_tracks[g] = len(ends)

    # ---- 3. connector ends: one slot per end, unique per gutter segment
    slot = _assign_slots(paths, cells, sizes, cw, rh, port_top, pre, box)

    # ---- 4. coordinates, labels; widen gutters until every label fits
    extra_v: dict[int, float] = defaultdict(float)
    extra_h: dict[int, float] = defaultdict(float)
    for attempt in range(6):
        gw = [max(base_g, 2 * M + (n_tracks.get(("V", v), 1) - 1) * T) + extra_v[v] for v in range(C + 1)]
        gh = [max(base_g, 2 * M + (n_tracks.get(("H", h), 1) - 1) * T) + extra_h[h] for h in range(R + 1)]
        g = _Geo(cw, rh, gw, gh, left, top)
        boxes = {i: box(i, g) for i in ids}
        lines = {k: _polyline(paths[k], k, track, n_tracks, slot, g, boxes, cells) for k in paths}
        placed, failed = _place_labels(labels, lines, boxes)
        if not failed or attempt == 5:
            break
        for k in failed:
            _widen(paths[k], labels[k], lines[k], g, extra_v, extra_h)
    for k in failed:                              # last resort: nearest free place, with a leader line
        placed[k] = _free_spot(labels[k], lines[k], boxes, placed)

    nodes = {i: {"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1), "cell": list(cells[i])}
             for i, (x, y, w, h) in boxes.items()}
    out_edges = [{"edge": k, "points": [[round(x, 1), round(y, 1)] for x, y in lines[k]],
                  "ends": [paths[k]["src_side"], paths[k]["dst_side"]]} for k in sorted(lines)]
    out_labels = [{"edge": k, **{q: round(v, 1) for q, v in placed[k].items()}} for k in sorted(placed)]
    width = max([g.right + 8] + [l["x"] + l["w"] + 16 for l in out_labels])
    height = max([g.bottom + 8] + [l["y"] + l["h"] + 16 for l in out_labels])
    return {"nodes": nodes, "edges": out_edges, "labels": out_labels, "width": round(width, 1),
            "height": round(height, 1), "rows": [(round(g.rowy[r], 1), round(rh[r], 1)) for r in range(R)],
            "cols": [(round(g.colx[c], 1), round(cw[c], 1)) for c in range(C)],
            "gutters_y": [(round(g.gy[h], 1), round(g.gh[h], 1)) for h in range(R + 1)]}


def _dist(p, q):
    return abs(p[0] - q[0]) + abs(p[1] - q[1])


SIDES = ("right", "left", "bottom", "top")


def _port_gutter(side, c, r):
    """Gutter and segment a box side opens into: ('V', gutter, row) or ('H', gutter, column)."""
    return {"right": ("V", c + 1, r), "left": ("V", c, r), "bottom": ("H", r + 1, c), "top": ("H", r, c)}[side]


def _allowed(sizes, port_top, n, side):
    """Range of offsets where a connector may end on this side of box n."""
    w, h = sizes[n]
    if side in ("right", "left"):
        lo, hi = (port_top.get(n) or 0) + 7, h - 7
        if hi < lo:
            lo = hi = h / 2
        return lo, hi
    half = max(w / 2 - 10, 0)
    return -half, half


def _candidates(sizes, port_top, n, side):
    lo, hi = _allowed(sizes, port_top, n, side)
    if side in ("right", "left"):
        start = math.ceil((lo - 6) / SLOT)
        vals = [6 + q * SLOT for q in range(start, int((hi - 6) // SLOT) + 1)]
    else:
        m = int(hi // SLOT)
        vals = [q * SLOT for q in range(-m, m + 1)]
    vals = [v for v in vals if lo - 1e-6 <= v <= hi + 1e-6]
    if len(vals) < 4 and side in ("right", "left"):      # short side (a table header only): finer steps
        k = int((hi - lo) // 4)
        vals = sorted(set(vals) | {round(lo + q * 4, 1) for q in range(k + 1)})
    return vals or [(lo + hi) / 2]


def _gap_value(lo, hi, taken):
    """A free offset in [lo, hi]: the middle of the widest gap between the offsets already taken."""
    pts = sorted([lo - 2] + [t for t in taken if lo - 2 < t < hi + 2] + [hi + 2])
    a, b = max(zip(pts, pts[1:]), key=lambda ab: ab[1] - ab[0])
    return round((a + b) / 2, 2)


def _search(a, b, cells, sizes, port_top, occ, g, box, usage, C, R):
    """Cheapest connector from box a to box b: a list of legs plus the sides it leaves and enters."""
    ca, cb = cells[a], cells[b]
    cand = []                                     # (cost, tie, path)

    # straight connectors across empty cells or one gutter (no corners)
    if a != b and ca[1] == cb[1]:
        lo, hi = sorted((ca[0], cb[0]))
        s1, s2 = ("right", "left") if ca[0] < cb[0] else ("left", "right")
        shared = set(_candidates(sizes, port_top, a, s1)) & set(_candidates(sizes, port_top, b, s2))
        if shared and all((c, ca[1]) not in occ for c in range(lo + 1, hi)):
            s1, s2 = ("right", "left") if ca[0] < cb[0] else ("left", "right")
            ax, _, aw, _ = box(a, g)
            bx, _, bw, _ = box(b, g)
            d = abs((bx if ca[0] < cb[0] else ax) - (ax + aw if ca[0] < cb[0] else bx + bw))
            cand.append((d * 0.9, 0, {"legs": [("DH", ca[1], lo, hi)], "src_side": s1, "dst_side": s2}))
    if a != b and ca[0] == cb[0]:
        lo, hi = sorted((ca[1], cb[1]))
        if all((ca[0], r) not in occ for r in range(lo + 1, hi)):
            s1, s2 = ("bottom", "top") if ca[1] < cb[1] else ("top", "bottom")
            _, ay, _, ah = box(a, g)
            _, by, _, bh = box(b, g)
            d = abs((by if ca[1] < cb[1] else ay) - (ay + ah if ca[1] < cb[1] else by + bh))
            cand.append((d * 0.9, 0, {"legs": [("DV", ca[0], lo, hi)], "src_side": s1, "dst_side": s2}))

    def port_xy(n, side):
        x, y, w, h = box(n, g)
        c, r = cells[n]
        kind, gi, _ = _port_gutter(side, c, r)
        if kind == "V":
            return g.jx(gi), y + h / 2, abs(g.jx(gi) - (x + w if side == "right" else x))
        return x + w / 2, g.jy(gi), abs(g.jy(gi) - (y + h if side == "bottom" else y))

    # Dijkstra over junctions (v, h); state = (node, orientation)
    targets = {}
    for side in SIDES:
        kind, gi, seg = _port_gutter(side, *cb)
        targets[side] = (kind, gi, seg)
    heap, best, parent = [], {}, {}
    tie = 0
    for side in SIDES:
        kind, gi, seg = _port_gutter(side, *ca)
        px, py, stub = port_xy(a, side)
        start = ("P", side)
        for side2, (k2, g2, s2) in targets.items():   # both ends in the same gutter segment
            if a == b and side2 == side:
                continue
            if (k2, g2, s2) == (kind, gi, seg):
                qx, qy, stub2 = port_xy(b, side2)
                d = stub + stub2 + (abs(py - qy) if kind == "V" else abs(px - qx)) + 2 * BEND * 0.5
                cand.append((d + usage[(kind, gi, 2 * seg + 1)] * 6, 1,
                             {"legs": [(kind, gi, 2 * seg + 1, 2 * seg + 1)], "src_side": side, "dst_side": side2}))
        for j in (seg, seg + 1):                  # into the junctions at both ends of the segment
            jx, jy = (g.jx(gi), g.jy(j)) if kind == "V" else (g.jx(j), g.jy(gi))
            d = stub + abs((py - jy) if kind == "V" else (px - jx)) + usage[(kind, gi, 2 * seg + 1)] * 6
            node = (gi, j) if kind == "V" else (j, gi)
            st = (node, kind)
            prev = ("start", side, kind, gi, 2 * seg + 1, 2 * j)
            if d < best.get(st, math.inf):
                best[st] = d
                parent[st] = prev
                tie += 1
                heapq.heappush(heap, (d, tie, node, kind))
    done = set()
    goal = None
    while heap:
        d, _, node, ori = heapq.heappop(heap)
        if (node, ori) in done:
            continue
        if node[0] == "END":
            goal = (node, ori, d)
            break
        done.add((node, ori))
        v, h = node
        moves = []
        if h > 0:
            moves.append(((v, h - 1), "V", g.jy(h) - g.jy(h - 1), ("V", v, 2 * h - 2, 2 * h)))
        if h < R:
            moves.append(((v, h + 1), "V", g.jy(h + 1) - g.jy(h), ("V", v, 2 * h, 2 * h + 2)))
        if v > 0:
            moves.append(((v - 1, h), "H", g.jx(v) - g.jx(v - 1), ("H", h, 2 * v - 2, 2 * v)))
        if v < C:
            moves.append(((v + 1, h), "H", g.jx(v + 1) - g.jx(v), ("H", h, 2 * v, 2 * v + 2)))
        for nxt, o, length, leg in moves:
            cost = d + length + (BEND if o != ori else 0) + usage[(leg[0], leg[1], (leg[2] + leg[3]) // 2)] * 6
            st = (nxt, o)
            if cost < best.get(st, math.inf):
                best[st] = cost
                parent[st] = ("move", (node, ori), leg)
                tie += 1
                heapq.heappush(heap, (cost, tie, nxt, o))
        for side2, (k2, g2, s2) in targets.items():   # out of a junction into the target segment
            if k2 == "V" and v == g2 and h in (s2, s2 + 1):
                qx, qy, stub2 = port_xy(b, side2)
                cost = d + abs(g.jy(h) - qy) + stub2 + (BEND if ori != "V" else 0)
            elif k2 == "H" and h == g2 and v in (s2, s2 + 1):
                qx, qy, stub2 = port_xy(b, side2)
                cost = d + abs(g.jx(v) - qx) + stub2 + (BEND if ori != "H" else 0)
            else:
                continue
            if a == b and side2 in _sides_of_start(parent, (node, ori)):
                continue
            st = (("END", side2), k2)
            if cost < best.get(st, math.inf):
                best[st] = cost
                coarse = 2 * (h if k2 == "V" else v)
                parent[st] = ("end", (node, ori), (k2, g2, coarse, 2 * s2 + 1), side2)
                tie += 1
                heapq.heappush(heap, (cost, tie, ("END", side2), k2))
    if goal:
        legs_raw = []
        st = (goal[0], goal[1])
        dst_side = goal[0][1]
        info = parent[st]
        legs_raw.append(info[2])
        st = info[1]
        src_side = None
        while True:
            info = parent[st]
            if info[0] == "start":
                _, src_side, kind, gi, c1, c2 = info
                legs_raw.append((kind, gi, c1, c2))
                break
            legs_raw.append(info[2])
            st = info[1]
        legs_raw.reverse()
        cand.append((goal[2], 2, {"legs": _merge_legs(legs_raw), "src_side": src_side, "dst_side": dst_side}))
    if not cand:                                  # cannot happen on a grid with outer gutters; keep a fallback
        cand.append((0, 3, {"legs": [("V", ca[0] + 1, 2 * ca[1] + 1, 2 * cb[1] + 1)], "src_side": "right",
                            "dst_side": "right"}))
    cand.sort(key=lambda c: (c[0], c[1]))
    return cand[0][2]


def _sides_of_start(parent, st):
    while True:
        info = parent.get(st)
        if info is None:
            return set()
        if info[0] == "start":
            return {info[1]}
        st = info[1]


def _merge_legs(raw):
    """Join consecutive pieces in the same gutter into one leg with a (low, high) coarse interval."""
    out: list = []
    for kind, gi, c1, c2 in raw:
        lo, hi = min(c1, c2), max(c1, c2)
        if out and out[-1][0] == kind and out[-1][1] == gi:
            _, _, l0, h0, f0, t0 = out[-1]
            out[-1] = (kind, gi, min(l0, lo), max(h0, hi), f0, c2)
        else:
            out.append((kind, gi, lo, hi, c1, c2))
    return [(k, g, lo, hi) for k, g, lo, hi, _, _ in out]


def _assign_slots(paths, cells, sizes, cw, rh, port_top, g, box):
    """Offset of each connector end along its box side: from the row top (left/right) or the column centre
    (top/bottom). Ends that share a gutter segment never share an offset."""
    ends: dict[tuple, list] = defaultdict(list)       # gutter segment -> [(edge, end, node, side)]
    direct = []
    for k, p in paths.items():
        legs = p["legs"]
        if legs[0][0] in ("DH", "DV"):
            direct.append(k)
    centre = {}
    for i in cells:
        x, y, w, h = box(i, g)
        centre[i] = (x + w / 2, y + h / 2)
    taken: dict[tuple, set] = defaultdict(set)
    slot: dict[tuple[int, int], float] = {}

    def allowed(n, side):
        return _allowed(sizes, port_top, n, side)

    def candidates(n, side):
        return _candidates(sizes, port_top, n, side)

    def pool(n, side):
        return _port_gutter(side, *cells[n])

    for k in sorted(direct):                      # straight connectors: the same offset at both ends
        p, legs = paths[k], paths[k]["legs"]
        a, b = _ends_of(k, paths, cells)
        sa, sb = p["src_side"], p["dst_side"]
        both = sorted(set(candidates(a, sa)) & set(candidates(b, sb)))
        ideal = (sum(allowed(a, sa)) / 2 + sum(allowed(b, sb)) / 2) / 2 if legs[0][0] == "DH" else 0.0
        free = [v for v in both if v not in taken[pool(a, sa)] and v not in taken[pool(b, sb)]]
        if not free:
            lo_, hi_ = max(allowed(a, sa)[0], allowed(b, sb)[0]), min(allowed(a, sa)[1], allowed(b, sb)[1])
            free = [_gap_value(lo_, hi_, taken[pool(a, sa)] | taken[pool(b, sb)])]
        v = min(free, key=lambda q: (abs(q - ideal), q))
        slot[(k, 0)] = slot[(k, 1)] = v
        taken[pool(a, sa)].add(v)
        taken[pool(b, sb)].add(v)

    per_side: dict[tuple, list] = defaultdict(list)
    for k, p in paths.items():
        if k in direct:
            continue
        a, b = _ends_of(k, paths, cells)
        for end, (n, side, other) in enumerate(((a, p["src_side"], b), (b, p["dst_side"], a))):
            ox, oy = centre[other]
            if other == n:
                ox, oy = ox + (1 if end else -1), oy + (1 if end else -1)
            key_v = oy if side in ("right", "left") else ox
            per_side[(n, side)].append((key_v, k, end))
    for (n, side), lst in sorted(per_side.items()):
        lst.sort()
        lo, hi = allowed(n, side)
        cands = candidates(n, side)
        cx, cy = centre[n]
        span_lo, span_hi = (lo, hi)
        m = len(lst)
        for q, (_, k, end) in enumerate(lst):
            ideal = span_lo + (q + 1) * (span_hi - span_lo) / (m + 1)
            free = [v for v in cands if v not in taken[pool(n, side)]]
            if not free:                          # more ends than slots: the widest free gap
                free = [_gap_value(lo, hi, taken[pool(n, side)])]
            v = min(free, key=lambda z: (abs(z - ideal), z))
            slot[(k, end)] = v
            taken[pool(n, side)].add(v)
    return slot


def _ends_of(k, paths, cells):
    return paths[k]["_a"], paths[k]["_b"]


def _side_point(side, bx, by, bw, bh, off, col_centre):
    if side == "right":
        return bx + bw, by + off
    if side == "left":
        return bx, by + off
    if side == "bottom":
        return col_centre + off, by + bh
    return col_centre + off, by


def _track_coord(g, kind, gi, t, n):
    if kind == "V":
        return g.gx[gi] + g.gw[gi] / 2 + (t - (n - 1) / 2) * T
    return g.gy[gi] + g.gh[gi] / 2 + (t - (n - 1) / 2) * T


def _polyline(p, k, track, n_tracks, slot, g, boxes, cells):
    a, b = p["_a"], p["_b"]
    ax, ay, aw, ah = boxes[a]
    bx, by, bw, bh = boxes[b]
    ca, cb = cells[a], cells[b]
    acx = g.colx[ca[0]] + g.cw[ca[0]] / 2
    bcx = g.colx[cb[0]] + g.cw[cb[0]] / 2
    offa = slot[(k, 0)] - (0 if p["src_side"] in ("top", "bottom") else 0)
    p0 = _side_point(p["src_side"], ax, g.rowy[ca[1]], aw, ah, offa, acx)
    p1 = _side_point(p["dst_side"], bx, g.rowy[cb[1]], bw, bh, slot[(k, 1)], bcx)
    if p["src_side"] in ("bottom",):
        p0 = (p0[0], ay + ah)
    if p["dst_side"] in ("bottom",):
        p1 = (p1[0], by + bh)
    legs = p["legs"]
    if legs[0][0] in ("DH", "DV"):
        return [p0, p1]
    pts = [p0]
    x, y = p0
    for j, leg in enumerate(legs):
        kind, gi = leg[0], leg[1]
        c = _track_coord(g, kind, gi, track[(k, j)], n_tracks[(kind, gi)])
        if kind == "V":
            x = c
        else:
            y = c
        pts.append((x, y))
    last = legs[-1][0]
    pts.append((x, p1[1]) if last == "V" else (p1[0], y))
    pts.append(p1)
    return _simplify(pts)


def _simplify(pts):
    out = []
    for p in pts:
        if out and abs(out[-1][0] - p[0]) < 1e-6 and abs(out[-1][1] - p[1]) < 1e-6:
            continue
        out.append(p)
    q = [out[0]]
    for i in range(1, len(out) - 1):
        a, b, c = q[-1], out[i], out[i + 1]
        if (abs(a[0] - b[0]) < 1e-6 and abs(b[0] - c[0]) < 1e-6) or (abs(a[1] - b[1]) < 1e-6 and abs(b[1] - c[1]) < 1e-6):
            continue
        q.append(b)
    if len(out) > 1:
        q.append(out[-1])
    return q


# =================================================================================================== labels
def _rect_hits(r, o, gap=LABEL_GAP):
    return not (r[0] + r[2] + gap <= o[0] or o[0] + o[2] + gap <= r[0] or
                r[1] + r[3] + gap <= o[1] or o[1] + o[3] + gap <= r[1])


def _seg_hits_rect(p, q, r):
    x1, x2 = sorted((p[0], q[0]))
    y1, y2 = sorted((p[1], q[1]))
    return not (x2 < r[0] or x1 > r[0] + r[2] or y2 < r[1] or y1 > r[1] + r[3])


def _label_candidates(pts, w, h):
    segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(abs(q[0] - p[0]) + abs(q[1] - p[1]) for p, q in segs) or 1.0
    out, run = [], 0.0
    for i, (p, q) in enumerate(segs):
        length = abs(q[0] - p[0]) + abs(q[1] - p[1])
        horizontal = abs(p[1] - q[1]) < 1e-6
        for f in (0.5, 0.35, 0.65, 0.2, 0.8):
            mx, my = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
            along = abs(run + length * f - total / 2)
            if horizontal:
                if length < w + 8:
                    continue
                out.append((along, (mx - w / 2, my - h - 3, w, h)))
                out.append((along + 5, (mx - w / 2, my + 3, w, h)))
                out.append((along + 25, (mx - w / 2, my - h / 2, w, h)))
            else:
                if length < h + 8:
                    continue
                out.append((along + 10, (mx - w / 2, my - h / 2, w, h)))
                out.append((along + 15, (mx + 5, my - h / 2, w, h)))
                out.append((along + 15, (mx - w - 5, my - h / 2, w, h)))
        run += length
    return out


def _place_labels(labels, lines, boxes):
    placed, failed = {}, []
    segs = {k: [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)] for k, pts in lines.items()}
    order = sorted((k for k in labels if k in lines), key=lambda k: (-labels[k][0], k))
    for k in order:
        w, h = labels[k]
        best = None
        for score, r in _label_candidates(lines[k], w, h):
            if any(_rect_hits(r, (bx, by, bw, bh)) for bx, by, bw, bh in boxes.values()):
                continue
            if any(_rect_hits(r, (o["x"], o["y"], o["w"], o["h"])) for o in placed.values()):
                continue
            s = score + 30 * sum(1 for k2, ss in segs.items() if k2 != k for p, q in ss if _seg_hits_rect(p, q, r))
            if best is None or s < best[0]:
                best = (s, r)
        if best is None:
            failed.append(k)
        else:
            x, y, w2, h2 = best[1]
            placed[k] = {"x": x, "y": y, "w": w2, "h": h2}
    return placed, failed


def _widen(p, size, pts, g, extra_v, extra_h):
    w, h = size
    legs = p["legs"]
    if legs[0][0] == "DH":
        _, r, lo, hi = legs[0]
        extra_v[lo + 1] = max(extra_v[lo + 1], extra_v[lo + 1] + w + 12 - (abs(pts[-1][0] - pts[0][0])))
        return
    if legs[0][0] == "DV":
        _, c, lo, hi = legs[0]
        extra_h[lo + 1] = max(extra_h[lo + 1], extra_h[lo + 1] + h + 12 - abs(pts[-1][1] - pts[0][1]))
        return
    hs = [leg for leg in legs if leg[0] == "H"]
    if hs:
        extra_h[hs[0][1]] += h + 8
    else:
        extra_v[legs[0][1]] += w + 12


def _free_spot(size, pts, boxes, placed):
    w, h = size
    mid = pts[len(pts) // 2]
    for radius in range(0, 4000, 12):
        for dx, dy in ((radius, 0), (0, radius), (-radius, 0), (0, -radius), (radius, radius), (-radius, radius),
                       (radius, -radius), (-radius, -radius)):
            r = (mid[0] + dx - w / 2, mid[1] + dy - h / 2, w, h)
            if r[0] < 0 or r[1] < 0:
                continue
            if any(_rect_hits(r, b) for b in boxes.values()):
                continue
            if any(_rect_hits(r, (o["x"], o["y"], o["w"], o["h"])) for o in placed.values()):
                continue
            return {"x": r[0], "y": r[1], "w": w, "h": h, "leader": True}
    return {"x": 0.0, "y": 0.0, "w": w, "h": h, "leader": True}


def overlaps(a: dict, b: dict, gap: float = 0.0) -> bool:
    return not (a["x"] + a["w"] + gap <= b["x"] or b["x"] + b["w"] + gap <= a["x"] or
                a["y"] + a["h"] + gap <= b["y"] or b["y"] + b["h"] + gap <= a["y"])
