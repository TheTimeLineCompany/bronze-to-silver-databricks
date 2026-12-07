"""Modelling-standard rules over the framework's files (logical model, STTM, scope, columns, bronze profiles).

Every rule returns (checked, findings), or None when an input it needs does not exist yet. A finding never holds
a data value: only table names, column names, counts and fill percentages (rules/privacy.md).
Finding fields follow the review format: finding, evidence, impact, severity, action (owner and closure come
from review.yaml, entered by a person).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

SEVERITIES = ("High", "Medium", "Low")


# ------------------------------------------------------------------ helpers
class Ctx:
    def __init__(self, inp):
        self.inp, self.p = inp, inp.profile
        lg = inp.logical or {}
        self.tables = lg.get("tables", [])
        self.by_name = {t["name"]: t for t in self.tables}
        self.rels = lg.get("relationships", [])
        self.referenced = {r["to"] for r in self.rels}
        self.registry = {e.get("target_table"): e for e in inp.entities if e.get("target_table")}
        self.reg_by_bo = {e.get("business_object") or e.get("name"): e for e in inp.entities}
        self.targets = {t["target_table"]: t for t in (inp.sttm or {}).get("tables", [])}
        n = self.p["naming"]
        rx = (n.get("entity_regex") or r"^(?P<entity>.+)$").replace("{system}", re.escape(inp.system))
        self.entity_rx = re.compile(rx)

    def entity(self, table: str) -> str:
        m = self.entity_rx.match(table)
        return m.group("entity") if m else table

    def suffix(self) -> str:
        return self.p["keys"].get("surrogate_suffix") or "_sk"

    def class_of_bo(self, bo):
        for t in self.tables:
            if t.get("business_object") == bo:
                return t.get("data_class")
        e = self.reg_by_bo.get(bo)
        return e.get("data_class") if e else None

    def lv(self, key):
        return self.inp.labels.get(key, key)


def F(rule, obj, finding, evidence, impact, action, severity="Medium"):
    return {"rule": rule, "object": obj, "finding": finding, "evidence": evidence, "impact": impact,
            "severity": severity, "action": action}


def rel_key(r: dict) -> str:
    """Identity of a relationship across model versions: child, parent, foreign-key column."""
    return f"{r['from']}|{r['to']}|{r.get('fk_column') or ''}"


def _cols(t):
    return [c["name"] for c in t.get("columns", [])]


def _source_tables(target: dict) -> list[str]:
    return list(dict.fromkeys(target.get("sources") or []))


def _short(table: str) -> str:
    return table.split(".")[-1]


# ------------------------------------------------------------------ naming
def n1(c: Ctx):
    pat = c.p["naming"].get("table_pattern")
    out = []
    for t in c.tables:
        name = t["name"]
        if name != name.lower() or (pat and not re.match(pat, name)):
            out.append(F("N1", name, f"Table name {name} does not follow the table pattern.",
                         [f"{c.lv('logical')}: table {name}", f"pattern {pat}"],
                         "Names drift between systems and code generation uses the wrong name.",
                         "Rename the table in the logical model (change request).", "High"))
    return len(c.tables), out


def n2(c: Ctx):
    pat = c.p["naming"].get("column_pattern")
    out = []
    for t in c.tables:
        bad = [x for x in _cols(t) if x != x.lower() or (pat and not re.match(pat, x))]
        if bad:
            out.append(F("N2", t["name"], f"{len(bad)} column name(s) do not follow the column pattern.",
                         [f"{c.lv('logical')}: {t['name']}." + ", ".join(bad), f"pattern {pat}"],
                         "Inconsistent column names across silver.", "Rename the columns (change request).", "High"))
    return len(c.tables), out


def n3(c: Ctx):
    mx = c.p["naming"].get("max_length")
    if not mx:
        return 0, []
    out = []
    for t in c.tables:
        long_ = [x for x in [t["name"], *_cols(t)] if len(x) > mx]
        if long_:
            out.append(F("N3", t["name"], f"{len(long_)} name(s) longer than {mx} characters.",
                         [f"{c.lv('logical')}: " + ", ".join(f"{x} ({len(x)})" for x in long_)],
                         "Long names are cut or abbreviated differently in downstream tools.",
                         f"Shorten to {mx} characters or fewer, using the standard abbreviations."))
    return len(c.tables), out


def n4(c: Ctx):
    words = c.p["naming"].get("class_words") or []
    if not words:
        return 0, []
    out = []
    for t in c.tables:
        bad = [x for x in _cols(t) if not any(x.endswith(w) for w in words)]
        if bad:
            out.append(F("N4", t["name"], f"{len(bad)} column(s) without a class word ({', '.join(words)}).",
                         [f"{c.lv('logical')}: {t['name']}." + ", ".join(bad)],
                         "The kind of value is not visible from the name.",
                         "Add the class word from the naming guideline, or add a missing class word to the profile "
                         "if the guideline has it."))
    return len(c.tables), out


def n5(c: Ctx):
    n = c.p["naming"]
    out = []
    for t in c.tables:
        name, ent = t["name"], c.entity(t["name"])
        last = ent.split("_")[-1]
        if n.get("singular") and len(last) > 3 and last.endswith("s") and not last.endswith(("ss", "us", "is")):
            out.append(F("N5", name, f"Entity name {ent} looks plural.", [f"{c.lv('logical')}: table {name}"],
                         "Entity names are singular in the standard.", "Use the singular form.", "Low"))
        if n.get("system_suffix") and name not in c.registry and not name.endswith("_" + c.inp.system):
            out.append(F("N5", name, f"System-specific entity {name} does not end in _{c.inp.system}.",
                         [f"{c.lv('logical')}: table {name}", "not a conformed entity in _project/entities.yaml"],
                         "Entities from different systems cannot be told apart.",
                         f"Rename to {ent}_{c.inp.system}, or register it as a conformed entity."))
    return len(c.tables), out


# ------------------------------------------------------------------ keys
def k1(c: Ctx):
    k = c.p["keys"]
    out = []
    for t in c.tables:
        pk, name = t.get("primary_key") or [], t["name"]
        if len(pk) == 1:
            want = (k.get("pk_name") or "{entity}{suffix}").format(entity=c.entity(name), suffix=c.suffix())
            if pk[0] != want:
                out.append(F("K1", name, f"Primary key {pk[0]} should be {want}.",
                             [f"{c.lv('logical')}: {name} primary key {pk[0]}"],
                             "Keys are not recognisable across tables and systems.",
                             f"Rename the key to {want} (change request).", "High"))
        elif len(pk) > 1 and name in c.referenced:
            out.append(F("K1", name, "Composite primary key on a table that other tables point to.",
                         [f"{c.lv('logical')}: {name} primary key {', '.join(pk)}",
                          "referenced by " + ", ".join(sorted({r['from'] for r in c.rels if r['to'] == name}))],
                         "Every child repeats the full composite key.",
                         "Add a hash surrogate key over the composite grain and point the children at it.", "High"))
    return len(c.tables), out


def k2(c: Ctx):
    out, checked = [], 0
    pairs = Counter((r["from"], r["to"]) for r in c.rels)
    seen = defaultdict(set)
    for r in c.rels:
        fk, parent = r.get("fk_column"), c.by_name.get(r["to"])
        ppk = (parent or {}).get("primary_key") or []
        if not fk or len(ppk) != 1:
            continue
        checked += 1
        want = ppk[0]
        ev = [f"{c.lv('logical')}: {r['from']}.{fk} → {r['to']}.{want}"]
        if fk != want and not fk.endswith("_" + want):
            out.append(F("K2", f"{r['from']}.{fk}", f"Foreign key {fk} is not named after its parent key {want}.",
                         ev, "Joins are hard to read and to check.",
                         f"Name it {want}, or <role>_{want} when the role matters.", "High"))
        if pairs[(r["from"], r["to"])] > 1:
            if fk == want:
                out.append(F("K2", f"{r['from']}.{fk}", f"{r['to']} is referenced more than once without a role prefix.",
                             ev, "The roles (for example shipper and consignee) cannot be told apart.",
                             f"Use role prefixes: <role>_{want}.", "High"))
            seen[(r["from"], r["to"])].add(fk)
    return checked, out


def k3(c: Ctx):
    ak = c.p["keys"].get("alternate_key")
    if not ak:
        return 0, []
    out, checked = [], 0
    for t in c.tables:
        bk = t.get("business_key") or []
        if len(bk) != 1:
            continue
        checked += 1
        want = ak.format(entity=c.entity(t["name"]))
        if bk[0] != want:
            out.append(F("K3", t["name"], f"Source key {bk[0]} is not kept as alternate key {want}.",
                         [f"{c.lv('logical')}: {t['name']} business key {bk[0]}"],
                         "The link back to the source record is not obvious.",
                         f"Keep the source key as {want} (AK1)."))
    return checked, out


def k4(c: Ctx):
    strat = c.p["keys"].get("strategy")
    if not strat:
        return 0, []
    out = []
    for name, tg in c.targets.items():
        sk = [x for x in tg.get("columns", []) if x.get("rule") == "surrogate_key"]
        if not sk:
            continue
        want = strat.get("referenced" if name in c.referenced else "unreferenced")
        if want and want != "hash":      # the framework's code generation derives a hash
            out.append(F("K4", name, f"Profile asks for an {want.replace('_', '-')} key; the STTM derives a hash.",
                         [f"{c.lv('sttm')}: {name}.{sk[0]['target_column']} rule surrogate_key",
                          "no table points to it" if name not in c.referenced else "referenced"],
                         "Key generation differs from the agreed strategy.",
                         "Agree the key strategy for link and fact tables; record it as a decision.", "Low"))
    return len(c.targets), out


def k5(c: Ctx):
    k = c.p["keys"]
    if not k.get("new_key_per_history_version"):
        return 0, []
    hist = set(k.get("history_columns") or [])
    out, checked = [], 0
    for name, tg in c.targets.items():
        cols = {x["target_column"] for x in tg.get("columns", [])}
        if not cols & hist:
            continue
        checked += 1
        for x in tg.get("columns", []):
            if x.get("rule") == "surrogate_key" and not set(x.get("derived_from") or []) & hist:
                out.append(F("K5", name, "History table: the surrogate key does not change with each version.",
                             [f"{c.lv('sttm')}: {name}.{x['target_column']} derived from "
                              + ", ".join(x.get("derived_from") or []), "history column(s): "
                              + ", ".join(sorted(cols & hist))],
                             "Two versions of the same record get the same key.",
                             "Derive the key from the business key and the validity start.", "High"))
    return checked, out


# ------------------------------------------------------------------ modelling
def r1(c: Ctx):
    out = []
    for t in c.tables:
        e = c.reg_by_bo.get(t.get("business_object"))
        if e and e.get("target_table") and e["target_table"] != t["name"]:
            out.append(F("R1", t["name"], f"Recreates the conformed entity {e['target_table']}.",
                         [f"{c.lv('logical')}: {t['name']} business object {t.get('business_object')}",
                          f"_project/entities.yaml: {e.get('name')} → {e['target_table']}"],
                         "Two silver copies of one business object drift apart.",
                         f"Reuse {e['target_table']}; filter it for this use in Gold.", "High"))
        elif not e and t.get("data_class") in ("master", "reference") and t["name"] not in c.registry:
            out.append(F("R1", t["name"], f"{t.get('data_class').capitalize()} table that is not a conformed entity.",
                         [f"{c.lv('logical')}: {t['name']} data class {t.get('data_class')}",
                          "_project/entities.yaml has no entity for " + str(t.get("business_object"))],
                         "Other systems may build the same entity again.",
                         "Check the shared silver for an existing entity; otherwise propose it for "
                         "_project/entities.yaml (change request)."))
    return len(c.tables), out


def _group(cls):
    return "reference" if cls == "reference" else "main"


def r2(c: Ctx):
    if c.inp.sttm is None or c.inp.scope is None:
        return None
    scope = c.inp.scope.get("tables", {})
    out, checked = [], 0
    for name, tg in c.targets.items():
        srcs = [s for s in _source_tables(tg) if s in scope]
        groups = {s: _group(c.class_of_bo(scope[s].get("business_object"))) for s in srcs
                  if scope[s].get("business_object")}
        if len(srcs) < 2 and tg.get("data_class") != "reference":
            continue
        checked += 1
        kinds = set(groups.values()) | ({_group(tg.get("data_class"))} if tg.get("data_class") else set())
        if len(kinds) > 1:
            out.append(F("R2", name, "Main and reference data are merged into one table.",
                         [f"{c.lv('sttm')}: {name} ({tg.get('data_class')}) sources "
                          + ", ".join(f"{s} ({g})" for s, g in groups.items())],
                         "Mixed grains and keys; the table means two things.",
                         "Merge main entities only with main entities and reference only with reference.", "High"))
    return checked, out


def r3(c: Ctx):
    if c.inp.sttm is None:
        return None
    marks = tuple(c.p["modelling"].get("history_markers") or [])
    cols = (c.inp.columns or {}).get("tables", {})
    out, checked = [], 0
    for name, tg in c.targets.items():
        srcs = [s for s in _source_tables(tg) if s in c.inp.tables]
        if len(srcs) < 2:
            continue
        checked += 1
        hist = [s for s in srcs if any(m in _short(s) for m in marks)]

        def key(s):
            return tuple(sorted((cols.get(s, {}).get("columns", {}).get(k) or {}).get("silver_name", k)
                                for k in c.inp.tables[s].get("key") or []))
        keys = {s: key(s) for s in srcs}
        if hist and len(hist) < len(srcs):
            why = "current and history sources are combined: " + ", ".join(srcs)
        elif len(set(keys.values())) > 1:
            why = "sources have different keys: " + "; ".join(f"{s} ({', '.join(k) or 'no key'})"
                                                               for s, k in keys.items())
        else:
            continue
        out.append(F("R3", name, "Sources with a different grain feed one table.",
                     [f"{c.lv('sttm')}: {name}", why, "keys from the bronze baseline " + c.lv("summary")],
                     "A union with dedupe loses history rows or mixes versions.",
                     "Keep current and history as separate tables with their own grain.", "High"))
    return checked, out


def r4(c: Ctx):
    if c.inp.sttm is None:
        return None
    silver = c.inp.silver_names
    decided = {d.get("about") for d in c.inp.review.get("decisions", []) if d.get("text")}
    out, checked = [], 0
    for name, tg in c.targets.items():
        for s in _source_tables(tg):
            if _short(s) in silver:
                checked += 1
                if name not in decided:
                    out.append(F("R4", name, f"Silver-to-Silver from {s} has no recorded reason.",
                                 [f"{c.lv('sttm')}: {name} source {s}"],
                                 "Hidden dependency between silver tables.",
                                 "Record why (derived role, useful subset, pre-joined package): "
                                 "python -m b2s_standards decide ... --about " + name))
    return checked, out


def r5(c: Ctx):
    rf = c.p["reference"]
    if not rf.get("single_table_per_system"):
        return 0, []
    want = (rf.get("table_name") or "reference_code_{system}").format(system=c.inp.system)
    refs = [t["name"] for t in c.tables if t.get("data_class") == "reference" and t["name"] not in c.registry]
    extra = [r for r in refs if r != want]
    if not extra:
        return len(refs), []
    return len(refs), [F("R5", ", ".join(extra), f"{len(extra)} system reference table(s) instead of one {want}.",
                         [f"{c.lv('logical')}: reference tables " + ", ".join(refs)],
                         "Many small lookups to maintain and join.",
                         f"Consolidate the code lists into {want} (code type, code, description).")]


def a1(c: Ctx):
    a = c.p["audit"]
    keep = set(a.get("keep") or [])
    drop = set(a.get("drop") or [])
    pats = [re.compile(x) for x in (a.get("drop_patterns") or [])]
    if not (drop or pats):
        return 0, []
    out = []
    for t in c.tables:
        bad = [x for x in _cols(t) if x not in keep and (x in drop or any(p.match(x) for p in pats))]
        if bad:
            out.append(F("A1", t["name"], f"{len(bad)} source audit column(s) kept.",
                         [f"{c.lv('logical')}: {t['name']}." + ", ".join(bad),
                          "keep only: " + (", ".join(sorted(keep)) or "none")],
                         "Audit columns are inconsistent across systems.",
                         "Drop them, keeping only the agreed audit columns."))
    return len(c.tables), out


# ------------------------------------------------------------------ coverage and evidence
def m1(c: Ctx):
    if c.inp.summary is None or c.inp.scope is None:
        return None
    scope = c.inp.scope.get("tables", {})
    out = []
    names = [t["table"] for t in c.inp.summary.get("tables", [])]
    for n in names:
        s = scope.get(n)
        if not s:
            out.append(F("M1", n, "Bronze table has no scope decision.", [f"{c.lv('summary')}: {n}",
                                                                         f"{c.lv('scope')}: missing"],
                         "The table may be silently dropped.", "Decide scope with a reason (P2.3).", "High"))
        elif s.get("scope") != "in_scope" and not (s.get("decision_reason") or s.get("reason")):
            out.append(F("M1", n, "Out-of-scope bronze table without a reason.", [f"{c.lv('scope')}: {n}"],
                         "Nobody can tell later why it was left out.", "Record the reason (P2.3).", "High"))
    return len(names), out


def m2(c: Ctx):
    if c.inp.sttm is None or c.inp.scope is None:
        return None
    used = {s for tg in c.targets.values() for s in _source_tables(tg)}
    ins = [n for n, s in c.inp.scope.get("tables", {}).items() if s.get("scope") == "in_scope"]
    out = [F("M2", n, "In-scope bronze table is not a source of any silver table.",
             [f"{c.lv('scope')}: {n} in scope", f"{c.lv('sttm')}: not a source"],
             "Data in scope is not loaded.", "Map it in the STTM, or set it out of scope with a reason.")
           for n in ins if n not in used]
    return len(ins), out


def used_columns(c: Ctx) -> dict:
    """bronze table -> {bronze column: [silver table.column]} from the STTM."""
    used = defaultdict(lambda: defaultdict(list))
    for name, tg in c.targets.items():
        for x in tg.get("columns", []):
            src = x.get("source") or {}
            for col in src.get("columns") or []:
                used[src.get("table")][col].append(f"{name}.{x['target_column']}")
    return used


def m3(c: Ctx):
    if c.inp.sttm is None or c.inp.scope is None or c.inp.columns is None:
        return None
    used = used_columns(c)
    out, checked = [], 0
    for n, s in c.inp.scope.get("tables", {}).items():
        if s.get("scope") != "in_scope":
            continue
        meta = (c.inp.columns.get("tables", {}).get(n) or {}).get("columns", {})
        prof = {p["column"]: p for p in (c.inp.tables.get(n) or {}).get("columns", [])}
        miss = []
        for col, m in meta.items():
            checked += 1
            fill = 100 - (prof.get(col, {}).get("null_pct") or 0)
            if m.get("use") == "map" and col not in used.get(n, {}) and fill > 0:
                miss.append(f"{col} ({fill:.0f}% filled)")
        if miss:
            out.append(F("M3", n, f"{len(miss)} column(s) marked 'map' are not mapped.",
                         [f"{c.lv('columns')}: {n}." + ", ".join(miss), f"{c.lv('sttm')}: no target"],
                         "Filled source data is not carried to silver.",
                         "Map them, or change their use to drop with a reason (P2.3).", "Low"))
    return checked, out


def e1(c: Ctx):
    if c.inp.sttm is None or c.inp.summary is None:
        return None
    silver = c.inp.silver_names
    out, checked = [], 0
    for t in c.tables:
        checked += 1
        if t["name"] not in c.targets:
            out.append(F("E1", t["name"], "Logical table has no STTM mapping.", [f"{c.lv('sttm')}: missing"],
                         "The table is not backed by bronze evidence.", "Map it in the STTM (P4).", "High"))
    for name, tg in c.targets.items():
        for x in tg.get("columns", []):
            src = x.get("source") or {}
            st = src.get("table")
            if not st or _short(st) in silver:
                continue
            checked += 1
            prof = c.inp.tables.get(st)
            have = {p["column"] for p in (prof or {}).get("columns", [])}
            gone = [col for col in src.get("columns") or [] if col not in have]
            if prof is None or gone:
                out.append(F("E1", f"{name}.{x['target_column']}", "Source is not in the bronze profile.",
                             [f"{c.lv('sttm')}: {st}." + ", ".join(src.get("columns") or []),
                              f"{c.lv('summary')}: " + ("table not profiled" if prof is None
                                                        else "missing " + ", ".join(gone))],
                             "The mapping cannot be checked against live bronze.",
                             "Rerun the baseline (P1) or correct the source in the STTM.", "High"))
    return checked, out


RULES = {
    "N1": ("Table name pattern", n1, ["logical"]),
    "N2": ("Column name pattern", n2, ["logical"]),
    "N3": ("Name length", n3, ["logical"]),
    "N4": ("Class words", n4, ["logical"]),
    "N5": ("Singular names and system suffix", n5, ["logical"]),
    "K1": ("Primary keys", k1, ["logical"]),
    "K2": ("Foreign keys and roles", k2, ["logical"]),
    "K3": ("Source key as alternate key", k3, ["logical"]),
    "K4": ("Key generation strategy", k4, ["logical", "sttm"]),
    "K5": ("New key per history version", k5, ["sttm"]),
    "R1": ("Reuse conformed entities", r1, ["logical"]),
    "R2": ("Like with like", r2, ["sttm", "scope"]),
    "R3": ("Current and history apart", r3, ["sttm", "summary"]),
    "R4": ("Silver-to-Silver justified", r4, ["sttm"]),
    "R5": ("One reference code table per system", r5, ["logical"]),
    "A1": ("Audit columns", a1, ["logical"]),
    "M1": ("Every bronze table has a scope reason", m1, ["summary", "scope"]),
    "M2": ("In-scope tables are mapped", m2, ["sttm", "scope"]),
    "M3": ("Columns to map are mapped", m3, ["sttm", "scope", "columns"]),
    "E1": ("Evidence against the bronze profile", e1, ["sttm", "summary"]),
}


def run(inp) -> dict:
    """{rule: {title, state: checked | missing, checked, findings, needs}}."""
    c = Ctx(inp)
    sev = inp.profile.get("severity") or {}
    res = {}
    for rid, (title, fn, needs) in RULES.items():
        missing = [n for n in needs if getattr(inp, n) is None]
        r = None if missing else fn(c)
        if r is None:
            res[rid] = {"title": title, "state": "missing", "checked": 0, "findings": [],
                        "needs": missing or needs}
            continue
        checked, found = r
        for f in found:
            if rid in sev:
                f["severity"] = sev[rid]
            f["id"] = f"{rid}:{f['object']}"
        res[rid] = {"title": title, "state": "checked", "checked": checked, "findings": found, "needs": needs}
    return res
