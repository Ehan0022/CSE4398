"""
Duyarlilik motoru testleri (arayuzsuz; matplotlib / Tkinter gerekmez).
Calistirma:  python src/arayuz/test_motor.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import motor  # noqa: E402

INPUTS = os.path.join(HERE, "..", "..", "sunum_demo", "kompakt", "inputs")


def test_center_matches_cli_ozet():
    """Merkez noktada motor, CLI OZET satiriyla ayni yapilandirma ve maliyeti verir."""
    c, _ = motor.load_center(None)
    r = motor.solve_point(c)
    assert r["mainframe"]["ozet"] == "M1 3931-524 (24 CP)"
    assert round(r["mainframe"]["total"]) == 1179197
    assert r["x86"]["ozet"].startswith("X1 ") and round(r["x86"]["total"]) == 576454


def test_sweep_holds_other_inputs():
    """Tarama yalnizca secilen girdiyi degistirir: merkez noktasi merkezle ayni sonucu verir."""
    c, _ = motor.load_center(None)
    sw = motor.sweep(c, "data_tb")
    i = sw["xs"].index(sw["center_x"])
    base = motor.solve_point(c)
    assert sw["rows"]["mid"][i]["mainframe"]["total"] == base["mainframe"]["total"]
    assert sw["rows"]["mid"][i]["x86"]["total"] == base["x86"]["total"]
    assert len(sw["xs"]) == len(set(sw["xs"]))


def test_x86_only_input_leaves_mainframe_flat():
    c, _ = motor.load_center(None)
    sw = motor.sweep(c, "staff_ratio")
    mf = {round(r["mainframe"]["total"], 6) for r in sw["rows"]["mid"]}
    xs = [r["x86"]["total"] for r in sw["rows"]["mid"]]
    assert len(mf) == 1 and xs == sorted(xs) and xs[0] < xs[-1]


def test_level_changes_with_tps():
    """TPS arttikca mainframe drawer ozelligi yukselir (Max39 -> ...); renk parcasi sayisi > 1."""
    c, _ = motor.load_center(None)
    sw = motor.sweep(c, "tps")
    segs = motor.segments(sw["rows"]["mid"], "mainframe", "donanim")
    names = [s[0] for s in segs]
    assert names[0].endswith("Max39") and len(names) >= 3
    assert len(motor.segments(sw["rows"]["mid"], "mainframe", "kademe")) > len(names)
    assert len(motor.segments(sw["rows"]["mid"], "mainframe", "mimari")) == 1


def test_infeasible_points_are_none():
    """%99,9995 + RPO 0'da x86 kurulamaz; tarama bunu None olarak tasir."""
    c, _ = motor.load_center(None)
    c["rpo_seconds"] = 0
    sw = motor.sweep(c, "availability")
    last = sw["rows"]["mid"][-1]
    assert last["x86"] is None and last["mainframe"] is not None
    assert motor.segments(sw["rows"]["mid"], "x86")[-1][0] is None


def test_case_file_center():
    c, info = motor.load_center(os.path.join(INPUTS, "case_11_availability_kazanan.json"), 2)
    assert c["tps"] == 50000 and c["availability"] == 0.99999
    c8, info8 = motor.load_center(os.path.join(INPUTS, "case_08_fiyatlama_abc.json"), 1)
    assert any(s.startswith("yearly") for s in info8["yok_sayilan"])


def test_range_levels_order():
    c, _ = motor.load_center(None)
    lo, mid, hi = (motor.solve_point(c, lv) for lv in ("low", "mid", "high"))
    for side in ("mainframe", "x86"):
        assert lo[side]["total"] < mid[side]["total"] < hi[side]["total"]


def test_pdf_report_pages(tmp=None):
    """PDF rapor: kapak + ozet + 17 grafik + yontem = 20 sayfa (bantsiz, hizli)."""
    import tempfile
    import matplotlib
    matplotlib.use("Agg")
    import rapor
    c, info = motor.load_center(None)
    path = os.path.join(tempfile.mkdtemp(), "r.pdf")
    rapor.build_report(c, info, path, band=False)
    with open(path, "rb") as f:
        data = f.read()
    import re
    assert data.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page(?!s)", data)) == 2 + len(motor.PARAMS) + 1
    assert len(rapor.winner_lines(motor.sweep(c, "staff_ratio"))) == 3   # x86 ucuz -> MF ucuz


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
