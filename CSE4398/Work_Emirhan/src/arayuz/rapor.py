"""
PDF duyarlilik raporu: bir merkez nokta icin 17 tek-girdi taramasinin
grafikleri ve yorumu (seviye gecisleri, kazanan bolgeleri) tek PDF'te.

Sayfalar (A4 yatay):
  1. Merkez nokta: kaynak, butun girdiler, iki tarafin en ucuz feasible
     yapilandirmasi ve low / mid / high araligi, grafigi okuma kilavuzu
  2. Ozet tablo: her girdi icin taranan aralik, kazanan bolgeleri, seviye sayisi
  3..19. Her girdi icin bir sayfa: arayuzdeki grafigin aynisi + yorum
  20. Yontem ve sinirlar

Calistirma (Work_Emirhan klasorunden):
  python src/arayuz/rapor.py                                   # varsayilan merkez (Case 1)
  python src/arayuz/rapor.py --input sunum_demo/kompakt/inputs/case_04_availability.json --kosu 2
  python src/arayuz/rapor.py --tum-case                        # butun case'lerin butun kosulari
  python src/arayuz/rapor.py --bantsiz --seviye kademe --cikti benim.pdf
Varsayilan cikti klasoru: data/out/raporlar/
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
import motor  # noqa: E402
from cizim import MUTED, SIDE_NAME, SIDES, TEXT, draw_sweep, money  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(ROOT, "data", "out", "raporlar")
INPUTS = os.path.join(ROOT, "sunum_demo", "kompakt", "inputs")
A4 = (11.69, 8.27)
MONO = "DejaVu Sans Mono"

INPUT_LABELS = [
    ("tps", "TPS (tepe)"), ("workload", "İş yükü profili"), ("availability", "Availability"),
    ("rpo_seconds", "RPO (s)"), ("rto_minutes", "RTO (dk)"), ("latency_ms", "Latency hedefi (ms)"),
    ("latency_percentile", "Latency persentili"), ("data_tb", "Veri hacmi (TB)"),
    ("data_growth", "Veri büyümesi (oran/yıl)"), ("sql_reads", "Nokta okuma / işlem"),
    ("sql_range_reads", "Aralık okuma / işlem"), ("sql_writes", "Yazma / işlem"),
    ("staff_ratio", "x86 personel oranı"), ("pg_support", "PG desteği ($/çekirdek/yıl)"),
    ("unmasked_share", "Maskelenemeyen pay u"), ("price_epoch", "Emtia fiyat dönemi"),
    ("backup_target", "Yedek hedefi"), ("db", "x86 veritabanı filtresi"),
    ("hypervisor", "x86 hipervizör filtresi"), ("placement", "x86 yerleşim filtresi"),
    ("allow_extrapolation", "Kalibrasyon dışı x86 düğümleri"),
]

WINNER_TR = {"mainframe": "mainframe ucuz", "x86": "x86 ucuz",
             "yalnizca mainframe": "yalnızca mainframe kurulabiliyor",
             "yalnizca x86": "yalnızca x86 kurulabiliyor",
             "ikisi de kurulamaz": "iki taraf da kurulamıyor"}


def center_text(c):
    parts = [f"{float(c['tps']):,.0f} TPS", c["workload"], motor._pct(float(c["availability"]))]
    for k, fmt in (("rpo_seconds", "RPO {:g} s"), ("rto_minutes", "RTO {:g} dk"),
                   ("latency_ms", "p{p} {:g} ms"), ("data_tb", "{:g} TB")):
        if c.get(k) is not None:
            parts.append(fmt.format(c[k], p=c.get("latency_percentile", 99)))
    return ", ".join(parts)


def _shown(c, key):
    v = c.get(key)
    if v is None or v == "":
        eff = motor._effective(c, key)
        return "-" if eff is None else f"{eff} (model varsayılanı)"
    return str(v)


def _span(p, a, b):
    return p.fmt(a) if a == b else f"{p.fmt(a)} – {p.fmt(b)}"


def _ratio(lo, hi):
    if lo is None:
        return ""
    return f" (MF/x86 oranı {lo:.2f})" if abs(hi - lo) < 0.005 else \
        f" (MF/x86 oranı {lo:.2f} – {hi:.2f})"


def side_lines(sw, side, gran, max_lines=10):
    """Bir tarafin seviye parcalari (soldan saga)."""
    p = sw["param"]
    tr = motor.transitions(sw, side, gran)
    lines = [f"{SIDE_NAME[side]} seviyeleri ({len([t for t in tr if t[0]])} parça, soldan sağa):"]
    shown = tr if len(tr) <= max_lines else tr[:max_lines // 2] + [None] + tr[-(max_lines // 2):]
    for t in shown:
        if t is None:
            lines.append(f"  … {len(tr) - max_lines} parça daha (CSV / arayüz tablosu)")
            continue
        lab, a, b, cmin, cmax = t
        if lab is None:
            na = side == "x86" and any(r.get("x86_yok") for r in sw["rows"]["mid"])
            lines.append(f"  {_span(p, a, b):<20} kurulamaz" + (" / karşılığı yok" if na else ""))
        else:
            cost = money(cmin) if abs(cmax - cmin) < 1 else f"{money(cmin)} – {money(cmax)}"
            lines.append(f"  {_span(p, a, b):<20} {lab}")
            lines.append(f"  {'':<20} {cost}/ay")
    return lines


def winner_lines(sw):
    p = sw["param"]
    lines = ["Kazanan bölgeleri (mid):"]
    for w, a, b, lo, hi in motor.winner_regions(sw):
        lines.append(f"  {_span(p, a, b):<20} {WINNER_TR[w]}{_ratio(lo, hi)}")
    if "low" in sw["rows"]:
        for lv in ("low", "high"):
            regs = motor.winner_regions(sw, lv)
            lines.append(f"  {lv} senaryosu: " + "; ".join(
                f"{_span(p, a, b)}: {WINNER_TR[w]}" for w, a, b, *_ in regs))
    return lines


def summary_row(sw):
    p = sw["param"]
    xs = sw["xs"]
    regions = motor.winner_regions(sw)
    reg = "; ".join(f"{_span(p, a, b)}: {WINNER_TR[w]}" for w, a, b, *_ in regions)
    nm = len([t for t in motor.transitions(sw, "mainframe") if t[0]])
    nx = len([t for t in motor.transitions(sw, "x86") if t[0]])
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
    fig.text(0.05, 0.95, "Mainframe (IBM z16) – kümelenmiş x86: tek-girdi duyarlılık raporu",
             fontsize=15, weight="bold", color=TEXT, va="top")
    sub = [f"Merkez nokta kaynağı: {info['kaynak']}",
           f"Oluşturulma: {datetime.date.today():%Y-%m-%d} · seviye ayrıntısı: "
           f"{motor.GRANULARITY[gran]} · aralık bandı: {'var (low / mid / high)' if band else 'yok'}"]
    if info.get("yok_sayilan"):
        sub.append("Statik modda yok sayılan girdiler: " + ", ".join(info["yok_sayilan"]))
    if info.get("prices"):
        sub.append(f"Kullanıcı fiyat dosyası: {os.path.basename(info['prices'])}")
    y = _page_text(fig, 0.05, 0.905, sum((_wrap(s, 150) for s in sub), []), 9, color=MUTED)

    fig.text(0.05, y - 0.02, "Merkez noktanın girdileri", fontsize=11, weight="bold", va="top")
    rows = [f"{lab:<32} {_shown(center, k)}" for k, lab in INPUT_LABELS]
    half = (len(rows) + 1) // 2
    _page_text(fig, 0.05, y - 0.06, rows[:half], 8.5, MONO)
    _page_text(fig, 0.50, y - 0.06, rows[half:], 8.5, MONO)
    y = y - 0.06 - half * 8.5 * 1.55 / 72 / A4[1] - 0.03

    fig.text(0.05, y, "Merkezde en ucuz feasible yapılandırma", fontsize=11, weight="bold",
             va="top")
    tps = float(center["tps"])
    lines = []
    for side in SIDES:
        e = res["mid"][side]
        if e is None:
            why = res["mid"].get("x86_yok") if side == "x86" else None
            lines.append(f"{SIDE_NAME[side]:<10} " + (f"karşılığı yok ({why})" if why else
                                                      "kurulamaz (girdiler bu tarafta sağlanamıyor)"))
        else:
            rng = " / ".join("kurulamaz" if res[lv][side] is None else money(res[lv][side]["total"])
                             for lv in ("low", "mid", "high"))
            lines.append(f"{SIDE_NAME[side]:<10} {e['ozet']}")
            lines.append(f"{'':<10} {money(e['total'])}/ay · ${e['total'] / tps:,.2f}/TPS-ay · "
                         f"aralık low / mid / high: {rng}")
    m, x = res["mid"]["mainframe"], res["mid"]["x86"]
    if m and x:
        lines.append(f"Oran mainframe / x86 = {m['total'] / x['total']:.2f} → "
                     f"{'x86' if x['total'] < m['total'] else 'mainframe'} ucuz (mid)")
    y = _page_text(fig, 0.05, y - 0.04, lines, 9, MONO) - 0.03

    fig.text(0.05, y, "Grafikleri okuma", fontsize=11, weight="bold", va="top")
    guide = [
        "Her sayfa tek bir girdiyi merkez etrafında tarar; diğer bütün girdiler yukarıdaki "
        "değerlerde sabittir. Noktalı dikey çizgi merkezdir.",
        "Her noktada iki model aynı girdiyle çözülür ve her tarafın en ucuz feasible yapılandırmasının "
        "aylık toplam maliyeti çizilir (CLI OZET satırıyla aynı hesap). Düz mavi çizgi mainframe, "
        "kesikli turuncu çizgi x86.",
        "Renk 'seviye'yi gösterir: en ucuz feasible seviye değiştiği noktadan sonra o tarafın rengi "
        "değişir ve ♦ konur. Ton, seviyenin ortalama maliyetine göre açıktan (ucuz) koyuya (pahalı). "
        f"Bu raporda seviye = {motor.GRANULARITY[gran]}. × işareti o noktada tarafın kurulamadığını gösterir.",
        "Gölgeli bant (varsa) her tarafın kendi kaynaklı parametre aralığıyla (low / high) hesaplanan "
        "maliyet zarfıdır; nokta tahmini değil aralık okunmalıdır.",
    ]
    _page_text(fig, 0.05, y - 0.04, sum((_wrap(g, 165) for g in guide), []), 8.5)
    pdf.savefig(fig)


def page_summary(pdf, sweeps):
    fig = Figure(figsize=A4)
    fig.text(0.05, 0.95, "Özet: her girdinin taranan aralığında kazanan", fontsize=13,
             weight="bold", color=TEXT, va="top")
    fig.text(0.05, 0.915, "MF / x86 seviye = mid senaryoda görülen farklı seviye parçası sayısı. "
             "Kazanan bölgeleri mid senaryoya göredir.", fontsize=8.5, color=MUTED, va="top")
    y = 0.88
    head = f"{'Girdi':<32} {'Taranan aralık':<26} {'MF':>3} {'x86':>4}  Kazanan bölgeleri"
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
    # Bant ortadaki cizgileri ezecek kadar genisse log Y (yalnizca raporda otomatik)
    mids = [r[sd]["total"] for r in sw["rows"]["mid"] for sd in SIDES if r[sd]]
    highs = [r[sd]["total"] for r in sw["rows"].get("high", []) for sd in SIDES if r[sd]]
    ylog = bool(mids and highs and max(highs) > 3 * max(mids))
    ax, *_ = draw_sweep(fig, sw, gran, "aylik", ylog, float(center["tps"]),
                        center_text(center), box=(0.0, 0.36, 1.0, 1.0))
    if ylog:
        ax.set_ylabel(ax.get_ylabel() + " · log ölçek", color=TEXT)
    fig.text(0.05, 0.35, "Yorum", fontsize=10, weight="bold", va="top", color=TEXT)
    lh = 7 * 1.45 / 72 / A4[1]
    room = int((0.33 - 0.02) / lh)

    def fit(lines):
        lines = sum((textwrap.wrap(ln, 86, subsequent_indent="      ", drop_whitespace=False)
                     or [""] for ln in lines), [])
        return lines if len(lines) <= room else lines[:room - 1] + ["  … (devamı CSV / arayüz)"]
    left = winner_lines(sw) + [""] + side_lines(sw, "mainframe", gran)
    _page_text(fig, 0.05, 0.325, fit(left), 7, MONO, lh=lh)
    _page_text(fig, 0.52, 0.325, fit(side_lines(sw, "x86", gran)), 7, MONO, lh=lh)
    pdf.savefig(fig)


def page_method(pdf, gran):
    fig = Figure(figsize=A4)
    fig.text(0.05, 0.95, "Yöntem ve sınırlar", fontsize=13, weight="bold", va="top")
    items = [
        "Tek-girdi (one-at-a-time) duyarlılık: her taramada yalnızca bir girdi değişir. Girdiler "
        "arası etkileşim (ör. TPS ile availability birlikte) bu raporda görünmez; kazanan haritası "
        "aracı (src/tools/kazanan_haritasi.py) iki boyutlu ızgarayı verir.",
        "Her noktada mainframe_model.solve ve x86_model.solve aynı girdiyle çağrılır "
        "(x86_model.compare ile aynı çağrı); sonuç her tarafın en ucuz feasible yapılandırmasıdır. "
        "Model kodu raporda değiştirilmez.",
        "Seviye ayrıntıları: tam yapılandırma = z16 A01 kademesi (ör. 3931-524) / x86 DB düğüm sayısı "
        "× SKU; donanım sınıfı = z16 CPC drawer özelliği (Max39/82/125/168/200) / x86 düğüm boyu; "
        "mimari = topoloji (M1–M4) / x86 topoloji + yığın. Topoloji değişimi her ayrıntıda seviye "
        f"değişimidir. Bu rapor: {motor.GRANULARITY[gran]}.",
        "Aralık bandı her tarafın kendi --range tablosuyla (low / high) çizilir. Eşleştirilmiş "
        "senaryolar (KB-18: ortak parametreler iki tarafta aynı uçta) bu raporda yok; x86 --compare "
        "--range çıktısında var.",
        "Kapsam statik mod (sabit tepe TPS). Yıllık mod (A/B/C fiyatlama) ve NPV taramaları "
        "raporlanmaz; girdi dosyasındaki yearly / npv bayrakları yok sayılır ve ilk sayfada yazılır.",
        "Kesikli girdilerde (availability, RPO, RTO, latency, iş yükü, fiyat dönemi, yedek hedefi) "
        "x ekseni eşit aralıklıdır; çizgi noktaları birleştirir ama ara değer anlamı taşımaz.",
        "Kapsam dışı (proje kararı): MQ / mesajlaşma, rack-mount z16 A02, Parallel Sysplex, Db2 DDF.",
    ]
    y = 0.9
    for it in items:
        y = _page_text(fig, 0.05, y, _wrap("• " + it, 160), 9) - 0.015
    pdf.savefig(fig)


def build_report(center, info, path, gran="donanim", band=True, progress=None):
    """PDF'i yazar. progress(i, n) her taramadan sonra. Donus: yol."""
    levels = ("low", "mid", "high") if band else ("mid",)
    res = {lv: motor.solve_point(center, lv) for lv in ("low", "mid", "high")}
    sweeps = []
    n = len(motor.PARAMS)
    for i, p in enumerate(motor.PARAMS, 1):
        sweeps.append(motor.sweep(center, p.key, levels))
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
        d["Title"] = f"Tek-girdi duyarlilik raporu: {center_text(center)}"
        d["Subject"] = info["kaynak"]
        d["Author"] = "CSE4398 duyarlilik araci"
    return path


def _slug(path, kosu):
    base = os.path.splitext(os.path.basename(path))[0]
    return f"{base}_kosu{kosu:02d}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tek-girdi duyarlılık PDF raporu")
    ap.add_argument("--input", default=None)
    ap.add_argument("--kosu", type=int, default=1)
    ap.add_argument("--tum-case", action="store_true",
                    help="sunum_demo/kompakt/inputs altındaki bütün case'lerin bütün koşuları")
    ap.add_argument("--seviye", choices=list(motor.GRANULARITY), default="donanim")
    ap.add_argument("--bantsiz", action="store_true", help="low / high bandı olmadan (hızlı)")
    ap.add_argument("--cikti", default=None, help="PDF yolu (tek rapor) ya da klasör (--tum-case)")
    a = ap.parse_args(argv)
    band = not a.bantsiz
    jobs = []
    if a.tum_case:
        for f in sorted(glob.glob(os.path.join(INPUTS, "case_*.json"))):
            with open(f, encoding="utf-8") as fh:
                nk = len(json.load(fh)["kosular"])
            jobs += [(f, k) for k in range(1, nk + 1)]
        out_dir = a.cikti or OUT_DIR
    else:
        jobs = [(a.input, a.kosu)]
        out_dir = OUT_DIR
    for f, k in jobs:
        center, info = motor.load_center(f, k)
        if info.get("prices"):
            snap = motor.cm.current_prices(motor.x._PARAM_MODULES)
            motor.apply_price_file(info["prices"])
        else:
            snap = None
        name = "referans_case01_varsayilan" if f is None else _slug(f, k)
        path = a.cikti if (a.cikti and not a.tum_case) else os.path.join(out_dir, f"{name}.pdf")
        build_report(center, info, path, a.seviye, band)
        if snap is not None:
            motor.cm.reset_user_prices(snap, motor.x._PARAM_MODULES)
        print(f"PDF: {os.path.relpath(path)}")


if __name__ == "__main__":
    main()
