"""Model standards add-on: each rule, stable relationship numbers, playbook statuses, project build, privacy, CLI."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from b2s import baseline, models, versions
from b2s.baseline.readers import LocalCsvReader
from b2s.columns import build_columns
from b2s.demo import fake_app
from b2s.demo.example_models import ALL
from b2s.project import init_project
from b2s_standards import build, inputs, rules


# ------------------------------------------------------------------ helpers
def T(name, bo, cls, pk, bk, cols, **kw):
    return {"name": name, "business_object": bo, "data_class": cls, "grain": "one row per x", "primary_key": pk,
            "business_key": bk, "columns": [{"name": c, "type": "string"} for c in cols], **kw}


def mk(profile="gpsc_edgo", tables=(), rels=(), **kw):
    inp = inputs.Inputs(root=Path("."), app="S01_csp", system="csp", prefix="S",
                        profile=inputs.load_profile(profile))
    inp.logical = {"tables": list(tables), "relationships": list(rels)}
    inp.labels = {"logical": "logical.v001", "sttm": "sttm.v001", "summary": "summary.v001", "scope": "scope.v001",
                  "columns": "columns.v001"}
    for k, v in kw.items():
        setattr(inp, k, v)
    return inp


def found(inp, rule):
    return rules.run(inp)[rule]["findings"]


def target(name, cls, sources, cols=()):
    return {"target_table": name, "data_class": cls, "sources": list(sources), "columns": list(cols)}


# ------------------------------------------------------------------ naming and keys (gpsc_edgo)
GOOD = T("shipment_csp", "Shipment", "event", ["shipment_id"], ["shipment_source_id"],
         ["shipment_id", "shipment_source_id", "ship_dt", "status_cd"])


def test_clean_table_has_no_findings():
    res = rules.run(mk(tables=[GOOD]))
    assert [f for r in res.values() for f in r["findings"]] == []


def test_naming_rules():
    bad = T("Shipments_Of_The_Customer_Order", "Shipment", "event", ["shipment_sk"], ["plan_id"],
            ["shipment_sk", "plan_id", "a_really_long_column_name_over_thirty", "status"])
    inp = mk(tables=[bad])
    assert found(inp, "N1") and found(inp, "N2") == []
    assert "longer than 30" in found(inp, "N3")[0]["finding"]
    n4 = found(inp, "N4")[0]
    assert "status" in n4["evidence"][0] and n4["severity"] == "Medium"
    ok = T("orders_csp", "Order", "event", ["orders_id"], ["orders_source_id"], ["orders_id", "orders_source_id"])
    n5 = [f["finding"] for f in found(mk(tables=[ok]), "N5")]
    assert any("plural" in x for x in n5)
    assert not any("_csp" in x for x in n5)             # has the system suffix
    nosuf = T("shipment", "Shipment", "event", ["shipment_id"], ["shipment_source_id"], ["shipment_id"])
    assert any("does not end in _csp" in f["finding"] for f in found(mk(tables=[nosuf]), "N5"))


def test_primary_and_alternate_keys():
    t = T("shipment_csp", "Shipment", "event", ["shipment_sk"], ["plan_id"], ["shipment_sk", "plan_id"])
    inp = mk(tables=[t])
    assert "should be shipment_id" in found(inp, "K1")[0]["finding"]
    assert "shipment_source_id" in found(inp, "K3")[0]["finding"]


def test_composite_key_referenced_needs_surrogate():
    p = T("price_csp", "Price", "agreement", ["contract_id", "part_id"], [], ["contract_id", "part_id"])
    c = T("order_line_csp", "Order", "event", ["order_line_id"], [], ["order_line_id", "contract_id"])
    rel = {"from": "order_line_csp", "to": "price_csp", "fk_column": "contract_id", "cardinality": "N:1"}
    assert any("hash surrogate" in f["action"] for f in found(mk(tables=[p, c], rels=[rel]), "K1"))


def test_foreign_keys_need_roles_when_parent_used_twice():
    party = T("party_csp", "Party", "master", ["party_id"], ["party_source_id"], ["party_id", "party_source_id"])
    ship = T("shipment_csp", "Shipment", "event", ["shipment_id"], ["shipment_source_id"],
             ["shipment_id", "shipment_source_id", "party_id", "consignee_party_id"])
    r1 = {"from": "shipment_csp", "to": "party_csp", "fk_column": "party_id", "cardinality": "N:1"}
    r2 = {"from": "shipment_csp", "to": "party_csp", "fk_column": "consignee_party_id", "cardinality": "N:1"}
    f = found(mk(tables=[party, ship], rels=[r1, r2]), "K2")
    assert len(f) == 1 and "role prefix" in f[0]["finding"] and f[0]["object"] == "shipment_csp.party_id"
    r1["fk_column"] = "shipper_party_id"
    ship["columns"][2]["name"] = "shipper_party_id"
    assert found(mk(tables=[party, ship], rels=[r1, r2]), "K2") == []
    r1["fk_column"] = "sender_ref"
    assert "not named after its parent" in found(mk(tables=[party, ship], rels=[r1, r2]), "K2")[0]["finding"]


def test_new_key_per_history_version():
    t = T("rate_csp", "Rate", "agreement", ["rate_id"], ["rate_source_id"], ["rate_id", "valid_from"])
    sk = {"target_column": "rate_id", "rule": "surrogate_key", "derived_from": ["rate_source_id"]}
    vf = {"target_column": "valid_from", "rule": "direct"}
    inp = mk(tables=[t], sttm={"tables": [target("rate_csp", "agreement", [], [sk, vf])]})
    assert "does not change with each version" in found(inp, "K5")[0]["finding"]
    sk["derived_from"].append("valid_from")
    assert found(inp, "K5") == []


def test_key_strategy_is_low_and_only_for_unreferenced():
    t = T("event_csp", "Event", "event", ["event_id"], [], ["event_id"])
    sk = {"target_column": "event_id", "rule": "surrogate_key", "derived_from": ["x"]}
    f = found(mk(tables=[t], sttm={"tables": [target("event_csp", "event", [], [sk])]}), "K4")
    assert f and f[0]["severity"] == "Low" and "auto-increment" in f[0]["finding"]


# ------------------------------------------------------------------ modelling rules
def test_reuse_conformed_entity():
    t = T("supplier_csp", "Supplier", "master", ["supplier_id"], ["supplier_source_id"], ["supplier_id"])
    ent = [{"name": "Supplier", "business_object": "Supplier", "target_table": "supplier"}]
    f = found(mk(tables=[t], entities=ent), "R1")
    assert f[0]["severity"] == "High" and "Reuse supplier" in f[0]["action"]
    plant = T("plant_csp", "Plant", "master", ["plant_id"], [], ["plant_id"])
    assert "not a conformed entity" in found(mk(tables=[plant]), "R1")[0]["finding"]


def test_like_with_like():
    a = T("container_csp", "Container", "master", ["container_id"], [], ["container_id"])
    b = T("reference_code_csp", "StatusCode", "reference", ["reference_code_id"], [], ["reference_code_id"])
    scope = {"tables": {"s.cntr": {"scope": "in_scope", "business_object": "Container"},
                        "s.status": {"scope": "in_scope", "business_object": "StatusCode"}}}
    st = {"tables": [target("container_csp", "master", ["s.cntr", "s.status"])]}
    f = found(mk(tables=[a, b], sttm=st, scope=scope), "R2")
    assert f and "Main and reference" in f[0]["finding"]


def test_current_and_history_kept_apart():
    st = {"tables": [target("order_csp", "event", ["s.order", "s.order_hist"])]}
    prof = {"s.order": {"key": ["order_no"], "columns": []}, "s.order_hist": {"key": ["order_no"], "columns": []}}
    inp = mk(tables=[GOOD], sttm=st, summary={"tables": []})
    inp.tables = prof
    f = found(inp, "R3")
    assert f and "current and history" in f[0]["evidence"][1]
    prof["s.order_hist"]["key"] = ["order_no", "version_no"]
    st["tables"][0]["sources"] = ["s.order", "s.order_v2"]
    inp.tables = {"s.order": prof["s.order"], "s.order_v2": prof["s.order_hist"]}
    assert "different keys" in found(inp, "R3")[0]["evidence"][1]


def test_silver_to_silver_needs_a_recorded_reason():
    emp = T("employee", "Employee", "master", ["employee_id"], [], ["employee_id"])
    buyer = T("buyer_csp", "Buyer", "master", ["buyer_id"], [], ["buyer_id"])
    st = {"tables": [target("buyer_csp", "master", ["silver.employee"])]}
    inp = mk(tables=[emp, buyer], sttm=st)
    assert found(inp, "R4")
    inp.review = {"decisions": [{"about": "buyer_csp", "text": "buyers are a subset of employees"}]}
    assert found(inp, "R4") == []
    assert rules.run(mk(tables=[GOOD], sttm={"tables": []}))["R4"]["checked"] == 0


def test_one_reference_code_table_per_system():
    a = T("status_csp", "Status", "reference", ["status_id"], [], ["status_id"])
    b = T("country_csp", "Country", "reference", ["country_id"], [], ["country_id"])
    f = found(mk(tables=[a, b]), "R5")
    assert "reference_code_csp" in f[0]["action"]
    one = T("reference_code_csp", "Code", "reference", ["reference_code_id"], [], ["reference_code_id"])
    assert found(mk(tables=[one]), "R5") == []


def test_audit_columns():
    t = T("order_csp", "Order", "event", ["order_id"], [], ["order_id", "create_gmin", "tcn", "updated_ts",
                                                             "source_update_ts"])
    ev = found(mk(tables=[t]), "A1")[0]["evidence"][0]
    assert "create_gmin" in ev and "tcn" in ev and "updated_ts" in ev and "source_update_ts" not in ev


# ------------------------------------------------------------------ coverage and evidence
def test_scope_mapping_and_evidence():
    summary = {"tables": [{"table": "s.a"}, {"table": "s.b"}, {"table": "s.c"}]}
    scope = {"tables": {"s.a": {"scope": "in_scope"}, "s.b": {"scope": "out_of_scope", "reason": ""}}}
    col = {"target_column": "x_cd", "rule": "direct", "source": {"table": "s.a", "columns": ["x", "gone"]}}
    st = {"tables": [target("a_csp", "event", ["s.a"], [col])]}
    inp = mk(tables=[T("a_csp", "A", "event", ["a_id"], [], ["a_id", "x_cd"])], sttm=st, scope=scope,
             summary=summary, columns={"tables": {"s.a": {"columns": {"x": {"use": "map"}, "y": {"use": "map"}}}}})
    inp.tables = {"s.a": {"columns": [{"column": "x", "null_pct": 0.0}, {"column": "y", "null_pct": 40.0}]}}
    m1 = {f["object"]: f["finding"] for f in found(inp, "M1")}
    assert "without a reason" in m1["s.b"] and "no scope decision" in m1["s.c"]
    assert found(inp, "M2") == []
    m3 = found(inp, "M3")[0]
    assert "y (60% filled)" in m3["evidence"][0]
    e1 = found(inp, "E1")[0]
    assert "missing gone" in e1["evidence"][1]


def test_missing_inputs_are_not_evidenced():
    res = rules.run(mk(tables=[GOOD]))
    assert res["R3"]["state"] == "missing" and "sttm" in res["R3"]["needs"]
    pb = inputs.load_playbook()
    steps = {s["id"]: s for s in build.evaluate(pb, res, {})}
    assert steps[4]["status"] == "Not evidenced" and steps[10]["status"] == "Pass"
    assert steps[6]["status"] == "N/A"                  # no reference tables to check


def test_recorded_result_is_kept_exactly():
    res = rules.run(mk(tables=[GOOD]))
    note = "ok per SME walkthrough 3 Dec, see minutes §2"
    steps = {s["id"]: s for s in build.evaluate(inputs.load_playbook(), res,
                                                {"steps": {12: {"status": "Pass", "note": note}}})}
    assert steps[12]["status"] == "Pass" and steps[12]["recorded"]["note"] == note


def test_b2s_profile_follows_framework_naming():
    p = inputs.load_profile("b2s")
    assert p["keys"]["surrogate_suffix"] == "_sk" and p["naming"]["table_pattern"].startswith("^slv_")
    t = T("slv_mst_part", "Part", "master", ["part_sk"], ["part_number"], ["part_sk", "part_number"])
    inp = mk("b2s", tables=[t])
    assert found(inp, "K1") == [] and found(inp, "K3") == [] and found(inp, "N1") == []


def test_unknown_profile():
    with pytest.raises(ValueError, match="known"):
        inputs.load_profile("nope")


# ------------------------------------------------------------------ project build
@pytest.fixture
def demo(tmp_path):
    proj = init_project(tmp_path / "proj", "Demo")
    fake = fake_app.make_fake_app(tmp_path / "fake")
    fake_app.install(proj, fake)
    app = fake["app"]
    baseline.run(proj, app, LocalCsvReader(fake["bronze_root"]))
    for kind in models.MODELS:
        versions.save(proj, proj.stem(app, f"models/{kind}"), "yaml", ALL[kind], reason="test", app=app)
    build_columns(proj, app)
    versions.save(proj, proj.stem(app, "sttm/sttm"), "json", STTM, reason="test", app=app)
    return proj, app


def _c(col, rule, table=None, cols=(), **kw):
    return {"target_column": col, "rule": rule, "type": "string", "status": "known",
            "source": {"table": table, "columns": list(cols)} if table else None, **kw}


# The STTM the framework drafts for the example logical model (saved directly: drafting needs CP3 in the chat).
STTM = {"app": "S90_yardops", "logical_version": "v001", "tables": [
    {"target_table": "slv_container", "data_class": "master", "sources": ["yard.cntr_mst"], "columns": [
        _c("container_sk", "surrogate_key", derived_from=["container_no"]),
        _c("container_no", "normalised_key", "yard.cntr_mst", ["cntr_no"]),
        _c("iso_type", "direct", "yard.cntr_mst", ["iso_type"])]},
    {"target_table": "slv_shipment", "data_class": "event", "sources": ["yard.mv_plan"], "columns": [
        _c("shipment_sk", "surrogate_key", derived_from=["plan_id"]),
        _c("plan_id", "direct", "yard.mv_plan", ["plan_id"])]},
    {"target_table": "slv_shipment_leg", "data_class": "event", "sources": ["yard.mv_leg"], "columns": [
        _c("shipment_leg_sk", "surrogate_key", derived_from=["plan_id", "leg_no"]),
        _c("plan_id", "direct", "yard.mv_leg", ["plan_id"]),
        _c("leg_no", "direct", "yard.mv_leg", ["leg_no"]),
        _c("shipment_sk", "lookup_fk", "yard.mv_leg", ["plan_id"]),
        _c("container_sk", "lookup_fk", "yard.mv_leg", ["cntr_no"])]}]}


def test_build_writes_report(demo):
    proj, app = demo
    res = build.build(proj.root, app, profile="gpsc_edgo")
    out = proj.app_dir(app) / "review" / "standards"
    files = {f.name for f in out.iterdir()}
    assert {"standards-v001.html", "findings-v001.json", "relationship_ids.yaml"} <= files
    assert not any(versions.VER_RE.match(f) or f.endswith(".meta.json") for f in files)
    html = Path(res["html"]).read_text(encoding="utf-8")
    assert "<script src" not in html and "http://" not in html and "https://" not in html
    for tab in ("SME playbook", "Entities (3NF)", "Mapping coverage", "Design decisions"):
        assert tab in html
    data = json.loads(Path(res["json"]).read_text(encoding="utf-8"))
    assert data["inputs"]["sttm"].startswith("sttm.v") and len(data["steps"]) == 12
    assert {s["status"] for s in data["steps"]} <= set(build.STATUSES)


def test_report_never_shows_sensitive_values(demo):
    proj, app = demo
    res = build.build(proj.root, app, profile="gpsc_edgo")
    text = Path(res["html"]).read_text(encoding="utf-8") + Path(res["json"]).read_text(encoding="utf-8")
    assert [v for v in fake_app.sensitive_values() if v and v in text] == []


def test_relationship_numbers_are_stable(demo):
    proj, app = demo
    first = build.build(proj.root, app)["data"]["relationships"]
    assert first and all(re.match(r"^[A-Z]+/\d+$", v) for v in first.values())
    model = json.loads(json.dumps(ALL["logical"]))
    removed = model["relationships"].pop(0)
    model["relationships"].insert(0, {"from": "slv_shipment", "to": "slv_container", "fk_column": "container_sk",
                                      "cardinality": "N:1"})
    versions.save(proj, proj.stem(app, "models/logical"), "yaml", model, reason="test", app=app)
    second = build.build(proj.root, app)["data"]["relationships"]
    for k, v in second.items():
        if k in first:
            assert first[k] == v
    new = second["slv_shipment|slv_container|container_sk"]
    assert new not in first.values()                    # the removed one's number is not reused
    assert build.rel_key(removed) not in second


def test_cross_system_numbers(demo):
    proj, app = demo
    ent = yaml.safe_load((proj.root / "_project" / "entities.yaml").read_text(encoding="utf-8"))
    ent["entities"].append({"name": "Container", "business_object": "Container", "target_table": "slv_container"})
    (proj.root / "_project" / "entities.yaml").write_text(yaml.safe_dump(ent), encoding="utf-8")
    ids = build.build(proj.root, app)["data"]["relationships"]
    assert ids["slv_shipment_leg|slv_container|container_sk"].startswith("X/")
    assert (proj.root / "_project" / "model_standards" / "cross_ids.yaml").exists()


def test_framework_check_unchanged(demo, capsys):
    """The add-on's files do not add or remove a single problem in the framework's own check."""
    proj, app = demo
    from b2s.cli import main as b2s_main

    def check():
        with pytest.raises(SystemExit) as ex:
            b2s_main(["--project", str(proj.root), "check", app])
        return ex.value.code, capsys.readouterr().out
    before = check()
    build.build(proj.root, app, profile="gpsc_edgo")
    build.decide(proj.root, app, "slv_shipment", "plans are loaded as-is")
    assert check() == before


# ------------------------------------------------------------------ command line
def test_cli(demo, capsys):
    from b2s_standards.__main__ import main
    proj, app = demo
    root = str(proj.root)
    assert main(["profiles"]) == 0 and "gpsc_edgo" in capsys.readouterr().out
    assert main(["--project", root, "init", "--profile", "gpsc_edgo"]) == 0
    assert main(["--project", root, "init"]) == 1                          # never overwrites
    assert main(["--project", root, "check", app]) == 0
    out = capsys.readouterr().out
    assert "profile gpsc_edgo" in out and "report:" in out
    note = "Reviewed with the SME; FK naming fine"
    assert main(["--project", root, "mark", app, "--step", "8", "--status", "Pass", "--note", note]) == 0
    assert main(["--project", root, "finding", app, "K1:slv_container", "--owner", "data-architect"]) == 0
    rv = yaml.safe_load((proj.app_dir(app) / "review" / "standards" / "review.yaml").read_text(encoding="utf-8"))
    assert rv["steps"][8]["note"] == note and rv["steps"][8]["by"] == "worker@example.com"
    data = build.build(proj.root, app)["data"]
    assert next(f for f in data["findings"] if f["id"] == "K1:slv_container")["owner"] == "data-architect"
    with pytest.raises(ValueError):
        build.mark(proj.root, app, 1, "OK", "x")
    with pytest.raises(ValueError):
        build.decide(proj.root, app, "slv_x", "  ")


def test_install_skill(tmp_path):
    from b2s_standards.__main__ import main
    assert main(["install-skill", str(tmp_path / "skills")]) == 0
    assert (tmp_path / "skills" / "x-model-standards" / "SKILL.md").exists()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_page_script_parses(demo, tmp_path):
    proj, app = demo
    html = Path(build.build(proj.root, app)["html"]).read_text(encoding="utf-8")
    js = re.findall(r"<script>(.*?)</script>", html, re.S)[-1]
    f = tmp_path / "page.js"
    f.write_text(js, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
