"""python -m b2s_standards --project <folder> check <app> [--profile gpsc_edgo] [--system csp] [--prefix S]
   python -m b2s_standards --project <folder> mark <app> --step 7 --status Pass --note "<as typed>"
   python -m b2s_standards --project <folder> finding <app> <finding id> [--owner ...] [--closure "<as typed>"]
   python -m b2s_standards --project <folder> decide <app> --about <silver table> --text "<as typed>"
   python -m b2s_standards --project <folder> init [--profile gpsc_edgo]
   python -m b2s_standards profiles
   python -m b2s_standards install-skill <Genie skill folder>"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="b2s_standards", description="Model standards for Bronze-to-Silver (add-on)")
    ap.add_argument("--project", help="project folder (has project.yaml)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="run the rules and write the report of one application")
    c.add_argument("app")
    c.add_argument("--profile", help="profile name or path (default: project config, else b2s)")
    c.add_argument("--system", help="system code for entity suffixes and reference_code_<system>")
    c.add_argument("--prefix", help="relationship number prefix for this application (S, D, C ...)")
    c.add_argument("--playbook", default="it_data_model_review")
    m = sub.add_parser("mark", help="record a person's result for a playbook step")
    m.add_argument("app")
    m.add_argument("--step", type=int, required=True)
    m.add_argument("--status", required=True, help="Pass | Action | N/A | Not evidenced")
    m.add_argument("--note", required=True, help="the reviewer's words, exactly as typed")
    f = sub.add_parser("finding", help="record owner or closure of a finding")
    f.add_argument("app")
    f.add_argument("id")
    f.add_argument("--owner")
    f.add_argument("--closure", help="exactly as typed")
    d = sub.add_parser("decide", help="record a design decision (for example why Silver-to-Silver)")
    d.add_argument("app")
    d.add_argument("--about", required=True, help="silver table the decision is about")
    d.add_argument("--text", required=True, help="the reason, exactly as typed")
    i = sub.add_parser("init", help="write _project/model_standards/config.yaml (refuses to overwrite)")
    i.add_argument("--profile", default="b2s")
    sub.add_parser("profiles", help="list the profiles")
    sk = sub.add_parser("install-skill", help="copy the @x-model-standards skill into Genie's skill folder")
    sk.add_argument("target")
    a = ap.parse_args(argv)
    sys.dont_write_bytecode = True

    from . import build, inputs
    if a.cmd == "profiles":
        for n in inputs.profile_names():
            print(f"{n:<12} {inputs.load_profile(n).get('description', '')}")
        return 0
    if a.cmd == "install-skill":
        import shutil
        from b2s.layout import guard_write
        src = Path(__file__).resolve().parent.parent / "skills" / "x-model-standards"
        dst = guard_write(Path(a.target) / "x-model-standards")
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        print(f"skill installed: {dst}")
        return 0
    if not a.project:
        ap.error("--project is required")
    if a.cmd == "init":
        import yaml
        from b2s.project import open_project
        from b2s.store import atomic_write
        inputs.load_profile(a.profile)
        lay = open_project(a.project)
        cfg = lay.root / "_project" / "model_standards" / "config.yaml"
        if cfg.exists():
            print(f"exists, not changed: {cfg}")
            return 1
        cfg.parent.mkdir(parents=True, exist_ok=True)
        text = ("# Model standards add-on settings. systems: <app>: {code: csp, prefix: S}\n"
                + yaml.safe_dump({"profile": a.profile, "systems": {}}, sort_keys=False))
        atomic_write(cfg, text.encode("utf-8"))
        print(f"written: {cfg}")
        return 0
    if a.cmd == "mark":
        print(build.mark(a.project, a.app, a.step, a.status, a.note))
        return 0
    if a.cmd == "finding":
        print(build.own(a.project, a.app, a.id, a.owner, a.closure))
        return 0
    if a.cmd == "decide":
        print(build.decide(a.project, a.app, a.about, a.text))
        return 0
    res = build.build(a.project, a.app, profile=a.profile, system=a.system, prefix=a.prefix, playbook=a.playbook)
    data = res["data"]
    for s in data["steps"]:
        print(f"{s['id']:>2}. {s['title']:<32} {s['status']}")
    sev = {k: sum(1 for f in data["findings"] if f["severity"] == k) for k in ("High", "Medium", "Low")}
    print(f"findings: {sev['High']} High, {sev['Medium']} Medium, {sev['Low']} Low  (profile {data['profile']})")
    print(f"report: {res['html']}")
    print(f"data:   {res['json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
