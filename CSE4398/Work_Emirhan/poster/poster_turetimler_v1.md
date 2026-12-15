# Poster: formula derivations, step by step (v1, 2026-12-15)

*Amaç: hocanın isteğiyle bölüm metinleri kısalır. Her model kutusunda yalnız (1) girdiler ve (2) kaynaktan adım adım türetim kalır. Poster metni İngilizce; köşeli parantezler §8'deki yeni kaynak listesine gider. Tüm sayılar `main` (1d4c0b1) kodundan yeniden hesaplandı. "assumption" = kaynak yok, aralıkla taranıyor.*

Notation: `⇒` = follows from the previous step. Values in parentheses = low–high range.

---

## 1. Capacity bridge (z16)

**Inputs:** peak TPS · SQL mix of one transaction (n_point, n_range, n_write) · candidate z16 capacity setting

**Derivation**

1. CPU per benchmark transaction (z13 CP):
   `c_TM = 14.994 CP-s / 174 624 tx = 85.9 µs`   — from [1] (Table 1: 1 499.4 % CICS CPU at 174 624 TPS)
2. CPU of a real transaction from its SQL mix:
   `CPU_tx = c_TM + (n_point + α·n_range)·c_read + n_write·c_write`
   - `α = 3.65` (3.4–3.9): range/point cost ratio from sysbench sub-tests [6]
   - `c_write = 70 µs`: Db2 INSERT inside CICS, measured 68 µs [5]
   - `c_read = 30 µs` (15–60): assumption
3. Workload weight (ratio ⇒ independent of processor generation):
   `w = CPU_tx / c_TM`  ⇒  oltp_rw (10 + 4 + 4): `CPU_tx = 1 104 µs, w = 12.85`
4. Throughput per capacity unit, two benchmark points [1] ÷ their PCI [2]:
   `174 000 / 21 579 = 8.06,   227 000 / 29 048 = 7.82   ⇒   k_PCI = 7.94 TPS/PCI`
5. PCI and MSU of each of the 317 z16 A01 settings: 120 read directly [3], 197 from the MSU table [4] via the MSU/PCI ratio (error ≤ 1.07 %).
6. Capacity of a setting (zIIP share f is not billed and does not load the CPs):
   `TPS_cap = PCI · k_PCI / w / (1 − f)`,   f = 0.10 (0–0.25, assumption)
   - Example 3931-524: `16 380 · 7.94 / 12.85 / 0.90 = 11 240 TPS`

## 2. Capacity bridge (x86)

**Inputs:** same SQL mix · server model (cores n, SPECint per core) · stack (hypervisor, DB) · RAC node count k

**Derivation**

1. Benchmark TPS, PostgreSQL sysbench oltp_read_write on 48 cores [6]:
   `519 069 queries/s ÷ 20 queries/tx = 25 953 TPS`
2. SPEC per core of the same CPU family [7]: `309 / 52 = 5.94`
3. TPS per SPECint point per core:
   `k_SPEC = 25 953 / 48 / 5.94 = 91.0`   (60–120)
4. Reference server [8]: `628 / 64 = 9.81 SPECint per core`
5. Core and node capacity:
   `TPS_core = k_SPEC · SPEC_core · (n/48)^(b−1) · (1 − v) / w_x86`,   b = 0.90, v = 0.07 (vSphere) / 0.12 (OpenShift)
   `TPS_node = n · TPS_core`
6. Oracle RAC, k nodes with marginal efficiency e:
   `TPS_RAC(k) = TPS_node · [1 + (k − 1)·e]`,   e = 0.90; lower end 0.80 from [9]
   PostgreSQL/Patroni: one writer ⇒ k = 1.

## 3. Latency feasibility (same on both sides)

**Inputs:** latency target R* and percentile p · fixed I/O and network delay D_fix · E[X] = cores / TPS_cap

**Derivation**

1. Each core is an M/M/1 queue: service rate `μ = 1/E[X]`, arrival rate `λ = ρ·μ`.
2. M/M/1 response time is exponential with rate `μ − λ` [10]:
   `P(T > t) = e^{−(μ−λ)t}`
3. p-th percentile: set `P(T > t_p) = 1 − p`
   `t_p = ln(1/(1−p)) / (μ − λ) = E[X] / (1 − ρ) · ln(1/(1−p))`
4. Add fixed delays:
   `R(p) = D_fix + E[X] / (1 − ρ) · ln(1/(1−p))`
5. Require `R(p) ≤ R*` and solve for ρ:
   `ρ_max = min( 1 − E[X]·ln(1/(1−p)) / (R* − D_fix) ,  ρ_ceil )`,   ρ_ceil = 0.90 (z16), 0.70 (x86)
   - p = 0.99 ⇒ `ln 100 = 4.61`
6. Feasible if `TPS ≤ ρ_max · TPS_cap`.

## 4. Availability feasibility (same equation on both sides)

**Inputs:** availability target A* · topology (recovery time T_rec, planned outage T_plan, servers N, masking layers k)

**Derivation**

1. Site events: rate λ_site per year.
   Uptime data [11]: 53 % of sites had an outage in 3 years ⇒ `≈ 0.25 /yr` (upper end); 9 % serious ⇒ lower end; `λ_site = 0.15` (0.05–0.25).
2. Event length is a two-point mixture: short `d_s = 2 h`, long `d_l = 48 h`, `P(long) = p_l = 0.15` (0.08–0.30); 8 % → 30 % of outages > 24 h [12].
3. Service is lost for `min(event, T_rec)`, so the expected loss per event is
   `E[loss] = (1 − p_l)·min(d_s, T_rec) + p_l·min(d_l, T_rec)`
4. Recovery time of each topology:
   single site `T_rec = ∞`; manual DR `2 h` (DR objectives 2–72 h [13]); GDPS Metro / two-site cluster `2 min` [14]; GDPS CA / active-active `30 s` (RTO 20–30 s [14]).
5. Server (platform) outages: ITIC hours per server per year, z16 `0.32 s` [15], x86 Linux `24 min` (0.5–59) [16]. Failover masks all but a share u:
   `D_plat = N · ITIC · u^k`,   k = 0 single server, 1 cluster, 2 active-active; u = 0.10 (0.05–0.20, assumption; direction from [17])
6. Yearly downtime and availability:
   `D = λ_site·E[loss] + λ_plan·T_plan + N·ITIC·u^k`
   `A = 1 − D / 8 760 h`,   feasible if `A ≥ A*`
   - Example, site term only: single site `0.15·(0.85·2 + 0.15·48) = 1.34 h`; GDPS Metro `0.15·(2/60) = 0.005 h`.

## 5. Software cost

**Inputs:** billed MSU m · price level L · (x86) cores, nodes, stack

**Derivation (z16)**

1. Billed capacity is the monthly peak of the 4-hour rolling average, not installed MSU [18]:
   `m = max_t R4HA(t)`,  in static mode `m = MSU_setting · TPS / TPS_cap`
2. AWLC is cumulative: each MSU is charged at the band it falls in. Bands from [19], band prices from [20]:
   `C_ref(m) = 3 960 + Σ_j (min(m, ub_j) − lb_j)⁺ · p_j`
   - bands 4–45 / 46–175 / 176–315 / 316–575 MSU, `p = 208 / 88 / 66 / 50 $/MSU`
   - above L3 unpublished: `p_{j+1} = 0.8·p_j`, from "Level 7 is 20 % below Level 6" [21]
3. Product factors calibrated on IBM's sample invoice [20]:
   `k_prod = Bill_prod(m₀) / C_ref(m₀)`  ⇒  z/OS `75 459 / 30 076 = 2.51`, CICS `1.25`, Db2 `1.06`
4. Monthly software:
   `C_SW = L · C_ref(m) · (k_z/OS + k_CICS + k_Db2)`,   L = 1.0 (0.5–1.75)

**x86 (list prices, no derivation):**
`C_SW = Σ_nodes (hypervisor + OS + DB)`; Oracle EE `$47 500 × 0.5 core factor × (1 − 0.45) + 22 % support` [22][23][24]; vSphere `$150/core/yr` [25].

## 6. Staff cost (one curve for both platforms)

**Inputs:** TPS · w · topology · staff ratio r · wage level

**Derivation**

1. Capacity the workload needs (not the installed machine):
   `PCI_eq = TPS · w / k_PCI / 0.90`   ⇒ 10 K TPS oltp_rw: `PCI_eq = 17 986`
2. Anchors: IBM Eagle `FTE = 5 + PCI/625` [26]; Gartner installed MIPS/FTE `152 → 268` [27].
   Both say MIPS per FTE grows with size ⇒ power law with exponent below 1:
   `FTE = a · (PCI/1000)^b,  b < 1   ⇒   PCI/FTE ∝ PCI^(1−b)` (rises with size)
3. Choose (a, b) so the low/mid/high curves bracket both anchors:
   `a = 5.5 (4.0–7.0), b = 0.70 (0.60–0.80)`
4. Floor and topology factor:
   `FTE = max(FTE_min, a·(PCI_eq/1000)^b) · τ`,   FTE_min = 4 (3–5), τ = 1.00–1.25
5. Loaded wage = gross wage × (1 + benefits), benefits 28 % [28] ⇒ `$162 K` (122–215 K)
6. `C_staff,z16 = FTE · wage / 12`,   `C_staff,x86 = r · C_staff,z16`

## 7. Total cost and outputs

**Inputs:** all cost items above · non-production factor NF · discount rate i

**Derivation**

1. Monthly total, identical item list on both sides:
   `C = C_SW + HW/60 + maint + energy + storage + backup + DR + C_staff + C_nonprod`
2. Non-production: `C_nonprod = NF · (C_SW + HW/60 + maint + energy + storage)`
   "Mainframe prod + 20 %, distributed often prod + 200 %" [29] ⇒ `NF_z16 = 0.20`, `NF_x86 = 0.50` (0–1.0)
3. Optimisation: `config* = argmin C(config)` over feasible configurations; `cost/TPS = C(config*) / TPS`
4. Break-even staff ratio: solve `C_z16 = C_x86(r*)`; staff enters x86 linearly ⇒
   `r* ≈ (C_z16 − C_x86,non-staff) / C_staff`  (exact value by bisection)
5. NPV mode: `NPV = Σ_y [capex_y/(1+i)^(y−1) + opex_y/(1+i)^y] − residual`,   i = 7 % [30]

*No derivation, inputs only (assumptions, swept): z16 hardware `$500 K + $200/PCI`, maintenance 12.5 %/yr, energy $0.12/kWh, GDPS $50–100 K/month.*

---

## 8. References (yeni liste; türetim adımlarındaki sırayla)

[1] J. Burgess, G. Mitchell, J. Moxey, "IBM CICS Performance Series: CICS TS V5.3 Benchmark on IBM z13," IBM Redpaper REDP-5320, 2016.
[2] IBM, "IBM Z LSPR ITR: z/OS V2R2 (z13)," IBM Support, 2026.
[3] IBM, "IBM Z LSPR ITRRs (z16)," IBM Support, 2026.
[4] IBM, "IBM Mainframe Exhibit: Full Capacity MSUs, IBM z16 (3931)," 2025.
[5] R. Catterall, "DB2 for z/OS: What's With DDF CPU Time?," blog (reader measurement), 2012.
[6] R. Feng (Vonng), "How Powerful is PostgreSQL Really?," blog.vonng.com.
[7] SPEC, "CPU2017 Integer Rate Result: Dell PowerEdge M640 (Xeon Platinum 8270)," 2019.
[8] SPEC, "CPU2017 Integer Rate Result: Dell PowerEdge R760 (Xeon Gold 6548Y+)," 2024.
[9] Oracle, "The New Generation Oracle RAC," white paper, 2024.
[10] L. Kleinrock, *Queueing Systems, Vol. 1: Theory*. New York: Wiley, 1975.
[11] Data Center Knowledge, "Data Center Outages Decline for Fourth Straight Year, But Issues Persist" (Uptime Institute 2025 data), 2025.
[12] Data Center Frontier, "Uptime: Longer Data Center Outages Are Becoming More Common," 2022.
[13] B. White et al., "Getting Started with Business Continuity on IBM Z," IBM Redbooks SG24-8446-01, 2026.
[14] S. Cook, "GDPS Overview: Availability, Disaster Recovery, and Cyber Resiliency," VM Workshop, 2026.
[15] ITIC, "ITIC 2023 Reliability Survey: IBM Z Results," 2023.
[16] IT Jungle, "IBM Nears the End of the Road for Server Reliability Improvements" (ITIC 2024 data), 2024.
[17] D. Yuan et al., "Simple Testing Can Prevent Most Critical Failures," USENIX OSDI, pp. 249–265, 2014.
[18] IBM, "IBM Z Software Pricing Reference Guide," 2020.
[19] IBM, "Advanced Workload License Charges (AWLC), Technology Update Pricing (TU11)," 2025.
[20] K. E. Adams, "IBM z9xx Software Pricing Overview," zExpo 2005, Session Z24, IBM, 2005.
[21] Longpela Expertise, "Mainframe Software Pricing," LongEx Mainframe Quarterly.
[22] Redress Compliance, "Oracle Database Price List 2026," 2026.
[23] Oracle, "Oracle Processor Core Factor Table," 2026.
[24] Oracle Licensing Experts, "Oracle Database Net Price Benchmarks 2026," 2026.
[25] AceMQ, "VVF vs VCF: Price per Core (2026)," 2026.
[26] IBM Competitive Project Office, "Mainframe Skills: The Myth and the Reality (v3)," 2014.
[27] CA Technologies, "Why the Mainframe Should Be Part of Your Digital Business Ecosystem" (Gartner IT Key Metrics 2016), 2016.
[28] IDC, "The Business Value of the Connected Mainframe for Digital Transformation," 2016.
[29] IBM Competitive Project Office, "TCO Lessons Learned From Customer Engagements (v4)," 2013.
[30] A. Damodaran, "Cost of Capital by Sector (US)," NYU Stern, Jan. 2026.

*Notlar:*
- *[10] yeni kaynak; ders kitabı, kopyası `dosyalar/`da yok (telifli). Alternatif: M. Harchol-Balter, Performance Modeling and Design of Computer Systems, Cambridge, 2013.*
- *[20]'nin kopyası tutulamadı (vm.ibm.com erişilemiyor); kademe fiyatları ve örnek fatura buradan. Tezde sınırlılık olarak yazılı.*
- *Eski listeden çıkanlar: Uptime basın bülteni (yerine [11]), Alibaba fiyat rehberi (donanım fiyatı artık "assumption"), EDB Store (kopyası yok), BLS (kopyası yok; ücret satırında yalnız [28]).*
- *Yer daralırsa x86 fiyat kaynakları [22]–[25] tek satıra indirilebilir ya da çıkarılabilir; türetim zinciri onlara dayanmıyor.*
