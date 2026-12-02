"""Diagrams for the five framework models, drawn like a data-modelling tool.

Logical model: tables with a header, key area (PK) above a line, other columns below, key chips (PK, FK, BK), data
types on the right, crow's-foot ends (IE notation), three display levels (tables only, keys, all columns).
Conceptual model: business objects with crow's-foot relationships and verb labels.
Dependencies, process (swimlanes per process) and mapping (business object -> silver <- bronze): cards and arrows.

The graph comes from the framework's Mermaid (b2s.models.parse_mermaid), so the page shows exactly what the .mmd
says; the model YAML adds the details (grain, keys, evidence ids) for the side panel and the report.
"""
from __future__ import annotations

import html as _html
import re

from . import engine

CW = 7.4          # width of one character, 12px monospace
CWB = 8.1         # 13px bold monospace (headers)
CWL = 6.8         # 11px monospace (labels)
HDR = 28.0
ROW = 20.0
PADX = 10.0
CHIP = 22.0
GUTTER = 84.0     # minimum space between rows and columns of boxes

_ER = {"1:1": "||--||", "1:N": "||--o{", "N:1": "}o--||", "N:M": "}o--o{"}
_CARD = re.compile(r"\b(1:1|1:N|N:1|N:M)\b")
WORD = {"1": "one", "N": "many", "M": "many"}


def e(s) -> str:
    return _html.escape(str(s), quote=True)


# ================================================================================================ node specs
def _status_of_label(label: str) -> str:
    if label.startswith("? "):
        return "unknown"
    return "assumed" if re.search(r"\(A-\d+\)", label) else "known"


def _col_rows(attrs, keys_only=False):
    """Rows of an entity box: PK rows first (key area), then the others."""
    pk, other = [], []
    for a in attrs:
        chips = list(a.get("keys") or [])
        comment = a.get("comment") or ""
        if "BK" in comment.split():
            chips.append("BK")
        note = comment.replace("BK", "").strip()
        st = "unknown" if note.startswith("?") else ("assumed" if "A-" in note else "known")
        row = {"col": a["name"], "name": ("? " if st == "unknown" else "") + a["name"], "type": a.get("type", ""),
               "chips": chips, "note": note.lstrip("? ").strip(), "status": st}
        if keys_only and not chips:
            continue
        (pk if "PK" in chips else other).append(row)
    return pk, other


def entity_spec(title: str, status: str, pk_rows: list, other_rows: list, *, dependent=False, style="entity") -> dict:
    rows = pk_rows + other_rows
    n_chips = max([len(r.get("chips") or []) for r in rows] + [0])
    chips_w = n_chips * (CHIP + 3)
    name_w = max([len(r["name"]) * CW for r in rows] + [0])
    type_w = max([len(r.get("type") or "") * CW for r in rows] + [0])
    note_w = max([(len(r["note"]) * CWL + 8) if r.get("note") else 0 for r in rows] + [0])
    w = max(len(title) * CWB + 2 * PADX, PADX + chips_w + name_w + (16 + type_w if type_w else 0) + note_w + PADX,
            150.0)
    divider = bool(pk_rows and other_rows)
    h = HDR + (len(rows) * ROW + 8 if rows else 0) + (4 if divider else 0)
    return {"style": style, "title": title, "status": status, "pk": pk_rows, "other": other_rows,
            "w": round(w, 1), "h": round(h, 1), "chips_w": chips_w, "name_w": name_w, "dependent": dependent,
            "port_top": HDR if rows else 0.0}


def card_spec(lines: list[str], status: str, style="card") -> dict:
    title, rest = lines[0], lines[1:]
    w = max([len(title) * CWB] + [len(l) * CW for l in rest]) + 2 * PADX + (6 if style == "card" else 0)
    h = 16 + 18 * len(lines) + (2 if rest else 0)
    if style == "pill":
        w, h = len(title) * CWB + 36, 34.0
    return {"style": style, "title": title, "lines": rest, "status": status, "w": round(max(w, 120.0), 1),
            "h": round(h, 1), "port_top": 0.0}


# ================================================================================================ per kind
def build(kind: str, model: dict, graph: dict) -> dict:
    """Levels (each a layout plus specs), edge facts, details per node, explorer groups and the report rows."""
    return globals()[f"_build_{kind}"](model, graph)


def _edge_status(ed: dict) -> str:
    if (ed.get("label") or "").startswith("? "):
        return "unknown"
    return "assumed" if ed.get("dashed") else "known"


def _er_meta(ed: dict) -> dict:
    card = ed.get("card")
    sym = _ER.get(card or "", "")
    if ed.get("dashed"):
        sym = sym.replace("--", "..")
    left, right = (card or "?:?").split(":")
    return {"cardinality": card, "mermaid": sym,
            "reading": f"{card} — {WORD.get(left, left)} {ed['from']}, {WORD.get(right, right)} {ed['to']}",
            "ends": ["many" if left in ("N", "M") else "one", "many" if right in ("N", "M") else "one"]}


def _build_logical(model, graph):
    tables = {t["name"]: t for t in model.get("tables") or []}
    rels = model.get("relationships") or []
    edges = []
    for k, ed in enumerate(graph["edges"]):
        r = rels[k] if k < len(rels) and rels[k]["from"] == ed["from"] and rels[k]["to"] == ed["to"] else {}
        meta = {"from": ed["from"], "to": ed["to"], "label": ed.get("label", ""), "status": _edge_status(ed),
                "fk_column": r.get("fk_column"), **_er_meta(ed)}
        meta["text"] = meta["label"]
        edges.append(meta)
    fk_cols = {}
    for m in edges:
        if m.get("fk_column"):
            fk_cols.setdefault(m["from"], set()).add(m["fk_column"])
    specs_by_level = {}
    for level, keys_only, none in (("entity", False, True), ("keys", True, False), ("all", False, False)):
        specs = {}
        for nid, n in graph["nodes"].items():
            t = tables.get(nid, {})
            st = t.get("status") or _status_of_label(n.get("label", nid))
            title = n.get("label") or nid
            pk, other = ([], []) if none else _col_rows(n.get("attrs", []), keys_only)
            pkset = {a["name"] for a in n.get("attrs", []) if "PK" in (a.get("keys") or [])}
            dependent = bool(pkset & fk_cols.get(nid, set()))
            specs[nid] = entity_spec(title, st, pk, other, dependent=dependent)
        specs_by_level[level] = specs
    groups = {nid: tables.get(nid, {}).get("business_object") for nid in graph["nodes"]}
    cells = engine.place_grid(list(graph["nodes"]), [(m["from"], m["to"]) for m in edges],
                              groups=groups if any(groups.values()) else None)
    levels = [_level(key, title, cells, specs_by_level[key], edges)
              for key, title in (("all", "All columns"), ("keys", "Keys only"), ("entity", "Tables only"))]
    details = {}
    for nid in graph["nodes"]:
        t = tables.get(nid, {})
        details[nid] = {k: t.get(k) for k in ("business_object", "data_class", "grain", "primary_key", "business_key",
                                              "status", "assumption", "question") if t.get(k)}
        details[nid]["columns"] = len(graph["nodes"][nid].get("attrs", []))
    explorer = _explorer(graph["nodes"], {n: (groups.get(n) or "(no business object)") for n in graph["nodes"]},
                         "Tables by business object")
    report = _report_logical(graph, tables, edges)
    return {"levels": levels, "edges": edges, "details": details, "explorer": explorer, "report": report,
            "subject_areas": _subject_areas(groups, len(graph["nodes"])), "notation": "ie"}


def _build_conceptual(model, graph):
    objects = {o["name"]: o for o in model.get("objects") or []}
    edges = []
    for ed in graph["edges"]:
        label = ed.get("label", "")
        m = _CARD.search(label)
        meta = {"from": ed["from"], "to": ed["to"], "label": label, "status": _edge_status(ed)}
        if m:
            meta.update(_er_meta({**ed, "card": m.group(1)}))
        meta["text"] = _CARD.sub("", label).replace("  ", " ").strip()
        edges.append(meta)
    levels_specs = {}
    for level in ("objects", "sources"):
        specs = {}
        for nid, n in graph["nodes"].items():
            o = objects.get(nid, {})
            st = n.get("status") or o.get("status") or "known"
            rows = [] if level == "objects" else [{"col": t, "name": t, "type": "", "chips": [], "note": "",
                                                   "status": "known"} for t in o.get("tables") or []]
            specs[nid] = entity_spec(n.get("label", nid), st, [], rows, style="concept")
        levels_specs[level] = specs
    cells = engine.place_grid(list(graph["nodes"]), [(m["from"], m["to"]) for m in edges])
    levels = [_level("objects", "Business objects", cells, levels_specs["objects"], edges),
              _level("sources", "With source tables", cells, levels_specs["sources"], edges)]
    details = {nid: {k: o.get(k) for k in ("status", "tables", "assumption", "question", "change_request") if o.get(k)}
               for nid, o in objects.items()}
    explorer = _explorer(graph["nodes"], {n: "Business objects" for n in graph["nodes"]}, "Objects")
    rows = [[nid, ", ".join(objects.get(nid, {}).get("tables") or []) or "none",
             _status_cell(graph["nodes"][nid].get("status", "known"), graph["nodes"][nid].get("label", ""))]
            for nid in graph["nodes"]]
    rel_rows = [[m["from"], m["text"], m.get("cardinality") or "", m["to"], _status_cell(m["status"], m["label"])]
                for m in edges]
    report = [{"title": "Business objects", "head": ["Object", "Source tables", "Status"], "rows": rows},
              {"title": "Relationships", "head": ["From", "Verb", "Cardinality", "To", "Status"], "rows": rel_rows}]
    return {"levels": levels, "edges": edges, "details": details, "explorer": explorer, "report": report,
            "subject_areas": {}, "notation": "ie"}


def _flow_edges(graph):
    out = []
    for ed in graph["edges"]:
        out.append({"from": ed["from"], "to": ed["to"], "label": ed.get("label", ""), "status": _edge_status(ed),
                    "text": ed.get("label", ""), "ends": ["none", "arrow" if ed.get("directed") else "none"]})
    return out


def _build_dependencies(model, graph):
    edges = _flow_edges(graph)
    specs = {}
    for nid, n in graph["nodes"].items():
        lines = str(n.get("label", nid)).split("<br/>")
        specs[nid] = card_spec(lines, n.get("status", "known"), style="app" if nid == "APP" else "card")
    cells = engine.place_grid(list(graph["nodes"]), [(m["from"], m["to"]) for m in edges], directed=True)
    levels = [_level("all", "Systems", cells, specs, edges)]
    systems = {s["id"]: s for s in model.get("systems") or []}
    details = {sid: {k: s.get(k) for k in ("relation", "gives", "status", "evidence", "assumption", "question")
                     if s.get(k)} for sid, s in systems.items()}
    explorer = _explorer(graph["nodes"], {n: ("Application" if n == "APP" else
                                              (systems.get(n, {}).get("relation") or "other").title())
                                          for n in graph["nodes"]}, "Systems")
    rows = [[s.get("name", sid), s.get("relation", ""), ", ".join(s.get("gives") or []),
             _status_cell(s.get("status", "known"), "")] for sid, s in systems.items()]
    report = [{"title": "Systems", "head": ["System", "Relation", "Gives", "Status"], "rows": rows}]
    return {"levels": levels, "edges": edges, "details": details, "explorer": explorer, "report": report,
            "subject_areas": {}, "notation": "flow"}


def _build_process(model, graph):
    edges = _flow_edges(graph)
    specs = {nid: card_spec(str(n.get("label", nid)).split("<br/>"), n.get("status", "known"))
             for nid, n in graph["nodes"].items()}
    lane_of = {nid: n.get("group") for nid, n in graph["nodes"].items() if n.get("group")}
    lane_order = list((graph.get("groups") or {}).keys())
    placed = engine.place_layered(list(graph["nodes"]), [(m["from"], m["to"]) for m in edges], lanes=lane_of,
                                  lane_order=lane_order)
    lanes = [{"id": l, "title": (graph.get("groups") or {}).get(l, l), "first": a, "last": b}
             for l, a, b in placed["lanes"]]
    levels = [_level("all", "Steps", placed["cells"], specs, edges, lanes=lanes)]
    details = {}
    for p in model.get("processes") or []:
        for st in p.get("steps") or []:
            details[st["id"]] = {"process": p.get("name"), **{k: st.get(k) for k in ("records", "status", "assumption",
                                                                                     "question") if st.get(k)}}
    explorer = _explorer(graph["nodes"], {n: (graph.get("groups") or {}).get(lane_of.get(n), "Other")
                                          for n in graph["nodes"]}, "Processes")
    rows = []
    for p in model.get("processes") or []:
        for st in p.get("steps") or []:
            rows.append([p.get("name", p["id"]), st.get("name", st["id"]), ", ".join(st.get("records") or []),
                         _status_cell(st.get("status", "known"), "")])
    report = [{"title": "Steps", "head": ["Process", "Step", "Records", "Status"], "rows": rows},
              {"title": "Flows", "head": ["From", "To", "Label", "Status"],
               "rows": [[m["from"], m["to"], m["label"], _status_cell(m["status"], m["label"])] for m in edges]}]
    return {"levels": levels, "edges": edges, "details": details, "explorer": explorer, "report": report,
            "subject_areas": {}, "notation": "flow"}


def _build_mapping(model, graph):
    edges = _flow_edges(graph)
    specs = {}
    fixed = {}
    for nid, n in graph["nodes"].items():
        lines = str(n.get("label", nid)).split("<br/>")
        if nid.startswith("bo_"):
            specs[nid] = card_spec(lines, n.get("status", "known"), style="pill")
            fixed[nid] = 0
        else:
            rows = [{"col": c, "name": c, "type": "", "chips": [], "note": "", "status": "known"} for c in lines[1:]]
            specs[nid] = entity_spec(lines[0], n.get("status", "known"), [], rows,
                                     style="silver" if nid.startswith("s_") else "bronze")
            fixed[nid] = 1 if nid.startswith("s_") else 2
    placed = engine.place_layered(list(graph["nodes"]), [(m["from"], m["to"]) for m in edges], fixed=fixed)
    titles = ["Business objects", "Silver", "Bronze"]
    levels = [_level("all", "Lineage", placed["cells"], specs, edges, col_titles=titles)]
    details = {}
    for l in model.get("links") or []:
        for nid in ("s_" + re.sub(r"[^A-Za-z0-9_]", "_", l["silver_table"]),
                    "b_" + re.sub(r"[^A-Za-z0-9_]", "_", l["bronze_table"])):
            d = details.setdefault(nid, {"links": []})
            d["links"].append(f"{l['bronze_table']} -> {l['silver_table']}: " +
                              ", ".join(f"{b} -> {s}" for b, s in zip(l["bronze_columns"], l["silver_columns"])))
    explorer = _explorer(graph["nodes"], {n: titles[fixed[n]] for n in graph["nodes"]}, "Layers")
    rows = [[l["silver_table"], l["bronze_table"],
             ", ".join(f"{b} → {s}" for b, s in zip(l["bronze_columns"], l["silver_columns"])),
             l.get("key_rule") or "", l.get("business_object") or "", _status_cell(l.get("status", "known"), "")]
            for l in model.get("links") or []]
    report = [{"title": "Links", "head": ["Silver table", "Bronze table", "Columns", "Key rule", "Business object",
                                          "Status"], "rows": rows}]
    return {"levels": levels, "edges": edges, "details": details, "explorer": explorer, "report": report,
            "subject_areas": {}, "notation": "flow"}


# ================================================================================================ layout + SVG
def _level(key, title, cells, specs, edges, *, lanes=None, col_titles=None) -> dict:
    sizes = {nid: (s["w"], s["h"]) for nid, s in specs.items()}
    labels = {k: (len(m["text"]) * CWL + 12, 18.0) for k, m in enumerate(edges) if m.get("text")}
    lay = engine.layout(cells, sizes, [(m["from"], m["to"]) for m in edges], labels=labels, min_gutter=GUTTER,
                        port_top={nid: s["port_top"] for nid, s in specs.items()},
                        left=engine.MARGIN + (34 if lanes else 0), top=engine.MARGIN + (30 if col_titles else 0))
    return {"key": key, "title": title, "layout": lay, "specs": specs, "lanes": lanes or [],
            "col_titles": col_titles or []}


def _chip(k, x, y):
    return (f'<rect class="chip c-{k.lower()}" x="{x}" y="{y - 12}" width="{CHIP}" height="15" rx="3"/>'
            f'<text class="chip-t t-{k.lower()}" x="{x + CHIP / 2}" y="{y - 1}" text-anchor="middle">{e(k)}</text>')


def node_svg(nid: str, s: dict, box: dict) -> str:
    x, y, w, h = box["x"], box["y"], box["w"], box["h"]
    st = s["status"]
    cls = f"node {s['style']} st-{st}" + (" dep" if s.get("dependent") else "")
    out = [f'<g class="{cls}" data-id="{e(nid)}" data-status="{st}" tabindex="0" transform="translate({x},{y})">']
    if s["style"] in ("entity", "concept", "silver", "bronze"):
        rx = 9 if s.get("dependent") or s["style"] == "concept" else 3
        out.append(f'<rect class="body" width="{w}" height="{h}" rx="{rx}"/>')
        out.append(f'<path class="head" d="{_top_rounded(w, HDR, rx, full=not (s["pk"] or s["other"]), h=h)}"/>')
        out.append(f'<text class="title" x="{PADX}" y="{HDR / 2 + 5}">{e(s["title"])}</text>')
        yy = HDR + 4
        rows = s["pk"] + s["other"]
        for i, r in enumerate(rows):
            if i == len(s["pk"]) and s["pk"] and s["other"]:
                out.append(f'<line class="divider" x1="0" x2="{w}" y1="{yy + 2}" y2="{yy + 2}"/>')
                yy += 4
            base = yy + ROW - 6
            pkattr = ' data-pk="1"' if "PK" in (r.get("chips") or []) else ""
            out.append(f'<g class="col st-{r["status"]}" data-col="{e(r["col"])}"{pkattr}>'
                       f'<rect class="rowbg" x="1" y="{yy}" width="{w - 2}" height="{ROW}"/>')
            cx = PADX
            for k in r.get("chips") or []:
                out.append(_chip(k, cx, base))
                cx += CHIP + 3
            nx = PADX + s["chips_w"]
            out.append(f'<text class="cn" x="{nx}" y="{base}">{e(r["name"])}</text>')
            tx = w - PADX
            if r.get("note"):
                out.append(f'<text class="note n-{r["status"]}" x="{tx}" y="{base}" text-anchor="end">{e(r["note"])}</text>')
                tx -= len(r["note"]) * CWL + 8
            if r.get("type"):
                out.append(f'<text class="ct" x="{tx}" y="{base}" text-anchor="end">{e(r["type"])}</text>')
            out.append("</g>")
            yy += ROW
    elif s["style"] == "pill":
        out.append(f'<rect class="pill-b" width="{w}" height="{h}" rx="{h / 2}"/>')
        out.append(f'<text class="pill-t" x="{w / 2}" y="{h / 2 + 5}" text-anchor="middle">{e(s["title"])}</text>')
    else:
        out.append(f'<rect class="body" width="{w}" height="{h}" rx="8"/>')
        if s["style"] == "card":
            out.append(f'<rect class="bar" x="0.75" y="0.75" width="5" height="{h - 1.5}" rx="2"/>')
        out.append(f'<text class="ctitle" x="{PADX + 6}" y="{24}">{e(s["title"])}</text>')
        for i, line in enumerate(s["lines"]):
            out.append(f'<text class="cline" x="{PADX + 6}" y="{24 + 18 * (i + 1)}">{e(line)}</text>')
    out.append(f"<title>{e(s['title'])}</title></g>")
    return "".join(out)


def _top_rounded(w, hh, rx, full, h):
    if full:
        return f"M{rx},0 H{w - rx} Q{w},0 {w},{rx} V{h - rx} Q{w},{h} {w - rx},{h} H{rx} Q0,{h} 0,{h - rx} V{rx} Q0,0 {rx},0 Z"
    return f"M{rx},0 H{w - rx} Q{w},0 {w},{rx} V{hh} H0 V{rx} Q0,0 {rx},0 Z"


def end_symbol(p, q, kind: str) -> tuple[str, tuple | None]:
    """Line-end symbol at box point p (q = next point along the line): path, and the circle of 'zero or many'.
    IE notation: one = two bars; many = crow's foot with a circle (zero or many); arrow for flows."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = (dx * dx + dy * dy) ** 0.5 or 1.0
    ux, uy = dx / n, dy / n
    vx, vy = -uy, ux

    def at(a, b):                                 # a along the line, b across it
        return f"{p[0] + ux * a + vx * b:.1f},{p[1] + uy * a + vy * b:.1f}"
    if kind == "one":
        return f"M{at(7, -6)} L{at(7, 6)} M{at(12, -6)} L{at(12, 6)}", None
    if kind == "many":
        c = (round(p[0] + ux * 17, 1), round(p[1] + uy * 17, 1))
        return f"M{at(0, -7)} L{at(12, 0)} L{at(0, 7)} M{at(0, 0)} L{at(12, 0)}", c
    if kind == "arrow":
        return f"M{at(0, 0)} L{at(10, -5)} L{at(10, 5)} Z", None
    return "", None


def _sym(p, q, kind):
    d, c = end_symbol(p, q, kind)
    out = f'<path class="sym{" fill" if kind == "arrow" else ""}" d="{d}"/>' if d else ""
    if c:
        out += f'<circle class="symc" cx="{c[0]}" cy="{c[1]}" r="4"/>'
    return out


def edge_svg(k: int, meta: dict, pts: list) -> str:
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    st = meta["status"]
    ends = meta.get("ends") or ["none", "none"]
    sym = _sym(pts[0], pts[1], ends[0]) + _sym(pts[-1], pts[-2], ends[1]) if len(pts) >= 2 else ""
    tip = meta.get("reading") or f"{meta['from']} → {meta['to']}"
    if meta.get("mermaid"):
        tip += f"   {meta['mermaid']}"
    if meta.get("label"):
        tip += "\n" + meta["label"]
    return (f'<g class="rel st-{st}" data-edge="{k}" data-from="{e(meta["from"])}" data-to="{e(meta["to"])}" '
            f'data-status="{st}"><path class="hit" d="{d}"/><path class="ln" d="{d}"/><g class="syms">{sym}</g>'
            f'<title>{e(tip)}</title></g>')


def label_svg(k: int, meta: dict, lab: dict, pts: list) -> str:
    st = meta["status"]
    lead = ""
    if lab.get("leader"):
        mx, my = pts[len(pts) // 2]
        lead = f'<line class="leader" x1="{lab["x"] + lab["w"] / 2}" y1="{lab["y"] + lab["h"] / 2}" x2="{mx}" y2="{my}"/>'
    return (f'<g class="lbl st-{st}" data-edge="{k}" data-status="{st}">{lead}<rect x="{lab["x"]}" y="{lab["y"]}" '
            f'width="{lab["w"]}" height="{lab["h"]}" rx="3"/><text x="{lab["x"] + 6}" y="{lab["y"] + 13}">'
            f'{e(meta["text"])}</text></g>')


def level_svg(level: dict, edges: list) -> str:
    lay = level["layout"]
    parts = []
    width = lay["width"]
    for i, lane in enumerate(level["lanes"]):
        gy = lay["gutters_y"]
        y0 = gy[lane["first"]][0] + gy[lane["first"]][1] / 2
        y1 = gy[lane["last"] + 1][0] + gy[lane["last"] + 1][1] / 2
        parts.append(f'<g class="lane l{i % 2}"><rect x="{engine.MARGIN / 2}" y="{y0}" width="{width - engine.MARGIN}" '
                     f'height="{y1 - y0}" rx="6"/><text transform="translate({engine.MARGIN / 2 + 21},{(y0 + y1) / 2}) '
                     f'rotate(-90)" text-anchor="middle">{e(lane["title"])}</text></g>')
    for i, t in enumerate(level["col_titles"]):
        if i < len(lay["cols"]):
            x, w = lay["cols"][i]
            parts.append(f'<text class="coltitle" x="{x + w / 2}" y="{engine.MARGIN + 6}" text-anchor="middle">{e(t)}</text>')
    pts = {ed["edge"]: ed["points"] for ed in lay["edges"]}
    parts += [edge_svg(k, edges[k], pts[k]) for k in sorted(pts)]
    parts += [node_svg(nid, level["specs"][nid], b) for nid, b in lay["nodes"].items()]
    parts += [label_svg(l["edge"], edges[l["edge"]], l, pts[l["edge"]]) for l in lay["labels"]]
    return "".join(parts)


# ================================================================================================ explorer, report
def _explorer(nodes, group_of, title):
    groups: dict[str, list] = {}
    for nid in nodes:
        groups.setdefault(group_of.get(nid) or "Other", []).append(nid)
    return {"title": title, "groups": [{"name": g, "items": sorted(v)} for g, v in sorted(groups.items())]}


def _subject_areas(groups, n):
    if n <= 25:
        return {}
    out: dict[str, list] = {}
    for nid, g in groups.items():
        out.setdefault(g or "(none)", []).append(nid)
    return out


def _status_cell(st, label):
    return {"status": st, "text": {"known": "known", "assumed": "assumed", "unknown": "unknown"}.get(st, st)}


def _report_logical(graph, tables, edges):
    rows = []
    for nid, n in graph["nodes"].items():
        t = tables.get(nid, {})
        fks = [f"{m['fk_column'] or m['label']} → {m['to']}" for m in edges if m["from"] == nid]
        rows.append([nid, f"{t.get('business_object') or ''} · {t.get('data_class') or ''}".strip(" ·"),
                     t.get("grain") or "", ", ".join(t.get("primary_key") or []),
                     ", ".join(t.get("business_key") or []), "; ".join(fks) or "none",
                     _status_cell(t.get("status", "known"), "")])
    rel = [[m["from"], m.get("fk_column") or "", m.get("cardinality") or "", m["to"], m["label"],
            _status_cell(m["status"], m["label"])] for m in edges]
    return [{"title": "Tables", "head": ["Table", "Business object · class", "Grain", "Primary key", "Business key",
                                         "Foreign keys (links)", "Status"], "rows": rows},
            {"title": "Relationships", "head": ["Child (holds FK)", "FK column", "Cardinality", "Parent", "Label",
                                                "Status"], "rows": rel}]
