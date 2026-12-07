"""One self-contained HTML page: summary, SME playbook, findings, 3NF entity cards, mapping coverage,
relationships and design decisions. No CDN, no external script; light and dark themes; prints cleanly.

Privacy: only names, counts and fill percentages. No min/max, no top values, no sample rows.
"""
from __future__ import annotations

import html
from collections import Counter, defaultdict

from .rules import rel_key


def e(x) -> str:
    return html.escape("" if x is None else str(x))


CSS = """
:root{--bg:#f1f5f9;--card:#fff;--text:#0f172a;--muted:#334155;--border:#cbd5e1;--code:#e2e8f0;--primary:#1e3a8a;
--head:#1e3a8a;--head-t:#fff;--pk:#7c2d12;--pk-bg:#fde68a;--fk:#1e3a8a;--fk-bg:#bfdbfe;--ak:#14532d;--ak-bg:#bbf7d0;
--high:#b91c1c;--high-bg:#fee2e2;--med:#9a3412;--med-bg:#ffedd5;--low:#334155;--low-bg:#e2e8f0;--ok:#166534;
--ok-bg:#dcfce7;--na-bg:#e2e8f0;--ne:#6b21a8;--ne-bg:#f3e8ff;--bar:#1e40af;--bar-bg:#e2e8f0}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#020617;--card:#0f172a;--text:#f1f5f9;
--muted:#cbd5e1;--border:#475569;--code:#1e293b;--primary:#bfdbfe;--head:#1d4ed8;--pk:#fde68a;--pk-bg:#422006;
--fk:#bfdbfe;--fk-bg:#172554;--ak:#bbf7d0;--ak-bg:#052e16;--high:#fca5a5;--high-bg:#450a0a;--med:#fdba74;
--med-bg:#431407;--low:#cbd5e1;--low-bg:#1e293b;--ok:#86efac;--ok-bg:#052e16;--na-bg:#1e293b;--ne:#e9d5ff;
--ne-bg:#3b0764;--bar:#93c5fd;--bar-bg:#1e293b}}
:root[data-theme=dark]{--bg:#020617;--card:#0f172a;--text:#f1f5f9;--muted:#cbd5e1;--border:#475569;--code:#1e293b;
--primary:#bfdbfe;--head:#1d4ed8;--pk:#fde68a;--pk-bg:#422006;--fk:#bfdbfe;--fk-bg:#172554;--ak:#bbf7d0;
--ak-bg:#052e16;--high:#fca5a5;--high-bg:#450a0a;--med:#fdba74;--med-bg:#431407;--low:#cbd5e1;--low-bg:#1e293b;
--ok:#86efac;--ok-bg:#052e16;--na-bg:#1e293b;--ne:#e9d5ff;--ne-bg:#3b0764;--bar:#93c5fd;--bar-bg:#1e293b}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;
background:var(--bg);color:var(--text)}a{color:var(--primary)}
header{background:var(--head);color:var(--head-t);padding:14px 22px;display:flex;gap:16px;align-items:center}
header h1{font-size:18px;margin:0;flex:1}header .meta{font-size:12px;opacity:.9}
header button{background:transparent;color:inherit;border:1px solid currentColor;border-radius:6px;padding:4px 10px;
cursor:pointer}
nav{display:flex;gap:2px;padding:0 22px;background:var(--card);border-bottom:1px solid var(--border);flex-wrap:wrap}
nav button{border:0;background:none;color:var(--muted);padding:10px 14px;font:inherit;cursor:pointer;
border-bottom:3px solid transparent}nav button[aria-selected=true]{color:var(--text);border-color:var(--primary);
font-weight:600}
main{padding:18px 22px;max-width:1500px}section{display:none}section.on{display:block}
h2{font-size:16px;margin:0 0 10px}h3{font-size:14px;margin:18px 0 8px}
.note{background:var(--card);border:1px solid var(--border);border-left:4px solid var(--med);padding:8px 12px;
border-radius:6px;margin:0 0 14px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-bottom:16px}
.tile{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:10px 12px}
.tile b{display:block;font-size:22px}.tile span{color:var(--muted);font-size:12px}
table.t{border-collapse:collapse;width:100%;background:var(--card);border:1px solid var(--border)}
.t th,.t td{border-bottom:1px solid var(--border);padding:6px 8px;text-align:left;vertical-align:top}
.t th{background:var(--code);font-size:12px;text-transform:uppercase;letter-spacing:.03em;color:var(--muted)}
code{background:var(--code);padding:0 4px;border-radius:4px;font-size:12px}
.chip{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;font-weight:600;white-space:nowrap}
.High{color:var(--high);background:var(--high-bg)}.Medium{color:var(--med);background:var(--med-bg)}
.Low{color:var(--low);background:var(--low-bg)}.Pass{color:var(--ok);background:var(--ok-bg)}
.Action{color:var(--high);background:var(--high-bg)}.NA{color:var(--muted);background:var(--na-bg)}
.NE{color:var(--ne);background:var(--ne-bg)}
.c-pk{color:var(--pk);background:var(--pk-bg)}.c-fk{color:var(--fk);background:var(--fk-bg)}
.c-ak{color:var(--ak);background:var(--ak-bg)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:14px;align-items:start}
.t td.st{white-space:nowrap}
.card{background:var(--card);border:1.5px solid var(--muted);border-radius:4px;break-inside:avoid}
.card.dep{border-radius:12px}.card h4{margin:0;padding:7px 10px;background:var(--head);color:var(--head-t);
font-size:13px;display:flex;justify-content:space-between;gap:8px}.card.dep h4{border-radius:10px 10px 0 0}
.card h4 small{font-weight:400;opacity:.9}
.card table{width:100%;border-collapse:collapse;font-size:12.5px}.card td{padding:3px 8px}
.card tr.sep td{border-bottom:1.5px solid var(--muted)}.card td.ty{color:var(--muted);font-family:ui-monospace,monospace}
.card td.nn{font-size:11px;color:var(--muted);width:28px}.card .foot{border-top:1px solid var(--border);padding:6px 10px;
font-size:12px;color:var(--muted)}
.bar{display:inline-block;width:80px;height:8px;background:var(--bar-bg);border-radius:4px;vertical-align:middle;
margin-right:6px;overflow:hidden}.bar i{display:block;height:100%;background:var(--bar)}
details{background:var(--card);border:1px solid var(--border);border-radius:6px;margin-bottom:8px}
summary{padding:8px 12px;cursor:pointer}details .t{border:0;border-top:1px solid var(--border)}
.muted{color:var(--muted)}.legend{font-size:12px;color:var(--muted);margin:6px 0 12px}
@media print{nav,header button{display:none}section{display:block!important;page-break-before:always}
body{background:#fff}}
"""

JS = """
(function(){var tabs=document.querySelectorAll('nav button');function show(id){tabs.forEach(function(b){
b.setAttribute('aria-selected',b.dataset.tab===id?'true':'false')});document.querySelectorAll('main section')
.forEach(function(s){s.classList.toggle('on',s.id===id)});try{location.hash=id}catch(_){}}
tabs.forEach(function(b){b.addEventListener('click',function(){show(b.dataset.tab)})});
var h=(location.hash||'').slice(1);show(document.getElementById(h)?h:tabs[0].dataset.tab);
document.getElementById('theme').addEventListener('click',function(){var r=document.documentElement;
var dark=r.dataset.theme?r.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
r.dataset.theme=dark?'light':'dark'});
document.querySelectorAll('a[data-go]').forEach(function(a){a.addEventListener('click',function(ev){
ev.preventDefault();show(a.dataset.go);var t=document.getElementById(a.getAttribute('href').slice(1));
if(t)t.scrollIntoView()})})})();
"""

STATUS_CLS = {"Pass": "Pass", "Action": "Action", "N/A": "NA", "Not evidenced": "NE"}
TABS = [("summary", "Summary"), ("playbook", "SME playbook"), ("findings", "Findings"), ("entities", "Entities (3NF)"),
        ("coverage", "Mapping coverage"), ("relationships", "Relationships"), ("decisions", "Design decisions")]


def chip(text, cls) -> str:
    return f'<span class="chip {e(cls)}">{e(text)}</span>'


def anchor(fid: str) -> str:
    return "f-" + "".join(ch if ch.isalnum() else "-" for ch in fid)


# ------------------------------------------------------------------ sections
def _summary(inp, data, pb) -> str:
    sev = Counter(f["severity"] for f in data["findings"])
    st = Counter(s["status"] for s in data["steps"])
    tiles = [(len((inp.logical or {}).get("tables", [])), "silver tables"),
             (len(data["relationships"]), "relationships"),
             (sev["High"], "High findings"), (sev["Medium"], "Medium findings"), (sev["Low"], "Low findings"),
             (st["Pass"], "steps Pass"), (st["Action"], "steps Action"),
             (st["Not evidenced"], "steps Not evidenced"), (st["N/A"], "steps N/A")]
    rows = "".join(f"<tr><td>{e(k)}</td><td><code>{e(v)}</code></td></tr>" for k, v in data["inputs"].items())
    rules = "".join(f"<tr><td><code>{e(k)}</code></td><td>{e(v['title'])}</td><td>"
                    f"{'checked ' + str(v['checked']) if v['state'] == 'checked' else 'waiting for ' + ', '.join(v['needs'])}"
                    f"</td><td>{sum(1 for f in data['findings'] if f['rule'] == k)}</td></tr>"
                    for k, v in data["rules"].items())
    draft = ('<p class="note">The playbook is a <b>draft</b> built from the modelling rules. Replace its steps with '
             'the agreed playbook (<code>playbooks/' + e(pb.get("name")) + '.yaml</code>).</p>'
             if data["playbook_draft"] else "")
    return (f'<section id="summary"><h2>Summary</h2>{draft}<div class="tiles">'
            + "".join(f"<div class=tile><b>{v}</b><span>{e(k)}</span></div>" for v, k in tiles)
            + f"</div><p>Profile <b>{e(data['profile'])}</b> · system code <code>{e(data['system'])}</code> · "
              f"built {e(data['built'])}</p><h3>Inputs (framework versions)</h3><table class=t><tr><th>Input</th>"
              f"<th>Version</th></tr>{rows}</table><h3>Rules</h3><table class=t><tr><th>Rule</th><th>What</th>"
              f"<th>State</th><th>Findings</th></tr>{rules}</table></section>")


def _playbook(data, pb) -> str:
    rows = []
    for s in data["steps"]:
        rec = s.get("recorded") or {}
        auto = f"auto: {s['auto']}" if s.get("auto") else "manual step"
        rec_txt = (f"<br><span class=muted>recorded by {e(rec.get('by'))} {e(rec.get('at'))}: "
                   f"“{e(rec.get('note'))}”</span>" if rec else "")
        miss = f"<br><span class=muted>waiting for {e(', '.join(s['missing']))}</span>" if s["missing"] else ""
        links = " ".join(f'<a href="#{anchor(fid)}" data-go="findings">{e(fid)}</a>' for fid in s["findings"])
        rows.append(f"<tr><td>{e(s['id'])}</td><td><b>{e(s['title'])}</b><br><span class=muted>{e(s['question'])}"
                    f"</span></td><td class=st>{chip(s['status'], STATUS_CLS[s['status']])}<br><span class=muted>{e(auto)}"
                    f"</span>{rec_txt}{miss}</td><td>{e(', '.join(s.get('rules') or []))}</td><td>{links}</td></tr>")
    return (f'<section id="playbook"><h2>{e(pb.get("title"))}</h2><p class=legend>Pass · Action (a High or Medium '
            f'finding) · N/A (nothing to check) · Not evidenced (input missing, or a manual step with no result). '
            f'A person records a result with <code>python -m b2s_standards mark</code>.</p><table class=t><tr>'
            f'<th>#</th><th>Step</th><th>Status</th><th>Rules</th><th>Findings</th></tr>{"".join(rows)}</table>'
            f'</section>')


def _findings(data) -> str:
    order = {"High": 0, "Medium": 1, "Low": 2}
    rows = "".join(
        f'<tr id="{anchor(f["id"])}"><td><code>{e(f["id"])}</code></td><td>{e(f["finding"])}</td><td>'
        + "<br>".join(e(x) for x in f["evidence"]) + f'</td><td>{e(f["impact"])}</td><td>'
        f'{chip(f["severity"], f["severity"])}</td><td>{e(f["action"])}</td><td>{e(f.get("owner") or "—")}</td>'
        f'<td>{e(f.get("closure") or "open")}</td></tr>'
        for f in sorted(data["findings"], key=lambda f: (order[f["severity"]], f["id"])))
    return ('<section id="findings"><h2>Findings</h2><p class=legend>Owner and closure are entered by a person '
            '(<code>python -m b2s_standards finding</code>). To change the model, propose a change request in the '
            'framework.</p><table class=t><tr><th>Id</th><th>Finding</th><th>Evidence</th><th>Impact</th>'
            f'<th>Severity</th><th>Action</th><th>Owner</th><th>Closure</th></tr>{rows or "<tr><td colspan=8>No findings.</td></tr>"}'
            '</table></section>')


def _cards(inp, data) -> str:
    lg = inp.logical or {}
    rels = lg.get("relationships", [])
    ids = data["relationships"]
    fks = defaultdict(dict)
    for r in rels:
        if r.get("fk_column"):
            fks[r["from"]].setdefault(r["fk_column"], []).append((ids.get(rel_key(r), ""), r["to"]))
    referenced = Counter(r["to"] for r in rels)
    k = inp.profile["keys"]
    hist = set(k.get("history_columns") or [])
    strat = k.get("strategy")
    cards = []
    for t in lg.get("tables", []):
        pk, bk = t.get("primary_key") or [], t.get("business_key") or []
        cols = {c["name"]: c for c in t.get("columns", [])}
        order = [c for c in pk if c in cols] + [c for c in cols if c not in pk]
        dep = any(c in fks[t["name"]] for c in pk)
        rows = []
        for i, name in enumerate(order):
            c = cols[name]
            marks = []
            if name in pk:
                marks.append(chip("PK", "c-pk"))
            if name in bk and name not in pk:
                marks.append(chip("AK1", "c-ak"))
            for rid, parent in fks[t["name"]].get(name, []):
                marks.append(f'<span class="chip c-fk" title="→ {e(parent)}">FK {e(rid)}</span>')
            tags = []
            if c.get("status") == "assumed":
                tags.append(chip(f"assumed {c.get('assumption', '')}", "Medium"))
            if c.get("status") == "unknown":
                tags.append(chip(f"? {c.get('question', '')}", "High"))
            if name in hist:
                tags.append(chip("history", "Low"))
            sep = ' class="sep"' if i == len([x for x in pk if x in cols]) - 1 else ""
            nn = "NN" if name in pk or name in bk or c.get("nullable") is False else ""
            rows.append(f"<tr{sep}><td>{e(name)}</td><td>{' '.join(marks)}</td><td class=ty>{e(c.get('type'))}</td>"
                        f"<td class=nn>{nn}</td><td>{' '.join(tags)}</td></tr>")
        n = referenced[t["name"]]
        gen = (strat.get("referenced" if n else "unreferenced") if strat else "hash (framework)")
        tstat = (" · " + chip(f"assumed {t.get('assumption', '')}", "Medium") if t.get("status") == "assumed" else
                 " · " + chip(f"? {t.get('question', '')}", "High") if t.get("status") == "unknown" else "")
        cards.append(
            f'<div class="card{" dep" if dep else ""}" id="t-{e(t["name"])}"><h4><span>{e(t["name"])}</span>'
            f'<small>{e(t.get("business_object"))} · {e(t.get("data_class"))}</small></h4><table>{"".join(rows)}'
            f'</table><div class=foot>{e(t.get("grain"))}<br>Key generation: {e(str(gen).replace("_", "-"))}'
            f' · referenced by {n}{tstat}</div></div>')
    cross = [(ids.get(rel_key(r)), r) for r in rels if str(ids.get(rel_key(r), "")).startswith("X/")]
    xs = "".join(f"<tr><td><code>{e(i)}</code></td><td>{e(r['from'])}.{e(r.get('fk_column'))}</td><td>{e(r['to'])}"
                 f"</td><td>{e(r.get('cardinality'))}</td></tr>" for i, r in cross)
    return ('<section id="entities"><h2>Entities and attributes (3NF)</h2><p class=legend>Primary key above the line · '
            'AK1 alternate (source) key · FK with its relationship number · NN not null (keys, or declared) · '
            'rounded corners: the primary key holds a foreign key (dependent). No source columns here; see Mapping '
            f'coverage.</p><div class=cards>{"".join(cards)}</div><h3>Cross-system relationships</h3>'
            + (f"<table class=t><tr><th>Id</th><th>From</th><th>To (conformed)</th><th>Card.</th></tr>{xs}</table>"
               if xs else "<p class=muted>None: no table points to a conformed entity from _project/entities.yaml.</p>")
            + "</section>")


def _coverage(inp, data) -> str:
    from .rules import Ctx, used_columns
    if inp.summary is None:
        return '<section id="coverage"><h2>Mapping coverage</h2><p class=muted>No bronze baseline yet (P1).</p></section>'
    c = Ctx(inp)
    used = used_columns(c) if inp.sttm else {}
    scope = (inp.scope or {}).get("tables", {})
    meta = (inp.columns or {}).get("tables", {})
    targets = defaultdict(list)
    for name, tg in c.targets.items():
        for s in tg.get("sources") or []:
            targets[s].append(name)
    blocks, n_in, n_out, n_mapped = [], 0, 0, 0
    for t in inp.summary.get("tables", []):
        name = t["table"]
        s = scope.get(name) or {}
        sc = s.get("scope") or "no decision"
        n_in += sc == "in_scope"
        n_out += sc != "in_scope"
        n_mapped += bool(targets.get(name))
        prof = {p["column"]: p for p in (inp.tables.get(name) or {}).get("columns", [])}
        cols = meta.get(name, {}).get("columns", {})
        rows = []
        for col in list(prof) or list(cols):
            p, m = prof.get(col, {}), cols.get(col, {})
            fill = max(0.0, 100 - (p.get("null_pct") or 0))
            to = used.get(name, {}).get(col, [])
            rows.append(f"<tr><td>{e(col)}</td><td>{e(m.get('class') or p.get('column_class'))}</td>"
                        f"<td>{e(m.get('use') or p.get('use'))}</td><td><span class=bar><i style=\"width:{fill:.0f}%\">"
                        f"</i></span>{fill:.0f}%</td><td>{e(', '.join(to)) or '<span class=muted>not mapped</span>'}"
                        f"</td></tr>")
        why = s.get("decision_reason") or s.get("reason") or ""
        head = (f"<b>{e(name)}</b> · {e(sc.replace('_', ' '))} · {e(t.get('row_count'))} rows · "
                + (f"→ {e(', '.join(targets[name]))}" if targets.get(name) else
                   f"<span class=muted>reason: {e(why) or 'none recorded'}</span>"))
        blocks.append(f"<details><summary>{head}</summary><table class=t><tr><th>Column</th><th>Class</th>"
                      f"<th>Use</th><th>Fill</th><th>Silver</th></tr>{''.join(rows)}</table></details>")
    return (f'<section id="coverage"><h2>Entity-to-source mapping and coverage</h2><div class=tiles>'
            f'<div class=tile><b>{len(inp.summary.get("tables", []))}</b><span>bronze tables</span></div>'
            f'<div class=tile><b>{n_in}</b><span>in scope</span></div><div class=tile><b>{n_out}</b>'
            f'<span>out of scope (each with a reason)</span></div><div class=tile><b>{n_mapped}</b>'
            f'<span>mapped to silver</span></div></div><p class=legend>Fill = 100% − nulls in the bronze profile '
            f'({e(inp.labels.get("summary"))}). Values are never shown.</p>{"".join(blocks)}</section>')


def _relationships(inp, data) -> str:
    rels = (inp.logical or {}).get("relationships", [])
    rows = "".join(f"<tr><td><code>{e(data['relationships'].get(rel_key(r)))}</code></td><td>{e(r['from'])}</td>"
                   f"<td>{e(r.get('fk_column'))}</td><td>{e(r['to'])}</td><td>{e(r.get('cardinality'))}</td>"
                   f"<td>{e(r.get('label'))}</td><td>{e(r.get('status', 'known'))}</td></tr>" for r in rels)
    return ('<section id="relationships"><h2>Relationships</h2><p class=legend>Numbers are stable: once given, a '
            'number stays with its relationship in every file and version (<code>review/standards/'
            'relationship_ids.yaml</code>; X/ numbers are project-wide in <code>_project/model_standards/'
            'cross_ids.yaml</code>).</p><table class=t><tr><th>Id</th><th>From</th><th>FK</th><th>To</th>'
            f'<th>Card.</th><th>Label</th><th>Status</th></tr>{rows}</table></section>')


def _decisions(data) -> str:
    rows = "".join(f"<tr><td><code>{e(d['id'])}</code></td><td>{e(d['about'])}</td><td>{e(d['text'])}</td>"
                   f"<td>{e(d.get('source'))}{(' · ' + e(d.get('by'))) if d.get('by') else ''}</td></tr>"
                   for d in data["decisions"])
    return ('<section id="decisions"><h2>Design decisions</h2><p class=legend>Scope decisions from P2.3, then '
            'decisions recorded with <code>python -m b2s_standards decide</code> (text exactly as typed).</p>'
            f'<table class=t><tr><th>#</th><th>About</th><th>Decision</th><th>Source</th></tr>'
            f'{rows or "<tr><td colspan=4>None yet.</td></tr>"}</table></section>')


def page(inp, data, pb) -> str:
    nav = "".join(f'<button data-tab="{k}">{e(v)}</button>' for k, v in TABS)
    body = (_summary(inp, data, pb) + _playbook(data, pb) + _findings(data) + _cards(inp, data)
            + _coverage(inp, data) + _relationships(inp, data) + _decisions(data))
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{e(inp.app)} · model standards</title>'
            f'<style>{CSS}</style></head><body><header><h1>{e(inp.app)} · model standards review</h1>'
            f'<span class=meta>{e(data["profile"])} · {e(data["inputs"].get("logical", "no logical model"))}</span>'
            f'<button id="theme" type="button">Theme</button></header><nav role="tablist">{nav}</nav>'
            f'<main>{body}</main><script>{JS}</script>'
            f'</body></html>')
