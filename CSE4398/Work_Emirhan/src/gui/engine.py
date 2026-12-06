"""
One-input sensitivity engine (the computation layer of the GUI).

Idea: the given input set is the CENTER POINT. Each input gets its own sweep:
only that input changes, all others stay at the center. At every sweep point
both models are solved with the same inputs (mainframe_model.solve and
x86_model.solve, exactly as x86_model.compare does) and for each side we record
  - the cheapest feasible configuration (its "level": on the mainframe the
    topology + z16 capacity setting, on x86 the topology + stack + node count x SKU)
  - and its monthly cost.

The GUI (app.py) and the PDF report (report.py) use this engine; it also runs
without a GUI and prints a table (for testing and reporting):
  python src/gui/engine.py --param tps [--input FILE --run N] [--range]

Scope: static mode (single point, fixed TPS). Yearly mode (A/B/C pricing) and
NPV sweeps are out of scope; yearly / npv / range / compare flags in an input
file are ignored.
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, ".."))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import common_model as cm  # noqa: E402
import mainframe_model as mf  # noqa: E402
import x86_model as x  # noqa: E402

# ------------------------------------------------------------------------------
# Center point: defaults and input file loading
# ------------------------------------------------------------------------------
# The static-mode scenario inputs of the compact demo input dictionary.
DEFAULTS = {
    "tps": 10000.0,
    "workload": "oltp_rw",
    "availability": 0.999,
    "rpo_seconds": None,
    "rto_minutes": None,
    "latency_ms": None,
    "latency_percentile": 99,
    "data_tb": None,            # None = model default (cm.DEFAULT_DATA_VOLUME_TB)
    "data_growth": None,        # None = model default (cm.DEFAULT_DATA_GROWTH)
    "sql_reads": None,
    "sql_range_reads": None,
    "sql_writes": None,
    "staff_ratio": None,        # None = x86_model.STAFF_RATIO_X86
    "pg_support": None,         # None = x86_model.PG_SUPPORT_USD_PER_CORE_YEAR
    "unmasked_share": None,     # None = cm.PLATFORM_UNMASKED_SHARE
    "price_epoch": None,        # None = cm.PRICE_EPOCH
    "backup_target": None,      # None = mainframe_model.BACKUP_TARGET ("auto")
    "db": None,
    "hypervisor": None,
    "placement": None,
    "allow_extrapolation": False,
}
DEFAULT_SOURCE = "default (Case 1 reference: 10,000 TPS, oltp_rw, 99.9%, 20 TB)"


def load_center(path=None, run=1):
    """Return (center, info). With path None: the defaults (Case 1 reference).
    The file can be a compact demo case file ({"kosular": [{"girdi": ...}]}, the
    run picked with run=N) or a flat dictionary ({"tps": 5000, "latency_ms": 20})."""
    center = dict(DEFAULTS)
    info = {"source": DEFAULT_SOURCE, "ignored": [], "prices": None}
    if not path:
        return center, info
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    runs = data.get("kosular") or data.get("runs")
    if runs:
        if not 1 <= run <= len(runs):
            raise ValueError(f"run {run}: the file has {len(runs)} runs")
        r = runs[run - 1]
        g = r.get("girdi") or r.get("inputs")
        # English labels first (label_en / title_en in the demo case files), then the
        # original (Turkish) ones, so the GUI and reports stay in English.
        label = r.get("label_en") or r.get("label") or r.get("etiket") or ""
        title = data.get("title_en") or data.get("title") or data.get("baslik") or ""
        info["source"] = f"{os.path.basename(path)}, run {run}: {label} ({title})"
    else:
        g = data
        info["source"] = os.path.basename(path)
    if g.get("yearly"):
        # Yearly mode has no static TPS; the yearly average TPS becomes the center.
        g = dict(g)
        g["tps"] = g.get("avg_tps") or DEFAULTS["tps"]
        info["ignored"].append("yearly (average TPS used as the static center)")
    for flag in ("npv", "range", "compare", "preset", "years", "discount_rate", "tps_growth"):
        if g.get(flag) not in (None, False):
            info["ignored"].append(flag)
    for k in DEFAULTS:
        if k in g:
            center[k] = g[k]
    if center["tps"] is None:
        center["tps"] = DEFAULTS["tps"]
    if g.get("prices"):
        p = g["prices"]
        info["prices"] = p if os.path.isabs(p) else os.path.join(os.path.dirname(path), p)
    return center, info


def apply_price_file(path):
    """Apply a user price file for the rest of the session (same as CLI --prices)."""
    return cm.apply_user_prices(cm.load_price_file(path), x._PARAM_MODULES)


# ------------------------------------------------------------------------------
# Solving one point
# ------------------------------------------------------------------------------
def _effective(inp, key):
    """The value the model actually uses for an input left empty (for plot axes)."""
    v = inp.get(key)
    if v is not None:
        return v
    return {
        "data_tb": cm.DEFAULT_DATA_VOLUME_TB,
        "data_growth": cm.DEFAULT_DATA_GROWTH,
        "staff_ratio": x.STAFF_RATIO_X86,
        "pg_support": x.PG_SUPPORT_USD_PER_CORE_YEAR,
        "unmasked_share": cm.PLATFORM_UNMASKED_SHARE,
        "price_epoch": cm.PRICE_EPOCH,
        "backup_target": mf.BACKUP_TARGET,
    }.get(key)


_ZERO_MIX = x.X86Workload("empty", 0.0, 0.0, 0.0, 1)


def _workload(inp):
    """x86 workload object; with sql_* given, a custom mix (missing fields from the
    profile). None for a mainframe-only profile (redp_light) without sql_*."""
    name = inp["workload"]
    custom = any(inp.get(k) is not None for k in ("sql_reads", "sql_range_reads", "sql_writes"))
    if name not in x.X86_WORKLOADS:
        if not custom:
            return None
        base = _ZERO_MIX
    else:
        base = x.get_workload(name)
    if not custom:
        return base
    pick = lambda k, d: d if inp.get(k) is None else float(inp[k])  # noqa: E731
    return x.X86Workload("custom", pick("sql_reads", base.point_reads),
                         pick("sql_range_reads", base.range_reads),
                         pick("sql_writes", base.writes), base.commits,
                         "Custom mix", "USER")


def _overrides(inp):
    vals = {}
    if inp.get("staff_ratio") is not None:
        vals["STAFF_RATIO_X86"] = float(inp["staff_ratio"])
    if inp.get("pg_support") is not None:
        vals["PG_SUPPORT_USD_PER_CORE_YEAR"] = float(inp["pg_support"])
    if inp.get("unmasked_share") is not None:
        vals["PLATFORM_UNMASKED_SHARE"] = float(inp["unmasked_share"])
    if inp.get("price_epoch"):
        vals["PRICE_EPOCH"] = inp["price_epoch"]
    if inp.get("backup_target"):
        vals["BACKUP_TARGET"] = inp["backup_target"]
    if inp.get("allow_extrapolation"):
        vals["ALLOW_EXTRAPOLATION"] = True
    return vals


def _stacks(inp):
    s = [st for st in x.STACKS if (inp.get("db") in (None, st.db))
         and (inp.get("hypervisor") in (None, st.hypervisor))
         and (inp.get("placement") in (None, st.placement))]
    return s or None


def level_values(side, level):
    """Scenario values other than 'mid'; each side with its own --range table."""
    if level == "mid":
        return {}
    if side == "mainframe":
        return mf.scenario_values(level)
    return x.scenario_values_for(level, x.X86_RANGE_PARAMETERS)


def solve_point(inp, level="mid"):
    """Solve both sides with the same inputs. Returns
    {"mainframe": dict | None, "x86": dict | None[, "x86_na": reason]}; each dict
    holds the monthly total and the fields of the chosen configuration."""
    tps = float(inp["tps"])
    wl = _workload(inp)
    common = dict(availability=float(inp["availability"]), latency_ms=inp.get("latency_ms"),
                  latency_percentile=int(inp.get("latency_percentile") or 99),
                  data_tb=inp.get("data_tb"), data_growth=inp.get("data_growth"),
                  rpo_seconds=inp.get("rpo_seconds"), rto_minutes=inp.get("rto_minutes"))
    out = {}
    ov = _overrides(inp)
    mf_wl = wl.mainframe_profile() if wl is not None else inp["workload"]
    with x.use_values(level_values("mainframe", level)), x.use_values(ov):
        m = mf.solve(tps, workload=mf_wl, verbose=False, **common)
    out["mainframe"] = None if m is None else {
        "total": m[2]["total"], "topo": m[1].code, "model": m[0].model, "cps": m[0].cps,
        "feature": mf.feature_for_cps(m[0].cps)[0],
        "label": f"{m[1].code} {m[0].model} ({m[0].cps} CP)"}
    if wl is None:      # the profile has no x86 counterpart (same rule as the CLI summary)
        out["x86"] = None
        out["x86_na"] = f"{inp['workload']} is a mainframe-only calibration profile"
        return out
    with x.use_values(level_values("x86", level)), x.use_values(ov):
        r = x.solve(tps, workload=wl, verbose=False, stacks=_stacks(inp), **common)
    if r is None:
        out["x86"] = None
    else:
        n = sum(r["topology"].db_nodes(r["stack"].db, r["k"]).values())
        out["x86"] = {
            "total": r["total"], "topo": r["topology"].code, "stack": str(r["stack"]),
            "sku": r["sku"].code, "n": n,
            "label": f"{r['topology'].code} {r['stack']}, {n} x {r['sku'].code} DB nodes"}
    return out


# Level granularity (GUI text): which change should switch the line color?
GRANULARITY = {
    "tier": "Full configuration (z16 capacity setting / node count)",
    "hardware": "Hardware class (z16 drawer feature / node size)",
    "architecture": "Architecture (topology / stack)",
}
DEFAULT_GRANULARITY = "hardware"


def level_label(side, e, gran=DEFAULT_GRANULARITY):
    """Level label of a solution. None -> infeasible."""
    if e is None:
        return None
    if side == "mainframe":
        if gran == "tier":
            return e["label"]
        if gran == "hardware":
            return f"{e['topo']} z16 A01 {e['feature']}"
        return e["topo"]
    if gran == "tier":
        return f"{e['topo']} {e['stack']}, {e['n']} x {e['sku']}"
    if gran == "hardware":
        return f"{e['topo']} {e['stack']}, {e['sku']} nodes"
    return f"{e['topo']} {e['stack']}"


# ------------------------------------------------------------------------------
# Swept inputs
# ------------------------------------------------------------------------------
def _merge(pts, center):
    """Add the center to the grid; drop a grid point that nearly equals it."""
    span = (max(pts) - min(pts)) or 1.0
    keep = [p for p in pts if abs(p - center) > 1e-6 * span]
    return sorted(keep + [center])


def _geom(center, lo_f, hi_f, n):
    a, b = math.log(center * lo_f), math.log(center * hi_f)
    pts = [math.exp(a + (b - a) * i / (n - 1)) for i in range(n)]
    return _merge(pts, center)


def _lin(lo, hi, n, center=None):
    pts = [round(lo + (hi - lo) * i / (n - 1), 10) for i in range(n)]
    return pts if center is None else _merge(pts, center)


def _with(values, center):
    """Add the center value to a discrete list (sorted; None last)."""
    vals = list(values)
    if center not in vals:
        vals.append(center)
    nn = sorted(v for v in vals if v is not None)
    return nn + ([None] if None in vals else [])


def pct(v):
    """0.99999 -> '99.999%'."""
    if v is None:
        return "-"
    return f"{v * 100:.4f}".rstrip("0").rstrip(".") + "%"


def _num(fmt):
    return lambda v: "-" if v is None else format(v, fmt)


class Param:
    """One tab: the sweep of one input.
    kind: 'log' / 'lin' (numeric axis) or 'cat' (discrete, evenly spaced)."""
    def __init__(self, key, title, unit, kind, values, fmt, side="both", note=""):
        self.key, self.title, self.unit, self.kind = key, title, unit, kind
        self._values, self.fmt, self.side, self.note = values, fmt, side, note

    def values(self, center):
        return self._values(center)


PARAMS = [
    Param("tps", "TPS", "transactions/s, peak", "log",
          lambda c: _geom(float(c["tps"]), 0.1, 10.0, 41), _num(",.0f")),
    Param("availability", "Availability target", "yearly", "cat",
          lambda c: _with([0.99, 0.995, 0.999, 0.9995, 0.9999, 0.99995, 0.99999, 0.999995],
                          c["availability"]), pct),
    Param("rpo_seconds", "RPO target", "s", "cat",
          lambda c: _with([0, 1, 5, 30, 60, 300, 900, 3600, None], c["rpo_seconds"]),
          lambda v: "no limit" if v is None else f"{v:g} s"),
    Param("rto_minutes", "RTO target", "min", "cat",
          lambda c: _with([5, 15, 30, 60, 120, 240, 480, 1440, None], c["rto_minutes"]),
          lambda v: "no limit" if v is None else f"{v:g} min"),
    Param("latency_ms", "Latency target", "ms", "cat",
          lambda c: _with([2, 3, 5, 7, 10, 15, 20, 30, 50, 100, 200, 500, None],
                          c["latency_ms"]),
          lambda v: "no target" if v is None else f"{v:g} ms"),
    Param("latency_percentile", "Latency percentile", "", "cat",
          lambda c: _with([50, 90, 95, 99], c["latency_percentile"]), lambda v: f"p{v}",
          note="Without a latency target the percentile has no effect."),
    Param("data_tb", "Data volume", "TB", "log",
          lambda c: _geom(float(_effective(c, "data_tb")), 0.1, 25.0, 31), _num(",.1f")),
    Param("data_growth", "Yearly data growth", "share/year", "lin",
          lambda c: _lin(0.0, 0.6, 25, _effective(c, "data_growth")), pct),
    Param("workload", "Workload profile", "", "cat",
          lambda c: list(mf.WORKLOAD_PROFILES), str,
          note="redp_light is a mainframe-only calibration profile (no SQL); no x86 counterpart."),
    Param("sql_reads", "Point reads / transaction", "SQL", "lin",
          lambda c: _lin(0.0, max(2.0, 3 * (_workload(c) or _ZERO_MIX).point_reads), 25,
                         (_workload(c) or _ZERO_MIX).point_reads), _num("g")),
    Param("sql_range_reads", "Range reads / transaction", "SQL", "lin",
          lambda c: _lin(0.0, max(2.0, 3 * (_workload(c) or _ZERO_MIX).range_reads), 25,
                         (_workload(c) or _ZERO_MIX).range_reads), _num("g")),
    Param("sql_writes", "Writes / transaction", "SQL", "lin",
          lambda c: _lin(0.0, max(2.0, 3 * (_workload(c) or _ZERO_MIX).writes), 25,
                         (_workload(c) or _ZERO_MIX).writes), _num("g")),
    Param("staff_ratio", "x86 staff ratio", "x", "lin",
          lambda c: _lin(0.0, 4.0, 33, _effective(c, "staff_ratio")), _num(".2f"),
          side="x86", note="Changes the x86 side only (STAFF_RATIO_X86)."),
    Param("pg_support", "PostgreSQL support", "USD/core/year", "lin",
          lambda c: _lin(0.0, 3000.0, 31, _effective(c, "pg_support")), _num(",.0f"),
          side="x86", note="x86 only. The SLA floor (99.99%/RPO 0: $1,600; "
                           "99.999%: $2,400) still applies."),
    Param("unmasked_share", "Unmasked platform share u", "share", "lin",
          lambda c: _lin(0.0, 0.30, 31, _effective(c, "unmasked_share")), _num(".2f"),
          note="Common parameter: applied to both platforms together."),
    Param("price_epoch", "Commodity price epoch", "", "cat",
          lambda c: list(cm.PRICE_EPOCHS), str, side="x86",
          note="x86 only: server / memory / disk price epoch."),
    Param("backup_target", "Backup target", "", "cat",
          lambda c: ["auto"] + list(mf.BACKUP_TARGETS), str),
]
PARAM_BY_KEY = {p.key: p for p in PARAMS}


def sweep(center, key, levels=("mid",), progress=None):
    """Sweep one input. Returns {"param", "xs", "center_x", "rows"};
    rows[level][i] = solve_point(...) result. progress(i, n) is called per point."""
    p = PARAM_BY_KEY[key]
    xs = p.values(center)
    cx = center.get(key) if key in ("workload",) else (
        center.get(key) if center.get(key) is not None or p.kind == "cat"
        else _effective(center, key))
    if key.startswith("sql_") and center.get(key) is None:
        wl = _workload(center) or _ZERO_MIX
        cx = {"sql_reads": wl.point_reads, "sql_range_reads": wl.range_reads,
              "sql_writes": wl.writes}[key]
    if key in ("price_epoch", "backup_target") and center.get(key) is None:
        cx = _effective(center, key)
    rows = {lv: [] for lv in levels}
    n = len(xs) * len(levels)
    done = 0
    for lv in levels:
        for v in xs:
            inp = dict(center)
            inp[key] = v
            rows[lv].append(solve_point(inp, lv))
            done += 1
            if progress:
                progress(done, n)
    return {"param": p, "xs": xs, "center_x": cx, "rows": rows}


def segments(results, side, gran=DEFAULT_GRANULARITY):
    """Group consecutive points of the same level: [(level, [i...])];
    an infeasible point has level None."""
    segs = []
    for i, r in enumerate(results):
        lab = level_label(side, r[side], gran)
        if segs and segs[-1][0] == lab:
            segs[-1][1].append(i)
        else:
            segs.append((lab, [i]))
    return segs


def table_rows(sw, level="mid"):
    p = sw["param"]
    out = []
    for v, r in zip(sw["xs"], sw["rows"][level]):
        m, xx = r["mainframe"], r["x86"]
        if m and xx:
            win = "mainframe" if m["total"] < xx["total"] else "x86"
        else:
            win = "mainframe only" if m else ("x86 only" if xx else "none")
        x_lab = xx["label"] if xx else ("no counterpart" if r.get("x86_na") else "infeasible")
        out.append((p.fmt(v), m["label"] if m else "infeasible", m["total"] if m else None,
                    x_lab, xx["total"] if xx else None, win))
    return out


# ------------------------------------------------------------------------------
# Report commentary: level transitions and winner regions
# ------------------------------------------------------------------------------
def transitions(sw, side, gran=DEFAULT_GRANULARITY, level="mid"):
    """Level segments: [(level | None, first x, last x, lowest $/month, highest $/month)]."""
    rows = sw["rows"][level]
    out = []
    for lab, idx in segments(rows, side, gran):
        costs = [rows[i][side]["total"] for i in idx if rows[i][side] is not None]
        out.append((lab, sw["xs"][idx[0]], sw["xs"][idx[-1]],
                    min(costs) if costs else None, max(costs) if costs else None))
    return out


WINNERS = ("mainframe", "x86", "mainframe only", "x86 only", "neither")


def winner_regions(sw, level="mid"):
    """Consecutive same-winner regions: [(winner, first x, last x, min ratio, max ratio)];
    ratio = mainframe / x86 (when both sides are feasible)."""
    out = []
    for v, r in zip(sw["xs"], sw["rows"][level]):
        m, xx = r["mainframe"], r["x86"]
        if m and xx:
            w, ratio = ("mainframe" if m["total"] < xx["total"] else "x86"), m["total"] / xx["total"]
        else:
            w, ratio = ("mainframe only" if m else ("x86 only" if xx else "neither")), None
        if out and out[-1][0] == w:
            last = out[-1]
            rs = [q for q in (last[3], last[4], ratio) if q is not None]
            out[-1] = (w, last[1], v, min(rs) if rs else None, max(rs) if rs else None)
        else:
            out.append((w, v, v, ratio, ratio))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="One-input sensitivity sweep (no GUI)")
    ap.add_argument("--param", choices=list(PARAM_BY_KEY), required=True)
    ap.add_argument("--input", default=None)
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--range", action="store_true", help="low / mid / high")
    ap.add_argument("--level", choices=list(GRANULARITY), default=DEFAULT_GRANULARITY)
    a = ap.parse_args(argv)
    center, info = load_center(a.input, a.run)
    if info["prices"]:
        apply_price_file(info["prices"])
    print(f"Center: {info['source']}")
    sw = sweep(center, a.param, ("low", "mid", "high") if a.range else ("mid",))
    print(f"{'value':>14} | {'mainframe level':<36} {'$/month':>12} | "
          f"{'x86 level':<52} {'$/month':>12} | winner")
    for row in table_rows(sw):
        v, ml, mc, xl, xc, w = row
        f = lambda c: "-" if c is None else f"{c:,.0f}"  # noqa: E731
        print(f"{v:>14} | {ml:<36} {f(mc):>12} | {xl:<52} {f(xc):>12} | {w}")
    for side in ("mainframe", "x86"):
        segs = segments(sw["rows"]["mid"], side, a.level)
        print(f"{side}: {len(segs)} level segments: " +
              " -> ".join(f"{lab or 'infeasible'}" for lab, _ in segs))


if __name__ == "__main__":
    main()
