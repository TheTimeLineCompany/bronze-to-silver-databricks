"""HTML shells: a modelling-tool workspace for diagrams, and a document page for ontology, profiling and the index.

Self-contained: inline CSS and JS, no external scripts or fonts (works on a Databricks workspace without a CDN).
"""
from __future__ import annotations

import json

from . import theme
from .diagram import e

BASE_CSS = """
* { box-sizing:border-box; }
html, body { margin:0; }
body { background:var(--bg); color:var(--text); font:14px/1.5 -apple-system,"Segoe UI",Roboto,Arial,sans-serif; }
code, .mono { font:12.5px ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace; }
code { background:var(--code-bg); padding:1px 5px; border-radius:4px; }
button, select { font:inherit; color:var(--text); background:var(--card); border:1px solid var(--border);
  border-radius:7px; padding:4px 10px; cursor:pointer; }
button:hover { border-color:var(--primary); }
button[aria-pressed=true] { background:var(--code-bg); }
input[type=search] { font:inherit; color:var(--text); background:var(--card); border:1px solid var(--border);
  border-radius:7px; padding:6px 10px; width:100%; }
.tag { display:inline-block; font:600 11px/1 ui-monospace,Consolas,monospace; padding:3px 6px; border-radius:5px;
  margin-right:4px; vertical-align:1px; }
.tag.pk { color:var(--pk); background:var(--pk-bg); } .tag.fk { color:var(--fk); background:var(--fk-bg); }
.tag.bk { color:var(--bk); background:var(--bk-bg); }
.st { font-size:12px; font-weight:600; white-space:nowrap; }
.st.known { color:var(--known-mark); } .st.assumed { color:var(--assumed-mark); } .st.unknown { color:var(--unknown-mark); }
.st.assumed::before { content:"◆ "; } .st.unknown::before { content:"? "; } .st.known::before { content:"● "; }
table.rep { width:100%; border-collapse:collapse; font-size:13.5px; background:var(--card); }
table.rep th, table.rep td { text-align:left; padding:7px 10px; border-bottom:1px solid var(--border); vertical-align:top; }
table.rep th { font-size:11.5px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); position:sticky; top:0;
  background:var(--card); }
table.rep td:first-child { font:600 12.5px ui-monospace,Consolas,monospace; white-space:nowrap; }
.muted { color:var(--muted); }
a { color:var(--primary); }
"""

DIAGRAM_CSS = """
/* diagram */
svg.dg text { font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace; }
.node .body { fill:var(--card); stroke:var(--box-stroke); stroke-width:1.3; }
.node .head { fill:var(--head); }
.node .title { fill:var(--head-text); font-size:13px; font-weight:700; }
.node.st-assumed .body { stroke:var(--assumed-stroke); stroke-dasharray:6 3; fill:var(--fill-assumed); stroke-width:1.6; }
.node.st-assumed .head { fill:var(--head-assumed); }
.node.st-unknown .body { stroke:var(--unknown-stroke); stroke-dasharray:4 3; fill:var(--fill-unknown); stroke-width:2; }
.node.st-unknown .head { fill:var(--head-unknown); }
.node .divider { stroke:var(--divider); stroke-width:1; }
.node .rowbg { fill:transparent; }
.node .cn { fill:var(--col-text); font-size:12px; }
.node .ct { fill:var(--type-text); font-size:12px; }
.node .note { font-size:11px; font-weight:600; }
.node .n-assumed { fill:var(--assumed-mark); } .node .n-unknown { fill:var(--unknown-mark); } .node .n-known { fill:var(--type-text); }
.node .col.st-unknown .cn { fill:var(--unknown-mark); }
.chip.c-pk { fill:var(--pk-bg); } .chip-t.t-pk { fill:var(--pk); }
.chip.c-fk { fill:var(--fk-bg); } .chip-t.t-fk { fill:var(--fk); }
.chip.c-bk { fill:var(--bk-bg); } .chip-t.t-bk { fill:var(--bk); }
.chip-t { font-size:10.5px; font-weight:700; }
.node.concept .cn, .node.silver .cn, .node.bronze .cn { fill:var(--type-text); }
.node.bronze .head { fill:var(--muted); }
.node.card .bar { fill:var(--known-mark); } .node.card.st-assumed .bar { fill:var(--assumed-mark); }
.node.card.st-unknown .bar { fill:var(--unknown-mark); }
.node .ctitle { fill:var(--text); font-size:13px; font-weight:700; } .node .cline { fill:var(--muted); font-size:12px; }
.node.app .body { fill:var(--app-bg); stroke:var(--app-bg); } .node.app .ctitle { fill:var(--app-text); }
.node.app .cline { fill:var(--app-text); }
.node .pill-b { fill:var(--card); stroke:var(--primary); stroke-width:1.6; } .node .pill-t { fill:var(--primary); font-size:13px; font-weight:700; }
.node { cursor:pointer; } .node:focus { outline:none; }
.node.sel .body, .node.sel .pill-b, .node:focus-visible .body { stroke:var(--hi); stroke-width:3; stroke-dasharray:none; }
.node .col.hl .rowbg { fill:var(--hi-bg); } .node .col.hl .cn { font-weight:700; }
.rel .ln { fill:none; stroke:var(--line); stroke-width:1.4; }
.rel .hit { fill:none; stroke:transparent; stroke-width:12; cursor:pointer; }
.rel .sym { fill:none; stroke:var(--line); stroke-width:1.4; } .rel .sym.fill { fill:var(--line); }
.rel .symc { fill:var(--canvas); stroke:var(--line); stroke-width:1.4; }
.rel.st-assumed .ln { stroke-dasharray:7 4; } .rel.st-unknown .ln { stroke:var(--unknown-stroke); stroke-dasharray:4 3; }
.rel.st-unknown .sym { stroke:var(--unknown-stroke); } .rel.st-unknown .sym.fill { fill:var(--unknown-stroke); }
.rel.st-unknown .symc { stroke:var(--unknown-stroke); }
.rel.on .ln, .rel:hover .ln { stroke:var(--hi); stroke-width:2.6; } .rel.on .sym, .rel:hover .sym { stroke:var(--hi); stroke-width:2; }
.rel.on .sym.fill, .rel:hover .sym.fill { fill:var(--hi); } .rel.on .symc, .rel:hover .symc { stroke:var(--hi); }
.lbl rect { fill:var(--label-bg); stroke:var(--border); } .lbl text { fill:var(--label-text); font-size:11px; }
.lbl.st-unknown rect { stroke:var(--unknown-stroke); } .lbl.st-assumed rect { stroke:var(--assumed-stroke); stroke-dasharray:3 2; }
.lbl.on rect { stroke:var(--hi); stroke-width:2; } .lbl .leader { stroke:var(--border); stroke-dasharray:2 2; }
.lane rect { stroke:var(--border); } .lane.l0 rect { fill:var(--lane-a); } .lane.l1 rect { fill:var(--lane-b); }
.lane text { fill:var(--lane-text); font:700 12.5px -apple-system,"Segoe UI",Roboto,Arial,sans-serif !important; }
.coltitle { fill:var(--muted); font:700 12px -apple-system,"Segoe UI",Arial,sans-serif !important; text-transform:uppercase; letter-spacing:.06em; }
.dim { opacity:.16; } .gone { display:none; }
"""

WS_CSS = """
body { height:100vh; display:flex; flex-direction:column; overflow:hidden; }
.top { display:flex; flex-wrap:wrap; align-items:center; gap:8px 14px; padding:8px 14px; background:var(--card);
  border-bottom:1px solid var(--border); }
.top h1 { font-size:17px; margin:0; color:var(--primary); }
.top .sub { color:var(--muted); font-size:12.5px; }
.tabs { display:flex; gap:2px; margin-left:auto; }
.tabs button { border-radius:7px 7px 0 0; }
.tabs button[aria-selected=true] { background:var(--head); color:var(--head-text); border-color:var(--head); }
.tools { display:flex; flex-wrap:wrap; align-items:center; gap:6px; padding:6px 14px; background:var(--bg);
  border-bottom:1px solid var(--border); }
.tools .sep { width:1px; height:22px; background:var(--border); margin:0 4px; }
.tools label { font-size:13px; color:var(--muted); }
#zoomv { min-width:52px; text-align:center; font-variant-numeric:tabular-nums; }
.ws { flex:1; display:flex; min-height:0; }
.explorer { width:250px; background:var(--card); border-right:1px solid var(--border); display:flex; flex-direction:column; min-height:0; }
.explorer .hd, .props .hd { font-size:11.5px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted);
  padding:10px 12px 6px; font-weight:600; }
.explorer .box { padding:0 12px 8px; }
.tree { overflow:auto; flex:1; padding:0 6px 10px; font-size:13px; }
.tree details { margin:2px 0; } .tree summary { cursor:pointer; padding:3px 6px; border-radius:5px; font-weight:600; }
.tree summary .n { color:var(--muted); font-weight:400; }
.tree a { display:block; padding:2px 6px 2px 20px; color:var(--text); text-decoration:none; border-radius:5px;
  font:12.5px ui-monospace,Consolas,monospace; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.tree a:hover { background:var(--code-bg); } .tree a.on { background:var(--hi-bg); color:var(--text); outline:1px solid var(--hi); }
.tree a.st-assumed::after { content:" ◆"; color:var(--assumed-mark); } .tree a.st-unknown::before { content:"? "; color:var(--unknown-mark); }
.filters { display:flex; flex-direction:column; gap:2px; font-size:13px; }
.areas { display:flex; flex-wrap:wrap; gap:4px; } .areas button { font-size:12px; padding:2px 8px; }
.canvas { flex:1; position:relative; min-width:0; background-color:var(--canvas);
  background-image:radial-gradient(var(--grid) 1px, transparent 1px); background-size:16px 16px; }
#svg { width:100%; height:100%; display:block; cursor:grab; user-select:none; }
#svg.panning { cursor:grabbing; }
.props { width:300px; background:var(--card); border-left:1px solid var(--border); overflow:auto; }
.props table { width:100%; border-collapse:collapse; font-size:12.5px; }
.props th { text-align:left; width:38%; color:var(--muted); font-weight:500; padding:4px 8px 4px 12px; vertical-align:top;
  border-bottom:1px solid var(--border); }
.props td { padding:4px 12px 4px 4px; border-bottom:1px solid var(--border); word-break:break-word;
  font:12px ui-monospace,Consolas,monospace; }
.props .hint { padding:4px 12px; color:var(--muted); font-size:13px; }
.props h3 { font:600 14px ui-monospace,Consolas,monospace; margin:6px 12px 8px; color:var(--primary); word-break:break-all; }
.props ul { margin:4px 0 10px; padding-left:28px; font-size:12.5px; } .props li { margin:2px 0; cursor:pointer; }
.statusbar { display:flex; gap:18px; padding:4px 14px; font-size:12px; color:var(--muted); background:var(--card);
  border-top:1px solid var(--border); }
.mini { position:absolute; right:12px; bottom:12px; width:220px; height:150px; background:var(--card);
  border:1px solid var(--border); border-radius:8px; box-shadow:0 2px 8px rgba(0,0,0,.15); overflow:hidden; }
.mini svg { width:100%; height:100%; display:block; cursor:pointer; }
.mini .vp { fill:var(--hi); fill-opacity:.12; stroke:var(--hi); stroke-width:2; vector-effect:non-scaling-stroke; }
.legend { position:absolute; left:12px; bottom:12px; background:var(--card); border:1px solid var(--border);
  border-radius:8px; padding:8px 10px; font-size:12px; max-width:340px; box-shadow:0 2px 8px rgba(0,0,0,.12); }
.legend svg { vertical-align:middle; } .legend div { margin:3px 0; }
.legend.closed .body { display:none; } .legend .t { cursor:pointer; font-weight:600; }
.pane { flex:1; overflow:auto; padding:18px 22px 40px; }
.pane h2 { font-size:16px; margin:22px 0 8px; color:var(--primary); }
.pane pre { background:var(--card); border:1px solid var(--border); border-radius:8px; padding:12px; overflow:auto;
  font:12.5px ui-monospace,Consolas,monospace; }
[hidden] { display:none !important; }

@media print {
  .top .tabs, .tools, .explorer, .props, .statusbar, .mini, .legend .t { display:none !important; }
  body { height:auto; overflow:visible; } .ws { display:block; } .canvas { background:none; }
  #svg { height:auto; min-height:90vh; } .legend { position:static; box-shadow:none; }
}
@media (max-width: 860px) { .explorer, .props { display:none; } }
"""

DOC_CSS = """
main { max-width:1180px; margin:0 auto; padding:28px 16px 64px; }
h1 { font-size:25px; margin:0 0 4px; color:var(--primary); }
h2 { font-size:18px; margin:34px 0 10px; } h3 { font-size:15px; margin:0 0 6px; }
p.lead { color:var(--muted); margin:0 0 18px; }
.card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; }
.grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:12px; }
.tiles { display:grid; grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:10px; margin:10px 0 6px; }
.tile { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:10px 14px; }
.tile b { display:block; font-size:24px; color:var(--primary); font-variant-numeric:tabular-nums; }
.tile span { color:var(--muted); font-size:13px; }
.scroll { overflow-x:auto; border:1px solid var(--border); border-radius:12px; }
.bar { display:inline-block; width:90px; height:8px; background:var(--bar-bg); border-radius:4px; vertical-align:middle;
  overflow:hidden; margin-right:6px; } .bar i { display:block; height:100%; background:var(--bar); }
details.tbl { background:var(--card); border:1px solid var(--border); border-radius:12px; margin:10px 0; }
details.tbl > summary { cursor:pointer; padding:10px 14px; list-style:none; display:flex; flex-wrap:wrap; gap:6px 16px;
  align-items:baseline; } details.tbl > summary::-webkit-details-marker { display:none; }
details.tbl > summary b { font:700 14px ui-monospace,Consolas,monospace; color:var(--primary); }
details.tbl[open] > summary { border-bottom:1px solid var(--border); }
.pill { display:inline-block; font-size:12px; border:1px solid var(--border); border-radius:999px; padding:1px 9px; color:var(--muted); }
.pill.warn { color:var(--warn); border-color:var(--warn); } .pill.ok { color:var(--ok); border-color:var(--ok); }
a { color:var(--primary); } .links a { display:block; padding:10px 14px; border-bottom:1px solid var(--border); text-decoration:none; }
.links a:last-child { border-bottom:0; } .links a:hover { background:var(--code-bg); } .links small { color:var(--muted); }
button.theme { float:right; }
.toolbar { display:flex; gap:10px; align-items:center; margin:8px 0; } .toolbar input { max-width:360px; }
.card.diagram { padding:8px; overflow-x:auto; background:var(--canvas); } .card.diagram svg { display:block; width:100%; height:auto; min-width:760px; }
table.crud td.c { text-align:center; font-weight:700; } table.crud td.cC { color:var(--pk); background:var(--pk-bg); } table.crud td.cU { color:var(--fk); background:var(--fk-bg); }
table.crud th.v { writing-mode:vertical-rl; transform:rotate(180deg); white-space:nowrap; text-transform:none; letter-spacing:0; font:600 12px ui-monospace,Consolas,monospace; color:var(--text); }
"""


def _json(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False).replace("</", "<\\/")


def _report_html(report: list) -> str:
    out = []
    for sec in report:
        out.append(f"<h2>{e(sec['title'])}</h2><div class=\"scroll\"><table class=\"rep\"><thead><tr>" +
                   "".join(f"<th>{e(h)}</th>" for h in sec["head"]) + "</tr></thead><tbody>")
        for row in sec["rows"]:
            cells = []
            for c in row:
                if isinstance(c, dict):
                    cells.append(f'<td><span class="st {e(c["status"])}">{e(c["text"])}</span></td>')
                else:
                    cells.append(f"<td>{e(c)}</td>")
            out.append("<tr>" + "".join(cells) + "</tr>")
        out.append("</tbody></table></div>")
    return "".join(out)


LEGEND_IE = """<div class="legend" id="legend"><div class="t" id="legend-t">Legend ▾</div><div class="body">
<div><svg width="46" height="16"><path d="M2,8 H44 M32,2 V14 M37,2 V14" stroke="currentColor" fill="none"/></svg> exactly one (parent)</div>
<div><svg width="46" height="16"><path d="M2,8 H44 M44,1 L32,8 L44,15" stroke="currentColor" fill="none"/><circle cx="27" cy="8" r="4" fill="none" stroke="currentColor"/></svg> zero or many (child)</div>
<div><span class="tag pk">PK</span>primary key <span class="tag fk">FK</span>foreign key <span class="tag bk">BK</span>business key</div>
<div>square corners: independent table · rounded: dependent (its PK holds an FK)</div>
<div><svg width="46" height="10"><path d="M2,5 H44" stroke="currentColor" stroke-dasharray="7 4"/></svg> assumed (A-) · <span class="st unknown">unknown</span> red dashed (Q-)</div>
</div></div>"""

LEGEND_FLOW = """<div class="legend" id="legend"><div class="t" id="legend-t">Legend ▾</div><div class="body">
<div><svg width="46" height="12"><path d="M2,6 H36" stroke="currentColor"/><path d="M44,6 L34,1 L34,11 Z" fill="currentColor"/></svg> flow / dependency</div>
<div><svg width="46" height="10"><path d="M2,5 H44" stroke="currentColor" stroke-dasharray="7 4"/></svg> assumed (A-) · <span class="st unknown">unknown</span> red dashed (Q-)</div>
<div>coloured left edge: <span class="st known">known</span> <span class="st assumed">assumed</span> <span class="st unknown">unknown</span></div>
</div></div>"""


def diagram_page(*, title: str, subtitle: str, kind: str, built: dict, graph: dict, mermaid: str, page_id: str,
                 level_svgs: dict, back_link: str = "index.html") -> str:
    levels = built["levels"]
    first = levels[0]
    lay0 = first["layout"]
    level_select = ""
    if len(levels) > 1:
        level_select = ('<label for="level">Display</label><select id="level">' +
                        "".join(f'<option value="{e(l["key"])}">{e(l["title"])}</option>' for l in levels) +
                        '</select><span class="sep"></span>')
    areas = ""
    if built.get("subject_areas"):
        areas = ('<div class="hd">Subject areas</div><div class="box areas">' + "".join(
            f'<button class="grp" data-group="{e(g)}" aria-pressed="false">{e(g)} ({len(v)})</button>'
            for g, v in sorted(built["subject_areas"].items())) + "</div>")
    tree = []
    for g in built["explorer"]["groups"]:
        tree.append(f'<details open><summary>{e(g["name"])} <span class="n">({len(g["items"])})</span></summary>')
        for nid in g["items"]:
            st = first["specs"][nid]["status"] if nid in first["specs"] else "known"
            label = first["specs"].get(nid, {}).get("title", nid)
            shown = nid if kind in ("logical", "conceptual") else label
            tree.append(f'<a href="#" class="st-{st}" data-id="{e(nid)}" title="{e(label)}">{e(shown)}</a>')
        tree.append("</details>")
    rel_items = "".join(f'<a href="#" data-edge="{k}" class="st-{m["status"]}">{e(m["from"])} → {e(m["to"])}</a>'
                        for k, m in enumerate(built["edges"]))
    tree.append(f'<details><summary>Relationships <span class="n">({len(built["edges"])})</span></summary>{rel_items}</details>')
    groups_svg = "".join(f'<g class="lvl" id="lvl-{e(l["key"])}" data-level="{e(l["key"])}"'
                         f'{"" if i == 0 else " hidden"}>{level_svgs[l["key"]]}</g>' for i, l in enumerate(levels))
    viewdata = {
        "page": page_id, "kind": kind, "edges": built["edges"], "details": built["details"],
        "areas": built.get("subject_areas") or {},
        "levels": {l["key"]: {"w": l["layout"]["width"], "h": l["layout"]["height"],
                              "nodes": {n: [b["x"], b["y"], b["w"], b["h"], l["specs"][n]["port_top"]]
                                        for n, b in l["layout"]["nodes"].items()},
                              "edges": {str(x["edge"]): x["points"] for x in l["layout"]["edges"]},
                              "labels": {str(x["edge"]): [x["x"], x["y"], x["w"], x["h"]] for x in l["layout"]["labels"]}}
                   for l in levels},
    }
    n_nodes, n_edges = len(graph["nodes"]), len(graph["edges"])
    n_ass = sum(1 for s in first["specs"].values() if s["status"] == "assumed") + \
        sum(1 for m in built["edges"] if m["status"] == "assumed")
    n_unk = sum(1 for s in first["specs"].values() if s["status"] == "unknown") + \
        sum(1 for m in built["edges"] if m["status"] == "unknown")
    noun = {"logical": "tables", "conceptual": "business objects", "dependencies": "systems", "process": "steps",
            "mapping": "boxes"}.get(kind, "boxes")
    legend = LEGEND_IE if built.get("notation") == "ie" else LEGEND_FLOW
    big = n_nodes > 10
    if big:
        legend = legend.replace('class="legend"', 'class="legend closed"', 1)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>{theme.css_block()}{BASE_CSS}{WS_CSS}{DIAGRAM_CSS}</style></head>
<body>
<header class="top"><div><h1>{e(title)}</h1><div class="sub">{e(subtitle)} · generated from the model version, do not edit · <a href="{e(back_link)}">all review pages</a></div></div>
<nav class="tabs" role="tablist"><button role="tab" data-tab="diagram" aria-selected="true">Diagram</button><button role="tab" data-tab="report" aria-selected="false">Report</button><button role="tab" data-tab="mermaid" aria-selected="false">Mermaid</button></nav></header>
<div class="tools" id="tools">{level_select}<button id="zout" title="Zoom out (-)">−</button><span id="zoomv">100%</span><button id="zin" title="Zoom in (+)">+</button><button id="fit" title="Fit (F)">Fit</button><button id="z100">100%</button><span class="sep"></span><button id="reset" title="Put moved boxes back">Reset layout</button><button id="minib" aria-pressed="{'true' if big else 'false'}">Overview</button><span class="sep"></span><button id="theme">Dark / light</button><button id="print">Print</button></div>
<div class="ws" id="diagram">
<aside class="explorer"><div class="hd">Find</div><div class="box"><input type="search" id="search" placeholder="Table, column or label" aria-label="Search"></div>
<div class="hd">Show</div><div class="box filters"><label><input type="checkbox" class="sf" value="known" checked> <span class="st known">known</span></label><label><input type="checkbox" class="sf" value="assumed" checked> <span class="st assumed">assumed (A-)</span></label><label><input type="checkbox" class="sf" value="unknown" checked> <span class="st unknown">unknown (Q-)</span></label></div>
{areas}<div class="hd">{e(built["explorer"]["title"])}</div><nav class="tree" id="tree">{''.join(tree)}</nav></aside>
<div class="canvas" id="canvas"><svg id="svg" class="dg" viewBox="0 0 {lay0['width']} {lay0['height']}" role="img" aria-label="{e(title)}">{groups_svg}</svg>
<div class="mini" id="mini"{'' if big else ' hidden'}><svg id="minisvg" viewBox="0 0 {lay0['width']} {lay0['height']}"><use id="miniuse" href="#lvl-{e(first['key'])}"/><rect class="vp" id="vpr" x="0" y="0" width="0" height="0"/></svg></div>{legend}</div>
<aside class="props"><div class="hd">Properties</div><div id="props"><p class="hint">Click a box or a line. Drag a box to move it; the lines follow. Scroll to zoom, drag the background to pan.</p></div></aside>
</div>
<footer class="statusbar"><span>{n_nodes} {noun} · {n_edges} links</span><span>{n_ass} assumed · {n_unk} unknown</span><span id="sbsel"></span><span id="sbzoom" style="margin-left:auto"></span></footer>
<section class="pane" id="report" hidden>{_report_html(built["report"])}</section>
<section class="pane" id="mermaid" hidden><p class="muted">The exact Mermaid of this version: the accountability record. The diagram shows the same graph.</p><pre id="mermaid-source">{e(mermaid)}</pre></section>
<script type="application/json" id="graph">{_json(graph)}</script>
<script type="application/json" id="viewdata">{_json(viewdata)}</script>
<script>{WS_JS}</script>
</body></html>
"""


WS_JS = r"""
(function(){
const V = JSON.parse(document.getElementById('viewdata').textContent);
const svg = document.getElementById('svg'), mini = document.getElementById('minisvg');
const $ = s => document.querySelector(s), $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const lvlSel = $('#level');
let level = lvlSel ? lvlSel.value : Object.keys(V.levels)[0];
let L = V.levels[level];
let vb = [0, 0, L.w, L.h];
const store = {get(k){ try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch(e) { return null; } },
               set(k, v){ try { localStorage.setItem(k, JSON.stringify(v)); } catch(e) {} }};
const NS = svg.namespaceURI;
function cur(){ return document.getElementById('lvl-' + level); }

// ---------------------------------------------------------------- zoom and pan
function scale(){ const r = svg.getBoundingClientRect(); return Math.min(r.width / vb[2], r.height / vb[3]) || 1; }
function setVB(){ svg.setAttribute('viewBox', vb.join(' ')); const z = Math.round(scale() * 100) + '%';
  $('#zoomv').textContent = z; $('#sbzoom').textContent = 'zoom ' + z; const r = $('#vpr');
  r.setAttribute('x', vb[0]); r.setAttribute('y', vb[1]); r.setAttribute('width', vb[2]); r.setAttribute('height', vb[3]); }
function fit(){ const r = svg.getBoundingClientRect(); const k = Math.min(r.width / L.w, r.height / L.h);
  if (k > 1 && r.width) vb = [L.w / 2 - r.width / 2, L.h / 2 - r.height / 2, r.width, r.height]; else vb = [0, 0, L.w, L.h]; setVB(); }
function zoomBy(k, cx, cy){ if (cx === undefined) { cx = vb[0] + vb[2] / 2; cy = vb[1] + vb[3] / 2; }
  vb = [cx - (cx - vb[0]) * k, cy - (cy - vb[1]) * k, vb[2] * k, vb[3] * k]; setVB(); }
function toSvg(ev){ const r = svg.getBoundingClientRect(), s = scale();
  const ox = (r.width - vb[2] * s) / 2, oy = (r.height - vb[3] * s) / 2;
  return [vb[0] + (ev.clientX - r.left - ox) / s, vb[1] + (ev.clientY - r.top - oy) / s]; }
svg.addEventListener('wheel', ev => { ev.preventDefault(); const p = toSvg(ev); zoomBy(ev.deltaY > 0 ? 1.12 : 1 / 1.12, p[0], p[1]); }, {passive:false});
$('#zin').onclick = () => zoomBy(1 / 1.25); $('#zout').onclick = () => zoomBy(1.25); $('#fit').onclick = fit;
$('#z100').onclick = () => { const r = svg.getBoundingClientRect(); const c = [vb[0] + vb[2] / 2, vb[1] + vb[3] / 2];
  vb = [c[0] - r.width / 2, c[1] - r.height / 2, r.width, r.height]; setVB(); };
function centreOn(x, y){ vb[0] = x - vb[2] / 2; vb[1] = y - vb[3] / 2; setVB(); }

let drag = null;
svg.addEventListener('mousedown', ev => {
  const n = ev.target.closest('.node');
  const p = toSvg(ev);
  if (n) { const b = L.nodes[n.dataset.id]; drag = {node:n, id:n.dataset.id, start:p, orig:[b[0], b[1]], moved:false}; }
  else { drag = {pan:true, start:[ev.clientX, ev.clientY], vb0:vb.slice(), moved:false}; svg.classList.add('panning'); }
});
window.addEventListener('mousemove', ev => {
  if (!drag) return;
  if (drag.pan) { const s = scale(); const dx = (ev.clientX - drag.start[0]) / s, dy = (ev.clientY - drag.start[1]) / s;
    if (Math.abs(dx) + Math.abs(dy) > 2) drag.moved = true;
    vb[0] = drag.vb0[0] - dx; vb[1] = drag.vb0[1] - dy; setVB(); return; }
  const p = toSvg(ev); const dx = p[0] - drag.start[0], dy = p[1] - drag.start[1];
  if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 3) return;
  drag.moved = true; moveNode(drag.id, Math.round(drag.orig[0] + dx), Math.round(drag.orig[1] + dy));
});
window.addEventListener('mouseup', ev => {
  if (!drag) return;
  const d = drag; drag = null; svg.classList.remove('panning');
  if (d.node && d.moved) { saveMoves(); return; }
  if (d.node) { select(d.id); return; }
  if (!d.moved) { const r = ev.target.closest('.rel,.lbl'); if (r) selectEdge(+r.dataset.edge); else clearSel(); }
});

// ---------------------------------------------------------------- moving boxes; lines follow
const ORIG = JSON.parse(JSON.stringify(V.levels));
function sym(p, q, kind){
  const dx = q[0] - p[0], dy = q[1] - p[1], n = Math.hypot(dx, dy) || 1, ux = dx / n, uy = dy / n, vx = -uy, vy = ux;
  const at = (a, b) => (p[0] + ux * a + vx * b).toFixed(1) + ',' + (p[1] + uy * a + vy * b).toFixed(1);
  if (kind === 'one') return {d:'M' + at(7, -6) + ' L' + at(7, 6) + ' M' + at(12, -6) + ' L' + at(12, 6)};
  if (kind === 'many') return {d:'M' + at(0, -7) + ' L' + at(12, 0) + ' L' + at(0, 7) + ' M' + at(0, 0) + ' L' + at(12, 0),
                               c:[p[0] + ux * 17, p[1] + uy * 17]};
  if (kind === 'arrow') return {d:'M' + at(0, 0) + ' L' + at(10, -5) + ' L' + at(10, 5) + ' Z', fill:true};
  return null;
}
function clamp(v, lo, hi){ return Math.max(lo, Math.min(hi, v)); }
function route(a, b, self){
  const A = {x:a[0], y:a[1], w:a[2], h:a[3], t:a[4]}, B = {x:b[0], y:b[1], w:b[2], h:b[3], t:b[4]};
  if (self) { const x = A.x + A.w, y = A.y + Math.max(A.t + 10, A.h * 0.55), bx = A.x + A.w * 0.65;
    return [[x, y], [x + 26, y], [x + 26, A.y + A.h + 26], [bx, A.y + A.h + 26], [bx, A.y + A.h]]; }
  const ylo = Math.max(A.y + A.t + 7, B.y + B.t + 7), yhi = Math.min(A.y + A.h - 7, B.y + B.h - 7);
  if (B.x >= A.x + A.w + 30 || A.x >= B.x + B.w + 30) {
    const ab = B.x >= A.x + A.w; const x1 = ab ? A.x + A.w : A.x, x2 = ab ? B.x : B.x + B.w;
    if (ylo <= yhi) { const y = (ylo + yhi) / 2; return [[x1, y], [x2, y]]; }
    const y1 = clamp(B.y + B.h / 2, A.y + A.t + 7, A.y + A.h - 7), y2 = clamp(A.y + A.h / 2, B.y + B.t + 7, B.y + B.h - 7);
    const xm = (x1 + x2) / 2; return [[x1, y1], [xm, y1], [xm, y2], [x2, y2]]; }
  if (B.y >= A.y + A.h + 30 || A.y >= B.y + B.h + 30) {
    const ab = B.y >= A.y + A.h; const y1 = ab ? A.y + A.h : A.y, y2 = ab ? B.y : B.y + B.h;
    const xlo = Math.max(A.x + 10, B.x + 10), xhi = Math.min(A.x + A.w - 10, B.x + B.w - 10);
    if (xlo <= xhi) { const x = (xlo + xhi) / 2; return [[x, y1], [x, y2]]; }
    const x1 = clamp(B.x + B.w / 2, A.x + 10, A.x + A.w - 10), x2 = clamp(A.x + A.w / 2, B.x + 10, B.x + B.w - 10);
    const ym = (y1 + y2) / 2; return [[x1, y1], [x1, ym], [x2, ym], [x2, y2]]; }
  const xr = Math.max(A.x + A.w, B.x + B.w) + 30;
  const y1 = A.y + Math.max(A.t + 10, A.h / 2), y2 = B.y + Math.max(B.t + 10, B.h / 2);
  return [[A.x + A.w, y1], [xr, y1], [xr, y2], [B.x + B.w, y2]];
}
function drawEdge(k, pts){
  const g = cur().querySelector('.rel[data-edge="' + k + '"]'); if (!g) return;
  const d = 'M' + pts.map(p => p[0] + ',' + p[1]).join(' L');
  g.querySelector('.ln').setAttribute('d', d); g.querySelector('.hit').setAttribute('d', d);
  const box = g.querySelector('.syms'); box.innerHTML = '';
  const ends = V.edges[k].ends || ['none', 'none'];
  [[pts[0], pts[1], ends[0]], [pts[pts.length - 1], pts[pts.length - 2], ends[1]]].forEach(([p, q, kind]) => {
    const s = sym(p, q, kind); if (!s) return;
    const path = document.createElementNS(NS, 'path'); path.setAttribute('class', 'sym' + (s.fill ? ' fill' : ''));
    path.setAttribute('d', s.d); box.appendChild(path);
    if (s.c) { const c = document.createElementNS(NS, 'circle'); c.setAttribute('class', 'symc'); c.setAttribute('r', 4);
      c.setAttribute('cx', s.c[0].toFixed(1)); c.setAttribute('cy', s.c[1].toFixed(1)); box.appendChild(c); } });
  L.edges[k] = pts;
  const lab = cur().querySelector('.lbl[data-edge="' + k + '"]');
  if (lab && L.labels[k]) { let best = 0, bi = 0; for (let i = 0; i < pts.length - 1; i++) {
      const len = Math.abs(pts[i + 1][0] - pts[i][0]) + Math.abs(pts[i + 1][1] - pts[i][1]); if (len > best) { best = len; bi = i; } }
    const p = pts[bi], q = pts[bi + 1], w = L.labels[k][2], h = L.labels[k][3];
    const mx = (p[0] + q[0]) / 2, my = (p[1] + q[1]) / 2, horiz = Math.abs(p[1] - q[1]) < 1;
    const x = horiz ? mx - w / 2 : mx + 5, y = horiz ? my - h - 3 : my - h / 2;
    const r = lab.querySelector('rect'), t = lab.querySelector('text');
    r.setAttribute('x', x); r.setAttribute('y', y); t.setAttribute('x', x + 6); t.setAttribute('y', y + 13);
    const ld = lab.querySelector('.leader'); if (ld) ld.remove(); }
}
function moveNode(id, x, y){
  x = Math.max(4, x); y = Math.max(4, y);
  const b = L.nodes[id]; b[0] = x; b[1] = y;
  const n = cur().querySelector('.node[data-id="' + CSS.escape(id) + '"]'); n.setAttribute('transform', 'translate(' + x + ',' + y + ')');
  V.edges.forEach((m, k) => { if ((m.from === id || m.to === id) && L.nodes[m.from] && L.nodes[m.to])
    drawEdge(k, route(L.nodes[m.from], L.nodes[m.to], m.from === m.to)); });
  L.w = Math.max(L.w, x + b[2] + 40); L.h = Math.max(L.h, y + b[3] + 40); mini.setAttribute('viewBox', '0 0 ' + L.w + ' ' + L.h);
}
function key(){ return 'b2s-review:' + V.page + ':' + level; }
function saveMoves(){ const o = ORIG[level].nodes, moved = {};
  Object.keys(L.nodes).forEach(id => { if (L.nodes[id][0] !== o[id][0] || L.nodes[id][1] !== o[id][1]) moved[id] = [L.nodes[id][0], L.nodes[id][1]]; });
  store.set(key(), moved); }
function loadMoves(){ const m = store.get(key()); if (!m) return; Object.keys(m).forEach(id => { if (L.nodes[id]) moveNode(id, m[id][0], m[id][1]); }); }
$('#reset').onclick = () => { store.set(key(), null); const o = ORIG[level];
  Object.keys(o.nodes).forEach(id => { L.nodes[id] = o.nodes[id].slice();
    cur().querySelector('.node[data-id="' + CSS.escape(id) + '"]').setAttribute('transform', 'translate(' + o.nodes[id][0] + ',' + o.nodes[id][1] + ')'); });
  Object.keys(o.edges).forEach(k => drawEdge(+k, o.edges[k]));
  Object.keys(o.labels).forEach(k => { const lab = cur().querySelector('.lbl[data-edge="' + k + '"]'); if (!lab) return;
    const v = o.labels[k], r = lab.querySelector('rect'), t = lab.querySelector('text');
    r.setAttribute('x', v[0]); r.setAttribute('y', v[1]); t.setAttribute('x', v[0] + 6); t.setAttribute('y', v[1] + 13); });
  L.w = o.w; L.h = o.h; mini.setAttribute('viewBox', '0 0 ' + L.w + ' ' + L.h); fit(); };

// ---------------------------------------------------------------- selection and properties
const props = $('#props');
function esc(s){ return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;'}[c])); }
function row(k, v){ if (v === undefined || v === null || v === '') return ''; if (Array.isArray(v)) v = v.join(', ');
  else if (typeof v === 'object') v = JSON.stringify(v); return '<tr><th>' + esc(k) + '</th><td>' + esc(v) + '</td></tr>'; }
function clearSel(){ $$('.dim,.on,.sel,.hl').forEach(el => el.classList.remove('dim', 'on', 'sel', 'hl'));
  $$('#tree a.on').forEach(a => a.classList.remove('on')); $('#sbsel').textContent = ''; }
function select(id, centre){
  clearSel(); const near = new Set([id]); const links = [];
  V.edges.forEach((m, k) => { if (m.from === id || m.to === id) { near.add(m.from); near.add(m.to); links.push(k);
    $$('[data-edge="' + k + '"]', cur()).forEach(el => el.classList.add('on')); } });
  $$('.node', cur()).forEach(n => { if (!near.has(n.dataset.id)) n.classList.add('dim'); });
  $$('.rel,.lbl', cur()).forEach(el => { if (!el.classList.contains('on')) el.classList.add('dim'); });
  const n = cur().querySelector('.node[data-id="' + CSS.escape(id) + '"]'); if (n) n.classList.add('sel');
  $$('#tree a[data-id="' + CSS.escape(id) + '"]').forEach(a => { a.classList.add('on'); a.scrollIntoView({block:'nearest'}); });
  const d = V.details[id] || {}; const st = n ? n.dataset.status : 'known';
  let h = '<h3>' + esc(id) + '</h3><table>' + row('status', st);
  Object.keys(d).forEach(k => h += row(k.replace(/_/g, ' '), d[k])); h += '</table>';
  const cols = n ? $$('.col', n).map(c => c.dataset.col) : [];
  if (cols.length) h += '<div class="hd">Columns (' + cols.length + ')</div><ul>' + cols.map(c => '<li>' + esc(c) + '</li>').join('') + '</ul>';
  h += '<div class="hd">Links (' + links.length + ')</div><ul>' + links.map(k => { const m = V.edges[k];
    return '<li data-k="' + k + '">' + esc(m.from) + ' → ' + esc(m.to) + (m.cardinality ? ' (' + esc(m.cardinality) + ')' : '') +
      (m.text ? ': ' + esc(m.text) : '') + '</li>'; }).join('') + '</ul>';
  props.innerHTML = h; $$('li[data-k]', props).forEach(li => li.onclick = () => selectEdge(+li.dataset.k));
  $('#sbsel').textContent = 'selected: ' + id;
  if (centre && L.nodes[id]) { const b = L.nodes[id]; centreOn(b[0] + b[2] / 2, b[1] + b[3] / 2); }
}
function markCols(k, on){ const m = V.edges[k]; if (!m.fk_column) return;
  const c = cur().querySelector('.node[data-id="' + CSS.escape(m.from) + '"] .col[data-col="' + CSS.escape(m.fk_column) + '"]');
  if (c) c.classList.toggle('hl', on);
  $$('.node[data-id="' + CSS.escape(m.to) + '"] .col[data-pk]', cur()).forEach(c => c.classList.toggle('hl', on)); }
function selectEdge(k){
  clearSel(); const m = V.edges[k];
  $$('[data-edge="' + k + '"]', cur()).forEach(el => el.classList.add('on'));
  $$('.node', cur()).forEach(n => { if (n.dataset.id !== m.from && n.dataset.id !== m.to) n.classList.add('dim'); });
  $$('.rel,.lbl', cur()).forEach(el => { if (!el.classList.contains('on')) el.classList.add('dim'); });
  markCols(k, true);
  let h = '<h3>' + esc(m.from) + ' → ' + esc(m.to) + '</h3><table>' + row('status', m.status) + row('label', m.label) +
    row('FK column', m.fk_column) + row('cardinality', m.cardinality) + row('reads', m.reading) + row('Mermaid', m.mermaid) + '</table>';
  props.innerHTML = h; $('#sbsel').textContent = 'selected: ' + m.from + ' → ' + m.to;
}
$$('.rel,.lbl').forEach(el => { el.addEventListener('mouseenter', () => markCols(+el.dataset.edge, true));
  el.addEventListener('mouseleave', () => { if (!el.classList.contains('on')) markCols(+el.dataset.edge, false); }); });
$$('.node').forEach(n => n.addEventListener('keydown', ev => { if (ev.key === 'Enter') select(n.dataset.id); }));
$$('#tree a[data-id]').forEach(a => a.onclick = ev => { ev.preventDefault(); select(a.dataset.id, true); });
$$('#tree a[data-edge]').forEach(a => a.onclick = ev => { ev.preventDefault(); selectEdge(+a.dataset.edge);
  const p = L.edges[a.dataset.edge]; if (p) { const q = p[Math.floor(p.length / 2)]; centreOn(q[0], q[1]); } });
document.addEventListener('keydown', ev => { if (ev.target.tagName === 'INPUT') return;
  if (ev.key === 'Escape') clearSel(); if (ev.key === '+' || ev.key === '=') zoomBy(1 / 1.25);
  if (ev.key === '-') zoomBy(1.25); if (ev.key === 'f' || ev.key === 'F') fit(); });

// ---------------------------------------------------------------- filters, subject areas, search
function applyFilters(){
  const on = new Set($$('.sf').filter(c => c.checked).map(c => c.value));
  const hidden = new Set(); $$('.grp[aria-pressed=true]').forEach(b => (V.areas[b.dataset.group] || []).forEach(t => hidden.add(t)));
  $$('.node').forEach(n => n.classList.toggle('gone', !on.has(n.dataset.status) || hidden.has(n.dataset.id)));
  $$('.rel,.lbl').forEach(el => { const m = V.edges[+el.dataset.edge];
    el.classList.toggle('gone', !on.has(el.dataset.status) || hidden.has(m.from) || hidden.has(m.to)); });
}
$$('.sf').forEach(c => c.addEventListener('change', applyFilters));
$$('.grp').forEach(b => b.onclick = () => { b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') === 'true' ? 'false' : 'true'); applyFilters(); });
$('#search').addEventListener('input', ev => { const q = ev.target.value.trim().toLowerCase(); clearSel();
  $$('#tree a[data-id]').forEach(a => a.hidden = q && !(a.dataset.id + ' ' + a.title).toLowerCase().includes(q));
  if (!q) return; $$('.node', cur()).forEach(n => n.classList.add((n.dataset.id + ' ' + n.textContent).toLowerCase().includes(q) ? 'sel' : 'dim')); });

// ---------------------------------------------------------------- levels, tabs, overview, theme, print
function setLevel(k){ level = k; L = V.levels[k];
  $$('.lvl').forEach(g => g.hidden = g.dataset.level !== k);
  $('#miniuse').setAttribute('href', '#lvl-' + k); mini.setAttribute('viewBox', '0 0 ' + L.w + ' ' + L.h);
  clearSel(); applyFilters(); loadMoves(); fit(); }
if (lvlSel) lvlSel.onchange = () => setLevel(lvlSel.value);
$$('.tabs button').forEach(t => t.onclick = () => { $$('.tabs button').forEach(b => b.setAttribute('aria-selected', b === t));
  const tab = t.dataset.tab; $('#diagram').hidden = tab !== 'diagram'; $('#tools').hidden = tab !== 'diagram';
  $('#report').hidden = tab !== 'report'; $('#mermaid').hidden = tab !== 'mermaid'; if (tab === 'diagram') setVB(); });
mini.addEventListener('click', ev => { const r = mini.getBoundingClientRect(); const s = Math.min(r.width / L.w, r.height / L.h);
  const ox = (r.width - L.w * s) / 2, oy = (r.height - L.h * s) / 2; centreOn((ev.clientX - r.left - ox) / s, (ev.clientY - r.top - oy) / s); });
$('#minib').onclick = () => { const b = $('#minib'), on = b.getAttribute('aria-pressed') !== 'true';
  b.setAttribute('aria-pressed', on); $('#mini').hidden = !on; };
$('#legend-t').onclick = () => $('#legend').classList.toggle('closed');
$('#theme').onclick = () => { const r = document.documentElement;
  const dark = r.dataset.theme ? r.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  r.dataset.theme = dark ? 'light' : 'dark'; };
$('#print').onclick = () => { fit(); window.print(); };
window.addEventListener('resize', setVB);
loadMoves(); fit();
})();
"""


def doc_page(*, title: str, lead: str, body: str, back_link: str | None = "index.html", script: str = "",
             diagrams: bool = False) -> str:
    back = f' · <a href="{e(back_link)}">all review pages</a>' if back_link else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>{theme.css_block()}{BASE_CSS}{DOC_CSS}{DIAGRAM_CSS if diagrams else ''}</style></head>
<body><main>
<button class="theme" id="theme" type="button">Dark / light</button>
<h1>{e(title)}</h1><p class="lead">{lead}{back}</p>
{body}
</main>
<script>
document.getElementById('theme').onclick = () => {{ const r = document.documentElement;
  const dark = r.dataset.theme ? r.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  r.dataset.theme = dark ? 'light' : 'dark'; }};
{script}
</script>
</body></html>
"""
