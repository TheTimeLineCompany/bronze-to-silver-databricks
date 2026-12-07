"""Run the rules, number the relationships, evaluate the playbook and write the report.

Outputs (apps/<app>/review/standards/): standards-<logical tag>.html and findings-<logical tag>.json. They are
generated and can be rebuilt at any time; they are not version files (no .vNNN. in the name, no .meta.json).
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import yaml

from b2s.store import atomic_write, now_iso

from . import inputs, report, rules
from .rules import rel_key


def _save_yaml(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))


# ------------------------------------------------------------------ stable relationship numbers
def number_relationships(inp, *, write: bool = True) -> dict:
    """Relationship key -> id. A number, once given, is never reused or changed.
    <prefix>/n within the application; X/n (project-wide) when a system table points to a conformed entity."""
    shared = {e.get("target_table") for e in inp.entities}
    app_f, cross_f = inp.out / "relationship_ids.yaml", inp.state / "cross_ids.yaml"
    app_reg = inputs._y(app_f) or {"prefix": inp.prefix, "ids": {}}
    cross_reg = inputs._y(cross_f) or {"ids": {}}
    app_ids, cross_ids = app_reg.setdefault("ids", {}), cross_reg.setdefault("ids", {})
    pre = app_reg.get("prefix") or inp.prefix

    def nxt(ids, p):
        nums = [int(v.split("/")[1]) for v in ids.values() if v.startswith(p + "/")]
        return f"{p}/{max(nums, default=0) + 1}"

    out, changed = {}, set()
    for r in (inp.logical or {}).get("relationships", []):
        k = rel_key(r)
        if r["to"] in shared and r["from"] not in shared:
            ck = f"{inp.app}|{k}"
            if ck not in cross_ids:
                cross_ids[ck] = nxt(cross_ids, "X")
                changed.add("cross")
            out[k] = cross_ids[ck]
        else:
            if k not in app_ids:
                app_ids[k] = nxt(app_ids, pre)
                changed.add("app")
            out[k] = app_ids[k]
    if write and "app" in changed:
        _save_yaml(app_f, app_reg)
    if write and "cross" in changed:
        _save_yaml(cross_f, cross_reg)
    return out


# ------------------------------------------------------------------ playbook
def evaluate(playbook: dict, res: dict, review: dict) -> list:
    rec = {str(k): v for k, v in (review.get("steps") or {}).items()}
    steps = []
    for s in playbook.get("steps", []):
        rids = s.get("rules") or []
        found = [f for r in rids for f in res.get(r, {}).get("findings", [])]
        if not rids:
            auto = None
        elif any(f["severity"] in ("High", "Medium") for f in found):
            auto = "Action"
        elif any(res.get(r, {}).get("state") != "checked" for r in rids):
            auto = "Not evidenced"
        elif sum(res[r]["checked"] for r in rids) == 0:
            auto = "N/A"
        else:
            auto = "Pass"
        r = rec.get(str(s["id"])) or {}
        steps.append({**s, "auto": auto, "recorded": r or None,
                      "status": r.get("status") or auto or "Not evidenced",
                      "findings": [f["id"] for f in found],
                      "missing": sorted({n for x in rids if res.get(x, {}).get("state") == "missing"
                                         for n in res[x]["needs"]})})
    return steps


def decisions(inp) -> list:
    """Numbered design decisions: scope decisions from P2.3, then decisions recorded in review.yaml."""
    out = []
    for t, s in sorted(((inp.scope or {}).get("tables") or {}).items()):
        if s.get("decided"):
            out.append({"about": t, "text": f"{s.get('scope', '').replace('_', ' ')}: "
                        f"{s.get('decision_reason') or s.get('reason') or ''}", "source": inp.labels.get("scope")})
    for d in inp.review.get("decisions", []) or []:
        out.append({"about": d.get("about"), "text": d.get("text"), "source": "review.yaml",
                    "by": d.get("by"), "at": d.get("at")})
    for i, d in enumerate(out, 1):
        d["id"] = f"DD-{i:02d}"
    return out


# ------------------------------------------------------------------ build
def build(project_root, app: str, *, profile: str | None = None, system: str | None = None,
          prefix: str | None = None, playbook: str = "it_data_model_review") -> dict:
    inp = inputs.load(project_root, app, profile, system, prefix)
    res = rules.run(inp)
    seen = defaultdict(int)
    owners = inp.review.get("findings") or {}
    for r in res.values():
        for f in r["findings"]:
            seen[f["id"]] += 1
            if seen[f["id"]] > 1:
                f["id"] = f"{f['id']}#{seen[f['id']]}"
            o = owners.get(f["id"]) or {}
            f["owner"], f["closure"] = o.get("owner"), o.get("closure")
    relids = number_relationships(inp) if inp.logical else {}
    pb = inputs.load_playbook(playbook)
    steps = evaluate(pb, res, inp.review)
    data = {"app": app, "system": inp.system, "profile": inp.profile["name"], "playbook": pb.get("name"),
            "playbook_draft": bool(pb.get("draft")), "inputs": inp.labels, "built": now_iso(),
            "rules": {k: {kk: v[kk] for kk in ("title", "state", "checked", "needs")} for k, v in res.items()},
            "findings": [f for r in res.values() for f in r["findings"]], "steps": steps,
            "decisions": decisions(inp), "relationships": relids}
    tag = (inp.labels.get("logical") or "logical.v000").split(".")[-1]
    inp.out.mkdir(parents=True, exist_ok=True)
    jf, hf = inp.out / f"findings-{tag}.json", inp.out / f"standards-{tag}.html"
    atomic_write(jf, json.dumps(data, indent=1, ensure_ascii=False).encode("utf-8"))
    atomic_write(hf, report.page(inp, data, pb).encode("utf-8"))
    return {"html": str(hf), "json": str(jf), "data": data}


# ------------------------------------------------------------------ what a person records
def _who() -> str:
    return os.environ.get("B2S_USER") or os.environ.get("USER") or os.environ.get("USERNAME") or "unknown"


def _review(project_root, app):
    inp = inputs.load(project_root, app)
    f = inp.out / "review.yaml"
    return f, inputs._y(f) or {}


STATUSES = ("Pass", "Action", "N/A", "Not evidenced")


def mark(project_root, app: str, step: int, status: str, note: str) -> dict:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    f, rv = _review(project_root, app)
    rv.setdefault("steps", {})[int(step)] = {"status": status, "note": note, "by": _who(), "at": now_iso()}
    _save_yaml(f, rv)
    return rv["steps"][int(step)]


def own(project_root, app: str, finding: str, owner: str | None, closure: str | None) -> dict:
    f, rv = _review(project_root, app)
    cur = rv.setdefault("findings", {}).setdefault(finding, {})
    if owner is not None:
        cur["owner"] = owner
    if closure is not None:
        cur["closure"] = closure
    cur.update(by=_who(), at=now_iso())
    _save_yaml(f, rv)
    return cur


def decide(project_root, app: str, about: str, text: str) -> dict:
    if not text.strip():
        raise ValueError("a decision needs the reason, exactly as the person typed it")
    f, rv = _review(project_root, app)
    d = {"about": about, "text": text, "by": _who(), "at": now_iso()}
    rv.setdefault("decisions", []).append(d)
    _save_yaml(f, rv)
    return d
