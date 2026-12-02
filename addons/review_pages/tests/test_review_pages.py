"""Review pages add-on: layout quality, same graph as the Mermaid, privacy, files written, contrast, script."""
import json
import re
import shutil
import subprocess
import time

import pytest

from b2s import baseline, models, versions
from b2s.baseline.readers import LocalCsvReader
from b2s.demo import fake_app
from b2s.demo.example_models import ALL
from b2s.project import init_project
from b2s_review import diagram, engine, pages, render, samples, theme
from test_m1_8b_viewer import big_logical, big_mapping

CASES = {**{k: (k, v) for k, v in ALL.items()}, "logical_big": ("logical", big_logical()),
         "mapping_big": ("mapping", big_mapping()), "logical_real": ("logical", samples.logical()),
         "conceptual_real": ("conceptual", samples.conceptual())}


def built(case):
    kind, model = CASES[case]
    graph = models.parse_mermaid(models.to_mermaid(kind, model))
    return kind, model, graph, diagram.build(kind, model, graph)


# ------------------------------------------------------------------ layout
def _segments(points):
    return [(points[i], points[i + 1]) for i in range(len(points) - 1)]


def _collinear_overlap(s, t):
    (a, b), (c, d) = s, t
    if a[1] == b[1] == c[1] == d[1]:
        lo, hi = max(min(a[0], b[0]), min(c[0], d[0])), min(max(a[0], b[0]), max(c[0], d[0]))
        return hi - lo > 0.5
    if a[0] == b[0] == c[0] == d[0]:
        lo, hi = max(min(a[1], b[1]), min(c[1], d[1])), min(max(a[1], b[1]), max(c[1], d[1]))
        return hi - lo > 0.5
    return False


def _on_border(p, b):
    x, y = p
    inside_x = b["x"] - 0.2 <= x <= b["x"] + b["w"] + 0.2
    inside_y = b["y"] - 0.2 <= y <= b["y"] + b["h"] + 0.2
    on_v = abs(x - b["x"]) < 0.2 or abs(x - b["x"] - b["w"]) < 0.2
    on_h = abs(y - b["y"]) < 0.2 or abs(y - b["y"] - b["h"]) < 0.2
    return (on_v and inside_y) or (on_h and inside_x)


@pytest.mark.parametrize("case", sorted(CASES))
def test_layout_is_clean(case):
    kind, model, graph, b = built(case)
    assert models.validate(kind, model) == []
    for level in b["levels"]:
        lay = level["layout"]
        boxes = list(lay["nodes"].items())
        for i, (n1, b1) in enumerate(boxes):
            for n2, b2 in boxes[i + 1:]:
                assert not engine.overlaps(b1, b2, gap=20), f"{level['key']}: boxes {n1} and {n2} overlap"
        for l in lay["labels"]:
            for n, bx in boxes:
                assert not engine.overlaps(l, bx), f"{level['key']}: label of edge {l['edge']} covers {n}"
        for i, l1 in enumerate(lay["labels"]):
            for l2 in lay["labels"][i + 1:]:
                assert not engine.overlaps(l1, l2), f"labels {l1['edge']} and {l2['edge']} overlap"
        segs = {}
        for ed in lay["edges"]:
            pts = ed["points"]
            assert all(p[0] == q[0] or p[1] == q[1] for p, q in _segments(pts)), f"edge {ed['edge']} not orthogonal"
            e = graph["edges"][ed["edge"]]
            assert _on_border(pts[0], lay["nodes"][e["from"]]) and _on_border(pts[-1], lay["nodes"][e["to"]])
            segs[ed["edge"]] = _segments(pts)
        keys = sorted(segs)
        for i, k1 in enumerate(keys):            # no two connectors share a stretch of line
            for k2 in keys[i + 1:]:
                for s in segs[k1]:
                    for t in segs[k2]:
                        assert not _collinear_overlap(s, t), f"{level['key']}: edges {k1} and {k2} run on top of each other"
        for n, bx in boxes:                       # text fits
            spec = level["specs"][n]
            assert spec["w"] == bx["w"] and len(spec["title"]) * diagram.CWB <= bx["w"]


def test_tables_spread_over_rows_and_columns():
    _, _, _, b = built("logical_real")
    cells = [n["cell"] for n in b["levels"][0]["layout"]["nodes"].values()]
    assert len({c for c, _ in cells}) >= 3 and len({r for _, r in cells}) >= 3
    _, _, _, b = built("logical_big")
    cells = [n["cell"] for n in b["levels"][0]["layout"]["nodes"].values()]
    assert len({c for c, _ in cells}) >= 5 and len({r for _, r in cells}) >= 5


def test_linked_tables_are_close():
    _, _, graph, b = built("logical_real")
    nodes = b["levels"][0]["layout"]["nodes"]
    dist = [abs(nodes[e["from"]]["cell"][0] - nodes[e["to"]]["cell"][0]) +
            abs(nodes[e["from"]]["cell"][1] - nodes[e["to"]]["cell"][1]) for e in graph["edges"]]
    assert sum(dist) / len(dist) <= 2.0


def test_levels_share_the_placement():
    _, _, _, b = built("logical_real")
    cells = [{n: tuple(v["cell"]) for n, v in l["layout"]["nodes"].items()} for l in b["levels"]]
    assert cells[0] == cells[1] == cells[2]
    sizes = [sum(v["h"] for v in l["layout"]["nodes"].values()) for l in b["levels"]]
    assert sizes[0] > sizes[1] > sizes[2]          # all columns > keys > tables only


def test_mapping_keeps_three_columns():
    _, _, _, b = built("mapping")
    nodes = b["levels"][0]["layout"]["nodes"]
    xs = {p: {n["cell"][0] for k, n in nodes.items() if k.startswith(p)} for p in ("bo_", "s_", "b_")}
    assert xs == {"bo_": {0}, "s_": {1}, "b_": {2}}


def test_separate_groups_do_not_mix():
    cells = engine.place_grid(list("abcdef"), [("a", "b"), ("b", "c"), ("d", "e"), ("e", "f")])
    left = {cells[i][0] for i in "abc"}
    right = {cells[i][0] for i in "def"}
    assert max(left) < min(right) or max(right) < min(left) or \
        {cells[i][1] for i in "abc"}.isdisjoint({cells[i][1] for i in "def"})


def test_fast_and_deterministic():
    t = time.time()
    a = render.model_page("logical", big_logical(), app="S01_x", version_label="logical.v001")
    assert time.time() - t < 10
    assert a == render.model_page("logical", big_logical(), app="S01_x", version_label="logical.v001")


# ------------------------------------------------------------------ same graph as the Mermaid (framework check)
@pytest.mark.parametrize("case", sorted(CASES))
def test_page_passes_framework_view_check(case):
    kind, model = CASES[case]
    html = render.model_page(kind, model, app="S01_x", version_label=f"{kind}.v001")
    assert render.check(kind, model, html) == []
    assert "<script src" not in html and "http://" not in html and "https://" not in html
    g = json.loads(re.search(r'<script type="application/json" id="graph">(.*?)</script>', html, re.S).group(1))
    assert g == models.graph_of(kind, model)


def test_check_catches_an_edited_page():
    html = render.model_page("logical", ALL["logical"], app="S01_x", version_label="logical.v001")
    assert render.check("logical", ALL["logical"], html.replace("}o--||", "||--||", 1).replace(
        '"card": "N:1"', '"card": "1:1"', 1))


def test_notation_and_status_shown():
    html = render.model_page("logical", ALL["logical"], app="S01_x", version_label="logical.v001")
    assert "N:1 — many slv_shipment_leg, one slv_shipment" in html and "}o--||" in html
    assert 'class="symc"' in html                       # zero-or-many circle
    assert 'class="rel st-assumed"' in html and "A-0004" in html and "Q-0004" in html
    assert 'data-pk="1"' in html and "chip c-pk" in html and "chip c-fk" in html and "chip c-bk" in html


def test_subject_areas_for_large_models():
    html = render.model_page("logical", big_logical(), app="S01_x", version_label="logical.v001")
    assert 'class="grp" data-group="Obj0"' in html
    assert 'class="grp"' not in render.model_page("logical", ALL["logical"], app="S01_x", version_label="v")


# ------------------------------------------------------------------ contrast, script
@pytest.mark.parametrize("name", ["light", "dark"])
def test_contrast(name):
    bad = [(w, round(theme.contrast(f, b), 2), m) for w, f, b, m in theme.pairs(name) if theme.contrast(f, b) < m]
    assert bad == []


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_page_script_parses(tmp_path):
    html = render.model_page("logical", samples.logical(), app="S01_x", version_label="logical.v001")
    js = re.findall(r"<script>(.*?)</script>", html, re.S)[-1]
    f = tmp_path / "page.js"
    f.write_text(js, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ------------------------------------------------------------------ project build, privacy
@pytest.fixture
def demo(tmp_path):
    proj = init_project(tmp_path / "proj", "Demo")
    fake = fake_app.make_fake_app(tmp_path / "fake")
    fake_app.install(proj, fake)
    app = fake["app"]
    baseline.run(proj, app, LocalCsvReader(fake["bronze_root"]))
    for kind in models.MODELS:
        versions.save(proj, proj.stem(app, f"models/{kind}"), "yaml", ALL[kind], reason="test", app=app)
    return proj, app


def test_build_writes_every_level(demo):
    proj, app = demo
    res = pages.build(proj.root, app)
    names = {p["name"] for p in res["pages"]}
    assert {"profiling", *models.MODELS} <= names
    assert all(p["errors"] == [] for p in res["pages"])
    out = proj.app_dir(app) / "review" / "pages"
    files = {f.name for f in out.iterdir()}
    assert "index.html" in files and "logical-v001.html" in files and "profiling-v001.html" in files
    assert not any(versions.VER_RE.match(f) or f.endswith(".meta.json") for f in files)   # not version files
    idx = (out / "index.html").read_text(encoding="utf-8")
    assert all(f'href="{k}-v001.html"' in idx for k in models.MODELS)


def test_build_only_keeps_index_complete(demo):
    proj, app = demo
    pages.build(proj.root, app)
    pages.build(proj.root, app, only=["logical"])
    idx = (proj.app_dir(app) / "review" / "pages" / "index.html").read_text(encoding="utf-8")
    assert 'href="mapping-v001.html"' in idx and 'href="profiling-v001.html"' in idx


def test_profiling_never_shows_sensitive_values(demo):
    proj, app = demo
    pages.build(proj.root, app, only=["profiling"])
    out = proj.app_dir(app) / "review" / "pages"
    text = "".join(f.read_text(encoding="utf-8") for f in out.glob("*.html"))
    leaked = [v for v in fake_app.sensitive_values() if v and v in text]
    assert leaked == []
    assert "hidden (sensitive)" in text


def test_ontology_pages(demo):
    proj, app = demo
    res = pages.build(proj.root, app, only=["ontology"])
    out = proj.app_dir(app) / "review" / "pages"
    if not (proj.root / "_project" / "business.yaml").exists():
        pytest.skip("project has no business ontology")
    assert any(p["name"] == "ontology" for p in res["pages"])
    html = (out / "ontology.html").read_text(encoding="utf-8")
    assert "Processes × business objects" in html and '<svg class="dg"' in html
    assert (out / "ontology-model.html").exists()


# ------------------------------------------------------------------ command line
def test_cli_preview_and_install_skill(tmp_path, capsys):
    from b2s_review.__main__ import main
    assert main(["preview", str(tmp_path / "prev")]) == 0
    assert (tmp_path / "prev" / "logical-sample.html").exists()
    assert main(["install-skill", str(tmp_path / "skills")]) == 0
    assert (tmp_path / "skills" / "x-review-pages" / "SKILL.md").exists()


def test_cli_build(demo, capsys):
    from b2s_review.__main__ import main
    proj, app = demo
    assert main(["--project", str(proj.root), "build", app]) == 0
    out = capsys.readouterr().out
    assert "FAIL" not in out and "logical" in out and "index:" in out
