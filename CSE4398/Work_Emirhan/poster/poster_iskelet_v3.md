# Poster iskeleti v3 (2026-12-07)

*v3: Conclusion bölümü "Outputs & Conclusion" olarak yeniden tasarlandı (GUI workload-profile ekran görüntüsü merkezde, KPI kutuları, 4 madde).*

*v2: model bölümü katman katman genişletildi (formül, her değişkenin tanımı, türetim ve dayanak); denklem numaraları kaldırıldı; iki sayı düzeltildi (oltp_rw w = 12,85, F kararı sonrası; personel girdisi PCI_eq'de (1 − f) yok, Değ. #10); kaynak listesi 25'e çıktı (★ = kısa liste).*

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
|------------------------|  capacity bridge kutusu        |  Fig. 3 başabaş |
| SCOPE & FAIRNESS       |  feasibility kutusu            |  bandı          |
|  aynı denklem iki      |  cost kutusu                   |  Tablo 1 (4     |
|  tarafa; kapsam dışı   |  outputs kutusu                |  satır)         |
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

*Alternatifler: "When Does the Mainframe Pay Off? A Full-Stack TCO Model for OLTP on IBM z16 vs. Clustered x86" (koordinatörün önerisi) · "Full-Stack TCO Crossover of IBM z16 and Clustered x86 for OLTP".*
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

## 3. Model: from inputs to outputs — detailed layer boxes (v2)

*Notlar Türkçe, poster metni İngilizce. Denklem numarası yok. Her kutu aynı düzende: **Formula → Variables → How it was derived / why it is defensible**. Köşeli parantezli sayılar §6'daki kaynak listesine gider. "mid" değerler ana senaryodur; parantez içinde low–high aralığı. Kısaltırken önce "Variables" listesindeki sayısal değerler, sonra ikinci derecedeki gerekçe maddeleri çıkarılabilir; formül ve "basis" satırı kalmalı.*

---

### 3.1 INPUTS

- **Load:** peak transactions per second (TPS) and the composition of one transaction: number of point reads, range reads and writes (SQL statements) plus one commit. Default mix = sysbench *oltp_read_write*: 10 point reads + 4 range reads + 4 writes + 1 commit.
- **Service level:** availability target A* (e.g. 99.99 %), recovery point objective RPO (seconds of data that may be lost in a site disaster), recovery time objective RTO (minutes until service is back), latency target with a percentile (e.g. p99 ≤ 10 ms).
- **Data:** logical database size D (TB, indexes included), yearly data growth g, backup target (tape library, on-prem object storage or cloud object storage; the model picks the cheapest that meets the restore window).
- **Economic:** price period (component prices of a given year), staff ratio r (x86 staff ÷ z16 staff for the same work; 1.0 = neutral), discount rate (NPV mode), and the uncertainty corner: low / mid / high.
- **Basis:** the user never chooses hardware or topology. Only *requirements* are entered; the model derives the configuration. IOPS and replication are not inputs either; they follow from the transaction mix and from the topology that the SLA requires.

---

### 3.2 CAPACITY BRIDGE — turning TPS into hardware

**(a) One common unit of work**

```
CPU_tx = 85.9 + (n_point + 3.65 · n_range) · 30 + n_write · 70        [µs, z13 CP]
w      = CPU_tx / 85.9
```
- **CPU_tx:** CPU time of one transaction on one z13 processor, microseconds.
- **85.9 µs:** CPU per transaction of IBM's published CICS benchmark, read from the report's own counters (1 499 % CPU at 174 624 TPS) [1]. It is the transaction-manager share.
- **n_point, n_range, n_write:** SQL statements per transaction from the input mix.
- **30 µs:** CPU of one indexed Db2 SELECT (assumption, swept 15–60 µs; the most sensitive parameter).
- **3.65:** cost of a range read relative to a point read, from sysbench sub-test ratios (3.4–3.9) [3].
- **70 µs:** CPU of one Db2 INSERT inside a CICS program (measured ≈ 68 µs) [2].
- **w:** workload weight = how many "benchmark transactions" one real transaction is worth. Default mix: CPU_tx = 1 104 µs, **w = 12.85**.
- **Basis:** the IBM benchmark transaction is very light (in-memory reads, no Db2), while x86 benchmarks use sysbench. Defining a transaction by its SQL mix makes "1 TPS" the **same work on both platforms**; w is a ratio, so it is independent of processor generation.

**(b) z16 capacity of a configuration**

```
TPS_cap(z16 setting) = PCI · 7.94 / w / (1 − f)
```
- **PCI:** Processor Capacity Index of one of the **317 z16 A01 capacity settings** (IBM's "MIPS"). 120 values come directly from IBM LSPR tables [4]; 197 are derived from IBM's official MSU table [5] through the MSU/PCI ratio curve (leave-one-out error ≤ 1.07 %, 200-way check 0.004 %).
- **MSU:** Million Service Units, IBM's software billing unit, read from the same table [5]; used later for licence cost.
- **7.94:** TPS per PCI = mean of the two benchmark points in [1]: 174 000 TPS / 21 579 PCI = 8.06 and 227 000 / 29 048 = 7.82 (3 % spread = bridge uncertainty).
- **f:** share of work offloaded to zIIP specialty engines, which are not billed in MSU (0.10; 0–0.25). Kept low on purpose, since a high f would favour the mainframe.
- **Basis:** official IBM capacity data + one published IBM benchmark; a plausibility check against IBM's "12 billion transactions/day on z14" claim gives w ≈ 9, the same order as ours.

**(c) x86 capacity of a node**

```
TPS_core = 91 · SPECint_core · S(n) · (1 − v) / w_x86
S(n)     = (n / 48)^(b − 1)
RAC:  TPS_cluster(k) = TPS_node · [1 + (k − 1) · e]
```
- **91:** TPS per SPECint point per core. Derived: published sysbench oltp_read_write run on PostgreSQL, 2 × Xeon 8275CL, 48 cores: 519 069 queries/s ÷ 20 statements = 25 953 TPS [3]; ÷ 48 cores ÷ 5.94 SPECint per core (same CPU family) [6] = 91.0. Range 60–120 until our own sysbench measurement.
- **SPECint_core:** SPEC CPU2017 integer rate per core of the reference server: Dell R760, Xeon Gold 6548Y+, 628 / 64 = 9.81 [7].
- **n:** cores per node (catalogue 2 × 8 … 2 × 32). **S(n):** in-node scaling relative to the 48-core anchor; **b** = 0.90 (0.80–1.00).
- **v:** virtualization overhead (vSphere 0.07, OpenShift Virtualization 0.12).
- **w_x86:** relative weight of the mix vs. oltp_read_write (= 1 for the default mix; same SQL counts as the z16 side).
- **k, e:** Oracle RAC node count (≤ 8, one spare node, N+1) and marginal scaling efficiency (0.90; 0.80–0.95). PostgreSQL + Patroni has a single writer: capacity grows only by a bigger node.
- **Basis:** two independent chains (IBM LSPR + CICS benchmark vs. SPEC + sysbench). Cross-check: 1 z16 processor ≈ 1.56 x86 cores for this mix, a plausible order of magnitude.

---

### 3.3 FEASIBILITY — a configuration survives only if all checks pass

**(a) Capacity and latency**

```
TPS ≤ TPS_cap · ρ_max
R(p) = D_fixed + E[X] / (1 − ρ) · ln(1 / (1 − p))
ρ_max = min( 1 − E[X] · ln(1/(1 − p)) / (R_target − D_fixed) ,  ρ_ceiling )
```
- **ρ:** processor utilization at the input TPS; **ρ_max:** highest utilization that still meets the latency target.
- **E[X]:** CPU service time of one transaction on one processor/core (= cores ÷ TPS_cap); sub-capacity z16 settings have slower processors, so a larger E[X].
- **p:** latency percentile (e.g. 0.99); **R(p):** response time at that percentile; **R_target:** the latency input.
- **D_fixed:** fixed delays. z16: storage I/O only (0.26 ms single site, 0.46 ms with synchronous mirroring). x86: network round trips (20 statements × 0.15 ms) + NVMe/SAN I/O + synchronous replication ≈ 3.7–4.4 ms.
- **ρ_ceiling:** operational ceiling: z16 0.90; x86 0.70 (0.50–0.90), because x86 has no workload manager or capacity-on-demand and database nodes are run with headroom.
- **Basis:** the percentile of an M/M/1 response time is exponential, giving the ln term. Modelling each core as an *independent* M/M/1 queue is worse than a shared M/M/c queue, so it is a **conservative upper bound**, and the same queue family is used on both sides.

**(b) Availability, event-based**

```
D = λ_site · [ (1 − p_long) · min(d_short, T_rec) + p_long · min(d_long, T_rec) ]
  + λ_plan · T_plan
  + N · ITIC · u^k
  (+ x86 only: patch switchovers + node failovers)
A = 1 − D / 8 760 h          feasible if A ≥ A*
```
- **D:** expected yearly downtime (hours); **A:** resulting availability.
- **λ_site:** data-centre-level outage events per year, 0.15 (0.05–0.25). Uptime Institute: 53 % of operators reported an outage in 3 years [10].
- **d_short, d_long, p_long:** duration of short events 2 h, of long events 48 h, share of long events 0.15 (0.08–0.30) [11].
- **T_rec:** recovery time of the topology: single site ∞; DR site with manual switch 2 h; GDPS Metro / two-site cluster 2 min; GDPS Continuous Availability / active-active 30 s [8][9]. The event lasts min(event, recovery).
- **λ_plan, T_plan:** planned outages per year that stop the service (0.5/yr) × their duration for that topology (4 h single site … 30 s active-active).
- **N:** servers whose failure stops the service; **ITIC:** yearly unplanned outage per server from the ITIC reliability survey: z16 0.32 s, x86 Linux server 24 min (0.5–59 min) [12].
- **u:** share of a server outage that automatic failover *cannot* mask, 0.10 (0.05–0.20); **k:** 0 single server, 1 cluster, 2 active-active.
- **Basis:** "nine nines" describes server hardware, not the service; vendors do not assign percentages to topologies. So downtime is built from event frequency × recovery time of the topology, **with the same equation and the same site-event data on both sides** (both platforms sit in the same data centre). u has only qualitative support: 92 % of catastrophic failures in distributed systems come from error-handling paths [13].

**(c) RPO / RTO**
- RPO = 0 requires synchronous mirroring (z16: Metro Mirror; x86: synchronous replica); RTO ≤ 60 min requires automated failover (GDPS / cluster manager); RTO ≤ 1 min requires active-active (GDPS CA / Oracle GoldenGate). RPO 0 together with RTO ≤ 1 min is infeasible on both sides (second-level recovery relies on asynchronous replication) [8][9].
- x86 equivalents: Oracle Data Guard SYNC or a synchronous remote Patroni replica for RPO 0; Fast-Start Failover / Patroni for automated failover; RAC + GoldenGate for active-active (PostgreSQL has no active-active option here).
- **Basis:** IBM business-continuity patterns [8] mapped one-to-one to x86 topologies X1–X4.

---

### 3.4 COST — same cost items, monthly, on both sides

**(a) Software**

```
z16:  C_SW = [ 3 960 + Σ_k ( min(m, ub_k) − lb_k )⁺ · price_k ] · L · (k_z/OS + k_CICS + k_Db2)
      m = peak monthly 4-hour rolling average MSU
x86:  C_SW = Σ nodes (hypervisor + OS / OpenShift + database subscription or licence)
```
- **m:** billed MSU: the highest 4-hour rolling average of the month (sub-capacity pricing), not installed capacity [15].
- **lb_k, ub_k, price_k:** IBM AWLC tier bands (Base 1–3, L0 4–45, L1 46–175, L2 176–315, L3 316–575, L4 576–875 … MSU) and the $/MSU of each band (Base $3 960, L0 $208, L1 $88, L2 $66, L3 $50). Each extra MSU is charged at the band it falls in → cumulative, decreasing marginal price [14]. L4+ prices are unpublished: −20 % per tier assumed [16].
- **(·)⁺:** max(·, 0), i.e. only bands that m reaches count.
- **k_z/OS, k_CICS, k_Db2:** product factors 2.51 / 1.25 / 1.06, calibrated so that the curve reproduces IBM's own sample invoice [14].
- **L:** price level factor 1.0 (0.5–1.75): discounts vs. inflation since the published list.
- **x86 items:** vSphere $150/core/yr; RHEL $2 904/node/yr; OpenShift $3 000 per 2 cores/yr; Oracle EE $47 500 list per processor (0.5 × cores), 45 % discount, 22 %/yr support [21]; PostgreSQL support mandatory at ≥ 99.99 % or RPO 0: $1 600–2 400/core/yr [22].
- **Basis:** the structural difference is modelled, not equalized: z16 bills consumed capacity (and a DR machine costs almost nothing in software, capacity-backup rule), x86 bills installed cores and the DR site is fully licensed. Check: the model gives ~£1.0 M/yr at 150 MSU, matching an independent industry figure.

**(b) Hardware, maintenance, energy**

```
z16:  HW = 500 000 + PCI · 200 + zIIP           x86: HW_node = (chassis + cores · CPU $/core + NIC) · (1 − discount) + RAM + NVMe
HW_month = HW / 60      maintenance = HW · 12.5 % / yr after warranty      energy = kW · 730 h · $0.12
```
- **500 000 / 200:** frame base cost ($250 K–1 M) and $ per PCI ($150–300); fitted to the public price range $0.5 M–10 M+ [20].
- **x86 node:** list prices of the Xeon 6548Y+ ($130/core) + platform, 35 % discount, memory max(128 GB, 8 GB/core).
- **60:** 5-year amortization (both sides); warranty 1 yr z16, 3 yr x86; power 30 kW per z16 frame, x86 (220 W + cores · TDP) × 1.25; DR frame at 50 % of hardware cost.

**(c) Staff — one curve for both platforms**

```
FTE   = max( FTE_min , FTE_1000 · (PCI_eq / 1000)^b ) · τ
PCI_eq = TPS · w / 7.94 / 0.90
C_staff = FTE · wage / 12           C_staff,x86 = r · C_staff
```
- **PCI_eq:** capacity the *workload* needs (not the installed machine), so idle capacity bought for latency does not add staff.
- **FTE_1000, b:** FTE per 1 000 PCI and scale exponent: 5.5, 0.70 (low 4.0/0.60, high 7.0/0.80); **b < 1** → sublinear, larger shops are more efficient. **FTE_min:** minimum team 4 (3–5).
- **τ:** topology factor 1.00 / 1.05 / 1.15 / 1.25 (single site → active-active).
- **wage:** fully loaded annual cost $162 K ($122–215 K) = BLS wage × benefit multiplier [19].
- **r:** staff ratio input (1.0 neutral).
- **Basis:** curve brackets the available anchors: IBM "5 FTE to start + 1 FTE per 625 MIPS" [17] and industry MIPS-per-FTE data 152 → 268 [18]. No independent cross-platform staff data exists, so staff is kept **neutral** and the ratio r is turned into the headline output (break-even).

**(d) Storage and backup** *(isteğe bağlı kutu)*

```
raw TB = D · (1 + g)^3 · 1.5 / 0.75 · copies        arrays = max(capacity need, IOPS / 0.70 peak)
```
- 3-year planning horizon, database overhead 1.5, RAID-6 usable 0.75; copies from topology (1 / 2 / 4); IOPS from the transaction mix. z16: IBM DS8900F; x86: local NVMe (PostgreSQL) or all-flash array (Oracle). Backup: 4 weekly full + daily incremental (3 %) + logs, cheapest target meeting the 8 h window.

**(e) Monthly total**

```
C = C_SW + HW/60 + maintenance + energy + storage + backup + DR/GDPS + C_staff + C_nonprod
C_nonprod = NF · (C_SW + HW/60 + maintenance + energy + primary storage)
```
- **DR/GDPS:** GDPS automation service $50 K / $100 K per month (z16, M3 / M4); x86 DR = a fully licensed second site.
- **NF:** non-production (dev/test/staging) factor. z16 0.20 (0–0.50): IBM TCO studies report "production + 20 %" [24]. x86 0.50 (0–1.0): one production-size staging node out of three plus small dev/test nodes; the high end covers IBM's "+200 % on distributed" claim [24].
- **Basis:** identical item list on both sides so the two cost breakdowns can be read line by line; shared values (electricity, wage, site events, backup prices) come from one common module, so they cannot be tuned per platform.

---

### 3.5 OUTPUTS

```
config* = argmin  C(config)    over all feasible configurations
cost per TPS = C(config*) / TPS        [$ per TPS per month]
r* :  C_z16(config*) = C_x86(config*, r*)        ≈ (C_z16 − C_x86,non-staff) / C_staff
```
- **config\*:** the cheapest feasible configuration. z16: topology M1–M4 × 317 capacity settings. x86: software stack (8 candidates) × topology X1–X4 × server size × RAC node count.
- **cost per TPS:** monthly cost divided by peak TPS, comparable across loads.
- **r\*:** break-even staff ratio: the x86 staff multiple at which both platforms cost the same. Found by bisection, re-optimizing the x86 stack at each step. If the real x86 staff need is below r\*, x86 is cheaper; above it, z16 is cheaper.
- **Range and sensitivity:** every parameter that sources cannot pin down has low / mid / high values (low = mainframe-favourable). Outputs are given as a low–mid–high band plus a tornado chart; the GUI sweeps one input at a time.
- **5-year NPV mode:** NPV = Σ_y [capex_y / (1 + i)^(y−1) + opex_y / (1 + i)^y] − residual value, i = 7 % [25], load growth 10 %/yr.

---

## 4. Outputs & Conclusion (tek bölüm, v3)

*Emirhan'ın isteği (2026-12-07): Outputs ve Conclusion tek bölüm; merkezde arayüzün "Workload profile" taraması ekran görüntüsü. Sayılar `--compare` ve `--compare --range` koşularından (10K TPS, %99,9, mid; Değ. #10 tabanı).*

### Yerleşim (sağ sütun, yukarıdan aşağı)
```
+--------------------------------------------------------------+
| OUTPUTS & CONCLUSION                                          |
|  1 satır giriş                                                |
|  +--------------------------------------------------------+  |
|  | Fig. X  GUI ekran görüntüsü (tam genişlik; ekranın      |  |
|  |         sol giriş paneli kırpılabilir, grafik+legend)   |  |
|  +--------------------------------------------------------+  |
|  Altyazı (2 satır)                                            |
|  [KPI 1]  $117.92 vs $57.65   [KPI 2] r* = 2.07     [KPI 3]   |
|           per TPS-month                (1.42–2.54)  z16-only  |
|                                                      SLA zone |
|  Conclusion: 4 madde                                          |
|  Limitations: 1 satır (küçük punto)                           |
+--------------------------------------------------------------+
```
*Not: Ekran görüntüsünde soldaki giriş paneli ve sekme listesi posterde okunmaz; yalnız grafik + legend kırpılırsa A0'da yazılar okunur kalır. Kırpmak istemezsen paneli "the tool" olarak kalsın, altyazıda "left: inputs, middle: sweep tabs" diye belirt.*

### Giriş cümlesi
For any input set the tool returns the cheapest feasible configuration on each platform, its monthly cost, the cost per TPS and the break-even staff ratio; the GUI sweeps one input at a time around a centre point.

### Fig. X altyazısı
**Fig. X.** Sensitivity GUI, workload-profile sweep at 10,000 TPS and 99.9 % availability (all other inputs at their baseline). Solid blue: cheapest feasible z16 configuration; dashed orange: cheapest feasible x86 configuration; marker colour changes when the selected hardware class changes. *redp_light* is IBM's benchmark transaction and has no x86 counterpart.

### KPI kutuları (büyük rakam + tek satır)
- **$117.92 vs $57.65** — cost per TPS-month at the reference point (10 K TPS, oltp_rw, 99.9 %): z16 3931-524 vs. three 2×8-core PostgreSQL nodes.
- **r\* = 2.07** — break-even staff ratio at the reference point; **1.42–2.54** across the tested cases.
- **Only z16 feasible** — at 99.999 % with RPO = 0 and at 99.9995 %, as long as failover masks less than ~90 % of server outages (u ≥ 0.1).

### Conclusion (4 madde)
- **No single crossover point.** With neutral staff, clustered x86 is about 2× cheaper wherever it can meet the targets, and the ratio stays near 2 across workload mixes (tpcb_like 2.17, oltp_rw 2.05, oltp_heavy 2.02). The mainframe wins on cost only if x86 needs more staff than the break-even ratio, 1.42–2.54 depending on load, latency and availability.
- **The gap is software licensing, not hardware.** Excluding staff, z16 costs 8–41× more, almost entirely from capacity-based IBM licence charges.
- **The highest availability tiers are mainframe territory.** At 99.999 % + RPO 0 and 99.9995 % only z16 is feasible, conditional on the unmaskable outage share u.
- **The answer is a range, not a price.** Even with every platform-specific uncertainty resolved in the mainframe's favour, x86 stays cheaper at 10 K TPS ($74.48 vs $61.91; break-even 1.22); the decision therefore depends on the staff ratio and the availability target, both of which the tool makes explicit.

### Limitations (tek satır, küçük punto)
x86 capacity rests on one public benchmark (own sysbench run planned); AWLC prices above tier L3 are unpublished; no independent cross-platform staff data; rack-mount z16 (A02), Parallel Sysplex and messaging are out of scope.

### Kısaltma sırası
1. Limitations satırı → yalnız ilk iki madde.
2. Conclusion 4. madde → ilk cümle.
3. KPI kutuları altındaki açıklama satırları.

---

## 5. Technologies Used (logolar)

- **Python 3** (models use the standard library only; 68 consistency tests)
- **Tkinter** (sensitivity GUI), **Matplotlib** (charts, 20-page PDF reports)
- **Git / GitHub** (versioned model, evaluation log)
- Data sources as "technologies": **IBM LSPR & MSU tables**, **SPEC CPU2017**, **sysbench**

---

## 6. References (★ = kısa liste için önerilen 10; numaralar model kutularındaki atıflarla eşleşir)

[1] ★ J. Burgess, G. Mitchell, J. Moxey, "IBM CICS Performance Series: CICS TS V5.3 Benchmark on IBM z13," IBM Redpaper REDP-5320, 2016.
[2] R. Catterall, "DB2 for z/OS: What's With DDF CPU Time?," Robert's Db2 blog, 2012.
[3] ★ R. Feng (Vonng), "How Powerful is PostgreSQL Really?," blog.vonng.com.
[4] ★ IBM, "IBM Z LSPR ITRRs," IBM Support, 2026.
[5] ★ IBM, "IBM Mainframe Exhibit: Full Capacity MSUs, IBM z16 (3931)," 2025.
[6] SPEC, "CPU2017 Integer Rate Result: Dell PowerEdge M640 (Intel Xeon Platinum 8270)," 2019.
[7] ★ SPEC, "CPU2017 Integer Rate Result: Dell PowerEdge R760 (Intel Xeon Gold 6548Y+)," 2024.
[8] ★ B. White et al., "Getting Started with Business Continuity on IBM Z," IBM Redbooks SG24-8446-01, 2nd ed., 2026.
[9] S. Cook, "GDPS Overview: Availability, Disaster Recovery, and Cyber Resiliency for z/OS, z/VM, and Linux on Z," VM Workshop, 2026.
[10] Uptime Institute, "Annual Outage Analysis 2025" (press release), Business Wire, 2025.
[11] Data Center Frontier, "Uptime: Longer Data Center Outages Are Becoming More Common," 2022.
[12] ★ ITIC, "ITIC 2023 Reliability Survey: IBM Z Results," 2023.
[13] D. Yuan et al., "Simple Testing Can Prevent Most Critical Failures: An Analysis of Production Failures in Distributed Data-Intensive Systems," USENIX OSDI, pp. 249–265, 2014.
[14] ★ K. E. Adams, "IBM z9xx Software Pricing Overview," zExpo 2005, Session Z24, IBM Software Group, 2005.
[15] IBM, "IBM Z Software Pricing Reference Guide," June 2020.
[16] Longpela Expertise, "Mainframe Software Pricing," LongEx Mainframe Quarterly.
[17] ★ IBM Competitive Project Office, "Mainframe Skills: The Myth and the Reality (v3)," 2014.
[18] CA Technologies, "Why the Mainframe Should Be Part of Your Digital Business Ecosystem," 2016.
[19] U.S. Bureau of Labor Statistics, "Occupational Outlook Handbook: Computer and Information Technology Occupations," 2026.
[20] Alibaba.com, "Mainframe Computer Price Guide: Hardware, Licensing & ROI 2026," 2026.
[21] Redress Compliance, "Oracle Database Price List 2026," 2026.
[22] EDB, "EDB Store" (PostgreSQL support subscriptions), 2026.
[23] AceMQ, "VVF vs VCF: Price per Core, What Is Included (2026)," 2026.
[24] ★ IBM Competitive Project Office, "TCO Lessons Learned From Customer Engagements (v4)," 2013.
[25] A. Damodaran, "Cost of Capital by Sector (US)," NYU Stern, 2026.

*Not: Hepsi `kaynaklar/KAYNAKCA.md`'de var. [23] metinde vSphere fiyatı için kullanılabilir (şu an x86 yazılım maddesinde atıf yok; istersen "vSphere $150/core/yr [23]" yap). Kısa listeye inersen model kutularındaki ★ olmayan atıfları sil ve numaraları yeniden sırala.*

---

## 7. Açık kararlar (Emirhan)
1. Başlık seçimi ve yazar/danışman bilgisi.
2. "Scope & fairness" ve "Inputs" Introduction altında mı, ayrı kutu mu?
3. Fig. 3 (başabaş bandı) üretilsin mi, yoksa Tablo 1 yeter mi?
4. Poster hangi araçla dizilecek (PowerPoint A0 şablonu / LaTeX tikzposter / Canva)? Buna göre sonraki adım: gerçek poster dosyası.

---

## 8. Şema altı kısa metinler (Canva, v1; numarasız)

```
INPUTS
• Load: peak TPS and the SQL mix of one transaction (point reads, range reads, writes).
• Service level: availability target, RPO, RTO, latency target and percentile.
• Data: data volume, yearly growth, backup target.
• Economic: price period, x86/z16 staff ratio, discount rate, low/mid/high corner.

CAPACITY BRIDGE
• The SQL mix gives each transaction a CPU weight w, so "1 TPS" means the same work on both platforms.
• z16: each of the 317 z16 A01 capacity settings is converted to PCI and MSU from IBM LSPR and MSU tables; a CICS/Db2 benchmark gives 7.94 TPS per PCI.
• x86: a sysbench benchmark divided by SPEC CPU2017 gives TPS per core; node scaling S(n) and Oracle RAC node efficiency are applied.
• Every candidate configuration on both sides gets a TPS capacity.

FEASIBILITY
• Latency: each core is modeled as an M/M/1 queue plus fixed storage I/O time; utilization is capped where the latency target would be missed, at most 90 %.
• Availability: yearly downtime = site events × the topology's recovery time + planned outages + server outages that failover cannot mask.
• RPO and RTO choose the minimum topology (single site, DR site, GDPS / active-active).
• Configurations that miss any target are dropped.

COST
• Software: z16 pays cumulative IBM AWLC tiers on the peak 4-hour rolling average MSU; x86 pays per-core subscriptions (hypervisor, OS, Oracle or supported PostgreSQL).
• Staff: one sublinear FTE curve driven by the workload, the same for both sides, multiplied by the x86 staff ratio.
• Monthly total = software + hardware (5-year amortization) + maintenance + energy + storage + backup + DR + staff + non-production.
• Same cost items and shared assumptions on both sides; a 5-year NPV mode is also available.

OUTPUTS
• The cheapest feasible configuration on each platform and its monthly cost.
• Cost per TPS per month ($/TPS-month) for a direct comparison.
• Break-even staff ratio: how many times more x86 staff makes both platforms cost the same.
• Low / mid / high range and sensitivity (tornado) instead of a single price.
```
