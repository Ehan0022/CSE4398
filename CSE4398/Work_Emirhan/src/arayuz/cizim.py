"""
Tek-girdi tarama grafigi: arayuz (uygulama.py) ve PDF rapor (rapor.py) ayni
cizimi kullanir. Yalnizca matplotlib; Tkinter gerekmez.
"""
import os
import sys

import matplotlib
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import motor  # noqa: E402

# Metinlerde '$' para birimidir; matplotlib bunu mathtext sanmasin.
matplotlib.rcParams["text.parse_math"] = False

SIDES = ("mainframe", "x86")
SIDE_NAME = {"mainframe": "Mainframe", "x86": "x86"}
SIDE_CMAP = {"mainframe": "Blues", "x86": "Oranges"}
SIDE_STYLE = {"mainframe": dict(ls="-", marker="o"), "x86": dict(ls="--", marker="s")}
LEGEND_MAX = 12          # taraf basina legend'da gosterilen en fazla seviye
TEXT = "#333333"
MUTED = "#777777"
GRID = "#e6e6e6"

METRICS = {"aylik": "Aylık toplam maliyet ($/ay)", "tps": "Birim maliyet ($/TPS-ay)"}

def money(v, _pos=None):
    if v is None:
        return "-"
    a = abs(v)
    if a >= 1e6:
        return f"${v / 1e6:,.2f} M"
    if a >= 1e3:
        return f"${v / 1e3:,.0f} K"
    return f"${v:,.2f}"


def level_colors(labels, ys, side):
    """Seviye -> renk. Renk seviyeye (varliga) baglidir, siraya degil: ayni seviye
    yeniden gorunurse ayni rengi alir. Taraf basina tek renk tonu; ton seviyenin
    ortalama maliyetine gore acik (ucuz) -> koyu (pahali)."""
    acc = {}
    for lab, y in zip(labels, ys):
        if lab is not None and y is not None:
            acc.setdefault(lab, []).append(y)
    uniq = sorted(acc, key=lambda k: sum(acc[k]) / len(acc[k]))
    cmap = matplotlib.colormaps[SIDE_CMAP[side]]
    n = len(uniq)
    out = {}
    for i, lab in enumerate(uniq):
        t = 0.7 if n == 1 else 0.40 + 0.55 * i / (n - 1)
        out[lab] = cmap(t)
    return out


def xpos(d):
    xs = d["xs"]
    if d["param"].kind == "cat":
        return list(range(len(xs)))
    return [float(v) for v in xs]


def ys_of(d, rows, side, metric, center_tps):
    out = []
    for v, r in zip(d["xs"], rows):
        e = r[side]
        if e is None:
            out.append(None)
        elif metric == "tps":
            tps = float(v) if d["param"].key == "tps" else float(center_tps)
            out.append(e["total"] / tps)
        else:
            out.append(e["total"])
    return out


def draw_sweep(fig, d, gran="donanim", metric="aylik", ylog=False, center_tps=10000.0,
               center_text="", box=(0.0, 0.0, 1.0, 1.0)):
    """Taramayi fig'e ciz. box: (sol, alt, sag, ust) figur kesri; grafik + legend
    bu kutuya yerlesir. Donus: (ax, x konumlari, {taraf: y degerleri})."""
    p = d["param"]
    fig.clear()
    ax = fig.add_subplot(111)
    xs = xpos(d)
    rows = d["rows"]["mid"]
    handles = {s: [] for s in SIDES}
    infeasible_any = {s: False for s in SIDES}
    series = {}
    ymax = 0.0
    for side in SIDES:
        ys = ys_of(d, rows, side, metric, center_tps)
        series[side] = ys
        labels = [motor.level_label(side, r[side], gran) for r in rows]
        colors = level_colors(labels, ys, side)
        st = SIDE_STYLE[side]
        # low/high bandi
        if "low" in d["rows"]:
            lo = ys_of(d, d["rows"]["low"], side, metric, center_tps)
            hi = ys_of(d, d["rows"]["high"], side, metric, center_tps)
            bx = [xv for xv, a, b in zip(xs, lo, hi) if a is not None and b is not None]
            if bx:
                ax.fill_between(
                    bx, [a for a, b in zip(lo, hi) if a is not None and b is not None],
                    [b for a, b in zip(lo, hi) if a is not None and b is not None],
                    color=matplotlib.colormaps[SIDE_CMAP[side]](0.6), alpha=0.13,
                    lw=0, zorder=1)
                ymax = max(ymax, max(b for b in hi if b is not None))
        segs = motor.segments(rows, side, gran)
        prev_last = None
        for k, (lab, idx) in enumerate(segs):
            if lab is None:
                infeasible_any[side] = True
                prev_last = None
                continue
            ix = ([prev_last] if prev_last is not None else []) + idx
            ax.plot([xs[i] for i in ix], [ys[i] for i in ix], color=colors[lab],
                    ls=st["ls"], lw=2, zorder=3)
            ax.plot([xs[i] for i in idx], [ys[i] for i in idx], color=colors[lab],
                    ls="none", marker=st["marker"], ms=4, zorder=4)
            if k > 0 and prev_last is not None:
                # seviye degisim noktasi: buyuk isaret (renge ek ikinci kodlama)
                ax.plot(xs[idx[0]], ys[idx[0]], marker="D", ms=7, color=colors[lab],
                        mec="white", mew=1.2, zorder=5)
            prev_last = idx[-1]
            ymax = max(ymax, max(ys[i] for i in idx))
        for lab in dict.fromkeys(l for l in labels if l is not None):
            handles[side].append(Line2D([], [], color=colors[lab], ls=st["ls"], lw=2,
                                        marker=st["marker"], ms=5,
                                        label=f"{SIDE_NAME[side]} · {lab}"))
    # kurulamaz isaretleri
    for side, yoff in (("mainframe", 0.02), ("x86", 0.05)):
        if infeasible_any[side]:
            pts = [xs[i] for i, r in enumerate(rows) if r[side] is None]
            ax.plot(pts, [yoff] * len(pts), transform=ax.get_xaxis_transform(),
                    ls="none", marker="x", ms=7, color=MUTED, zorder=5)
            na = any(r.get("x86_yok") for r in rows) if side == "x86" else False
            handles[side].append(Line2D([], [], ls="none", marker="x", color=MUTED,
                                        label=f"{SIDE_NAME[side]} · kurulamaz "
                                              f"(girdi bu tarafta sağlanamıyor"
                                              + ("; redp_light: karşılığı yok)" if na else ")")))
    # merkez
    cx = d["center_x"]
    if p.kind == "cat":
        cpos = d["xs"].index(cx) if cx in d["xs"] else None
    else:
        cpos = float(cx) if cx is not None else None
    if cpos is not None:
        ax.axvline(cpos, color="#999999", ls=":", lw=1.3, zorder=2)
        ax.text(cpos, 0.985, " merkez ", transform=ax.get_xaxis_transform(), ha="center",
                va="top", fontsize=8, color=MUTED, zorder=6,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    # eksenler
    if p.kind == "cat":
        ax.set_xticks(xs)
        ax.set_xticklabels([p.fmt(v) for v in d["xs"]], rotation=30 if len(xs) > 6 else 0,
                           ha="right" if len(xs) > 6 else "center", fontsize=9)
    elif p.kind == "log":
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: p.fmt(v)))
    else:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: p.fmt(v)))
    ax.set_xlabel(f"{p.title}" + (f" ({p.unit})" if p.unit else ""), color=TEXT)
    ax.set_ylabel(METRICS[metric], color=TEXT)
    ax.yaxis.set_major_formatter(FuncFormatter(money))
    if ylog:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FuncFormatter(money))
    else:
        ax.set_ylim(bottom=0, top=ymax * 1.08 if ymax > 0 else 1)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT, labelsize=9)
    band = " · gölge: low–high aralığı" if "low" in d["rows"] else ""
    ax.set_title(f"{p.title}: yalnızca bu girdi değişiyor, diğerleri merkezde sabit\n"
                 f"Merkez: {center_text}   ·   seviye: "
                 f"{motor.GRANULARITY[gran].split(' (')[0].lower()}{band}",
                 fontsize=10, color=TEXT, loc="left")
    if p.note:
        ax.text(0.0, -0.13 if p.kind != "cat" else -0.2, p.note, transform=ax.transAxes,
                fontsize=8, color=MUTED)
    # legend: iki sutun (mainframe | x86), cok seviyede kisalt
    cols = []
    for side in SIDES:
        h = handles[side]
        if len(h) > LEGEND_MAX:
            extra = len(h) - LEGEND_MAX + 1
            h = h[:LEGEND_MAX // 2] + [Line2D([], [], ls="none", label=(
                f"… {extra} seviye daha (tabloda)"))] + h[-(LEGEND_MAX // 2 - 1):]
        cols.append(h)
    n = max(len(c) for c in cols)
    for c in cols:
        c += [Line2D([], [], ls="none", label=" ")] * (n - len(c))
    allh = cols[0] + cols[1]
    bl, bb, br, bt = box
    h = bt - bb
    fig.subplots_adjust(left=bl + 0.11 * (br - bl), right=bl + 0.98 * (br - bl),
                        top=bb + 0.88 * h, bottom=bb + min(0.62, 0.17 + 0.033 * n) * h)
    fig.legend(handles=allh, loc="lower center", ncol=2, fontsize=8, frameon=False,
               bbox_to_anchor=(0.5, bb), handlelength=3, columnspacing=2.5)
    return ax, xs, series
