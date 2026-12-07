"""
PDF sensitivity report: the charts and commentary (level transitions, winner
regions) of the 17 one-input sweeps around one center point, in a single PDF.

Pages (A4 landscape):
  1. Center point: source, all inputs, the cheapest feasible configuration of
     both sides with its low / mid / high range, and how to read the charts
  2. Summary table: swept range, winner regions and level count per input
  3..19. One page per input: the same chart as in the GUI + commentary
  20. Method and limitations

Usage (from the Work_Emirhan folder):
  python src/gui/report.py                                   # default center (Case 1)
  python src/gui/report.py --input sunum_demo/kompakt/inputs/case_04_availability.json --run 2
  python src/gui/report.py --all-cases                       # every run of every case
  python src/gui/report.py --no-band --level tier --output my_report.pdf
Default output folder: data/out/reports/
"""
import argparse
import datetime
import glob
import json
import os
import sys
import textwrap

import matplotlib
if __name__ == "__main__":
    matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import engine  # noqa: E402
from plotting import MUTED, SIDE_NAME, SIDES, TEXT, draw_sweep, money  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(ROOT, "data", "out", "reports")
INPUTS = os.path.join(ROOT, "sunum_demo", "kompakt", "inputs")
A4 = (11.69, 8.27)
MONO = "DejaVu Sans Mono"
DEFAULT_NAME = "reference_case01_default"

INPUT_LABELS = [
    ("tps", "TPS (peak)"), ("workload", "Workload profile"), ("availability", "Availability"),
    ("rpo_seconds", "RPO (s)"), ("rto_minutes", "RTO (min)"), ("latency_ms", "Latency target (ms)"),
    ("latency_percentile", "Latency percentile"), ("data_tb", "Data volume (TB)"),
    ("data_growth", "Data growth (ratio/year)"), ("sql_reads", "Point reads / transaction"),
    ("sql_range_reads", "Range reads / transaction"), ("sql_writes", "Writes / transaction"),
    ("staff_ratio", "x86 staff ratio"), ("pg_support", "PG support ($/core/year)"),
    ("unmasked_share", "Unmasked share u"), ("price_epoch", "Commodity price epoch"),
    ("backup_target", "Backup target"), ("db", "x86 database filter"),
    ("hypervisor", "x86 hypervisor filter"), ("placement", "x86 placement filter"),
    ("allow_extrapolation", "Uncalibrated x86 nodes"),
]

WINNER_TEXT = {"mainframe": "mainframe cheaper", "x86": "x86 cheaper",
               "mainframe only": "only mainframe is feasible",
               "x86 only": "only x86 is feasible",
               "neither": "neither side is feasible"}
assert set(WINNER_TEXT) == set(engine.WINNERS)


def center_text(c):
    parts = [f"{float(c['tps']):,.0f} TPS", c["workload"], engine.pct(float(c["availability"]))]
    for k, fmt in (("rpo_seconds", "RPO {:g} s"), ("rto_minutes", "RTO {:g} min"),
                   ("latency_ms", "p{p} {:g} ms"), ("data_tb", "{:g} TB")):
        if c.get(k) is not None:
            parts.append(fmt.format(c[k], p=c.get("latency_percentile", 99)))
    return ", ".join(parts)


def _shown(c, key):
    v = c.get(key)
    if v is None or v == "":
        eff = engine._effective(c, key)
        return "-" if eff is None else f"{eff} (model default)"
    return str(v)


def _span(p, a, b):
    return p.fmt(a) if a == b else f"{p.fmt(a)} – {p.fmt(b)}"


def _ratio(lo, hi):
    if lo is None:
        return ""
    return f" (MF/x86 ratio {lo:.2f})" if abs(hi - lo) < 0.005 else \
        f" (MF/x86 ratio {lo:.2f} – {hi:.2f})"


def side_lines(sw, side, gran, max_lines=10):
    """Level segments of one side (left to right)."""
    p = sw["param"]
    tr = engine.transitions(sw, side, gran)
    lines = [f"{SIDE_NAME[side]} levels ({len([t for t in tr if t[0]])} segments, left to right):"]
    shown = tr if len(tr) <= max_lines else tr[:max_lines // 2] + [None] + tr[-(max_lines // 2):]
    for t in shown:
        if t is None:
            lines.append(f"  … {len(tr) - max_lines} more segments (CSV / GUI table)")
            continue
        lab, a, b, cmin, cmax = t
        if lab is None:
            na = side == "x86" and any(r.get("x86_na") for r in sw["rows"]["mid"])
            lines.append(f"  {_span(p, a, b):<20} infeasible" + (" / no counterpart" if na else ""))
        else:
            cost = money(cmin) if abs(cmax - cmin) < 1 else f"{money(cmin)} – {money(cmax)}"
            lines.append(f"  {_span(p, a, b):<20} {lab}")
            lines.append(f"  {'':<20} {cost}/month")
    return lines


def winner_lines(sw):
    p = sw["param"]
    lines = ["Winner regions (mid):"]
    for w, a, b, lo, hi in engine.winner_regions(sw):
        lines.append(f"  {_span(p, a, b):<20} {WINNER_TEXT[w]}{_ratio(lo, hi)}")
    if "low" in sw["rows"]:
        for lv in ("low", "high"):
            regs = engine.winner_regions(sw, lv)
            lines.append(f"  {lv} scenario: " + "; ".join(
                f"{_span(p, a, b)}: {WINNER_TEXT[w]}" for w, a, b, *_ in regs))
    return lines


def summary_row(sw):
    p = sw["param"]
    xs = sw["xs"]
    regions = engine.winner_regions(sw)
    reg = "; ".join(f"{_span(p, a, b)}: {WINNER_TEXT[w]}" for w, a, b, *_ in regions)
    nm = len([t for t in engine.transitions(sw, "mainframe") if t[0]])
    nx = len([t for t in engine.transitions(sw, "x86") if t[0]])
    return (p.title, _span(p, xs[0], xs[-1]), nm, nx, reg)


def _page_text(fig, x, y, lines, size=8.5, family=None, color=TEXT, lh=None):
    lh = lh or size * 1.55 / 72 / A4[1]
    for i, ln in enumerate(lines):
        fig.text(x, y - i * lh, ln, fontsize=size, family=family, color=color, va="top")
    return y - len(lines) * lh


def _wrap(s, width):
    return textwrap.wrap(s, width) or [""]


def page_center(pdf, center, info, res, gran, band):
    fig = Figure(figsize=A4)
    fig.text(0.05, 0.95, "Mainframe (IBM z16) vs clustered x86: one-input sensitivity report",
             fontsize=15, weight="bold", color=TEXT, va="top")
    sub = [f"Center point source: {info['source']}",
           f"Generated: {datetime.date.today():%Y-%m-%d} · level granularity: "
           f"{engine.GRANULARITY[gran]} · range band: {'on (low / mid / high)' if band else 'off'}"]
    if info.get("ignored"):
        sub.append("Inputs ignored in static mode: " + ", ".join(info["ignored"]))
    if info.get("prices"):
        sub.append(f"User price file: {os.path.basename(info['prices'])}")
    y = _page_text(fig, 0.05, 0.905, sum((_wrap(s, 150) for s in sub), []), 9, color=MUTED)

    fig.text(0.05, y - 0.02, "Inputs of the center point", fontsize=11, weight="bold", va="top")
    rows = [f"{lab:<32} {_shown(center, k)}" for k, lab in INPUT_LABELS]
    half = (len(rows) + 1) // 2
    _page_text(fig, 0.05, y - 0.06, rows[:half], 8.5, MONO)
    _page_text(fig, 0.50, y - 0.06, rows[half:], 8.5, MONO)
    y = y - 0.06 - half * 8.5 * 1.55 / 72 / A4[1] - 0.03

    fig.text(0.05, y, "Cheapest feasible configuration at the center", fontsize=11, weight="bold",
             va="top")
    tps = float(center["tps"])
    lines = []
    for side in SIDES:
        e = res["mid"][side]
        if e is None:
            why = res["mid"].get("x86_na") if side == "x86" else None
            lines.append(f"{SIDE_NAME[side]:<10} " + (f"no counterpart ({why})" if why else
                                                      "infeasible (the inputs cannot be met on this side)"))
        else:
            rng = " / ".join("infeasible" if res[lv][side] is None else money(res[lv][side]["total"])
                             for lv in ("low", "mid", "high"))
            lines.append(f"{SIDE_NAME[side]:<10} {e['label']}")
            lines.append(f"{'':<10} {money(e['total'])}/month · ${e['total'] / tps:,.2f}/TPS-month · "
                         f"range low / mid / high: {rng}")
    m, x = res["mid"]["mainframe"], res["mid"]["x86"]
    if m and x:
        lines.append(f"Ratio mainframe / x86 = {m['total'] / x['total']:.2f} → "
                     f"{'x86' if x['total'] < m['total'] else 'mainframe'} cheaper (mid)")
    y = _page_text(fig, 0.05, y - 0.04, lines, 9, MONO) - 0.03

    fig.text(0.05, y, "How to read the charts", fontsize=11, weight="bold", va="top")
    guide = [
        "Each page sweeps one input around the center; all other inputs stay fixed at the values "
        "above. The dotted vertical line is the center.",
        "At every point both models are solved with the same inputs, and the total monthly cost of "
        "each side's cheapest feasible configuration is plotted (the same calculation as the CLI "
        "OZET line). Solid blue line = mainframe, dashed orange line = x86.",
        "Color shows the 'level': from the point where the cheapest feasible level changes, that "
        "side's color changes and a ♦ is drawn. The shade runs from light (cheap) to dark "
        "(expensive) by the level's mean cost. "
        f"In this report level = {engine.GRANULARITY[gran]}. A × marks a point where the side is infeasible.",
        "The shaded band (if shown) is the cost envelope computed with each side's own sourced "
        "parameter range (low / high); read a range, not a point estimate.",
    ]
    _page_text(fig, 0.05, y - 0.04, sum((_wrap(g, 165) for g in guide), []), 8.5)
    pdf.savefig(fig)


def page_summary(pdf, sweeps):
    fig = Figure(figsize=A4)
    fig.text(0.05, 0.95, "Summary: the winner over each input's swept range", fontsize=13,
             weight="bold", color=TEXT, va="top")
    fig.text(0.05, 0.915, "MF / x86 levels = number of distinct level segments seen in the mid scenario. "
             "Winner regions refer to the mid scenario.", fontsize=8.5, color=MUTED, va="top")
    y = 0.88
    head = f"{'Input':<32} {'Swept range':<26} {'MF':>3} {'x86':>4}  Winner regions"
    fig.text(0.05, y, head, fontsize=8, family=MONO, weight="bold", va="top")
    y -= 0.025
    lh = 8 * 1.5 / 72 / A4[1]
    for sw in sweeps:
        t, span, nm, nx, reg = summary_row(sw)
        wrapped = _wrap(reg, 95)
        fig.text(0.05, y, f"{t:<32} {span:<26} {nm:>3} {nx:>4}  {wrapped[0]}", fontsize=8,
                 family=MONO, va="top", color=TEXT)
        for extra in wrapped[1:]:
            y -= lh
            fig.text(0.05, y, f"{'':<32} {'':<26} {'':>3} {'':>4}  {extra}", fontsize=8,
                     family=MONO, va="top", color=TEXT)
        y -= lh * 1.35
    pdf.savefig(fig)


def page_sweep(pdf, sw, center, gran):
    fig = Figure(figsize=A4)
    # Log Y when the band is wide enough to flatten the lines (automatic, report only)
    mids = [r[sd]["total"] for r in sw["rows"]["mid"] for sd in SIDES if r[sd]]
    highs = [r[sd]["total"] for r in sw["rows"].get("high", []) for sd in SIDES if r[sd]]
    ylog = bool(mids and highs and max(highs) > 3 * max(mids))
    ax, *_ = draw_sweep(fig, sw, gran, "monthly", ylog, float(center["tps"]),
                        center_text(center), box=(0.0, 0.36, 1.0, 1.0))
    if ylog:
        ax.set_ylabel(ax.get_ylabel() + " · log scale", color=TEXT)
    fig.text(0.05, 0.35, "Commentary", fontsize=10, weight="bold", va="top", color=TEXT)
    lh = 7 * 1.45 / 72 / A4[1]
    room = int((0.33 - 0.02) / lh)

    def fit(lines):
        lines = sum((textwrap.wrap(ln, 86, subsequent_indent="      ", drop_whitespace=False)
                     or [""] for ln in lines), [])
        return lines if len(lines) <= room else lines[:room - 1] + ["  … (more in the CSV / GUI)"]
    left = winner_lines(sw) + [""] + side_lines(sw, "mainframe", gran)
    _page_text(fig, 0.05, 0.325, fit(left), 7, MONO, lh=lh)
    _page_text(fig, 0.52, 0.325, fit(side_lines(sw, "x86", gran)), 7, MONO, lh=lh)
    pdf.savefig(fig)


def page_method(pdf, gran):
    fig = Figure(figsize=A4)
    fig.text(0.05, 0.95, "Method and limitations", fontsize=13, weight="bold", va="top")
    items = [
        "One-at-a-time sensitivity: only one input changes in each sweep. Interactions between "
        "inputs (e.g. TPS and availability together) are not visible in this report; the winner "
        "map tool (src/tools/kazanan_haritasi.py) gives the two-dimensional grid.",
        "At every point mainframe_model.solve and x86_model.solve are called with the same inputs "
        "(the same call as x86_model.compare); the result is each side's cheapest feasible "
        "configuration. The report does not change any model code.",
        "Level granularity: full configuration = z16 A01 capacity setting (e.g. 3931-524) / x86 DB "
        "node count × SKU; hardware class = z16 CPC drawer feature (Max39/82/125/168/200) / x86 "
        "node size; architecture = topology (M1–M4) / x86 topology + stack. A topology change is a "
        f"level change at every granularity. This report: {engine.GRANULARITY[gran]}.",
        "The range band is drawn with each side's own --range table (low / high). Paired scenarios "
        "(KB-18: shared parameters at the same end on both sides) are not in this report; they are "
        "in the x86 --compare --range output.",
        "Scope is static mode (fixed peak TPS). Yearly mode (A/B/C pricing) and NPV sweeps are not "
        "reported; yearly / npv flags in the input file are ignored and listed on the first page.",
        "For discrete inputs (availability, RPO, RTO, latency, workload, price epoch, backup target) "
        "the x axis is evenly spaced; the line joins the points but values between them have no meaning.",
        "Out of scope (project decision): MQ / messaging, rack-mount z16 A02, Parallel Sysplex, Db2 DDF.",
    ]
    y = 0.9
    for it in items:
        y = _page_text(fig, 0.05, y, _wrap("• " + it, 160), 9) - 0.015
    pdf.savefig(fig)


def build_report(center, info, path, gran=engine.DEFAULT_GRANULARITY, band=True, progress=None):
    """Write the PDF. progress(i, n) after each sweep. Returns the path."""
    levels = ("low", "mid", "high") if band else ("mid",)
    res = {lv: engine.solve_point(center, lv) for lv in ("low", "mid", "high")}
    sweeps = []
    n = len(engine.PARAMS)
    for i, p in enumerate(engine.PARAMS, 1):
        sweeps.append(engine.sweep(center, p.key, levels))
        if progress:
            progress(i, n)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with PdfPages(path) as pdf:
        page_center(pdf, center, info, res, gran, band)
        page_summary(pdf, sweeps)
        for sw in sweeps:
            page_sweep(pdf, sw, center, gran)
        page_method(pdf, gran)
        d = pdf.infodict()
        d["Title"] = f"One-input sensitivity report: {center_text(center)}"
        d["Subject"] = info["source"]
        d["Author"] = "CSE4398 sensitivity tool"
    return path


def _slug(path, run):
    base = os.path.splitext(os.path.basename(path))[0]
    return f"{base}_run{run:02d}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="One-input sensitivity PDF report")
    ap.add_argument("--input", default=None)
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--all-cases", action="store_true",
                    help="every run of every case in sunum_demo/kompakt/inputs")
    ap.add_argument("--level", choices=list(engine.GRANULARITY), default=engine.DEFAULT_GRANULARITY)
    ap.add_argument("--no-band", action="store_true", help="without the low / high band (faster)")
    ap.add_argument("--output", default=None, help="PDF path (single report) or folder (--all-cases)")
    a = ap.parse_args(argv)
    band = not a.no_band
    jobs = []
    if a.all_cases:
        for f in sorted(glob.glob(os.path.join(INPUTS, "case_*.json"))):
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
            nk = len(data.get("kosular") or data.get("runs"))
            jobs += [(f, k) for k in range(1, nk + 1)]
        out_dir = a.output or OUT_DIR
    else:
        jobs = [(a.input, a.run)]
        out_dir = OUT_DIR
    for f, k in jobs:
        center, info = engine.load_center(f, k)
        if info.get("prices"):
            snap = engine.cm.current_prices(engine.x._PARAM_MODULES)
            engine.apply_price_file(info["prices"])
        else:
            snap = None
        name = DEFAULT_NAME if f is None else _slug(f, k)
        path = a.output if (a.output and not a.all_cases) else os.path.join(out_dir, f"{name}.pdf")
        build_report(center, info, path, a.level, band)
        if snap is not None:
            engine.cm.reset_user_prices(snap, engine.x._PARAM_MODULES)
        print(f"PDF: {os.path.relpath(path)}")


if __name__ == "__main__":
    main()
