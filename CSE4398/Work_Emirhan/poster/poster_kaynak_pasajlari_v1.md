# Poster kanıt dosyası: her formül ve değer için kaynak pasajı (v1, 2026-12-06)

*Bu dosya posterin yanında durur; poster metni kısa kalır. Her satır posterdeki bir değeri, onun hangi kaynağın hangi pasajından geldiğini ve birebir alıntıyı verir. Alıntılar `kaynaklar/dosyalar/` altındaki saklı kopyalardan çıkarıldı (`/mnt/project-files/kaynaklar/dosyalar/`). Konum "PDF s. N" = PDF dosyasının N'inci sayfası (basılı sayfa numarası farklı olabilir); HTML kaynaklarda bölüm/tablo adı verildi.*

**Durum etiketleri**
- **DOĞRUDAN** — değer kaynakta aynen yazıyor.
- **TÜRETİLMİŞ** — kaynaktaki sayılardan bizim hesabımız; hesap gösterildi.
- **İKİNCİL** — değer, birincil kaynağı aktaran başka bir yayından.
- **VARSAYIM** — kaynak yok ya da yalnızca nitel/yön desteği var; aralıkla taşınıyor.
- **SAKLANMADI** — kaynak katalogda var ama kopyası tutulamadı (indirme hatası); pasaj gösterilemiyor.

Köşeli parantez numaraları posterin kaynak listesine (iskelet v2 §6) karşılık gelir.

---

## 1. Capacity bridge

### 85,9 µs (işlem yöneticisinin işlem başına CPU'su) — TÜRETİLMİŞ
- Kaynak: [1] Burgess vd. 2016, REDP-5320, PDF s. 15, Table 1 "CICS V5.3 results with 18 CPs".
- Pasaj: *"ETR 174624.30 … Total CICS CPU% 1499.40"* ve aynı sayfada *"Total CICS CPU%: The percent of 1 CP that is being used by the combination of all the CICS address spaces."*
- Hesap: 14,994 CP × 1 s / 174 624 işlem = 85,9 µs/işlem (z13 CP).

### 7,94 TPS / PCI — TÜRETİLMİŞ (iki DOĞRUDAN kaynaktan)
- [1] REDP-5320, PDF s. 3: *"The first workload executes on a single IBM z13™ logical partition (LPAR) with 18 central processors (CPs) up to a rate of 174,000 CICS transactions per second. The second workload executes on a single z13 LPAR with 26 CPs up to a rate of 227,000 CICS transactions per second (TPS)."*
- PCI değerleri: IBM LSPR z/OS 2.2 tablosu (`IBM-LSPR-zOS22.html`), satırlar: *"2964-718 | 18 | 21579 | 2584 …"* ve *"2964-726 | 26 | 29048 | 3414 …"*.
- Hesap: 174 000 / 21 579 = 8,063; 227 000 / 29 048 = 7,815; ortalama 7,939.
- Not: posterde [4] yalnız z16 ITRR sayfası; z13 PCI'leri ayrı sayfadan (IBM LSPR z/OS 2.2). Kaynak listesine eklenebilir ya da [4] "IBM LSPR tables" diye genelleştirilebilir.

### PCI ve MSU tanımları; 317 kapasite ayarı — DOĞRUDAN
- [4] IBM LSPR ITRRs (`IBM-LSPR-ITRR.html`), tablo dipnotu: *"** PCI stands for Processor Capacity Index. The PCI values were calculated by multiplying the LSPR Average column by a common scaling factor associated with a particular LSPR table."* ve *"*** MSUs are used for software pricing only; they are not a capacity metric."*
- Örnek satırlar: *"3931-701 | 1 | 2253 | 278 …"*, *"3931-524 | 24 | 16380 | 1971 …"*, *"3931-7K0 | 200 | 215089 | 25216 …"*.
- [5] IBM MSU Exhibit, PDF s. 14: *"IBM 3931-7K0 (A) PSLC = YES 25,216"*.
- IBM SG24-8950 (IBM z16 Technical Introduction), PDF s. 20: *"Up to 200 characterizable PUs. … Up to 39 subcapacity settings for CPs. … Up to 317 total capacity levels."* (Posterin kaynak listesinde yok; eklenebilir.)
- Not: Saklı ITRR sayfası artık 7xx satırlarının tamamını içeriyor. Modeldeki 197 türetilmiş PCI bu satırlarla %0,13 içinde tutarlı (7K0: türetilen 215 099, tablo 215 089).

### 70 µs (Db2 INSERT CPU'su) — İKİNCİL, zayıf
- Kaynak: [2] Catterall 2012 blog yazısı, okur yorumu ("Unknown", 14 Ekim 2015).
- Pasaj: *"For example , INSERT stmt CPU in CICS PGM - 68 microseconds, while the same INSERT in SP is 139 microseconds."*
- Dürüst not: değer blog sahibinin değil, bir okurun kendi ölçümü. Tek saha gözlemi; tezde böyle yazılmalı.

### 30 µs (nokta SELECT CPU'su) — VARSAYIM
- Kaynak yok. 15–60 µs taranıyor; tornado'da birinci sıra. Sınırlılıklarda açıkça yazılmalı.

### 3,65 (aralık okuma / nokta okuma) — TÜRETİLMİŞ
- Kaynak: [3] Vonng, "Sysbench 10-item test results (QPS, higher is better)" tablosu, PGSQL.C5D96C sütunu: *"oltp_point_select | 1372654"*, *"oltp_read_only | 852440"*, *"oltp_read_write | 519069"*, *"oltp_write_only | 495942"*.
- Hesap (Değ. #8 §2.3): read_only = 10 nokta + 4 aralık (+ BEGIN/COMMIT), işlem başına 16 sorgu. Nokta sorgusu 0,73 makine-µs, read_only işlemi 18,77 makine-µs → aralık sorgusu nokta sorgusunun 3,4 (BEGIN/COMMIT bir nokta sayılırsa) – 3,9 (hiç sayılmazsa) katı; orta 3,65.

### 91 TPS / SPECint / çekirdek — TÜRETİLMİŞ
- [3] Vonng, aynı tablo: *"oltp_read_write | 519069"*, *"Machine | c5d.metal"*, *"Spec | 96C 192G"*, *"Table | 16 x 10M"*.
- [6] SPEC 2019, Dell M640 (Xeon Platinum 8270): *"SPECrate2017_int_base: 309"*, *"Enabled: 52 cores, 2 chips, 2 threads/core"* → 5,94 / çekirdek.
- Hesap: 519 069 QPS / 20 ifade = 25 953 TPS; / 48 fiziksel çekirdek / 5,94 = 91,0.
- Dürüst not: (a) Kaynak makineyi "96C" (96 vCPU) diye verir; 48 fiziksel çekirdek c5d.metal'in donanım tanımından (2 × 24 çekirdek), Vonng sayfasında yazmıyor. (b) SPEC değeri aynı nesildeki 8270'ten, c5d.metal'deki 8275CL'nin SPEC sonucu yayımlanmamış. (c) Kaynak PG ayarlarını (fsync, synchronous_commit) yazmıyor. Bu yüzden aralık 60–120 ve K6 ölçümü planlı.

### 9,81 SPECint / çekirdek (R760) — DOĞRUDAN + basit bölme
- [7] SPEC 2024, Dell R760 (Xeon Gold 6548Y+): *"SPECrate2017_int_base: 628"*, *"Enabled: 64 cores, 2 chips, 2 threads/core"* → 628 / 64 = 9,81.

### S(n) üssü b = 0,90; sanallaştırma payı v = 0,07 / 0,12; RAC e = 0,90 — VARSAYIM (e için yön desteği var)
- e'nin alt ucu (0,80) için Oracle RAC belgesi, `Oracle2024-RAC.pdf` PDF s. 9: *"If an application shows a scalability rate of less than 80%, this application is likely subject to a performance-inhibiting contention."*
- b ve v için doğrudan pasaj yok (v: VMware ve Red Hat'in kendi yayınları arasından seçildi).

### f = 0,10 (zIIP payı) — VARSAYIM
- Kaynak yok; bilerek düşük tutuldu (yüksek f mainframe lehine olurdu).

### "12 milyar işlem/gün" makullük kontrolü — DOĞRUDAN (haber)
- `AmwalAlGhad2017-z14.html`: *"IBM has launched a new mainframe system capable of running more than 12 billion encrypted transactions a day"*. (w ≈ 9 hesabı bizim kaba tahminimiz; z14 PCI'si tahmin.)

---

## 2. Feasibility

### Latency formülü (M/M/1 yüzdelik dilimi) — standart kuyruk kuramı
- M/M/1'de yanıt süresi üstel dağılır (oran μ − λ); p'inci yüzdelik = E[X]/(1 − ρ) · ln(1/(1 − p)). Projede saklı bir ders kitabı kopyası yok. Posterde kaynak gerekiyorsa standart bir kuyruk kuramı kitabı (ör. Kleinrock 1975) eklenmeli. Bu, kaynaklar klasörüne eklenecek yeni bir kaynak olur.
- ρ_ceiling z16 0,90, x86 0,70: VARSAYIM (x86 değeri Emirhan'ın U kararı; 0,90 ucu z16 ile eşit).
- Ağ RTT 0,15 ms, NVMe 141 µs gibi gecikmeler: çoğu VARSAYIM; NVMe okuma üretici sponsorlu bir testten (StorageReview 2022).

### λ_site 0,15 / yıl (aralık 0,05–0,25) — İKİNCİL + TÜRETİLMİŞ
- Birincil kaynak (Uptime Institute 2025 basın bülteni) SAKLANMADI (bağlantı hatası). Aynı rakamları aktaran haber saklı: `DCK2025-Outages.html` (Data Center Knowledge 2025): *"53% of operators reported an outage in the past three years, down from 78% in 2020."* ve *"Only 9% of reported incidents in 2024 were classified as serious or severe, the lowest level recorded by Uptime to date."*
- Türetme: 3 yılda %53 → yılda ~0,25 olay (üst uç); ciddi olay payı %9 → alt uç. Orta 0,15 bizim seçimimiz.
- Öneri: posterdeki [10] yerine DCK2025 haberini (ya da ikisini birlikte) göster.

### p_long 0,15 (0,08–0,30) — İKİNCİL
- [11] Data Center Frontier 2022: *"nearly 30% of these outages in 2021 lasted more than 24 hours, which Uptime characterized as "a disturbing increase" from just 8% in 2017."*
- d_short 2 sa ve d_long 48 sa: VARSAYIM (48 sa'nin üst ucu 72 sa, SG24-8446'nın DR aralığından).

### T_rec, topoloji kurtarma süreleri — DOĞRUDAN
- [8] SG24-8446, PDF s. 27: *"For DR, failover to a second data center is required. Typical objectives range from 2–72 hours. To achieve objectives under 2 hours, tools like IBM Geographically Dispersed Parallel Sysplex (IBM GDPS) and other automation tools that are combined with well-tested processes are critical."*
- [9] Cook 2026 (GDPS Overview), PDF s. 5: *"Supports RTO of about 2 minutes (Multi-Site Workload) / less than one hour (Single-Site Workload) and RPO of zero"*.
- [9] Cook 2026, PDF s. 28 (GDPS Continuous Availability): *"RPO = 0-5 secs, RTO = 20-30 seconds"*.
- IBM SG24-6374 (saklı; posterde yok), PDF s. 23, Table 1-1: *"Active storage replication to remote "in-house" site | Zero to minutes … | One or more hours (dependent on automation)"* → M2 elle geçiş 2 sa.
- Not: x86 tarafındaki eş değerler (X3 1/2/5 dk, X4 < 30 sn) Oracle MAA ve Patroni kaynaklarından; bu dosyaya henüz eklenmedi.

### λ_plan 0,5 / yıl ve T_plan değerleri — VARSAYIM
- Tek dayanak M4 ucu: Aubert 2021 (GDPS CA vakası), planlı kesinti "4 saatten 30 saniyenin altına". Diğer değerler kaynaksız; Değ. #10'da "en etkili availability varsayımı" olarak işaretli.

### ITIC sunucu kesintisi — z16 DOĞRUDAN, x86 İKİNCİL
- [12] ITIC 2023 IBM Z sayfası: *"The latest z16 server, introduced in April 2022, delivers nine nines—99.9999999%—of uptime and reliability. This is just over 30 milliseconds – 31.56 milliseconds to be precise – of per server annual downtime"* ve *"An IBM spokesperson says that currently the IBM Z mainframe achieves an average of "eight nines" or 99.999999% reliability"* ve *"seven and eight nines, 99.99999% and 99.999999% represent 3.15 seconds and 315 milliseconds"* → z16 0,03 / 0,32 / 3,15 sn.
- x86 değerleri saklı ITIC sayfasında YOK. Aynı ankete atıf yapan IT Jungle 2024 haberinde var (`ITJungle2024-Reliability.html`): *"In the four 9s club were Dell PowerEdge running Linux (24 minutes of annual downtime); Oracle X86 running Linux (32 minutes); Oracle OpenSolaris (37 minutes); and HPE ProLiant running Linux (39 minutes). The worst performing server in DiDio's analysis was a generic "white box server" running Linux, with 59 minutes of downtime per year"* ve *"The Lenovo ThinkSystem running Linux … came in third place with 31.5 seconds of annual downtime"*.
- Öneri: posterde [12]'nin yanına IT Jungle 2024'ü ekle; ITIC bir web anketi, bağımsız doğrulaması yok (tehdit olarak yazılı).

### u = 0,10 (maskelenemeyen pay) — VARSAYIM, nitel destek
- [13] Yuan vd. 2014, PDF s. 9: *"Finding 10 Almost all catastrophic failures (92%) are the result of incorrect handling of non-fatal errors"*. Bu yalnızca yönü destekler; u'nun sayısal değeri kaynaksız.

### RPO/RTO → topoloji eşlemesi — DOĞRUDAN (mainframe), eşleme bizim
- [9] Cook 2026, PDF s. 9 (GDPS portföy tablosu): *"RPO 0 & RTO <60 min | RPO 3-5 sec & RTO <60 min | RPO 3-5 sec & RTO <60 min | RPO 3-5 sec & RTO <60 sec"*. "RPO 0 + RTO ≤ 1 dk kurulamaz" kuralı bu tablodan: saniye düzeyindeki RTO yalnızca asenkron (RPO 3–5 sn) seçenekte var.

---

## 3. Cost

### AWLC kademe bantları — DOĞRUDAN
- IBM AWLC TU11 belgesi (`IBM-AWLC-TU11.pdf`), PDF s. 1: *"Advanced Workload License Charges Structure (cumulative monthly pricing) Base WLC 3 MSUs · Level 0 4 - 45 MSUs · Level 1 46 - 175 MSUs · Level 2 176 - 315 MSUs · Level 3 316 - 575 MSUs · Level 4 576 - 875 MSUs · Level 5 876 - 1315 MSUs · Level 6 1316 - 1975 MSUs · Level 7 1976+ MSUs"*.
- Not: posterde bantlar [14]'e atanmış; doğru kaynak bu IBM belgesi. Kaynak listesine eklenmeli.

### Faturalanan MSU = aylık en yüksek 4 saatlik ortalama — DOĞRUDAN
- [15] IBM Z Software Pricing Reference Guide 2020, PDF s. 5: *"LPAR capacity is determined each month by measuring the highest rolling 4-hour average utilization of the LPAR each month in MSUs."* ve *"Pay for software based on the highest 4-hour rolling average utilization (a benefit when compared with the measured peak utilization)"*.

### Kademe fiyatları ($3 960, $208, $88, $66, $50) ve ürün katsayıları — SAKLANMADI
- [14] Adams 2005 (zExpo sunumu, IBM'in Db2 liste fiyatları ve örnek faturası). Kopya indirilemedi (vm.ibm.com HTTP 502; bugün yeniden denendi, bağlantı yok). Pasaj gösterilemiyor.
- Bu, modelin en kritik fiyat girdisi. Öneriler: (a) Emirhan belgeye başka bir yerden erişebilirse `dosyalar/`a ekleyelim; (b) posterde bu satır "IBM published Db2 list prices (2004)" diye kaynağıyla birlikte, sınırlılık olarak durabilir. Bağımsız büyüklük kontrolü saklı (aşağıda).

### L4 ve üstü −%20/kademe — İKİNCİL + VARSAYIM
- [16] Longpela: *"IBM had eight bands for its Variable Workload Licensing: Level 0 was 4-45 MSU, Level 7 greater than 1976 MSU. Level 7 pricing was advertised as 20% less than Level 6 per MSU."* Kaynak yalnız L6→L7 için söylüyor; her kademeye uygulamak bizim varsayımımız.

### "150 MSU'da ~£1,0M/yıl" bağımsız kontrol — DOĞRUDAN
- Moss 2010 (value-4it sunumu), PDF s. 8: *"150 MSU - ~1000 MIPS … DB2 for z/OS ~£22,500 · CICS TS for z/OS ~£23,500 · z/OS V1 Base ~£40,000 · IBM WLC Total Monthly Cost ~£86,000"* → yılda ~£1,03M. (Posterin kaynak listesinde yok.)

### x86 yazılım fiyatları
- vSphere $150/çekirdek/yıl — DOĞRUDAN aralık, değer bizim: [23] AceMQ: *"VMware vSphere Foundation (VVF) has a reported list price of $135 per core per year … both billed per physical core with a 16-core minimum per CPU and a 72-core minimum order."* ve *"Two VVF quotes for the same 96 cores, issued the same day, came in at $117 and $196 per core."*
- Oracle EE $47 500 / işlemci — DOĞRUDAN: [21] Redress 2026: *"Enterprise Edition lists at $47,500 per Processor"*; aynı sayfada *"Support at 22 percent of net licence fees follows the net price"*.
- Oracle %45 indirim — TÜRETİLMİŞ: OLE 2026: *"Tier 2 ($500K–$5M) $19,000–$28,500 / Processor · Tier 2 discount band 40 – 60% off list"*. %45 bu bandın içinde seçildi.
- Oracle çekirdek katsayısı 0,5 — DOĞRUDAN: Oracle Processor Core Factor Table 2026: *"Intel® Xeon® Processors: … Gold 65xx/S/N/Q/Y/+ …  0.5"*.
- PostgreSQL desteği $1 600 / $2 400 / çekirdek / yıl — SAKLANMADI: [22] EDB Store (HTTP 503; bugün yeniden denendi, yine 503). Destek kademelerinin tanımı saklı `EDB-Plans.html`'de, fiyatlar değil.
- RHEL $2 904 / düğüm, OpenShift $3 000 / 2 çekirdek: kaynakları saklı (CloudIngenuity 2025, VendorBenchmark 2026); bu dosyaya henüz alınmadı.

### Mainframe donanım fiyatı ($500K taban + $200/PCI) ve bakım %12,5 — VARSAYIM (kaynak kopyası artık desteklemiyor)
- [20] Alibaba fiyat rehberi dinamik bir sayfa. Saklı kopya (Ağustos 2026 sürümü) "$500K – $10M+" ve "%10–15 bakım" ifadelerini artık içermiyor; pasaj gösterilemiyor. Değerler modelde zaten [PRICE → ASSUME] etiketli. Posterde "assumption, swept $250K–1M and $150–300/PCI" diye yazılmalı, [20] atfı çıkarılmalı.

### Personel eğrisi
- IBM Eagle formülü — DOĞRUDAN, üretici kaynağı: [17] IBM CPO 2014, PDF s. 5: *"Study of 17 customers shows labor costs tail off in a predictable, scalable, and economic manner … Formula = 5 FTE to start + 1 FTE for every 625 MIPS"* (Source: IBM Eagle Team).
- MIPS/FTE 152 → 268 — İKİNCİL (Gartner'ı aktarır): [18] CA 2016, PDF s. 4: *"installed MIPS per FTE increased from 152 to 268."* (dipnot 10: Gartner IT Key Metrics Data 2016).
- FTE_1000 = 5,5, b = 0,70, taban 4 — TÜRETİLMİŞ/kalibre: bu iki çapayı sarmalayacak biçimde seçildi (v3 §7.7.3 tablosu).
- Yüklü ücret $162K — kısmen SAKLANMADI: yan hak çarpanının alt ucu DOĞRUDAN, IDC 2016 PDF s. 18: *"Time values are multiplied by burdened salary (salary + 28% for benefits and overhead)"*. Brüt maaşlar (BLS OOH) ve ×1,43 üst ucu (BLS ECEC) SAKLANMADI (bls.gov HTTP 403).

### Üretim dışı ortam katsayısı — DOĞRUDAN (üretici), x86 değeri TÜRETİLMİŞ
- [24] IBM CPO 2013 "TCO Lessons", PDF s. 30: *"Development and Test Capacity — Mainframe – Prod +20% — Distributed – a range, often Prod +200%"*.
- z16 NF = 0,20 bu pasajdan. x86 NF = 0,50 düğüm sayımından bizim türetmemiz; +%200 yalnız üst uç (high = 1,0, stres 2,0).

### GDPS $50K / $100K aylık — VARSAYIM
- GDPS fiyatı yayımlanmıyor; değerler kaynaksız.

### İskonto oranı %7 — DOĞRUDAN, yuvarlama bizim
- [25] Damodaran, Ocak 2026, "Cost of Capital" sütunu: *"Total Market | 5994 | 0.91 | 8.02% | … | 6.96%"* → %6,96 ≈ %7.

---

## 4. Özet: posterde düzeltilmesi önerilenler

1. **AWLC bantları** için IBM AWLC belgesini kaynak listesine ekle; [14] (Adams 2005) yalnız fiyatlar için kalsın ve "kopyası tutulamadı" notu tezde dursun.
2. **x86 ITIC değerleri** için IT Jungle 2024'ü [12]'nin yanına ekle.
3. **λ_site** için Uptime basın bülteni yerine saklı DCK 2025 haberini göster.
4. **Mainframe donanım fiyatı** satırından [20]'yi çıkar; "assumption" yaz.
5. **70 µs INSERT** değeri bir blog okurunun ölçümü; posterde "single field measurement" diye nitelendir.
6. **Latency formülü** için bir kuyruk kuramı ders kitabı eklemek istersen yeni bir kaynak olarak indirip kataloğa ekleriz.
7. Kopyası olmayan dört kaynak: Adams 2005, EDB Store, BLS (OOH ve ECEC), Uptime 2025 basın bülteni. Bugün yeniden denendi, hâlâ erişilemiyor.
