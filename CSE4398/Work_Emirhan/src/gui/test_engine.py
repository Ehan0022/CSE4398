"""
Sensitivity engine tests (no GUI; Tkinter is not needed).
Usage:  python src/gui/test_engine.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine  # noqa: E402

INPUTS = os.path.join(HERE, "..", "..", "sunum_demo", "kompakt", "inputs")


def test_center_matches_cli_ozet():
    """At the center the engine gives the same configuration and cost as the CLI OZET line."""
    c, _ = engine.load_center(None)
    r = engine.solve_point(c)
    assert r["mainframe"]["label"] == "M1 3931-524 (24 CP)"
    assert round(r["mainframe"]["total"]) == 1179197
    assert r["x86"]["label"].startswith("X1 ") and round(r["x86"]["total"]) == 576454


def test_sweep_holds_other_inputs():
    """A sweep changes only the chosen input: its center point equals the center result."""
    c, _ = engine.load_center(None)
    sw = engine.sweep(c, "data_tb")
    i = sw["xs"].index(sw["center_x"])
    base = engine.solve_point(c)
    assert sw["rows"]["mid"][i]["mainframe"]["total"] == base["mainframe"]["total"]
    assert sw["rows"]["mid"][i]["x86"]["total"] == base["x86"]["total"]
    assert len(sw["xs"]) == len(set(sw["xs"]))


def test_x86_only_input_leaves_mainframe_flat():
    c, _ = engine.load_center(None)
    sw = engine.sweep(c, "staff_ratio")
    mf = {round(r["mainframe"]["total"], 6) for r in sw["rows"]["mid"]}
    xs = [r["x86"]["total"] for r in sw["rows"]["mid"]]
    assert len(mf) == 1 and xs == sorted(xs) and xs[0] < xs[-1]


def test_level_changes_with_tps():
    """As TPS rises the mainframe drawer feature steps up (Max39 -> ...); more than one color segment."""
    c, _ = engine.load_center(None)
    sw = engine.sweep(c, "tps")
    segs = engine.segments(sw["rows"]["mid"], "mainframe", "hardware")
    names = [s[0] for s in segs]
    assert names[0].endswith("Max39") and len(names) >= 3
    assert len(engine.segments(sw["rows"]["mid"], "mainframe", "tier")) > len(names)
    assert len(engine.segments(sw["rows"]["mid"], "mainframe", "architecture")) == 1


def test_infeasible_points_are_none():
    """At 99.9995% + RPO 0 x86 is infeasible; the sweep carries this as None."""
    c, _ = engine.load_center(None)
    c["rpo_seconds"] = 0
    sw = engine.sweep(c, "availability")
    last = sw["rows"]["mid"][-1]
    assert last["x86"] is None and last["mainframe"] is not None
    assert engine.segments(sw["rows"]["mid"], "x86")[-1][0] is None


def test_case_file_center():
    c, info = engine.load_center(os.path.join(INPUTS, "case_11_availability_kazanan.json"), 2)
    assert c["tps"] == 50000 and c["availability"] == 0.99999
    c8, info8 = engine.load_center(os.path.join(INPUTS, "case_08_fiyatlama_abc.json"), 1)
    assert any(s.startswith("yearly") for s in info8["ignored"])


def test_range_levels_order():
    c, _ = engine.load_center(None)
    lo, mid, hi = (engine.solve_point(c, lv) for lv in ("low", "mid", "high"))
    for side in ("mainframe", "x86"):
        assert lo[side]["total"] < mid[side]["total"] < hi[side]["total"]


def test_pdf_report_pages(tmp=None):
    """PDF report: cover + summary + 17 charts + method = 20 pages (no band, fast)."""
    import tempfile
    import matplotlib
    matplotlib.use("Agg")
    import report
    c, info = engine.load_center(None)
    path = os.path.join(tempfile.mkdtemp(), "r.pdf")
    report.build_report(c, info, path, band=False)
    with open(path, "rb") as f:
        data = f.read()
    import re
    assert data.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page(?!s)", data)) == 2 + len(engine.PARAMS) + 1
    assert len(report.winner_lines(engine.sweep(c, "staff_ratio"))) == 3   # x86 cheaper -> MF cheaper


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
