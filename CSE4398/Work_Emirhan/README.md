# CSE4398 Bitirme Projesi — Mainframe vs On-Prem Clustered x86 (OLTP, full-stack TCO)

## Klasör yapısı

| Yol | İçerik |
|---|---|
| `PROJECT_LOG.md` | Kronolojik log: aksiyon → sebep → sonuç. Her çalışma oturumundan sonra en alta eklenir. |
| `docs/` | Tasarım dokümanları: `project_justification.md` (gerekçe), `project_context_restore_v4.md` (kararlar ve gerekçeleri), `mainframe_model_documentation_v3.md` (mainframe modelinin **güncel** teknik dokümantasyonu). `mainframe_model_documentation_v2.md` tarihsel kayıt olarak duruyor. `acik_sistem_arastirma_plani_v1.md` açık sistem (clustered x86) tarafının araştırma bulguları ve model planı. `kopruler_v1.md` iki tarafı bağlayan köprülerin (KB-01..KB-18) ayrıntılı dokümanı ve köprü kararları. `x86_model_dokumantasyonu_v1.md` clustered x86 modelinin **güncel** teknik dokümantasyonu ve mainframe ile karşılaştırma. `benzer_calismalar_v1.md` projeye paralel yapılmış çalışmaların taraması, bulguları ve modele çıkan sonuçlar. `arayuz_dokumantasyonu_v1.md` duyarlılık arayüzü ve PDF raporlar (seviye tanımı, renk kodlaması, rapor sayfaları). `ortak_modul_dokumantasyonu_v1.md` iki platformun paylaştığı parametre ve kuralların (ortak modül: işlem bileşimi, ortak personel eğrisi, fiyat dönemi dahil) dokümantasyonu. |
| `src/` | Kod: `common_model.py` (iki platformun ortak parametre ve kuralları: saha olayları, ücret, enerji, nesne depolama/S3, storage fiyat sözleşmesi, fiyat dönemi, NPV, üretim dışı ortamlar, fiyat kaydı, işlem bileşimi ve I/O, yedek hacmi, ortak personel eğrisi), `mainframe_model.py` (mainframe modeli + CLI), `x86_model.py` (clustered x86 modeli + CLI + mainframe ile karşılaştırma), `test_mainframe_model.py` ve `test_x86_model.py` (tutarlılık testleri), `tools/build_z16_capacity_table.py` (kademe tablosunu ham verilerden üretir), `tools/pricing_sensitivity.py` (fiyatlama varsayımlarının duyarlılık analizi), `tools/storage_sensitivity.py` (storage duyarlılık analizi), `tools/software_sensitivity.py` (yazılım yığını: AWLC + zIIP duyarlılık analizi), `tools/workload_sensitivity.py` (iş yükü profili: işlem bileşimi duyarlılık analizi), `tools/range_curve.py` (maliyet/TPS aralığı, low/mid/high, CSV `data/out/`), `tools/availability_sensitivity.py` (olay tabanlı availability, hedef → topoloji → maliyet, RPO/RTO), `tools/npv_sensitivity.py` (TS7770 yedekleme ve 5 yıllık NPV duyarlılığı), `tools/golden_snapshot.py` (refaktör regresyonu için altın sonuç kümesi), `gui/` (sekmeli duyarlılık arayüzü ve PDF raporlar, İngilizce: `app.py` Tkinter arayüzü, `engine.py` tek-girdi tarama motoru, `plotting.py` ortak grafik, `report.py` PDF rapor, `test_engine.py`; bkz. `docs/arayuz_dokumantasyonu_v1.md`) |
| `data/` | `z16_a01_capacity.csv` (317 z16 A01 kademesi), `ds8900f_models.csv` (DS8900F model kataloğu); `raw/` altında ham IBM verileri (kaynak ve erişim tarihi dosya başlığında); `out/` araç çıktıları (CSV); `test/golden_step5.json` ortak modüle taşıma öncesi altın sonuç kümesi |
| `evaluations/` | Tarihli rutin akademik değerlendirmeler: `YYYY-MM-DD_degerlendirme_NN.md` |
| `poster/` | Bitirme posteri (A0, İngilizce): `poster_iskelet_v3.md` güncel iskelet (yerleşim, bölüm metinleri, formüller, Outputs & Conclusion, kaynaklar); v1/v2 önceki sürümler; `poster_kaynak_pasajlari_v1.md` posterdeki her formül ve değer için kaynaktan birebir pasaj ve sayfa. |

## Çalıştırma

```
cd src
python mainframe_model.py --demo
python mainframe_model.py --yearly --preset retail_bursty --avg-tps 10000 --workload oltp_rw
python mainframe_model.py --tps 10000 --npv --range   # 5 yıllık NPV aralığı
python mainframe_model.py --tps 10000 --prices fiyatlarim.json   # kullanıcı fiyat dosyası (kısmi geçersiz kılma)
python mainframe_model.py --list-prices      # geçersiz kılınabilecek fiyatlar (şablon)
python mainframe_model.py --price-vintages   # fiyatların kaynak yılı ve yaşı
python test_mainframe_model.py
python x86_model.py --tps 10000                     # clustered x86, statik
python x86_model.py --tps 10000 --compare           # mainframe ile karşılaştırma, başabaş personel oranı
python x86_model.py --tps 10000 --compare --range   # + eşleştirilmiş aralık senaryoları
python x86_model.py --tps 10000 --npv --range       # x86 5 yıllık NPV aralığı
python x86_model.py --calibration                   # köprü ve fiyat dönemi kontrolleri
python test_x86_model.py
cd ..
python src/tools/build_z16_capacity_table.py   # kademe tablosunu yeniden üretir
python src/tools/pricing_sensitivity.py        # fiyatlama duyarlılık analizi (~2 dk)
python src/tools/storage_sensitivity.py        # storage duyarlılık analizi
python src/tools/software_sensitivity.py       # yazılım yığını (AWLC + zIIP) duyarlılık analizi
python src/tools/workload_sensitivity.py       # iş yükü profili (işlem bileşimi) duyarlılık analizi
python src/tools/range_curve.py                # maliyet/TPS aralığı (low/mid/high) + CSV
python src/tools/availability_sensitivity.py   # availability, DR maliyeti, RPO/RTO
python src/tools/npv_sensitivity.py            # yedekleme + 5 yıllık NPV (--fast: yıllık stratejiler hariç)
```

### Duyarlılık arayüzü (masaüstü)

Verilen girdi seti merkez noktadır; her girdi için ayrı bir sekmede yalnızca o girdi değişir, diğerleri merkezde sabit kalır. Düz çizgi mainframe, kesikli çizgi x86; en ucuz feasible seviye (z16 drawer özelliği / kademe, x86 topoloji + yığın + düğüm) değiştiği noktadan sonra o tarafın rengi değişir (♦), legend taraf · seviye adını yazar.

```
pip install -r src/gui/requirements.txt          # yalnızca matplotlib; Tkinter Python ile gelir
python src/gui/app.py                            # Windows'ta: start_gui.bat
python src/gui/app.py --input sunum_demo/kompakt/inputs/case_11_availability_kazanan.json --run 2 --tab staff_ratio
python src/gui/engine.py --param tps --range     # aynı tarama arayüzsüz, tablo olarak
python src/gui/report.py                         # PDF rapor: merkez özeti + 17 grafik + yorum (data/out/reports/)
python src/gui/report.py --input sunum_demo/kompakt/inputs/case_04_availability.json --run 2
python src/gui/report.py --all-cases             # 14 case'in 62 koşusunun her biri için PDF (~13 dk)
python src/gui/test_engine.py
```
