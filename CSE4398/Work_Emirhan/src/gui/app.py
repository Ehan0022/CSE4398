"""
Sensitivity GUI: a tabbed desktop application (Tkinter + matplotlib).

The given input set is the center point. Every input has its own tab; in that
tab's chart only that input changes, all others stay fixed at the center. The
chart shows both sides (mainframe solid line, x86 dashed line) by monthly cost.
From the point where the cheapest feasible level changes, that side's color
changes; the legend names the side and the level.

Usage (from the Work_Emirhan folder):
  python src/gui/app.py
  python src/gui/app.py --input sunum_demo/kompakt/inputs/case_04_availability.json --run 2
Requirements: Python 3.9+ (Tkinter ships with the Windows installer), matplotlib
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine  # noqa: E402

from plotting import (  # noqa: E402
    METRICS, MUTED, SIDE_NAME, SIDES, TEXT, draw_sweep, money, xpos)

# Center point form: (key, label, options | None)
FORM = [
    ("tps", "TPS (peak)", None),
    ("workload", "Workload", list(engine.mf.WORKLOAD_PROFILES)),
    ("availability", "Availability (0-1)", None),
    ("rpo_seconds", "RPO (s)", None),
    ("rto_minutes", "RTO (min)", None),
    ("latency_ms", "Latency target (ms)", None),
    ("latency_percentile", "Latency percentile", ["50", "90", "95", "99"]),
    ("data_tb", "Data volume (TB)", None),
    ("data_growth", "Data growth (ratio/year)", None),
    ("sql_reads", "Point reads / transaction", None),
    ("sql_range_reads", "Range reads / transaction", None),
    ("sql_writes", "Writes / transaction", None),
    ("staff_ratio", "x86 staff ratio", None),
    ("pg_support", "PG support ($/core/year)", None),
    ("unmasked_share", "Unmasked share u", None),
    ("price_epoch", "Commodity price epoch", [""] + list(engine.cm.PRICE_EPOCHS)),
    ("backup_target", "Backup target", ["", "auto"] + list(engine.mf.BACKUP_TARGETS)),
    ("db", "x86 database filter", [""] + list(engine.x.DATABASES)),
    ("hypervisor", "x86 hypervisor filter", [""] + list(engine.x.HYPERVISORS)),
    ("placement", "x86 placement filter", [""] + list(engine.x.PLACEMENTS)),
]
INT_KEYS = {"latency_percentile"}
STR_KEYS = {"workload", "price_epoch", "backup_target", "db", "hypervisor", "placement"}


class Worker:
    """The models change global parameters (use_values); calculations run one
    after another on a single worker thread."""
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
            except Exception as e:  # noqa: BLE001 (shown in the GUI)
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

        cols = ("value", "mf", "mfc", "x86", "x86c", "ratio", "winner")
        heads = (param.title, "Mainframe level", "Mainframe $/month", "x86 level",
                 "x86 $/month", "MF / x86", "Winner")
        widths = (100, 190, 90, 330, 90, 70, 100)
        self.tree = ttk.Treeview(bottom, columns=cols, show="headings", height=7)
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor=tk.W if c in ("mf", "x86") else tk.E)
        self.tree.tag_configure("center", background="#fff4cc")
        sb = ttk.Scrollbar(bottom, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.ax.text(0.5, 0.5, "Calculating…", ha="center", va="center",
                     transform=self.ax.transAxes, color=MUTED)
        self.ax.set_axis_off()

    # ---- calculation -------------------------------------------------------------
    def ensure(self):
        key = (self.app.center_version, self.app.band.get())
        if self.key_done == key or self.pending:
            return
        self.pending = True
        center = dict(self.app.center)
        levels = ("low", "mid", "high") if self.app.band.get() else ("mid",)
        name = self.param.title

        def job(progress):
            return engine.sweep(center, self.param.key, levels, progress)

        def done(res, err):
            self.pending = False
            if err is not None:
                self.app.status.set(f"{name}: error: {err}")
                return
            self.data = res
            self.key_done = key
            self.draw()
            self.app.status.set(f"{name}: {len(res['xs'])} points x {len(levels)} scenarios "
                                f"calculated.")
            # Recalculate if the center or band changed meanwhile
            if self.app.nb.select() == str(self.frame):
                self.ensure()

        def progress(i, n):
            self.app.status.set(f"{name}: calculating {i}/{n}")

        self.app.worker.submit(job, done, progress)

    # ---- drawing ---------------------------------------------------------------
    def _xpos(self):
        return xpos(self.data)

    def draw(self):
        if self.data is None:
            return
        ax, _xs, self.series = draw_sweep(
            self.fig, self.data, self.app.gran.get(), self.app.metric.get(),
            self.app.ylog.get(), float(self.app.center["tps"]), self.app.center_text())
        self.ax = ax
        xs = self._xpos()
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
        for v, row in zip(self.data["xs"], engine.table_rows(self.data)):
            val, ml, mc, xl, xc, w = row
            ratio = f"{mc / xc:.2f}" if mc and xc else "-"
            tag = ("center",) if v == cx else ()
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
            lines.append(f"{SIDE_NAME[side]}: " + ("infeasible" if e is None else
                                                   f"{money(y)}  ({e['label']})"))
        self.tip.set_text("\n".join(lines))
        ys = [y for y in (self.series["mainframe"][i], self.series["x86"][i]) if y is not None]
        self.tip.xy = (xs[i], max(ys) if ys else 0)
        # in the right half, open the box to the left
        frac = (self.ax.transData.transform((xs[i], 0))[0] - self.ax.bbox.x0) / self.ax.bbox.width
        self.tip.set_position((-12, 12) if frac > 0.5 else (12, 12))
        self.tip.set_ha("right" if frac > 0.5 else "left")
        self.tip.set_visible(True)
        self.vline.set_xdata([xs[i], xs[i]])
        self.vline.set_visible(True)
        self.canvas.draw_idle()

    # ---- export ---------------------------------------------------------
    def save_png(self, path):
        self.fig.savefig(path, dpi=160, bbox_inches="tight")

    def save_csv(self, path):
        d = self.data
        levels = list(d["rows"])
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            head = [self.param.key]
            for lv in levels:
                head += [f"mainframe_{lv}_level", f"mainframe_{lv}_usd_month",
                         f"x86_{lv}_level", f"x86_{lv}_usd_month"]
            w.writerow(head)
            for i, v in enumerate(d["xs"]):
                row = ["" if v is None else v]
                for lv in levels:
                    r = d["rows"][lv][i]
                    for side in SIDES:
                        e = r[side]
                        row += [e["label"], round(e["total"], 2)] if e else ["infeasible", ""]
                w.writerow(row)


class App:
    def __init__(self, root, center, info):
        self.root = root
        self.center, self.info = center, info
        self.center_version = 0
        self.worker = Worker(root)
        root.title("CSE4398 · Mainframe vs x86 sensitivity GUI")
        root.geometry("1440x900")
        self.status = tk.StringVar(value="Ready.")
        self.gran = tk.StringVar(value=engine.DEFAULT_GRANULARITY)
        self.metric = tk.StringVar(value="monthly")
        self.band = tk.BooleanVar(value=False)
        self.ylog = tk.BooleanVar(value=False)
        self.path = None
        self.run = 1

        bar = ttk.Frame(root, padding=(8, 6))
        bar.pack(fill=tk.X)
        ttk.Button(bar, text="Open input file…", command=self.open_file).pack(side=tk.LEFT)
        ttk.Label(bar, text="  Run:").pack(side=tk.LEFT)
        self.run_cb = ttk.Combobox(bar, width=40, state="readonly")
        self.run_cb.pack(side=tk.LEFT)
        self.run_cb.bind("<<ComboboxSelected>>", self._run_changed)
        ttk.Button(bar, text="Default center", command=self.reset_defaults).pack(
            side=tk.LEFT, padx=6)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)
        ttk.Label(bar, text="Color changes at:").pack(side=tk.LEFT)
        g = ttk.Combobox(bar, width=44, state="readonly",
                         values=list(engine.GRANULARITY.values()))
        g.current(list(engine.GRANULARITY).index(self.gran.get()))
        g.bind("<<ComboboxSelected>>",
               lambda e: (self.gran.set(list(engine.GRANULARITY)[g.current()]), self.redraw()))
        g.pack(side=tk.LEFT, padx=4)
        ttk.Label(bar, text="  Y axis:").pack(side=tk.LEFT)
        mcb = ttk.Combobox(bar, width=24, state="readonly", values=list(METRICS.values()))
        mcb.current(0)
        mcb.bind("<<ComboboxSelected>>",
                 lambda e: (self.metric.set(list(METRICS)[mcb.current()]), self.redraw()))
        mcb.pack(side=tk.LEFT, padx=4)
        ttk.Checkbutton(bar, text="low–high range band", variable=self.band,
                        command=self._band_changed).pack(side=tk.LEFT, padx=8)
        ttk.Checkbutton(bar, text="Y log", variable=self.ylog,
                        command=self.redraw).pack(side=tk.LEFT)
        ttk.Button(bar, text="Save CSV", command=self.save_csv).pack(side=tk.RIGHT)
        ttk.Button(bar, text="PDF report…", command=self.save_pdf).pack(side=tk.RIGHT, padx=4)
        ttk.Button(bar, text="Save PNG", command=self.save_png).pack(side=tk.RIGHT, padx=4)

        main = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(main, padding=8)
        main.add(left, weight=0)
        self.nb = ttk.Notebook(main, style="Side.TNotebook")
        main.add(self.nb, weight=1)
        self._build_form(left)

        self.summary = tk.Text(self.nb, wrap=tk.WORD, font=("Consolas", 10), padx=12, pady=10)
        self.nb.add(self.summary, text="Center point")
        self.tabs = []
        for p in engine.PARAMS:
            t = SweepTab(self, p)
            self.tabs.append(t)
            self.nb.add(t.frame, text=p.title)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._tab_changed())
        ttk.Label(root, textvariable=self.status, anchor=tk.W, padding=(8, 3),
                  relief=tk.SUNKEN).pack(fill=tk.X, side=tk.BOTTOM)
        self.worker.poll()
        self._load_form()
        self.compute_summary()

    # ---- center form ---------------------------------------------------------
    def _build_form(self, f):
        ttk.Label(f, text="Center point", font=("Segoe UI", 11, "bold")).grid(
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
        ttk.Checkbutton(f, text="Uncalibrated x86 nodes", variable=self.extrap).grid(
            row=r, column=0, columnspan=2, sticky=tk.W)
        ttk.Label(f, text="Empty field = model default / no constraint.", foreground=MUTED).grid(
            row=r + 1, column=0, columnspan=2, sticky=tk.W, pady=(4, 0))
        ttk.Button(f, text="Apply center and recalculate", command=self.apply_form).grid(
            row=r + 2, column=0, columnspan=2, sticky=tk.EW, pady=8)

    def _load_form(self):
        for k, v in self.vars.items():
            val = self.center.get(k)
            v.set("" if val is None else (f"{val:g}" if isinstance(val, float) else str(val)))
        self.extrap.set(bool(self.center.get("allow_extrapolation")))
        txt = self.info["source"]
        if self.info["ignored"]:
            txt += "\nIgnored in static mode: " + ", ".join(self.info["ignored"])
        if self.info.get("prices"):
            txt += f"\nPrice file: {os.path.basename(self.info['prices'])}"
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
                raise ValueError("TPS must be positive")
            if not new["availability"] or not 0 < new["availability"] < 1:
                raise ValueError("availability must be between 0 and 1")
            if new["latency_percentile"] is None:
                new["latency_percentile"] = 99
        except ValueError as e:
            messagebox.showerror("Input error", str(e))
            return
        self.center = new
        self.info = dict(self.info, source=self.info["source"].split(" [edited")[0] +
                         " [edited by hand]")
        self._load_form()
        self._recenter()

    def _recenter(self):
        self.center_version += 1
        self.compute_summary()
        self._tab_changed()

    def center_text(self):
        c = self.center
        parts = [f"{float(c['tps']):,.0f} TPS", c["workload"],
                 engine.pct(float(c["availability"]))]
        for k, fmt in (("rpo_seconds", "RPO {:g} s"), ("rto_minutes", "RTO {:g} min"),
                       ("latency_ms", "p{p} {:g} ms"), ("data_tb", "{:g} TB")):
            if c.get(k) is not None:
                parts.append(fmt.format(c[k], p=c.get("latency_percentile", 99)))
        return ", ".join(parts)

    # ---- file ------------------------------------------------------------------
    def open_file(self):
        start = os.path.join(HERE, "..", "..", "sunum_demo", "kompakt", "inputs")
        path = filedialog.askopenfilename(
            title="Input file (case JSON or flat dictionary)",
            initialdir=os.path.normpath(start), filetypes=[("JSON", "*.json")])
        if path:
            self.load(path, 1)

    def load(self, path, run):
        import json
        try:
            center, info = engine.load_center(path, run)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError, KeyError) as e:
            messagebox.showerror("Could not read the file", str(e))
            return
        self.path, self.run = path, run
        runs = data.get("kosular") or data.get("runs")
        if runs:
            self.run_cb.configure(values=[f"{i}. {r.get('label_en') or r.get('label') or r.get('etiket', '')} ({r.get('model', '')})"
                                           for i, r in enumerate(runs, 1)])
            self.run_cb.current(run - 1)
        else:
            self.run_cb.configure(values=[])
            self.run_cb.set("")
        if info.get("prices"):
            try:
                engine.apply_price_file(info["prices"])
            except (OSError, ValueError, KeyError) as e:
                messagebox.showwarning("Price file", f"Could not apply: {e}")
        self.center, self.info = center, info
        self._load_form()
        self._recenter()

    def _run_changed(self, _e):
        if self.path:
            self.load(self.path, self.run_cb.current() + 1)

    def reset_defaults(self):
        self.path = None
        self.run_cb.configure(values=[])
        self.run_cb.set("")
        self.center, self.info = engine.load_center(None)
        self._load_form()
        self._recenter()

    # ---- tabs ------------------------------------------------------------------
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
            return {lv: engine.solve_point(center, lv) for lv in ("mid", "low", "high")}

        def done(res, err):
            self.summary.configure(state=tk.NORMAL)
            self.summary.delete("1.0", tk.END)
            if err is not None:
                self.summary.insert(tk.END, f"Error: {err}")
                return
            tps = float(center["tps"])
            lines = ["CENTER POINT", "=" * 72, f"Source: {self.info['source']}", ""]
            for k, lab, _ in FORM:
                v = center.get(k)
                lines.append(f"  {lab:<30} {'-' if v is None else v}")
            lines += ["", "CHEAPEST FEASIBLE CONFIGURATION (mid)", "-" * 72]
            mid = res["mid"]
            for side in SIDES:
                e = mid[side]
                lines.append(f"  {SIDE_NAME[side]:<10} " + (
                    (f"no counterpart ({mid['x86_na']})" if side == "x86" and mid.get("x86_na")
                     else "infeasible (the inputs cannot be met on this side)") if e is None else
                    f"{e['label']}\n             {money(e['total'])}/month · "
                    f"${e['total'] / tps:,.2f}/TPS-month"))
            m, xx = mid["mainframe"], mid["x86"]
            if m and xx:
                lines.append(f"\n  Ratio mainframe / x86: {m['total'] / xx['total']:.2f} → "
                             f"{'x86' if xx['total'] < m['total'] else 'mainframe'} cheaper")
            lines += ["", "RANGE (each side with its own low / mid / high parameters)", "-" * 72]
            for side in SIDES:
                vals = [res[lv][side] for lv in ("low", "mid", "high")]
                lines.append(f"  {SIDE_NAME[side]:<10} " + " / ".join(
                    "infeasible" if e is None else money(e["total"]) for e in vals) + "  ($/month)")
            lines += ["", "Tabs: each tab sweeps one input around the center; "
                          "the other inputs stay fixed at the values above.",
                      "In the chart the solid line is mainframe, the dashed line x86. The color "
                      "changes where the cheapest feasible level changes (♦ marker); the legend "
                      "names side · level. 'Color changes at' in the toolbar picks the "
                      "granularity of a level change."]
            self.summary.insert(tk.END, "\n".join(lines))
            self.summary.configure(state=tk.DISABLED)

        self.worker.submit(job, done)

    # ---- export ------------------------------------------------------------
    def save_png(self):
        t = self.current_tab()
        if t is None or t.data is None:
            messagebox.showinfo("PNG", "Open an input tab first.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".png",
                                         initialfile=f"sensitivity_{t.param.key}.png")
        if p:
            t.save_png(p)
            self.status.set(f"Saved: {p}")

    def save_pdf(self):
        """PDF report with 17 charts for the center point (same as report.py)."""
        import report
        name = report.DEFAULT_NAME if not self.path else \
            report._slug(self.path, self.run)
        p = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"{name}.pdf",
                                         initialdir=report.OUT_DIR if os.path.isdir(report.OUT_DIR)
                                         else None)
        if not p:
            return
        center, info = dict(self.center), dict(self.info)
        gran = self.gran.get()

        def job(progress):   # the report always has the low / mid / high band (range output)
            return report.build_report(center, info, p, gran, True, progress)

        def done(res, err):
            self.status.set(f"PDF report error: {err}" if err else f"PDF report saved: {res}")

        self.worker.submit(job, done,
                           lambda i, n: self.status.set(f"PDF report: calculating chart {i}/{n}"))

    def save_csv(self):
        t = self.current_tab()
        if t is None or t.data is None:
            messagebox.showinfo("CSV", "Open an input tab first.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv",
                                         initialfile=f"sensitivity_{t.param.key}.csv")
        if p:
            t.save_csv(p)
            self.status.set(f"Saved: {p}")


def _style(root):
    """Tabs stacked on the left (17 inputs do not fit in one row)."""
    st = ttk.Style(root)
    st.configure("Side.TNotebook", tabposition="wn")
    st.configure("Side.TNotebook.Tab", padding=(10, 4), width=22, anchor=tk.W)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mainframe vs x86 sensitivity GUI")
    ap.add_argument("--input", default=None, help="case JSON or flat input dictionary")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--tab", default=None, help="input tab to select at start (e.g. tps)")
    a = ap.parse_args(argv)
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("vista" if sys.platform == "win32" else "clam")
    except tk.TclError:
        pass
    _style(root)
    center, info = engine.load_center(None)
    app = App(root, center, info)
    if a.input:
        app.load(a.input, a.run)
    if a.tab:
        for t in app.tabs:
            if t.param.key == a.tab:
                app.nb.select(t.frame)
    root.mainloop()


if __name__ == "__main__":
    main()
