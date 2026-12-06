# Duyarlılık arayüzü ve PDF raporlar — dokümantasyon v1

*2026-12-06 · kod: `src/gui/` · log: PROJECT_LOG Oturum 16–17, 19 (Oturum 19: arayüz ve PDF raporlar İngilizceye çevrildi; bu doküman Türkçe kalır, ekran ve rapor metinleri İngilizce adlarıyla anılır)*

## 1. Amaç

Modelin ana çıktıları kesişim noktaları ve duyarlılık analizi. Komut satırı tek bir girdi noktasını çözüyor; bir girdinin değişimine karşı sonucun nasıl değiştiğini görmek için o girdiyi elle değiştirip modeli tekrar tekrar çalıştırmak gerekiyordu. Arayüz bunu sistematik hale getiriyor:

- Verilen girdi seti **merkez noktadır**.
- Her girdi için ayrı bir sekme vardır. Sekmedeki grafikte **yalnızca o girdi değişir**, diğer bütün girdiler merkezde sabit kalır (tek-girdi, *one-at-a-time* duyarlılık).
- Her noktada iki taraf aynı girdiyle çözülür ve her tarafın **en ucuz feasible yapılandırmasının** aylık maliyeti çizilir.
- En ucuz feasible **seviye** değiştiği noktadan sonra o tarafın **rengi değişir**. Legend taraf ve seviye adını yazar.
- Aynı içerik **PDF rapor** olarak da üretilir: merkez özeti, 17 grafik ve her grafiğin yorumu.

## 2. Bileşenler

| Dosya | Görev |
|---|---|
| `engine.py` | Tarama motoru: merkez noktayı okur, bir girdinin ızgarasını üretir, her noktada iki modeli çözer, seviye etiketlerini, seviye geçişlerini ve kazanan bölgelerini çıkarır. Arayüzsüz de çalışır (`--param`). |
| `plotting.py` | Tek tarama grafiği (matplotlib). Arayüz ve PDF rapor aynı fonksiyonu kullanır, böylece ekrandaki grafik ile rapordaki grafik birebir aynıdır. |
| `app.py` | Tkinter masaüstü arayüzü: merkez formu, solda alt alta sekmeler, grafik, nokta tablosu, PNG / CSV / PDF dışa aktarma. |
| `report.py` | PDF rapor üreticisi: tek koşu ya da bütün case koşuları (`--all-cases`). |
| `test_engine.py` | 8 test (merkez = CLI OZET, diğer girdiler sabit, yalnızca-x86 girdisi, seviye geçişi, kurulamaz noktalar, case dosyası, aralık sırası, PDF sayfa sayısı). |
| `requirements.txt` | `matplotlib` (Tkinter Python ile gelir). |
| `../../start_gui.bat` | Windows'ta çift tıklayarak başlatma. |

Model koduna (`common_model.py`, `mainframe_model.py`, `x86_model.py`, `ozet.py`) dokunulmadı.

## 3. Merkez nokta

- **Varsayılan:** Case 1 referansı: 10.000 TPS, `oltp_rw`, %99,9, 20 TB, diğer her şey model varsayılanı.
- **Dosyadan:** kompakt demonun case dosyaları (`sunum_demo/kompakt/inputs/case_NN_*.json`, koşu `--run N` ya da arayüzdeki "Run" menüsüyle seçilir) ya da düz bir girdi sözlüğü (`{"tps": 5000, "latency_ms": 20}`).
- **Elle:** soldaki formda değiştirip "Apply center and recalculate". Boş alan = model varsayılanı / kısıt yok.
- Dosyada `prices` varsa kullanıcı fiyat dosyası uygulanır (CLI `--prices` ile aynı).
- Kapsam statik moddur. `yearly`, `npv`, `range`, `compare`, `preset` bayrakları yok sayılır ve ekranda / raporda yazılır. Yıllık modda TPS yerine `avg_tps` merkez alınır.

## 4. Taranan girdiler

| Sekme | Izgara | Eksen | Not |
|---|---|---|---|
| TPS | merkez × 0,1 … × 10, 41 nokta | log | |
| Availability hedefi | %99, 99,5, 99,9, 99,95, 99,99, 99,995, 99,999, 99,9995 | kesikli | |
| RPO hedefi | 0, 1, 5, 30, 60, 300, 900, 3600 s, kısıt yok | kesikli | |
| RTO hedefi | 5, 15, 30, 60, 120, 240, 480, 1440 dk, kısıt yok | kesikli | |
| Latency hedefi | 2 … 500 ms, hedef yok | kesikli | |
| Latency persentili | p50, p90, p95, p99 | kesikli | Latency hedefi yoksa etkisizdir. |
| Veri hacmi | merkez × 0,1 … × 25, 31 nokta | log | |
| Yıllık veri büyümesi | %0 … %60 | doğrusal | |
| İş yükü profili | redp_light, tpcb_like, oltp_rw, oltp_heavy | kesikli | redp_light'ın x86 karşılığı yok. |
| Nokta okuma / aralık okuma / yazma | 0 … max(2, 3 × merkez) | doğrusal | Diğer iki alan profilden. |
| x86 personel oranı | 0 … 4 | doğrusal | Yalnızca x86 (`STAFF_RATIO_X86`). |
| PostgreSQL desteği | 0 … 3.000 $/çekirdek/yıl | doğrusal | Yalnızca x86; SLA tabanı yine uygulanır. |
| Maskelenemeyen pay u | 0 … 0,30 | doğrusal | Ortak parametre, iki tarafa birlikte. |
| Emtia fiyat dönemi | 2025-mid, 2026-Q3 | kesikli | Yalnızca x86. |
| Yedek hedefi | auto, ts7770, cos_onprem, aws_s3 | kesikli | |

Merkez değeri her ızgaraya eklenir. Merkez noktada motor CLI OZET'iyle aynı sonucu verir (test ediliyor).

## 5. Seviye ve renk

**Seviye**, bir tarafın en ucuz feasible yapılandırmasının bir özetidir. Üç ayrıntı vardır. Emirhan'ın kararıyla (2026-12-06) **donanım sınıfı varsayılandır**.

| Ayrıntı | Mainframe | x86 |
|---|---|---|
| Tam yapılandırma | topoloji + z16 A01 kademesi (ör. `M1 3931-524 (24 CP)`) | topoloji + yığın + DB düğüm sayısı × SKU |
| **Donanım sınıfı** (varsayılan) | topoloji + CPC drawer özelliği (Max39 / 82 / 125 / 168 / 200) | topoloji + yığın + düğüm boyu (2×8c … 2×32c) |
| Mimari | topoloji (M1–M4) | topoloji + yığın |

Gerekçe: kademe neredeyse her TPS adımında değiştiği için (TPS taramasında 41 noktada 41 farklı kademe) "tam yapılandırma" renk olarak okunmuyor. Drawer özelliği ise fiziksel bir sınır: CP sayısı bir özelliğin tavanını aşınca daha büyük bir özelliğe geçmek gerekiyor ve geçici (CoD) upgrade bu sınırı aşamıyor (v3, CoD bölümü). x86'da bunun karşılığı düğüm boyudur. Topoloji ve yığın değişimi her ayrıntıda seviye değişimi sayılır.

**Görsel kodlama**

- Mainframe düz çizgi, daire işaret, mavi tonları. x86 kesikli çizgi, kare işaret, turuncu tonları. Taraf hem çizgi tipiyle hem renk tonuyla ayrılıyor, renk görme farklılığında da okunabiliyor.
- Ton seviyeye bağlıdır, sıraya değil. Aynı seviye yeniden görünürse aynı rengi alır. Ton, seviyenin o taramadaki ortalama maliyetine göre açıktan (ucuz) koyuya (pahalı) gider.
- Seviye değişim noktası ♦ ile işaretlenir (renge ek ikinci kodlama).
- × işareti o noktada tarafın kurulamadığını gösterir (girdiler sağlanamıyor ya da profilin karşılığı yok).
- Noktalı dikey çizgi merkezdir.
- Legend iki sütundur: solda mainframe, sağda x86; her satır "taraf · seviye". Bir tarafta 12'den fazla seviye varsa ilk ve son seviyeler gösterilir, aradakiler tabloda.

## 6. Aralık

"low–high range band" seçilince her nokta üç kez çözülür (low / mid / high). Gölge, her tarafın **kendi** `--range` tablosundaki low ve high değerleriyle hesaplanan maliyet zarfıdır. Çizgi mid senaryodur. Projenin nihai çıktısı aralık olduğu için PDF rapor bandı her zaman içerir.

Band mid'e göre çok genişse (ör. 10K'da mainframe high/mid ≈ 4,8) doğrusal eksende çizgiler ezilir. Arayüzde "Y log" seçeneği var. Raporda band, mid'in en yüksek değerinin 3 katını aşarsa Y ekseni otomatik log olur ve eksen etiketinde yazar.

Sınır: eşleştirilmiş senaryolar (KB-18; ortak parametreler iki tarafta aynı uçta) henüz bir seçenek değil. İki tarafın band'leri bağımsız okunmalıdır.

## 7. Arayüz

- **Üst çubuk:** Open input file, Run, Default center, Color changes at (seviye ayrıntısı: Full configuration / Hardware class / Architecture), Y axis ($/month ya da $/TPS-month), low–high range band, Y log, PDF report, Save PNG, Save CSV.
- **Sol:** merkez nokta formu.
- **Sekmeler (alt alta):** "Center point" özeti ve 17 girdi. Bir sekme ilk açıldığında hesaplanır (~0,5 s; bantla ~1,5 s), sonra önbellekten gelir. Merkez ya da band değişince yeniden hesaplanır.
- **Grafik:** fareyle bir noktanın üzerine gelince iki tarafın tam yapılandırması ve maliyeti görünür. matplotlib araç çubuğuyla yakınlaştırma ve kaydırma yapılabilir.
- **Tablo:** her noktada iki tarafın tam yapılandırması, maliyeti, MF/x86 oranı ve kazanan. Merkez satırı vurguludur.
- Modeller global parametre değiştirdiği için (`use_values`) hesaplar tek bir iş parçacığında sırayla çalışır ve arayüz donmaz.

## 8. PDF rapor

```
python src/gui/report.py                                     # varsayılan merkez
python src/gui/report.py --input sunum_demo/kompakt/inputs/case_04_availability.json --run 2
python src/gui/report.py --all-cases                         # 14 case, 62 koşu → 62 PDF
python src/gui/report.py --level tier --no-band --output x.pdf
```

Arayüzde "PDF report…" o anki merkez ve seviye ayrıntısıyla aynı raporu yazar. Varsayılan klasör `data/out/reports/`. Dosya adı `case_NN_<ad>_runMM.pdf` biçimindedir; varsayılan merkezin raporu `reference_case01_default.pdf`. Rapor metni İngilizcedir. Daha önce üretilmiş Türkçe raporlar `data/out/raporlar/` altında olduğu gibi duruyor (yeniden üretilmedi).

Sayfalar (A4 yatay, 20 sayfa):

1. **Merkez nokta:** kaynak, yok sayılan bayraklar, bütün girdiler (varsayılan olanlar işaretli), iki tarafın en ucuz feasible yapılandırması, $/ay, $/TPS-ay, low / mid / high, oran, grafik okuma kılavuzu.
2. **Özet tablo:** her girdi için taranan aralık, iki tarafta görülen seviye sayısı ve kazanan bölgeleri.
3. **–19. Her girdi için bir sayfa:** arayüzdeki grafiğin aynısı ve yorum: kazanan bölgeleri (mid, MF/x86 oran aralığıyla), low ve high senaryolarında kazanan, iki tarafın seviye parçaları (x aralığı, seviye, maliyet aralığı).
20. **Yöntem ve sınırlar.**

Yorum metni model sonucundan otomatik üretilir, elle yazılmaz.

## 9. Referans noktadan ilk okumalar (10K, mid)

- **TPS:** mainframe ~40K'da Max39 → Max82, ~70K'da Max125, 100K'da Max168. x86 ~40K'da PostgreSQL'den Oracle'a geçiyor. 1K–100K aralığında x86 ucuz (oran ~2,0–2,4).
- **Availability:** %99,99'da M1 → M2 ve X1 → X2; %99,995'te M3 / X3; %99,999'da M3 / X4 (Oracle); %99,9995'te yalnızca mainframe kurulabiliyor.
- **Latency:** 5 ms ve altında iki taraf da kurulamıyor; 7 ms'de yalnızca mainframe.
- **x86 personel oranı:** ~2,1'in üstünde mainframe ucuz (başabaş 2,07 ile tutarlı).

## 10. Sınırlar

- Tek-girdi duyarlılık: girdiler arası etkileşim görünmez. İki boyutlu ızgara için `src/tools/kazanan_haritasi.py`.
- Statik mod. Yıllık (A/B/C fiyatlama) ve NPV taramaları yok.
- Band'ler her tarafın kendi aralığıyla. KB-18 eşleştirilmiş senaryoları yok.
- Kesikli eksenlerde çizgi noktaları birleştirir ama ara değer anlamı taşımaz.
- Seviye etiketleri arayüzde İngilizce üretilir (ör. `M1 z16 A01 Max39`, `X1 PG, 2x8c nodes`); case dosyalarındaki koşu etiketleri Türkçe kalır, çünkü onlar demo girdisidir.
