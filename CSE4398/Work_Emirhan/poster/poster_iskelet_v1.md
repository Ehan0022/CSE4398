# Poster iskeleti v1 (2026-12-06)

*Poster metni İngilizce, notlar Türkçe. Format örnek posterlerle aynı: A0 dikey, Marmara başlık bandı, 3 sütun, ikonlu bölüm başlıkları, numaralı denklem kutuları. Sayılar `main` (3c4cd44) koşularından; kaynak: slaytlar 01–04, v3 dokümanı, x86 dokümanı, Değ. #10, Demo Case 13–14.*

**Kelime bütçesi:** örnek posterler 600–900 kelime. Bu iskelet ~800 kelime; kesilecekse önce "derivation" satırları kısalır, denklemler kalır.

---

## 0. Yerleşim taslağı (A0 dikey)

```
+---------------------------------------------------------------------------+
| [MÜ logo]   MAINFRAME OR CLUSTER? A Parametric Full-Stack TCO Model   [MÜF]|
|             for OLTP on IBM z16 vs. Clustered x86                         |
|             Emirhan ...   e-posta     Supervisor: ...                     |
+------------------------+--------------------------------+-----------------+
| INTRODUCTION           | MODEL: FROM INPUTS TO OUTPUTS  | CONCLUSION      |
|  problem, gap,         |  Fig. 1 akış şeması (tam genişlik|  (sonuçlar)    |
|  research question,    |  orta sütun, 5 kutu yukarıdan  |  4 madde +      |
|  contributions         |  aşağı)                        |  Fig. 2 GUI     |
|------------------------|  (1)–(2) capacity bridge       |  Fig. 3 başabaş |
| SCOPE & FAIRNESS       |  (3)–(4) feasibility           |  bandı          |
|  aynı denklem iki      |  (5)–(7) cost                  |  Tablo 1 (4     |
|  tarafa; kapsam dışı   |  (8)     outputs               |  satır)         |
|------------------------|                                |-----------------|
| INPUTS (4 grup ikonu)  |                                | LIMITATIONS (3  |
|                        |                                |  satır)         |
|------------------------+--------------------------------+-----------------|
| TECHNOLOGIES USED (logolar)        | REFERENCES [1]–[9] (küçük punto)     |
+---------------------------------------------------------------------------+
```

*Not: Sütun oranı ~ 28% / 44% / 28%. Orta sütun posterin kalbi. "Scope & Fairness" ve "Inputs" kutuları istenirse Introduction'ın alt başlığı yapılabilir; zorunlu bölüm sayısı değişmez.*

---

## 1. Başlık

**Title:** Mainframe or Cluster? A Parametric Full-Stack TCO Model for OLTP on IBM z16 vs. Clustered x86

*Alternatif kısa: "Full-Stack TCO Crossover of IBM z16 and Clustered x86 for OLTP".*
*Yazar/danışman bilgisi: (doldurulacak).*

---

## 2. Introduction

**Problem.** Choosing the platform for core transaction processing is one of the most consequential infrastructure decisions an organization makes: it fixes costs, skills and vendor dependencies for a decade or more. The two main options, a scale-up mainframe (IBM z16) and a scale-out cluster of x86 servers, differ in how they are priced, scaled, made highly available and staffed, so their costs cannot be compared by hardware price alone. Existing comparisons are mostly vendor case studies or compute-only benchmarks; software licensing, storage, disaster recovery and staff are rarely modeled together and reproducibly.

**Research question.** *For a given OLTP workload and service level, which platform delivers the lowest full-stack total cost of ownership: an on-premises IBM z16 or a clustered x86 system, and under which conditions does the answer change?*

**Contributions.**
- Two optimization models (z16, x86) that pick the cheapest *feasible* configuration for the same inputs.
- 18 "bridges" that put both platforms on the same unit (same transaction, same availability equation, same staff curve).
- Results reported as **ranges and regions**, not a single price: low / mid / high corners, tornado sensitivity, and a break-even staff ratio.
- An interactive sensitivity GUI and automatic PDF reports.

### Scope & fairness (Introduction alt kutusu, 3 madde)
- **In scope:** compute, software licences, storage, backup, DR/high availability, staff, non-production environments, energy, 5-year NPV.
- **Fairness rule:** shared assumptions live in one common module; both models read them, so they cannot be tuned per side.
- **Out of scope (both sides):** messaging (MQ), Parallel Sysplex / sharding, z16 rack-mount (A02) models, data-center space/PUE.

---

## 3. Model: from inputs to outputs (orta sütun)

### Fig. 1 — Akış şeması (merkez görsel)

```
 INPUTS ──► CAPACITY BRIDGE ──► FEASIBILITY ──► COST ──► OUTPUTS
 (4 grup)    TPS → PCI → MSU      latency (3)    (5)(6)(7)  cheapest feasible
             TPS → x86 cores      availability   same eqs.  config, $/TPS-month,
             (1)(2)               RPO/RTO (4)    both sides break-even staff ratio (8)
                                    │
                         infeasible configs dropped
```
*Not: Her kutunun altında denklem numarası; mainframe yolu mavi, x86 yolu turuncu (GUI ile aynı renk dili). Ortak kısımlar gri: "same equation on both sides".*

### Inputs (4 ikonlu grup, ayrı ayrı 17 girdi yazılmaz)
| Group | Inputs |
|---|---|
| Load | peak TPS, workload mix (point reads, range reads, writes per transaction) |
| Service level | availability target, RPO, RTO, latency target and percentile |
| Data | data volume (TB), yearly growth, backup target |
| Economic | price period, staff ratio (x86/z16), discount rate, low/mid/high corner |

### Step 1 — Capacity bridge

**(1) Workload weight**
```
CPU_tx = 85.9 + (n_point + 3.65·n_range)·30 + 70·n_write  [µs]     w = CPU_tx / 85.9
```
*Derivation:* one "transaction" is defined by its SQL mix, so TPS means the same work on both platforms; the default mix is sysbench `oltp_read_write` (w = 9.15), the most measured OLTP mix on x86 [3].

**(2) Capacity per configuration**
```
z16:  TPS_cap = PCI · 7.94 / w / (1 − f)
x86:  TPS_node = 91 · SPECint_core · n · S(n),   S(n) = (n/48)^(b−1),   RAC: × [1 + (k−1)·0.9]
```
*Derivation:* PCI of all 317 z16 A01 capacity settings from IBM LSPR + MSU tables [1][2]; 7.94 TPS/PCI is the mean of two CICS/Db2 benchmark points (174 K TPS / 21 579 PCI and 227 K / 29 048) [3]. x86: sysbench anchor 25 953 TPS on 48 cores [7] divided by SPEC CPU2017 per-core score [8]; f = zIIP offload share.

### Step 2 — Feasibility (a configuration is kept only if all checks pass)

**(3) Latency, per-core M/M/1 + fixed I/O**
```
R(p) = D_io (+ D_net + D_repl on x86) + E[X]/(1 − ρ) · ln(1/(1 − p)),     ρ ≤ min(ρ_lat, 0.90)
```
*Derivation:* c independent M/M/1 queues give an upper bound on response time (worse than shared M/M/c), applied identically to both sides; D_io comes from the storage layer's service times.

**(4) Availability, event-based**
```
D = λ_site·[(1−p_L)·min(d_s, T_rec) + p_L·min(d_L, T_rec)] + λ_plan·T_plan + N·ITIC·u^k
A = 1 − D / 8760 h
```
*Derivation:* "nine nines" is server hardware, not the service; downtime is built from site events × the topology's recovery time T_rec (IBM GDPS patterns M1–M4 ↔ x86 X1–X4) [5], plus the platform share that failover cannot mask (u = 0.05–0.20, k = 2 for active-active) using ITIC server outage data [6]. RPO/RTO select the topology.

### Step 3 — Cost (same item structure on both sides)

**(5) Software (z16): cumulative AWLC tiers on the 4-hour rolling average**
```
C_SW(m) = [base + Σ_k (min(m, ub_k) − lb_k)⁺ · price_k] · (k_z/OS + k_CICS + k_Db2),   m = peak R4HA MSU
```
*Derivation:* IBM monthly licence charge structure [4]; product factors calibrated on IBM's sample invoice. x86 side: per-core subscriptions (hypervisor, OS, Oracle or supported PostgreSQL).

**(6) Staff, sublinear, one curve for both sides**
```
FTE = max(FTE_min, FTE_1000 · (PCI_eq/1000)^b) · topo,    PCI_eq = TPS·w·(1−f) / 7.94 / 0.90
FTE_x86 = FTE · r     (r = staff ratio, 1.0 = neutral)
```
*Derivation:* IBM "5 FTE to start + 1 per 625 MIPS" and industry MIPS-per-FTE data [9]; staff is driven by workload, not by the hardware chosen, so it cannot favour either side.

**(7) Monthly total**
```
C = SW + HW/60 + maintenance + energy + storage + backup + DR/GDPS + staff + nonprod
nonprod = NF · (SW + HW + energy + primary storage)
```
*Derivation:* 5-year amortization; DR frame priced as capacity backup; NPV mode discounts capex/opex at r = 7 % with 10 %/yr load growth.

### Step 4 — Outputs

**(8)**
```
config* = argmin C(config)  over feasible configs           cost per TPS = C(config*) / TPS   [$/TPS-month]
break-even staff ratio r*:  C_z16 = C_x86(r*)  (bisection, x86 stack re-optimized at each step)
```
Plus: low / mid / high range, tornado chart, winner map.

*Not: "Range" için tek satır yeter: "Every parameter that sources cannot pin down has low/mid/high values; low = mainframe-favourable corner."*

---

## 4. Conclusion (sonuçlar burada)

**Tablo 1 — Cheapest feasible configuration, mid assumptions, neutral staff (r = 1.0)**
| Input | z16 | x86 | Break-even r* |
|---|---|---|---|
| 1 K TPS, 99.9 % | $299.85 | $126.94 | 2.54 |
| 10 K TPS, 99.9 % (reference) | $117.92 | $57.65 | 2.07 |
| 10 K TPS, 99.99 %, p99 ≤ 10 ms | $133.83 | $133.82 at r = 1.42 | 1.42 |
| 10 K TPS, 99.999 % + RPO 0 | $138.35 | infeasible | — |

*($/TPS-month)*

- **No single crossover point.** With neutral staff, clustered x86 is cheaper wherever it is feasible (about 2× at 10 K TPS). z16 wins on cost only when x86 needs more staff than the mainframe for the same work; that **break-even staff ratio ranges from 1.42 to 2.54** depending on load, latency and availability.
- **The gap is software, not hardware.** Excluding staff, z16 costs 8–41× more; nearly all of it is the AWLC licence model.
- **A region where only z16 is feasible:** 99.999 % with RPO = 0, and 99.9995 %, at every load, as long as the unmaskable platform share u ≥ ~0.1.
- **Results are ranges.** Every output is conditional on stated assumptions; the tool makes these visible (tornado, GUI, PDF reports).

**Fig. 2** — GUI, TPS tab: monthly cost vs. TPS for both platforms; colour changes when the cheapest hardware class changes. (*Kaynak: `/mnt/project-files/arayuz/ekran_tps.png`; posterde yeniden, yüksek çözünürlükte alınmalı.*)

**Fig. 3 (öneri)** — Break-even staff ratio band: yatay çubuk 1.42–2.54, üstünde case noktaları (1K, 10K, 50K, p99 10 ms). *İstenirse matplotlib ile üretilir.*

**Limitations (3 satır).** x86 capacity anchor is a single public benchmark (own sysbench run planned); AWLC prices above tier L3 are unpublished; staff productivity has no independent cross-platform data, hence the break-even ratio is the headline output.

---

## 5. Technologies Used (logolar)

- **Python 3** (models use the standard library only; 68 consistency tests)
- **Tkinter** (sensitivity GUI), **Matplotlib** (charts, 20-page PDF reports)
- **Git / GitHub** (versioned model, evaluation log)
- Data sources as "technologies": **IBM LSPR & MSU tables**, **SPEC CPU2017**, **sysbench**

---

## 6. References (9; küçük punto, numaralar denklem altlarıyla eşleşir)

[1] IBM, "IBM Z LSPR ITRRs," IBM Support, 2026. https://www.ibm.com/support/pages/ibm-z-lspr-itrrs
[2] IBM, "IBM Mainframe Exhibit: Full Capacity MSUs, IBM z16 (3931)," 2025.
[3] J. Burgess, G. Mitchell, J. Moxey, "IBM CICS Performance Series: CICS TS V5.3 Benchmark on IBM z13," IBM Redpaper REDP-5320, 2016.
[4] IBM, "IBM Z Software Pricing Reference Guide," June 2020.
[5] B. White et al., "Getting Started with Business Continuity on IBM Z," IBM Redbooks SG24-8446-01, 2nd ed., 2026.
[6] ITIC, "ITIC 2023 Reliability Survey: IBM Z Results," 2023.
[7] R. Feng (Vonng), "How Powerful is PostgreSQL Really?," blog.vonng.com.
[8] SPEC, "CPU2017 Integer Rate Result: Dell PowerEdge R760 (Intel Xeon Gold 6548Y+)," 2024.
[9] IBM Competitive Project Office, "Mainframe Skills: The Myth and the Reality (v3)," 2014.

*Not: Hepsi `kaynaklar/KAYNAKCA.md`'de var ve tam kopyaları saklı. 8'e indirmek gerekirse [8] [7]'nin içine "with SPEC CPU2017 [7]" diye katılabilir.*

---

## 7. Açık kararlar (Emirhan)
1. Başlık seçimi ve yazar/danışman bilgisi.
2. "Scope & fairness" ve "Inputs" Introduction altında mı, ayrı kutu mu?
3. Fig. 3 (başabaş bandı) üretilsin mi, yoksa Tablo 1 yeter mi?
4. Poster hangi araçla dizilecek (PowerPoint A0 şablonu / LaTeX tikzposter / Canva)? Buna göre sonraki adım: gerçek poster dosyası.

---

## 8. Şema altı metinler (Canva, v1)

```
INPUTS
• Load: peak TPS and the SQL mix of one transaction (point reads, range reads, writes).
• Service level: availability target, RPO, RTO, latency target and percentile.
• Data: data volume, yearly growth, backup target.
• Economic: price period, x86/z16 staff ratio, discount rate, low/mid/high corner.

CAPACITY BRIDGE
• The SQL mix gives each transaction a CPU weight w, so "1 TPS" means the same work on both platforms (1).
• z16: each of the 317 z16 A01 capacity settings is converted to PCI and MSU from IBM LSPR and MSU tables; a CICS/Db2 benchmark gives 7.94 TPS per PCI (2).
• x86: a sysbench benchmark divided by SPEC CPU2017 gives TPS per core; node scaling S(n) and Oracle RAC node efficiency are applied (2).
• Every candidate configuration on both sides gets a TPS capacity.

FEASIBILITY
• Latency: each core is modeled as an M/M/1 queue plus fixed storage I/O time; utilization is capped where the latency target would be missed, at most 90 % (3).
• Availability: yearly downtime = site events × the topology's recovery time + planned outages + server outages that failover cannot mask (4).
• RPO and RTO choose the minimum topology (single site, DR site, GDPS / active-active).
• Configurations that miss any target are dropped.

COST
• Software: z16 pays cumulative IBM AWLC tiers on the peak 4-hour rolling average MSU; x86 pays per-core subscriptions (hypervisor, OS, Oracle or supported PostgreSQL) (5).
• Staff: one sublinear FTE curve driven by the workload, the same for both sides, multiplied by the x86 staff ratio (6).
• Monthly total = software + hardware (5-year amortization) + maintenance + energy + storage + backup + DR + staff + non-production (7).
• Same cost items and shared assumptions on both sides; a 5-year NPV mode is also available.

OUTPUTS
• The cheapest feasible configuration on each platform and its monthly cost.
• Cost per TPS per month ($/TPS-month) for a direct comparison.
• Break-even staff ratio: how many times more x86 staff makes both platforms cost the same (8).
• Low / mid / high range and sensitivity (tornado) instead of a single price.
```
