"""One review page per model version, checked with the framework's own view check."""
from __future__ import annotations

from b2s import models

from . import diagram, page

TITLES = {"dependencies": "Dependencies", "process": "Process", "conceptual": "Conceptual model",
          "logical": "Logical model", "mapping": "Mapping (lineage)"}


def model_page(kind: str, model: dict, *, app: str, version_label: str, page_id: str | None = None) -> str:
    mmd = models.to_mermaid(kind, model)
    graph = models.parse_mermaid(mmd)
    built = diagram.build(kind, model, graph)
    svgs = {l["key"]: diagram.level_svg(l, built["edges"]) for l in built["levels"]}
    return page.diagram_page(title=f"{app} · {TITLES.get(kind, kind)}", subtitle=f"{version_label} · {kind} model",
                             kind=kind, built=built, graph=graph, mermaid=mmd, page_id=page_id or f"{app}:{kind}",
                             level_svgs=svgs)


def check(kind: str, model: dict, html_text: str) -> list[str]:
    """Same check as the framework viewer: the page holds exactly the graph and the Mermaid of the model."""
    from b2s.viewer import check_views
    return check_views(kind, model, models.to_mermaid(kind, model), html_text)


def business_model(business: dict) -> tuple[dict, dict]:
    """The business ontology as a conceptual model (objects, relationships), plus details per object."""
    bos = business.get("business_objects") or {}
    domains = business.get("domains") or {}
    objects, details = [], {}
    for name, b in bos.items():
        b = b if isinstance(b, dict) else {}
        dom = domains.get(b.get("domain"), {}).get("name", b.get("domain", ""))
        objects.append({"name": name, "status": "known", "tables": [f"{b.get('kind', '')} · {dom}".strip(" ·")]})
        details[name] = {k: v for k, v in (("kind", b.get("kind")), ("domain", dom), ("definition", b.get("definition")),
                                            ("synonyms", b.get("synonyms"))) if v}
    names = set(bos)
    rels = [{"from": r["subject"], "to": r["object"], "verb": r.get("verb", ""), "cardinality": r.get("cardinality", "N:1"),
             "status": "known"} for r in (business.get("relationships") or {}).values()
            if r.get("subject") in names and r.get("object") in names]
    return {"objects": objects, "relationships": rels}, details


def business_model_page(business: dict, *, app: str) -> str:
    model, details = business_model(business)
    mmd = models.to_mermaid("conceptual", model)
    graph = models.parse_mermaid(mmd)
    built = diagram.build("conceptual", model, graph)
    built["details"] = details
    built["levels"] = built["levels"][::-1]               # with kind and domain first
    built["levels"][0]["title"] = "With kind and domain"
    svgs = {l["key"]: diagram.level_svg(l, built["edges"]) for l in built["levels"]}
    return page.diagram_page(title=f"{app} · Business ontology", subtitle="_project/business.yaml · business layer",
                             kind="conceptual", built=built, graph=graph, mermaid=mmd, page_id=f"{app}:business",
                             level_svgs=svgs, back_link="ontology.html")


def inline_svg(kind: str, model: dict, level_key: str | None = None) -> str:
    """One diagram as a plain SVG (for document pages)."""
    graph = models.parse_mermaid(models.to_mermaid(kind, model))
    built = diagram.build(kind, model, graph)
    lv = next((l for l in built["levels"] if l["key"] == level_key), built["levels"][0])
    lay = lv["layout"]
    return (f'<svg class="dg" viewBox="0 0 {lay["width"]} {lay["height"]}" role="img">'
            f'{diagram.level_svg(lv, built["edges"])}</svg>')
