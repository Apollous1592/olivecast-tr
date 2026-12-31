# src/: kod rehberi

Bütün komutlar repo kökünden çalıştırılır (`python src/...`).

## 1. Günlük tahmin hattı (GitHub Actions her sabah çalıştırır)

| Sıra | Betik | Ne yapar |
|---|---|---|
| 1 | `nasa_power_indir.py`, `nasa_power_ek_indir.py` | NASA POWER günlük hava verisi (sıcaklık, yağış, radyasyon, nem, toprak ıslaklığı) |
| 2 | `terraclimate_indir.py` | TerraClimate aylık su dengesi ve SPEI kuraklık indeksi (yılda bir) |
| 3 | `iklim_indeks_indir.py` | NAO, EA, EA/WR, SCA, POL, Niño 3.4 |
| 4 | `hava_veri_indir.py` | Open-Meteo geçmişi (sıcaklık ERA5-Land, yağış/ET0/radyasyon/rüzgâr ERA5; NASA POWER ile aylık karşılaştırma), 16 günlük tahmin, ECMWF SEAS5 mevsimsel tahmin (51 üye) |
| 5 | `ndvi_indir.py`, `modis_ek_indir.py` | MODIS NDVI, yüzey sıcaklığı, nem indeksi, NPP |
| 6 | `tuik_bulten_kontrol.py` | TÜİK Bitkisel Üretim bülten zincirini kontrol eder; yeni 1. ya da 2. tahmin veya kesin rakam bülteni varsa zeytin satırını `data/raw/tuik_tahmin/` dosyasına ekler |
| 7 | `pytest tests/` | Sızıntı testleri; geçmezse model adımı çalışmaz |
| 8 | `model_tahmin.py --genis --kayip l1` | Özellikleri üretir (`ozellik_uret.py`), modeli eğitir, doğrular (pazartesi) ve 2 hasat yılı için tahmin yapar. TÜİK kalibrasyonunu uygular (`tuik_kalibrasyon.py`), modelleri kaydeder (`model_kaydet.py`), ilçe tablosunu üretir (`ilce_tahmin.py`). |

Çıktılar `data/model/` altında: `tahmin_ozet.md`, `tahmin_<yıl>.csv`, `tahmin_ilce_<yıl>.csv`, `dogrulama*.csv`, `egitilmis/`.

## 2. Model modülleri

| Betik | Görev |
|---|---|
| `ozellik_uret.py` | Tahmin tarihine (kesim) göre dönemsel hava, NDVI ve iklim indeksi özellikleri. Bilinmeyen aylar ECMWF ya da klimatoloji ile doldurulur. |
| `model_tahmin.py` | Panel, gecikmeler, doğrulama (kayan pencere), operasyonel tahmin ve aralıklar, rapor |
| `model_arama.py` | Hiperparametre ve özellik seti araması, `data/model/secili_model.json` dosyasını yazar (~1 saat, yalnızca model değişecekse) |
| `tuik_kalibrasyon.py` | TÜİK 1. ve 2. tahminine ulusal kalibrasyon |
| `ilce_tahmin.py` | Birleşik birimleri ilçelere ağaç sayısı payıyla dağıtır |
| `model_kaydet.py` | Eğitilmiş modelleri kaydeder ve yükler: `python src/model_kaydet.py data/model/egitilmis/2026_kesim10` |
| `aciklama.py` | Birim ve il bazında tahmin açıklaması: etken gruplarının katkısı (XGBoost TreeSHAP) ve TÜİK kalibrasyon etkisi |
| `harita.py` | Etkileşimli ilçe haritası (`docs/harita/index.html`); sınırlar bir kez `harita_sinirlar.py` ile hazırlanır (shapely gerekir) |
| `dogrulama_ozeti.py`, `onem_analizi.py` | Yıllık hata ve aralık kapsama özeti, SHAP özellik önemi |

## 3. Veri hazırlama (bir kez / nadiren)

| Betik | Görev |
|---|---|
| `tuik_medas_duzenle.py`, `birim_esle.py` | TÜİK MEDAS dışa aktarımlarını panele çevirir, sınırı değişen ilçeleri birimlerde birleştirir |
| `nokta_genislet.py` | 352 birimin tamamı için koordinat |
| `veri_hazirla.py`, `veri_hazirlama_kontrol.py`, `ek_kaynak_paketle.py` | Hazır SQLite veri paketi ve bağımsız kontrolleri (`Veri Paketini Yenile.cmd`) |
| `ek_veri_indir.py`, `saatlik_veri_indir.py`, `polen_veri_indir.py`, `verileri_sql_topla.py` | Ek ham kaynaklar (DEM, toprak, saatlik ERA5, polen) ve ham veritabanı. Modele bağlı değil. |

## 4. Deneyler: `deneyler/`

Operasyonel hatta kullanılmaz. Sonuçlar `data/model/v2/` ve `data/model/son_test/` altında, yorumları `docs/Yontem.md` 8b–8c bölümlerinde.

| Betik | Deney |
|---|---|
| `son_test.py` | v1'in 2023–2025 son testi (`docs/raporlar/Son Test.md`) |
| `v2_deney.py` | Oransal hedefler, periyodisite ve önceki yıl çiçeklenme özellikleri |
| `v2_nn.py` | Ridge, hibrit ve PyTorch sinir ağı (ayrıca `pip install torch` gerekir) |
| `v2_tuik.py` | TÜİK tahmininin özellik ve kalibrasyon olarak denenmesi |
| `v2_fenoloji.py` | GDD tabanlı çiçeklenme penceresi ve Huber kaybı |
| `v2_secim.py` | Çekirdek özellik seti, düzenlileştirme, uç yıl ağırlığı, genç ağaç payı, bağıl nem, Random Forest ve topluluğu |
| `v2_uydu.py` | Earth Engine Landsat zeytinlik indeksleri (`src/uydu_ozellik.py`; girdi `data/processed/uydu_zeytinlik_aylik.csv.gz`) |
| `v2_teshis.py` | Ölçüm gücü (eşleştirilmiş bootstrap), seviye/dağıtım ayrışımı, FAOSTAT AR(2) seviye ve rejim geçişi |
| `v3_birim.py` | Birim kişiliği özellikleri ve Random Forest topluluğu (eşleştirilmiş bootstrap ile) |
| `v3_dogrusal.py` | Dağıtım hatası ablasyonu: tam model, yalnız gecikme, 5 katsayılı log-doğrusal model |
| `v3_il_tarama.py`, `v3_il_duzelt.py`, `v3_il_uydu.py` | İl×yıl artığı: ritim ve uydu taraması, sızıntısız il düzeltmesi |
| `v3_hata_analizi.py` | RMSE/MAE/R² baseline tablosu (birim ve il), en hatalı 20 birim-yıl, TÜİK kayıt kontrolü, oransal hedefin ekstrapolasyon testi |
| `v3_hiyerarsik.py` | C adayı: Ridge il modeli + birim dağıtımı (negatif sonuç) |
| `v3_kesim_tablosu.py` | TÜİK kalibrasyonsuz modelin 1 Haziran / 1 Eylül / 1 Kasım doğrulama ölçütleri |
| `v3_conformal.py` | Kronolojik conformal aralıklar (Gauss, sabit, ölçek-normalize, ACI): kapsam, genişlik, Winkler, birim heterojenliği |
| `v3_uc_olay.py`, `v3_uc_olay_faz.py` | Uç hava olayları (günlük eşik) olay çalışması ve faz etkileşimi teşhisi |
| `v3_ramos.py` | Ramos ve diğ. (2025) Jaén yönteminin benzeri: SVR/RF, yılı dışarıda bırak ve genişleyen pencere |
| `v3_soguklama.py` | Kış soğuklaması: 1982–2026 eğilimi ve verimle ilişki |
| `v3_soguklama_cmip6.py` | Soğuklama: CMIP6 (CCKP, 27 model) SSP1-2.6/2-4.5/5-8.5 delta senaryoları, üretim ağırlıklı maruziyet |
| `v3_soguklama_senaryo.py` | Soğuklama senaryosu: +1/+2/+3 °C delta ve eğilim uzatması, çeşit eşikleri, üretim ağırlıklı maruziyet |
| `v3_istatistik.py` | Beceri skoru, HLN düzeltmeli Diebold–Mariano, artıkta Moran's I, ilçe/il ABI |
| `v3_tsfm.py` | Zaman serisi temel modelleri (Chronos-2, TiRex, TabPFN v2), sıfır eğitim, ileriye dönük doğrulama, topluluk |
| `v3_aralik.py` | Kaçırılan yıllar, oynaklık kalıcılığı, rejime koşullu aralık (Winkler) |
| `v2_hava.py` | Havanın ağırlığını artırma (artık modeli, XGBoost özellik ağırlığı) |
