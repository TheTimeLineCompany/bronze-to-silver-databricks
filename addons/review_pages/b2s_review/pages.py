"""Review pages for one application, at every level: ontology (the conceptual layer), data profiling (P1), the
models (dependencies, process, conceptual, logical, mapping) and an index.

Pages go to apps/<app>/review/pages/<name>-vNNN.html. They are generated from the framework's version files and
can be built again at any time; they are not version files themselves (no .vNNN. in the name, no .meta.json).

Privacy (rules/privacy.md): the profiling page never shows a value of a sensitive column. For other columns it
shows counts, shapes and the min/max the profile already holds; it never shows top values.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from b2s import models, versions
from b2s.columns import SENSITIVE
from b2s.project import open_project
from b2s.store import atomic_write

from . import page, render
from .diagram import e

PHASE = {"dependencies": "P2.2b", "process": "P2.2b", "conceptual": "P2.2b", "logical": "P3 → CP3",
         "mapping": "P4 → CP4"}


# ================================================================================================ build
def build(project_root: str | Path, app: str, only: list[str] | None = None) -> dict:
    """Write all pages that have inputs. Returns {"pages": [{name, file, source, errors}], "index": path}."""
    lay = open_project(project_root)
    out = lay.app_dir(app) / "review" / "pages"
    done = []

    def want(name):
        return not only or name in only

    if want("ontology"):
        html = ontology_page(lay.root / "_project", app)
        if html:
            done.append(_write(out / "ontology.html", html, "ontology", "_project/*.yaml", []))
            business = _y(lay.root / "_project" / "business.yaml")
            if business and business.get("business_objects"):
                _write(out / "ontology-model.html", render.business_model_page(business, app=app), "ontology-model",
                       "_project/business.yaml", [])
    if want("profiling"):
        v = versions.latest(lay.stem(app, "baseline/summary"), "json")
        if v:
            html = profiling_page(lay, app, v)
            done.append(_write(out / f"profiling-{v.tag}.html", html, "profiling", v.label, []))
    for kind in models.MODELS:
        if not want(kind):
            continue
        v = versions.latest(lay.stem(app, f"models/{kind}"), "yaml")
        if not v:
            continue
        model = versions.read(v)
        html = render.model_page(kind, model, app=app, version_label=v.label, page_id=f"{app}:{kind}")
        done.append(_write(out / f"{kind}-{v.tag}.html", html, kind, v.label, render.check(kind, model, html)))
    idx = _write(out / "index.html", index_page(app, _present(out, done)), "index", "", [])
    return {"pages": done, "index": idx["file"]}


def _present(out: Path, done: list) -> list:
    """Latest page of each kind in the folder (also from earlier runs); errors from this run."""
    errs = {p["name"]: p["errors"] for p in done}
    found = []
    for name in ["ontology", "profiling", *models.MODELS]:
        files = sorted(out.glob(f"{name}-v[0-9][0-9][0-9].html")) or sorted(out.glob(f"{name}.html"))
        if files:
            f = files[-1]
            src = f.stem.split("-")[-1] if "-v" in f.stem else "_project/*.yaml"
            label = {"profiling": "summary"}.get(name, name)
            found.append({"name": name, "file": str(f), "source": f"{label}.{src}" if src.startswith("v") else src,
                          "errors": errs.get(name, [])})
    return found


def _write(path: Path, html: str, name: str, source: str, errors: list) -> dict:
    atomic_write(path, html.encode("utf-8"))
    return {"name": name, "file": str(path), "source": source, "errors": errors}


# ================================================================================================ index
TITLE = {"ontology": "Ontology (conceptual layer)", "profiling": "Data profiling (P1 baseline)",
         "dependencies": "Dependencies", "process": "Process", "conceptual": "Conceptual model",
         "logical": "Logical model", "mapping": "Mapping (lineage)"}
WHAT = {"ontology": "Domains, processes, business vocabulary, data classes and conformed entities of the project.",
        "profiling": "Bronze tables: rows, keys found, copies, column classes, nulls and shapes.",
        "dependencies": "Upstream and downstream systems of the application.",
        "process": "Business process steps, one lane per process.",
        "conceptual": "Business objects and how they relate (crow's foot).",
        "logical": "Silver tables, keys and relationships: the central model approved at CP3.",
        "mapping": "Business object → silver table ← bronze table, with the column pairs."}


def index_page(app: str, done: list) -> str:
    links = []
    for p in done:
        if p["name"] == "index":
            continue
        name = Path(p["file"]).name
        bad = f' <span class="pill warn">check failed: {len(p["errors"])}</span>' if p["errors"] else ""
        phase = PHASE.get(p["name"], {"ontology": "P0", "profiling": "P1 → CP1"}.get(p["name"], ""))
        links.append(f'<a href="{e(name)}"><b>{e(TITLE.get(p["name"], p["name"]))}</b> '
                     f'<span class="pill">{e(phase)}</span> <span class="pill">{e(p["source"])}</span>{bad}<br>'
                     f'<small>{e(WHAT.get(p["name"], ""))}</small></a>')
    body = ('<div class="card links" style="padding:0">' + "".join(links) + "</div>" if links else
            '<p class="muted">No inputs yet. Run P1 first.</p>')
    return page.doc_page(title=f"{app} · review pages", back_link=None, body=body,
                         lead="Each page is generated from the latest version of its file. The model pages hold the "
                              "same graph as the Mermaid file (checked). Open a page, review it, then approve in the "
                              "chat as usual.")


# ================================================================================================ ontology
def _y(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def ontology_page(onto_dir: Path, app: str) -> str | None:
    business, data, entities, info = (_y(onto_dir / f) for f in ("business.yaml", "data.yaml", "entities.yaml",
                                                                 "information.yaml"))
    if not any((business, data, entities, info)):
        return None
    parts = []
    if business:
        domains = business.get("domains") or {}
        procs = business.get("processes") or {}
        cards = []
        for code, d in domains.items():
            ps = [f"<li><code>{e(pid)}</code> {e(p.get('name', ''))}</li>" for pid, p in procs.items()
                  if p.get("domain") == code]
            cards.append(f'<div class="card"><h3>{e(d.get("name", code))} <span class="pill">{e(code)}</span></h3>'
                         f'<p class="muted" style="margin:0 0 6px">{e(d.get("desc", ""))}</p>'
                         f'<ul style="margin:0;padding-left:18px">{"".join(ps) or "<li class=muted>no processes</li>"}</ul></div>')
        parts.append("<h2>Business layer: domains and processes</h2><div class=\"grid\">" + "".join(cards) + "</div>")
        bos = business.get("business_objects") or {}
        if bos:
            model, _ = render.business_model(business)
            parts.append('<h2>Business objects and how they relate</h2><p class="muted">Crow&#39;s foot (IE): two bars = '
                         'one, circle and fork = zero or many. <a href="ontology-model.html">Open as a full diagram</a> '
                         '(zoom, move, select).</p><div class="card diagram">' +
                         render.inline_svg("conceptual", model, "sources") + "</div>")
            rows = [[k, (v or {}).get("kind", ""), (domains.get((v or {}).get("domain"), {}) or {}).get("name", ""),
                     (v or {}).get("definition", ""), ", ".join((v or {}).get("synonyms") or [])]
                    for k, v in bos.items() if isinstance(v, dict)]
            parts.append(_table("Business objects", ["Object", "Kind", "Domain", "Definition", "Synonyms"], rows))
        po = business.get("process_objects") or {}
        if po and bos:
            objs = list(bos)
            head = "".join(f'<th class="v">{e(o)}</th>' for o in objs)
            body_rows = []
            for pid, m in po.items():
                cells = []
                for o in objs:
                    v = "C" if o in (m.get("C") or []) else ("U" if o in (m.get("U") or []) else "")
                    cells.append(f'<td class="c{" c" + v if v else ""}">{v}</td>')
                body_rows.append(f"<tr><td>{e(pid)} <span class=muted>{e((procs.get(pid) or {}).get('name', ''))}</span>"
                                 f"</td>{''.join(cells)}</tr>")
            parts.append('<h2>Processes × business objects</h2><p class="muted"><b>C</b> creates or maintains, '
                         '<b>U</b> uses.</p><div class="scroll"><table class="rep crud"><thead><tr><th>Process</th>' +
                         head + "</tr></thead><tbody>" + "".join(body_rows) + "</tbody></table></div>")
        br = business.get("business_rules") or {}
        if br:
            parts.append(_table("Business rules", ["Rule", "Object", "Rule text", "Status", "Owner"],
                                [[k, v.get("object", ""), v.get("desc", ""), v.get("status", ""), v.get("owner", "")]
                                 for k, v in br.items()]))
        abbr = business.get("abbreviations") or {}
        if abbr:
            chips = " ".join(f'<span class="pill"><code>{e(k)}</code> → {e(v)}</span>' for k, v in sorted(abbr.items()))
            parts.append(f'<h2>Vocabulary: abbreviations in source names</h2><div class="card">{chips}</div>')
    if data:
        dc = data.get("data_classes") or {}
        rows = [[k, v.get("desc", ""), ", ".join(v.get("allowed_load_patterns") or []), v.get("history", ""),
                 v.get("key", "")] for k, v in dc.items()]
        parts.append(_table("Data layer: data classes", ["Class", "What", "Load patterns", "History", "Key"], rows))
        layers = data.get("layers") or {}
        if layers:
            parts.append(_table("Layers", ["Layer", "What", "Owner"],
                                [[k, v.get("desc", ""), v.get("owner", "")] for k, v in layers.items()]))
    if entities:
        cards = []
        for ent in entities.get("entities") or []:
            st = ent.get("status", "")
            cards.append(
                f'<div class="card"><h3><code>{e(ent.get("name"))}</code> <span class="pill">{e(ent.get("data_class", ""))}</span>'
                f' <span class="pill {"ok" if st == "approved" else "warn"}">{e(st)}</span></h3>'
                f'<div class="mono">{e(ent.get("target_table", ""))}</div>'
                f'<p class="muted" style="margin:6px 0">{e(ent.get("grain", ""))}</p>'
                f'<div><span class="tag pk">SK</span>{e(ent.get("surrogate_key", ""))} '
                f'<span class="tag bk">BK</span>{e(", ".join(ent.get("business_key") or []))}</div>'
                f'<div class="muted" style="font-size:13px;margin-top:4px">SCD {e(ent.get("scd_type", ""))} · key rule '
                f'{e(ent.get("key_rule", ""))} · owner {e(ent.get("owner", ""))}</div></div>')
        parts.append("<h2>Conformed entities (shared ER model)</h2><div class=\"grid\">" + "".join(cards) + "</div>")
    if info:
        classes = info.get("classes") or {}
        rows = [[k, (v or {}).get("desc", ""), ", ".join((v or {}).get("has") or []),
                 ", ".join((v or {}).get("about") or [])] for k, v in classes.items()]
        parts.append(_table("Information layer: what the framework records", ["Class", "Meaning", "Has", "About"], rows))
        dt = info.get("document_types") or {}
        if dt:
            parts.append(_table("Document types and authority", ["Type", "Authority", "Default relevance"],
                                [[k, v.get("authority", ""), v.get("default_relevance", "")] for k, v in dt.items()]))
    return page.doc_page(title=f"{app} · Ontology", body="".join(parts), diagrams=True,
                         lead="The three layers the project shares: business (what the business is made of), data "
                              "(how it becomes bronze and silver) and information (what the framework records). From "
                              "<code>_project/</code>.")


def _table(title, head, rows):
    return (f"<h2>{e(title)}</h2><div class=\"scroll\"><table class=\"rep\"><thead><tr>" +
            "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>" +
            "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")


# ================================================================================================ profiling
def _pct_bar(p):
    if p is None:
        return ""
    p = max(0.0, min(100.0, float(p)))
    return f'<span class="bar"><i style="width:{p:.0f}%"></i></span>{p:.1f}%'


def profiling_page(lay, app: str, v) -> str:
    summary = versions.read(v)
    tables_dir = lay.stem(app, "baseline/summary").parent / "tables"
    col_meaning = {}
    cv = versions.latest(lay.stem(app, "columns/columns"), "yaml")
    if cv:
        for t, td in (versions.read(cv).get("tables") or {}).items():
            for c, cd in (td.get("columns") or {}).items():
                col_meaning[(t, c)] = cd
    tabs = summary.get("tables") or []
    total_rows = sum(t.get("row_count") or 0 for t in tabs)
    tiles = [("tables", len(tabs)), ("rows", f"{total_rows:,}"),
             ("columns", sum(t.get("n_columns") or 0 for t in tabs)),
             ("unique key found", sum(1 for t in tabs if t.get("key_result") == "key")),
             ("copies", sum(1 for t in tabs if t.get("copy_of"))), ("empty", sum(1 for t in tabs if t.get("empty"))),
             ("sensitive columns", sum(len(t.get("sensitive_columns") or []) for t in tabs)),
             ("open points", len(summary.get("open_points") or []))]
    parts = ['<div class="tiles">' + "".join(f'<div class="tile"><b>{e(v_)}</b><span>{e(k)}</span></div>'
                                             for k, v_ in tiles) + "</div>"]
    rows = []
    for t in tabs:
        key = ", ".join(t.get("key") or []) or "—"
        res = t.get("key_result", "")
        flag = ("ok" if res == "key" else "warn")
        rows.append(f'<tr data-q="{e(t["table"])}"><td><a href="#t-{e(t["table"])}">{e(t["table"])}</a></td>'
                    f'<td>{e(t.get("kind", ""))}</td><td style="text-align:right">{e(t.get("row_count", ""))}</td>'
                    f'<td style="text-align:right">{e(t.get("n_columns", ""))}</td><td><code>{e(key)}</code> '
                    f'<span class="pill {flag}">{e(res)}</span></td><td>{e(t.get("copy_of") or "")}</td>'
                    f'<td>{len(t.get("sensitive_columns") or [])}</td><td>{e(", ".join(t.get("open_points") or []))}</td></tr>')
    parts.append('<h2>Tables</h2><div class="toolbar"><input type="search" id="q" placeholder="Filter by table or '
                 'column name" aria-label="Filter"></div><div class="scroll"><table class="rep" id="tt"><thead><tr>'
                 '<th>Table</th><th>Kind</th><th>Rows</th><th>Columns</th><th>Unique key</th><th>Copy of</th>'
                 '<th>Sensitive</th><th>Open points</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")
    parts.append("<h2>Columns per table</h2>")
    for t in tabs:
        prof = _table_profile(tables_dir, t)
        sens = set(t.get("sensitive_columns") or [])
        crow = []
        names = []
        for c in (prof or {}).get("columns") or []:
            name = c.get("column")
            names.append(name)
            cls = c.get("column_class") or ""
            hidden = name in sens or cls in SENSITIVE
            meaning = col_meaning.get((t["table"], name)) or {}
            minmax = "hidden (sensitive)" if hidden else (
                f'{_short(c.get("min"))} … {_short(c.get("max"))}' if c.get("min") is not None else "")
            shapes = ", ".join(c.get("shapes") or [])[:60]
            st = meaning.get("status", "")
            crow.append(
                f'<tr><td>{e(name)}</td><td>{e(c.get("type", ""))}</td><td><span class="pill{" warn" if hidden else ""}">'
                f'{e(cls)}</span></td><td>{e(c.get("use", ""))}</td><td>{_pct_bar(c.get("null_pct"))}</td>'
                f'<td style="text-align:right">{e(c.get("approx_distinct", ""))}</td><td><code>{e(shapes)}</code></td>'
                f'<td>{e(minmax)}</td><td>{e(meaning.get("meaning", ""))}'
                f'{f" <span class=pill>{e(st)}</span>" if st else ""}</td></tr>')
        body = ('<div class="scroll" style="border:0;border-radius:0"><table class="rep"><thead><tr><th>Column</th>'
                '<th>Type</th><th>Class</th><th>Use</th><th>Nulls</th><th>≈ distinct</th><th>Shapes</th><th>Min … max</th>'
                '<th>Meaning (P2.3)</th></tr></thead><tbody>' + "".join(crow) + "</tbody></table></div>") if crow else \
            '<p class="muted" style="padding:0 14px">No column profile.</p>'
        q = " ".join([t["table"]] + names)
        parts.append(f'<details class="tbl" id="t-{e(t["table"])}" data-q="{e(q)}"><summary><b>{e(t["table"])}</b>'
                     f'<span class="muted">{e(t.get("row_count", ""))} rows · {e(t.get("n_columns", ""))} columns</span>'
                     f'{"<span class=pill>copy of " + e(t["copy_of"]) + "</span>" if t.get("copy_of") else ""}'
                     f'{"<span class=" + chr(34) + "pill warn" + chr(34) + ">empty</span>" if t.get("empty") else ""}'
                     f'</summary>{body}</details>')
    script = """
const q = document.getElementById('q');
q.addEventListener('input', () => { const s = q.value.trim().toLowerCase();
  document.querySelectorAll('[data-q]').forEach(el => el.hidden = s && !el.dataset.q.toLowerCase().includes(s)); });
document.querySelectorAll('a[href^="#t-"]').forEach(a => a.addEventListener('click', () => {
  const d = document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1))); if (d) d.open = true; }));
"""
    return page.doc_page(title=f"{app} · Data profiling", body="".join(parts), script=script,
                         lead=f"From {e(v.label)} (P1 baseline). Counts, keys and shapes only: values of sensitive "
                              "columns are never shown.")


def _table_profile(tables_dir: Path, t: dict):
    ver = t.get("version")
    if not ver:
        return None
    p = tables_dir / f"{ver}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _short(v):
    s = str(v)
    return s if len(s) <= 24 else s[:21] + "…"
