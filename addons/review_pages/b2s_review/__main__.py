"""python -m b2s_review --project <folder> build <app> [--only logical,profiling]
   python -m b2s_review install-skill <Genie skill folder>
   python -m b2s_review preview <out folder>        (sample pages, no project needed)"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="b2s_review", description="Review pages for Bronze-to-Silver (add-on)")
    ap.add_argument("--project", help="project folder (has project.yaml)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write the review pages of one application")
    b.add_argument("app")
    b.add_argument("--only", help="comma list: ontology,profiling,dependencies,process,conceptual,logical,mapping")
    pv = sub.add_parser("preview", help="write sample pages to a folder")
    pv.add_argument("out")
    sk = sub.add_parser("install-skill", help="copy the @x-review-pages skill into Genie's skill folder")
    sk.add_argument("target", help="for example /Workspace/Users/<me>/.assistant/skills")
    a = ap.parse_args(argv)
    sys.dont_write_bytecode = True
    if a.cmd == "install-skill":
        import shutil
        from b2s.layout import guard_write
        src = Path(__file__).resolve().parent.parent / "skills" / "x-review-pages"
        dst = guard_write(Path(a.target) / "x-review-pages")
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        print(f"skill installed: {dst}")
        return 0
    if a.cmd == "preview":
        from . import render, samples
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for kind, m in (("logical", samples.logical()), ("conceptual", samples.conceptual())):
            (out / f"{kind}-sample.html").write_text(render.model_page(kind, m, app="S01_sample",
                                                                       version_label=f"{kind}.v001"), encoding="utf-8")
        print(f"sample pages in {out}")
        return 0
    if not a.project:
        ap.error("--project is required for build")
    from .pages import build
    res = build(a.project, a.app, a.only.split(",") if a.only else None)
    bad = 0
    for p in res["pages"]:
        mark = "FAIL" if p["errors"] else "ok"
        print(f"{mark:4} {p['name']:<13} {p['source']:<22} {p['file']}")
        for err in p["errors"]:
            print(f"       {err}")
        bad += bool(p["errors"])
    print(f"index: {res['index']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
