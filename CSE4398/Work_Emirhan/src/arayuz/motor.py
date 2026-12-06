"""
Tek-girdi duyarlilik motoru (grafik arayuzun hesap katmani).

Fikir: verilen girdi seti MERKEZ NOKTADIR. Her girdi icin ayri bir tarama
yapilir: yalnizca o girdi degisir, digerleri merkezde sabit kalir. Her tarama
noktasinda iki model ayni girdiyle cozulur (mainframe_model.solve ve
x86_model.solve; x86_model.compare'in yaptigi gibi) ve iki tarafin
  - en ucuz feasible yapilandirmasi ("seviye": mainframe'de topoloji + z16
    kademesi, x86'da topoloji + yigin + dugum sayisi x SKU) ve
  - aylik maliyeti
kaydedilir. Seviye etiketi ozet.py'nin OZET satirindaki etiketin aynisidir.

Arayuz (uygulama.py) bu motoru kullanir; motor arayuzsuz da calisir:
  python src/arayuz/motor.py --param tps [--input DOSYA --kosu N] [--aralik]
ekrana tablo basar (test ve rapor icin).

Kapsam: statik mod (tek nokta, sabit TPS). Yillik mod (A/B/C fiyatlama) ve
NPV taramalari kapsam disidir; girdi dosyasindaki yearly / npv / range /
compare bayraklari yok sayilir.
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
import ozet  # noqa: E402

# ------------------------------------------------------------------------------
# Merkez nokta: varsayilanlar ve girdi dosyasi okuma
# ------------------------------------------------------------------------------
# Kompakt demo girdi sozlugundeki senaryo girdilerinin statik modla ilgili olanlari.
DEFAULTS = {
    "tps": 10000.0,
    "workload": "oltp_rw",
    "availability": 0.999,
    "rpo_seconds": None,
    "rto_minutes": None,
    "latency_ms": None,
    "latency_percentile": 99,
    "data_tb": None,            # None = model varsayilani (cm.DEFAULT_DATA_VOLUME_TB)
    "data_growth": None,        # None = model varsayilani (cm.DEFAULT_DATA_GROWTH)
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


def load_center(path=None, kosu=1):
    """Merkez noktayi dondurur. path None ise varsayilanlar (Case 1 referansi).
    Dosya iki bicimde olabilir: kompakt demo case dosyasi ({"kosular": [{"girdi": ...}]},
    --kosu N ile secilir) ya da duz sozluk ({"tps": 5000, "latency_ms": 20})."""
    center = dict(DEFAULTS)
    info = {"kaynak": "varsayilan (Case 1 referansi: 10.000 TPS, oltp_rw, %99,9, 20 TB)",
            "yok_sayilan": [], "prices": None}
    if not path:
        return center, info
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "kosular" in data:
        runs = data["kosular"]
        if not 1 <= kosu <= len(runs):
            raise ValueError(f"kosu {kosu}: dosyada {len(runs)} kosu var")
        run = runs[kosu - 1]
        g = run["girdi"]
        info["kaynak"] = (f"{os.path.basename(path)}, kosu {kosu}: {run.get('etiket', '')}"
                          f" ({data.get('baslik', '')})")
    else:
        g = data
        info["kaynak"] = os.path.basename(path)
    if g.get("yearly"):
        # Yillik modda statik TPS yok; tepe yerine ortalama TPS merkez alinir.
        g = dict(g)
        g["tps"] = g.get("avg_tps") or DEFAULTS["tps"]
        info["yok_sayilan"].append("yearly (statik modda ortalama TPS merkez alindi)")
    for flag in ("npv", "range", "compare", "preset", "years", "discount_rate", "tps_growth"):
        if g.get(flag) not in (None, False):
            info["yok_sayilan"].append(flag)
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
    """Kullanici fiyat dosyasini kalici uygular (CLI --prices ile ayni)."""
    return cm.apply_user_prices(cm.load_price_file(path), x._PARAM_MODULES)


# ------------------------------------------------------------------------------
# Tek nokta cozumu
# ------------------------------------------------------------------------------
def _effective(inp, key):
    """None olan girdinin modeldeki etkin degeri (grafik ekseni icin)."""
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


_ZERO_MIX = x.X86Workload("bos", 0.0, 0.0, 0.0, 1)


def _workload(inp):
    """x86 is yuku nesnesi; sql_* verildiyse ozel bilesim (eksik alan profilden).
    Yalnizca mainframe'de olan profil (redp_light) ve sql_* yoksa None."""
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
                         "Ozel bilesim", "USER")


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
    """'mid' disindaki senaryo degerleri; her taraf kendi --range tablosuyla."""
    if level == "mid":
        return {}
    if side == "mainframe":
        return mf.scenario_values(level)
    return x.scenario_values_for(level, x.X86_RANGE_PARAMETERS)


def solve_point(inp, level="mid"):
    """Iki tarafi ayni girdiyle coz. Donus:
    {"mainframe": (seviye, aylik) | None, "x86": (seviye, aylik) | None}"""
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
        "feature": mf.feature_for_cps(m[0].cps)[0], "ozet": ozet.mf_entry(m)[0]}
    if wl is None:      # profilin x86 karsiligi yok (ozet.py ile ayni kural)
        out["x86"] = None
        out["x86_yok"] = f"{inp['workload']} yalnizca mainframe kalibrasyon profili"
        return out
    with x.use_values(level_values("x86", level)), x.use_values(ov):
        r = x.solve(tps, workload=wl, verbose=False, stacks=_stacks(inp), **common)
    out["x86"] = None if r is None else {
        "total": r["total"], "topo": r["topology"].code, "stack": str(r["stack"]),
        "sku": r["sku"].code,
        "n": sum(r["topology"].db_nodes(r["stack"].db, r["k"]).values()),
        "ozet": ozet.x86_entry(r)[0]}
    return out


# Seviye ayrintisi (arayuz metni): renk hangi degisiklikte degissin?
GRANULARITY = {
    "kademe": "Tam yapılandırma (z16 kademesi / düğüm sayısı)",
    "donanim": "Donanım sınıfı (z16 drawer özelliği / düğüm boyu)",
    "mimari": "Mimari (topoloji / yığın)",
}


def level_label(side, e, gran="donanim"):
    """Bir cozumun seviye etiketi. None -> kurulamaz."""
    if e is None:
        return None
    if side == "mainframe":
        if gran == "kademe":
            return e["ozet"]
        if gran == "donanim":
            return f"{e['topo']} z16 A01 {e['feature']}"
        return e["topo"]
    if gran == "kademe":
        return f"{e['topo']} {e['stack']}, {e['n']} x {e['sku']}"
    if gran == "donanim":
        return f"{e['topo']} {e['stack']}, {e['sku']} dugum"
    return f"{e['topo']} {e['stack']}"


# ------------------------------------------------------------------------------
# Taranacak girdiler
# ------------------------------------------------------------------------------
def _merge(pts, center):
    """Izgaraya merkezi ekle; merkeze cok yakin izgara noktasini at."""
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
    """Kesikli listeye merkez degeri ekle (sirali; None en sonda)."""
    vals = list(values)
    if center not in vals:
        vals.append(center)
    nn = sorted(v for v in vals if v is not None)
    return nn + ([None] if None in vals else [])


def _pct(v):
    if v is None:
        return "-"
    t = f"{v * 100:.4f}".rstrip("0").rstrip(".")
    return "%" + t.replace(".", ",")


def _num(fmt):
    return lambda v: "-" if v is None else format(v, fmt)


class Param:
    """Bir sekme: tek girdinin taramasi.
    kind: 'log' / 'lin' (sayisal eksen) ya da 'cat' (kesikli, esit aralikli)."""
    def __init__(self, key, title, unit, kind, values, fmt, side="ikisi", note=""):
        self.key, self.title, self.unit, self.kind = key, title, unit, kind
        self._values, self.fmt, self.side, self.note = values, fmt, side, note

    def values(self, center):
        return self._values(center)


def _opt_list(base):
    return lambda c: _with(base, c)


PARAMS = [
    Param("tps", "TPS", "işlem/s, tepe", "log",
          lambda c: _geom(float(c["tps"]), 0.1, 10.0, 41), _num(",.0f")),
    Param("availability", "Availability hedefi", "yıllık", "cat",
          lambda c: _with([0.99, 0.995, 0.999, 0.9995, 0.9999, 0.99995, 0.99999, 0.999995],
                          c["availability"]), _pct),
    Param("rpo_seconds", "RPO hedefi", "s", "cat",
          lambda c: _with([0, 1, 5, 30, 60, 300, 900, 3600, None], c["rpo_seconds"]),
          lambda v: "kisit yok" if v is None else f"{v:g} s"),
    Param("rto_minutes", "RTO hedefi", "dk", "cat",
          lambda c: _with([5, 15, 30, 60, 120, 240, 480, 1440, None], c["rto_minutes"]),
          lambda v: "kisit yok" if v is None else f"{v:g} dk"),
    Param("latency_ms", "Latency hedefi", "ms", "cat",
          lambda c: _with([2, 3, 5, 7, 10, 15, 20, 30, 50, 100, 200, 500, None],
                          c["latency_ms"]),
          lambda v: "hedef yok" if v is None else f"{v:g} ms"),
    Param("latency_percentile", "Latency persentili", "", "cat",
          lambda c: _with([50, 90, 95, 99], c["latency_percentile"]), lambda v: f"p{v}",
          note="Latency hedefi yoksa persentilin etkisi olmaz."),
    Param("data_tb", "Veri hacmi", "TB", "log",
          lambda c: _geom(float(_effective(c, "data_tb")), 0.1, 25.0, 31), _num(",.1f")),
    Param("data_growth", "Yıllık veri büyümesi", "oran/yıl", "lin",
          lambda c: _lin(0.0, 0.6, 25, _effective(c, "data_growth")), _pct),
    Param("workload", "İş yükü profili", "", "cat",
          lambda c: list(mf.WORKLOAD_PROFILES), str,
          note="redp_light yalnızca mainframe kalibrasyon profilidir (SQL içermez); x86 karşılığı yok."),
    Param("sql_reads", "Nokta okuma / işlem", "SQL", "lin",
          lambda c: _lin(0.0, max(2.0, 3 * (_workload(c) or _ZERO_MIX).point_reads), 25,
                         (_workload(c) or _ZERO_MIX).point_reads), _num("g")),
    Param("sql_range_reads", "Aralık okuma / işlem", "SQL", "lin",
          lambda c: _lin(0.0, max(2.0, 3 * (_workload(c) or _ZERO_MIX).range_reads), 25,
                         (_workload(c) or _ZERO_MIX).range_reads), _num("g")),
    Param("sql_writes", "Yazma / işlem", "SQL", "lin",
          lambda c: _lin(0.0, max(2.0, 3 * (_workload(c) or _ZERO_MIX).writes), 25, (_workload(c) or _ZERO_MIX).writes),
          _num("g")),
    Param("staff_ratio", "x86 personel oranı", "kat", "lin",
          lambda c: _lin(0.0, 4.0, 33, _effective(c, "staff_ratio")), _num(".2f"),
          side="x86", note="Yalnızca x86 tarafını değiştirir (STAFF_RATIO_X86)."),
    Param("pg_support", "PostgreSQL desteği", "USD/çekirdek/yıl", "lin",
          lambda c: _lin(0.0, 3000.0, 31, _effective(c, "pg_support")), _num(",.0f"),
          side="x86", note="Yalnızca x86. SLA tabanı (%99,99/RPO 0: $1.600; "
                           "%99,999: $2.400) yine uygulanır."),
    Param("unmasked_share", "Maskelenemeyen platform payı u", "oran", "lin",
          lambda c: _lin(0.0, 0.30, 31, _effective(c, "unmasked_share")), _num(".2f"),
          note="Ortak parametre: iki platforma birlikte uygulanır."),
    Param("price_epoch", "Emtia fiyat dönemi", "", "cat",
          lambda c: list(cm.PRICE_EPOCHS), str, side="x86",
          note="Yalnızca x86: sunucu / bellek / disk fiyat dönemi."),
    Param("backup_target", "Yedek hedefi", "", "cat",
          lambda c: ["auto"] + list(mf.BACKUP_TARGETS), str),
]
PARAM_BY_KEY = {p.key: p for p in PARAMS}


def sweep(center, key, levels=("mid",), progress=None):
    """Bir girdinin taramasi. Donus: {"param", "xs", "center_x", "rows"};
    rows[level][i] = solve_point(...) sonucu. progress(i, n) her noktada cagrilir."""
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


def segments(results, side, gran="donanim"):
    """Ayni seviyenin ardisik noktalarini grupla: [(seviye, [i...])];
    kurulamayan nokta seviye=None."""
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
            win = "mainframe tek" if m else ("x86 tek" if xx else "yok")
        out.append((p.fmt(v), m["ozet"] if m else "kurulamaz", m["total"] if m else None,
                    xx["ozet"] if xx else ("karsiligi yok" if r.get("x86_yok") else "kurulamaz"), xx["total"] if xx else None, win))
    return out


# ------------------------------------------------------------------------------
# Rapor icin yorum: seviye gecisleri ve kazanan bolgeleri
# ------------------------------------------------------------------------------
def transitions(sw, side, gran="donanim", level="mid"):
    """Seviye parcalari: [(seviye | None, ilk x, son x, en dusuk $/ay, en yuksek $/ay)]."""
    rows = sw["rows"][level]
    out = []
    for lab, idx in segments(rows, side, gran):
        costs = [rows[i][side]["total"] for i in idx if rows[i][side] is not None]
        out.append((lab, sw["xs"][idx[0]], sw["xs"][idx[-1]],
                    min(costs) if costs else None, max(costs) if costs else None))
    return out


def winner_regions(sw, level="mid"):
    """Ardisik ayni-kazanan bolgeleri: [(kazanan, ilk x, son x, min oran, max oran)];
    oran = mainframe / x86 (iki taraf da kurulabildiginde)."""
    out = []
    for v, r in zip(sw["xs"], sw["rows"][level]):
        m, xx = r["mainframe"], r["x86"]
        if m and xx:
            w, ratio = ("mainframe" if m["total"] < xx["total"] else "x86"), m["total"] / xx["total"]
        else:
            w, ratio = ("yalnizca mainframe" if m else ("yalnizca x86" if xx else "ikisi de kurulamaz")), None
        if out and out[-1][0] == w:
            last = out[-1]
            rs = [q for q in (last[3], last[4], ratio) if q is not None]
            out[-1] = (w, last[1], v, min(rs) if rs else None, max(rs) if rs else None)
        else:
            out.append((w, v, v, ratio, ratio))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tek-girdi duyarlilik taramasi (arayuzsuz)")
    ap.add_argument("--param", choices=list(PARAM_BY_KEY), required=True)
    ap.add_argument("--input", default=None)
    ap.add_argument("--kosu", type=int, default=1)
    ap.add_argument("--aralik", action="store_true", help="low / mid / high")
    ap.add_argument("--seviye", choices=list(GRANULARITY), default="donanim")
    a = ap.parse_args(argv)
    center, info = load_center(a.input, a.kosu)
    if info["prices"]:
        apply_price_file(info["prices"])
    print(f"Merkez: {info['kaynak']}")
    sw = sweep(center, a.param, ("low", "mid", "high") if a.aralik else ("mid",))
    print(f"{'deger':>14} | {'mainframe seviye':<36} {'$/ay':>12} | "
          f"{'x86 seviye':<52} {'$/ay':>12} | kazanan")
    for row in table_rows(sw):
        v, ml, mc, xl, xc, w = row
        f = lambda c: "-" if c is None else f"{c:,.0f}"  # noqa: E731
        print(f"{v:>14} | {ml:<36} {f(mc):>12} | {xl:<52} {f(xc):>12} | {w}")
    ap_g = a.seviye
    for side in ("mainframe", "x86"):
        segs = segments(sw["rows"]["mid"], side, ap_g)
        print(f"{side}: {len(segs)} seviye parcasi: " +
              " -> ".join(f"{lab or 'kurulamaz'}" for lab, _ in segs))


if __name__ == "__main__":
    main()
