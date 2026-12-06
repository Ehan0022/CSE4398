"""
Duyarlilik arayuzu: sekmeli masaustu uygulamasi (Tkinter + matplotlib).

Verilen girdi seti merkez noktadir. Her girdi icin ayri bir sekme vardir; o
sekmedeki grafikte yalnizca o girdi degisir, digerleri merkezde sabit kalir.
Grafikte iki taraf (mainframe duz cizgi, x86 kesikli cizgi) aylik maliyetiyle
gosterilir. En ucuz feasible seviye degistigi noktadan sonra o tarafin rengi
degisir; legend taraf + seviye adini yazar.

Calistirma (Work_Emirhan klasorunden):
  python src/arayuz/uygulama.py
  python src/arayuz/uygulama.py --input sunum_demo/kompakt/inputs/case_04_availability.json --kosu 2
Gerekenler: Python 3.9+ (Tkinter Windows kurulumuyla gelir), matplotlib
  (pip install matplotlib).
"""
import argparse
import csv
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import (  # noqa: E402
    FigureCanvasTkAgg, NavigationToolbar2Tk)
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import motor  # noqa: E402

SIDES = ("mainframe", "x86")
SIDE_NAME = {"mainframe": "Mainframe", "x86": "x86"}
SIDE_CMAP = {"mainframe": "Blues", "x86": "Oranges"}
SIDE_STYLE = {"mainframe": dict(ls="-", marker="o"), "x86": dict(ls="--", marker="s")}
LEGEND_MAX = 12          # taraf basina legend'da gosterilen en fazla seviye
TEXT = "#333333"
MUTED = "#777777"
GRID = "#e6e6e6"

METRICS = {"aylik": "Aylık toplam maliyet ($/ay)", "tps": "Birim maliyet ($/TPS-ay)"}

# Merkez nokta formu: (anahtar, etiket, secenekler | None)
FORM = [
    ("tps", "TPS (tepe)", None),
    ("workload", "İş yükü", list(motor.mf.WORKLOAD_PROFILES)),
    ("availability", "Availability (0-1)", None),
    ("rpo_seconds", "RPO (s)", None),
    ("rto_minutes", "RTO (dk)", None),
    ("latency_ms", "Latency hedefi (ms)", None),
    ("latency_percentile", "Latency persentili", ["50", "90", "95", "99"]),
    ("data_tb", "Veri hacmi (TB)", None),
    ("data_growth", "Veri büyümesi (oran/yıl)", None),
    ("sql_reads", "Nokta okuma / işlem", None),
    ("sql_range_reads", "Aralık okuma / işlem", None),
    ("sql_writes", "Yazma / işlem", None),
    ("staff_ratio", "x86 personel oranı", None),
    ("pg_support", "PG desteği ($/çekirdek/yıl)", None),
    ("unmasked_share", "Maskelenemeyen pay u", None),
    ("price_epoch", "Emtia fiyat dönemi", [""] + list(motor.cm.PRICE_EPOCHS)),
    ("backup_target", "Yedek hedefi", ["", "auto"] + list(motor.mf.BACKUP_TARGETS)),
    ("db", "x86 veritabanı filtresi", [""] + list(motor.x.DATABASES)),
    ("hypervisor", "x86 hipervizör filtresi", [""] + list(motor.x.HYPERVISORS)),
    ("placement", "x86 yerleşim filtresi", [""] + list(motor.x.PLACEMENTS)),
]
INT_KEYS = {"latency_percentile"}
STR_KEYS = {"workload", "price_epoch", "backup_target", "db", "hypervisor", "placement"}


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


class Worker:
    """Modeller global parametre degistirir (use_values); hesaplar tek is
    parcaciginda sirayla kosar."""
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.results = queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()

    def submit(self, fn, done, progress=None):
        self.q.put((fn, done, progress))

    def _run(self):
        while True:
            fn, done, progress = self.q.get()
            try:
                res = fn(lambda i, n: self.results.put(("p", progress, (i, n))))
                self.results.put(("ok", done, res))
            except Exception as e:  # noqa: BLE001 (arayuze tasinir)
                self.results.put(("err", done, e))

    def poll(self):
        try:
            while True:
                kind, cb, payload = self.results.get_nowait()
                if kind == "p":
                    if cb:
                        cb(*payload)
                elif cb:
                    cb(payload if kind == "ok" else None, payload if kind == "err" else None)
        except queue.Empty:
            pass
        self.root.after(60, self.poll)


class SweepTab:
    def __init__(self, app, param):
        self.app, self.param = app, param
        self.frame = ttk.Frame(app.nb)
        self.data = None
        self.key_done = None
        self.pending = False

        pw = ttk.PanedWindow(self.frame, orient=tk.VERTICAL)
        pw.pack(fill=tk.BOTH, expand=True)
        top = ttk.Frame(pw)
        bottom = ttk.Frame(pw)
        pw.add(top, weight=4)
        pw.add(bottom, weight=1)

        self.fig = Figure(figsize=(10, 6.2), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=top)
        NavigationToolbar2Tk(self.canvas, top).update()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.canvas.mpl_connect("motion_notify_event", self._hover)
        self.tip = None

        cols = ("deger", "mf", "mfc", "x86", "x86c", "oran", "kazanan")
        heads = (param.title, "Mainframe seviyesi", "Mainframe $/ay", "x86 seviyesi",
                 "x86 $/ay", "MF / x86", "Kazanan")
        widths = (100, 190, 90, 330, 90, 70, 100)
        self.tree = ttk.Treeview(bottom, columns=cols, show="headings", height=7)
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor=tk.W if c in ("mf", "x86") else tk.E)
        self.tree.tag_configure("merkez", background="#fff4cc")
        sb = ttk.Scrollbar(bottom, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.ax.text(0.5, 0.5, "Hesaplanıyor…", ha="center", va="center",
                     transform=self.ax.transAxes, color=MUTED)
        self.ax.set_axis_off()

    # ---- hesap ----------------------------------------------------------------
    def ensure(self):
        key = (self.app.center_version, self.app.band.get())
        if self.key_done == key or self.pending:
            return
        self.pending = True
        center = dict(self.app.center)
        levels = ("low", "mid", "high") if self.app.band.get() else ("mid",)
        name = self.param.title

        def job(progress):
            return motor.sweep(center, self.param.key, levels, progress)

        def done(res, err):
            self.pending = False
            if err is not None:
                self.app.status.set(f"{name}: hata: {err}")
                return
            self.data = res
            self.key_done = key
            self.draw()
            self.app.status.set(f"{name}: {len(res['xs'])} nokta x {len(levels)} senaryo "
                                f"hesaplandı.")
            # Bu arada merkez/band degistiyse yeniden hesapla
            if self.app.nb.select() == str(self.frame):
                self.ensure()

        def progress(i, n):
            self.app.status.set(f"{name}: hesaplanıyor {i}/{n}")

        self.app.worker.submit(job, done, progress)

    # ---- cizim ------------------------------------------------------------------
    def _xpos(self):
        xs = self.data["xs"]
        if self.param.kind == "cat":
            return list(range(len(xs)))
        return [float(v) for v in xs]

    def _ys(self, rows, side, xs_raw):
        out = []
        for v, r in zip(xs_raw, rows):
            e = r[side]
            if e is None:
                out.append(None)
            elif self.app.metric.get() == "tps":
                tps = float(v) if self.param.key == "tps" else float(self.app.center["tps"])
                out.append(e["total"] / tps)
            else:
                out.append(e["total"])
        return out

    def draw(self):
        if self.data is None:
            return
        d, p = self.data, self.param
        gran = self.app.gran.get()
        ax = self.ax
        self.fig.clear()
        ax = self.ax = self.fig.add_subplot(111)
        xs = self._xpos()
        rows = d["rows"]["mid"]
        handles = {s: [] for s in SIDES}
        infeasible_any = {s: False for s in SIDES}
        self.series = {}
        ymax = 0.0
        for side in SIDES:
            ys = self._ys(rows, side, d["xs"])
            self.series[side] = ys
            labels = [motor.level_label(side, r[side], gran) for r in rows]
            colors = level_colors(labels, ys, side)
            st = SIDE_STYLE[side]
            # low/high bandi
            if "low" in d["rows"]:
                lo = self._ys(d["rows"]["low"], side, d["xs"])
                hi = self._ys(d["rows"]["high"], side, d["xs"])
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
        ax.set_ylabel(METRICS[self.app.metric.get()], color=TEXT)
        ax.yaxis.set_major_formatter(FuncFormatter(money))
        if self.app.ylog.get():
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
                     f"Merkez: {self.app.center_text()}   ·   seviye: "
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
        self.fig.subplots_adjust(left=0.11, right=0.98, top=0.88,
                                 bottom=min(0.62, 0.17 + 0.033 * n))
        self.fig.legend(handles=allh, loc="lower center", ncol=2, fontsize=8, frameon=False,
                        bbox_to_anchor=(0.5, 0.0), handlelength=3, columnspacing=2.5)
        self.tip = ax.annotate("", xy=(0, 0), xytext=(12, 12), textcoords="offset points",
                               fontsize=8, color=TEXT, zorder=10,
                               bbox=dict(boxstyle="round", fc="white", ec="#bbbbbb"))
        self.tip.set_visible(False)
        self.vline = ax.axvline(xs[0], color="#cccccc", lw=0.8, zorder=1)
        self.vline.set_visible(False)
        self.canvas.draw_idle()
        self._fill_table()

    def _fill_table(self):
        self.tree.delete(*self.tree.get_children())
        cx = self.data["center_x"]
        for v, row in zip(self.data["xs"], motor.table_rows(self.data)):
            val, ml, mc, xl, xc, w = row
            ratio = f"{mc / xc:.2f}" if mc and xc else "-"
            tag = ("merkez",) if v == cx else ()
            self.tree.insert("", tk.END, values=(val, ml, money(mc), xl, money(xc), ratio, w),
                             tags=tag)

    def _hover(self, ev):
        if self.data is None or self.tip is None or ev.inaxes is not self.ax:
            if self.tip is not None and self.tip.get_visible():
                self.tip.set_visible(False)
                self.vline.set_visible(False)
                self.canvas.draw_idle()
            return
        xs = self._xpos()
        if self.param.kind == "log":
            import math
            i = min(range(len(xs)), key=lambda j: abs(math.log(xs[j]) - math.log(max(ev.xdata, 1e-12))))
        else:
            i = min(range(len(xs)), key=lambda j: abs(xs[j] - ev.xdata))
        r = self.data["rows"]["mid"][i]
        lines = [f"{self.param.title}: {self.param.fmt(self.data['xs'][i])}"]
        for side in SIDES:
            e = r[side]
            y = self.series[side][i]
            lines.append(f"{SIDE_NAME[side]}: " + ("kurulamaz" if e is None else
                                                   f"{money(y)}  ({e['ozet']})"))
        self.tip.set_text("\n".join(lines))
        ys = [y for y in (self.series["mainframe"][i], self.series["x86"][i]) if y is not None]
        self.tip.xy = (xs[i], max(ys) if ys else 0)
        # sag yarida kutuyu sola ac
        frac = (self.ax.transData.transform((xs[i], 0))[0] - self.ax.bbox.x0) / self.ax.bbox.width
        self.tip.set_position((-12, 12) if frac > 0.5 else (12, 12))
        self.tip.set_ha("right" if frac > 0.5 else "left")
        self.tip.set_visible(True)
        self.vline.set_xdata([xs[i], xs[i]])
        self.vline.set_visible(True)
        self.canvas.draw_idle()

    # ---- disa aktarma ------------------------------------------------------------
    def save_png(self, path):
        self.fig.savefig(path, dpi=160, bbox_inches="tight")

    def save_csv(self, path):
        d = self.data
        levels = list(d["rows"])
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            head = [self.param.key]
            for lv in levels:
                head += [f"mainframe_{lv}_seviye", f"mainframe_{lv}_usd_ay",
                         f"x86_{lv}_seviye", f"x86_{lv}_usd_ay"]
            w.writerow(head)
            for i, v in enumerate(d["xs"]):
                row = ["" if v is None else v]
                for lv in levels:
                    r = d["rows"][lv][i]
                    for side in SIDES:
                        e = r[side]
                        row += [e["ozet"], round(e["total"], 2)] if e else ["kurulamaz", ""]
                w.writerow(row)


class App:
    def __init__(self, root, center, info):
        self.root = root
        self.center, self.info = center, info
        self.center_version = 0
        self.worker = Worker(root)
        root.title("CSE4398 · Mainframe vs x86 duyarlılık arayüzü")
        root.geometry("1440x900")
        self.status = tk.StringVar(value="Hazır.")
        self.gran = tk.StringVar(value="donanim")
        self.metric = tk.StringVar(value="aylik")
        self.band = tk.BooleanVar(value=False)
        self.ylog = tk.BooleanVar(value=False)
        self.path = None
        self.kosu = 1

        bar = ttk.Frame(root, padding=(8, 6))
        bar.pack(fill=tk.X)
        ttk.Button(bar, text="Girdi dosyası aç…", command=self.open_file).pack(side=tk.LEFT)
        ttk.Label(bar, text="  Koşu:").pack(side=tk.LEFT)
        self.kosu_cb = ttk.Combobox(bar, width=40, state="readonly")
        self.kosu_cb.pack(side=tk.LEFT)
        self.kosu_cb.bind("<<ComboboxSelected>>", self._kosu_changed)
        ttk.Button(bar, text="Varsayılan merkez", command=self.reset_defaults).pack(
            side=tk.LEFT, padx=6)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)
        ttk.Label(bar, text="Renk değişimi:").pack(side=tk.LEFT)
        g = ttk.Combobox(bar, width=44, state="readonly",
                         values=list(motor.GRANULARITY.values()))
        g.current(list(motor.GRANULARITY).index(self.gran.get()))
        g.bind("<<ComboboxSelected>>",
               lambda e: (self.gran.set(list(motor.GRANULARITY)[g.current()]), self.redraw()))
        g.pack(side=tk.LEFT, padx=4)
        ttk.Label(bar, text="  Y ekseni:").pack(side=tk.LEFT)
        mcb = ttk.Combobox(bar, width=24, state="readonly", values=list(METRICS.values()))
        mcb.current(0)
        mcb.bind("<<ComboboxSelected>>",
                 lambda e: (self.metric.set(list(METRICS)[mcb.current()]), self.redraw()))
        mcb.pack(side=tk.LEFT, padx=4)
        ttk.Checkbutton(bar, text="low–high aralık bandı", variable=self.band,
                        command=self._band_changed).pack(side=tk.LEFT, padx=8)
        ttk.Checkbutton(bar, text="Y log", variable=self.ylog,
                        command=self.redraw).pack(side=tk.LEFT)
        ttk.Button(bar, text="CSV kaydet", command=self.save_csv).pack(side=tk.RIGHT)
        ttk.Button(bar, text="PNG kaydet", command=self.save_png).pack(side=tk.RIGHT, padx=4)

        main = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(main, padding=8)
        main.add(left, weight=0)
        self.nb = ttk.Notebook(main, style="Yan.TNotebook")
        main.add(self.nb, weight=1)
        self._build_form(left)

        self.summary = tk.Text(self.nb, wrap=tk.WORD, font=("Consolas", 10), padx=12, pady=10)
        self.nb.add(self.summary, text="Merkez nokta")
        self.tabs = []
        for p in motor.PARAMS:
            t = SweepTab(self, p)
            self.tabs.append(t)
            self.nb.add(t.frame, text=p.title)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._tab_changed())
        ttk.Label(root, textvariable=self.status, anchor=tk.W, padding=(8, 3),
                  relief=tk.SUNKEN).pack(fill=tk.X, side=tk.BOTTOM)
        self.worker.poll()
        self._load_form()
        self.compute_summary()

    # ---- merkez formu ------------------------------------------------------------
    def _build_form(self, f):
        ttk.Label(f, text="Merkez nokta", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky=tk.W)
        self.src_lbl = ttk.Label(f, text="", wraplength=270, foreground=MUTED)
        self.src_lbl.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))
        self.vars = {}
        for i, (k, lab, opts) in enumerate(FORM, start=2):
            ttk.Label(f, text=lab).grid(row=i, column=0, sticky=tk.W, pady=1)
            v = tk.StringVar()
            w = (ttk.Combobox(f, textvariable=v, values=opts, width=14, state="readonly")
                 if opts else ttk.Entry(f, textvariable=v, width=16))
            w.grid(row=i, column=1, sticky=tk.EW, pady=1)
            self.vars[k] = v
        r = len(FORM) + 2
        self.extrap = tk.BooleanVar()
        ttk.Checkbutton(f, text="Kalibrasyon dışı x86 düğümleri", variable=self.extrap).grid(
            row=r, column=0, columnspan=2, sticky=tk.W)
        ttk.Label(f, text="Boş alan = model varsayılanı / kısıt yok.", foreground=MUTED).grid(
            row=r + 1, column=0, columnspan=2, sticky=tk.W, pady=(4, 0))
        ttk.Button(f, text="Merkezi uygula ve yeniden hesapla", command=self.apply_form).grid(
            row=r + 2, column=0, columnspan=2, sticky=tk.EW, pady=8)

    def _load_form(self):
        for k, v in self.vars.items():
            val = self.center.get(k)
            v.set("" if val is None else (f"{val:g}" if isinstance(val, float) else str(val)))
        self.extrap.set(bool(self.center.get("allow_extrapolation")))
        txt = self.info["kaynak"]
        if self.info["yok_sayilan"]:
            txt += "\nStatik modda yok sayılan: " + ", ".join(self.info["yok_sayilan"])
        if self.info.get("prices"):
            txt += f"\nFiyat dosyası: {os.path.basename(self.info['prices'])}"
        self.src_lbl.configure(text=txt)

    def apply_form(self):
        new = dict(self.center)
        try:
            for k, v in self.vars.items():
                s = v.get().strip().replace(",", ".") if k not in STR_KEYS else v.get().strip()
                if s == "":
                    new[k] = None
                elif k in STR_KEYS:
                    new[k] = s
                elif k in INT_KEYS:
                    new[k] = int(float(s))
                else:
                    new[k] = float(s)
            new["allow_extrapolation"] = self.extrap.get()
            if not new["tps"] or new["tps"] <= 0:
                raise ValueError("TPS pozitif olmalı")
            if not new["availability"] or not 0 < new["availability"] < 1:
                raise ValueError("availability 0 ile 1 arasında olmalı")
            if new["latency_percentile"] is None:
                new["latency_percentile"] = 99
        except ValueError as e:
            messagebox.showerror("Girdi hatası", str(e))
            return
        self.center = new
        self.info = dict(self.info, kaynak=self.info["kaynak"].split(" [elle")[0] +
                         " [elle düzenlendi]")
        self._load_form()
        self._recenter()

    def _recenter(self):
        self.center_version += 1
        self.compute_summary()
        self._tab_changed()

    def center_text(self):
        c = self.center
        parts = [f"{float(c['tps']):,.0f} TPS", c["workload"],
                 motor._pct(float(c["availability"]))]
        for k, fmt in (("rpo_seconds", "RPO {:g} s"), ("rto_minutes", "RTO {:g} dk"),
                       ("latency_ms", "p{p} {:g} ms"), ("data_tb", "{:g} TB")):
            if c.get(k) is not None:
                parts.append(fmt.format(c[k], p=c.get("latency_percentile", 99)))
        return ", ".join(parts)

    # ---- dosya ---------------------------------------------------------------------
    def open_file(self):
        start = os.path.join(HERE, "..", "..", "sunum_demo", "kompakt", "inputs")
        path = filedialog.askopenfilename(
            title="Girdi dosyası (case JSON ya da düz sözlük)",
            initialdir=os.path.normpath(start), filetypes=[("JSON", "*.json")])
        if path:
            self.load(path, 1)

    def load(self, path, kosu):
        import json
        try:
            center, info = motor.load_center(path, kosu)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError, KeyError) as e:
            messagebox.showerror("Dosya okunamadı", str(e))
            return
        self.path, self.kosu = path, kosu
        runs = data.get("kosular")
        if runs:
            self.kosu_cb.configure(values=[f"{i}. {r.get('etiket', '')} ({r.get('model', '')})"
                                           for i, r in enumerate(runs, 1)])
            self.kosu_cb.current(kosu - 1)
        else:
            self.kosu_cb.configure(values=[])
            self.kosu_cb.set("")
        if info.get("prices"):
            try:
                motor.apply_price_file(info["prices"])
            except (OSError, ValueError, KeyError) as e:
                messagebox.showwarning("Fiyat dosyası", f"Uygulanamadı: {e}")
        self.center, self.info = center, info
        self._load_form()
        self._recenter()

    def _kosu_changed(self, _e):
        if self.path:
            self.load(self.path, self.kosu_cb.current() + 1)

    def reset_defaults(self):
        self.path = None
        self.kosu_cb.configure(values=[])
        self.kosu_cb.set("")
        self.center, self.info = motor.load_center(None)
        self._load_form()
        self._recenter()

    # ---- sekmeler ---------------------------------------------------------------------
    def current_tab(self):
        sel = self.nb.select()
        for t in self.tabs:
            if str(t.frame) == sel:
                return t
        return None

    def _tab_changed(self):
        t = self.current_tab()
        if t is not None:
            t.ensure()

    def _band_changed(self):
        self._tab_changed()

    def redraw(self):
        for t in self.tabs:
            if t.data is not None:
                t.draw()

    def compute_summary(self):
        center = dict(self.center)

        def job(progress):
            return {lv: motor.solve_point(center, lv) for lv in ("mid", "low", "high")}

        def done(res, err):
            self.summary.configure(state=tk.NORMAL)
            self.summary.delete("1.0", tk.END)
            if err is not None:
                self.summary.insert(tk.END, f"Hata: {err}")
                return
            tps = float(center["tps"])
            lines = ["MERKEZ NOKTA", "=" * 72, f"Kaynak: {self.info['kaynak']}", ""]
            for k, lab, _ in FORM:
                v = center.get(k)
                lines.append(f"  {lab:<30} {'-' if v is None else v}")
            lines += ["", "EN UCUZ FEASIBLE YAPILANDIRMA (mid)", "-" * 72]
            mid = res["mid"]
            for side in SIDES:
                e = mid[side]
                lines.append(f"  {SIDE_NAME[side]:<10} " + (
                    (f"karşılığı yok ({mid['x86_yok']})" if side == "x86" and mid.get("x86_yok")
                     else "kurulamaz (girdiler bu tarafta sağlanamıyor)") if e is None else
                    f"{e['ozet']}\n             {money(e['total'])}/ay · "
                    f"${e['total'] / tps:,.2f}/TPS-ay"))
            m, xx = mid["mainframe"], mid["x86"]
            if m and xx:
                lines.append(f"\n  Oran mainframe / x86: {m['total'] / xx['total']:.2f} → "
                             f"{'x86' if xx['total'] < m['total'] else 'mainframe'} ucuz")
            lines += ["", "ARALIK (her taraf kendi low / mid / high parametreleriyle)", "-" * 72]
            for side in SIDES:
                vals = [res[lv][side] for lv in ("low", "mid", "high")]
                lines.append(f"  {SIDE_NAME[side]:<10} " + " / ".join(
                    "kurulamaz" if e is None else money(e["total"]) for e in vals) + "  ($/ay)")
            lines += ["", "Sekmeler: her sekme tek bir girdiyi merkez etrafında tarar; "
                          "diğer girdiler yukarıdaki değerlerde sabit kalır.",
                      "Grafikte düz çizgi mainframe, kesikli çizgi x86. Renk, en ucuz feasible "
                      "seviye değiştiği noktada değişir (♦ işareti); legend taraf · seviye "
                      "adını yazar. Renk değişiminin hangi ayrıntıda olacağını üst çubuktaki "
                      "'Renk değişimi' seçer."]
            self.summary.insert(tk.END, "\n".join(lines))
            self.summary.configure(state=tk.DISABLED)

        self.worker.submit(job, done)

    # ---- disa aktarma ---------------------------------------------------------------
    def save_png(self):
        t = self.current_tab()
        if t is None or t.data is None:
            messagebox.showinfo("PNG", "Önce bir girdi sekmesi açın.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".png",
                                         initialfile=f"duyarlilik_{t.param.key}.png")
        if p:
            t.save_png(p)
            self.status.set(f"Kaydedildi: {p}")

    def save_csv(self):
        t = self.current_tab()
        if t is None or t.data is None:
            messagebox.showinfo("CSV", "Önce bir girdi sekmesi açın.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv",
                                         initialfile=f"duyarlilik_{t.param.key}.csv")
        if p:
            t.save_csv(p)
            self.status.set(f"Kaydedildi: {p}")


def _style(root):
    """Sekmeler solda alt alta (17 girdi tek satira sigmaz)."""
    st = ttk.Style(root)
    st.configure("Yan.TNotebook", tabposition="wn")
    st.configure("Yan.TNotebook.Tab", padding=(10, 4), width=22, anchor=tk.W)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mainframe vs x86 duyarlılık arayüzü")
    ap.add_argument("--input", default=None, help="case JSON ya da düz girdi sözlüğü")
    ap.add_argument("--kosu", type=int, default=1)
    ap.add_argument("--sekme", default=None, help="açılışta seçilecek girdi (ör. tps)")
    a = ap.parse_args(argv)
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("vista" if sys.platform == "win32" else "clam")
    except tk.TclError:
        pass
    _style(root)
    center, info = motor.load_center(None)
    app = App(root, center, info)
    if a.input:
        app.load(a.input, a.kosu)
    if a.sekme:
        for t in app.tabs:
            if t.param.key == a.sekme:
                app.nb.select(t.frame)
    root.mainloop()


if __name__ == "__main__":
    main()
