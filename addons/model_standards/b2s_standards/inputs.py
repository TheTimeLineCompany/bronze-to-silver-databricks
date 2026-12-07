"""Read the framework's files for one application (read only) and the add-on's own settings.

Add-on files (never framework files, never version files):
  _project/model_standards/config.yaml           profile and per-application system code / relationship prefix
  _project/model_standards/cross_ids.yaml        X/ relationship numbers, shared by all applications
  apps/<app>/review/standards/relationship_ids.yaml   this application's relationship numbers
  apps/<app>/review/standards/review.yaml        results a person records: step results, finding owner/closure,
                                                  decisions (each text exactly as typed)
  apps/<app>/review/standards/*.html, *.json     generated report
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from b2s import FRAMEWORK_ROOT, versions
from b2s.project import open_project

HERE = Path(__file__).resolve().parent


def _y(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None


# ------------------------------------------------------------------ profiles
def profile_names() -> list[str]:
    return sorted(p.stem for p in (HERE / "profiles").glob("*.yaml"))


def load_profile(name_or_path: str) -> dict:
    """A profile by name (profiles/<name>.yaml) or by path. framework_naming fills the gaps from naming.yaml."""
    p = Path(name_or_path)
    if not p.suffix:
        p = HERE / "profiles" / f"{name_or_path}.yaml"
    if not p.exists():
        raise ValueError(f"unknown profile {name_or_path!r}; known: {', '.join(profile_names())}")
    prof = yaml.safe_load(p.read_text(encoding="utf-8"))
    for sect in ("naming", "keys", "reference", "audit", "modelling", "severity"):
        prof.setdefault(sect, {})
    if prof.get("framework_naming"):
        fw = _y(FRAMEWORK_ROOT / "standards" / "naming.yaml") or {}
        n, k = prof["naming"], prof["keys"]
        n["table_pattern"] = n.get("table_pattern") or fw.get("table_pattern")
        n["column_pattern"] = n.get("column_pattern") or fw.get("column_pattern")
        k["surrogate_suffix"] = k.get("surrogate_suffix") or fw.get("surrogate_key_suffix")
        prof["framework_audit_columns"] = list(fw.get("audit_columns") or [])
    return prof


def load_playbook(name_or_path: str = "it_data_model_review") -> dict:
    p = Path(name_or_path)
    if not p.suffix:
        p = HERE / "playbooks" / f"{name_or_path}.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ project inputs
@dataclass
class Inputs:
    root: Path
    app: str
    system: str
    prefix: str
    profile: dict
    logical: dict | None = None
    sttm: dict | None = None
    scope: dict | None = None
    columns: dict | None = None
    summary: dict | None = None
    tables: dict = field(default_factory=dict)        # bronze table -> profile (column stats, never values used)
    entities: list = field(default_factory=list)      # _project/entities.yaml
    audit_regex: list = field(default_factory=list)   # information.yaml audit column patterns
    labels: dict = field(default_factory=dict)        # input -> version label
    out: Path | None = None
    state: Path | None = None
    review: dict = field(default_factory=dict)

    @property
    def silver_names(self) -> set:
        names = {t["name"] for t in (self.logical or {}).get("tables", [])}
        return names | {e.get("target_table") for e in self.entities if e.get("target_table")}


def config(root: Path) -> dict:
    return _y(root / "_project" / "model_standards" / "config.yaml") or {}


def system_of(app: str, cfg: dict) -> tuple[str, str]:
    """System code (entity suffix, reference_code_<system>) and relationship prefix for the application."""
    s = (cfg.get("systems") or {}).get(app) or {}
    code = s.get("code") or app.split("_", 1)[-1].lower()
    return code, (s.get("prefix") or code[:1].upper())


def load(project_root, app: str, profile: str | None = None, system: str | None = None,
         prefix: str | None = None) -> Inputs:
    lay = open_project(project_root)
    cfg = config(lay.root)
    code, pre = system_of(app, cfg)
    prof = load_profile(profile or cfg.get("profile") or "b2s")
    inp = Inputs(root=lay.root, app=app, system=(system or code).lower(), prefix=prefix or pre, profile=prof)
    inp.out = lay.app_dir(app) / "review" / "standards"
    inp.state = lay.root / "_project" / "model_standards"
    for key, stem, ext in (("logical", "models/logical", "yaml"), ("sttm", "sttm/sttm", "json"),
                           ("scope", "scope/scope", "yaml"), ("columns", "columns/columns", "yaml"),
                           ("summary", "baseline/summary", "json")):
        v = versions.latest(lay.stem(app, stem), ext)
        if v:
            setattr(inp, key, versions.read(v))
            inp.labels[key] = v.label
    for t in (inp.summary or {}).get("tables", []):
        ver = t.get("version") or ""
        m = re.match(r"^(.*)\.v(\d{3})$", ver)
        if m:
            v = versions.get(lay.stem(app, f"baseline/tables/{m.group(1)}"), int(m.group(2)), "json")
            if v:
                inp.tables[t["table"]] = versions.read(v)
    inp.entities = (_y(lay.root / "_project" / "entities.yaml") or {}).get("entities") or []
    info = _y(lay.root / "_project" / "information.yaml") or _y(FRAMEWORK_ROOT / "registry_template" /
                                                                "information.yaml") or {}
    inp.audit_regex = _find_audit(info)
    inp.review = _y(inp.out / "review.yaml") or {}
    return inp


def _find_audit(node):
    """The 'audit' column-name patterns of information.yaml, wherever they sit."""
    if isinstance(node, dict):
        if isinstance(node.get("audit"), list) and all(isinstance(x, str) for x in node["audit"]):
            return node["audit"]
        for v in node.values():
            r = _find_audit(v)
            if r:
                return r
    return []
