# OliveCast-TR

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Apollous1592/olivecast-tr/blob/main/demo.ipynb)

**Türkiye'de ilçe düzeyinde zeytin verimi ve rekolte tahmini**

Marmara Üniversitesi Elektrik-Elektronik Mühendisliği, EE4197 bitirme projesi (Aralık 2026).
Yazarlar: Zeynep Taşçı, Abdulsamet Yaramış. Danışman: Salih Bayar.

> **English summary.** OliveCast-TR forecasts olive yield (kg/tree) and production (t) for 123 harmonised district units in 17 provinces of Türkiye, up to one year before harvest. It combines open agro-climatic data, gradient boosting and the national crop estimates of the Turkish Statistical Institute (TÜİK). This is the code and data repository of an EE4197 graduation project at Marmara University. Documentation and code comments are in Turkish; the project report is in English.

## Hızlı Deneme (Modeli Doğrudan Çalıştır)

- **Tarayıcıda tek tık (kurulumsuz):** Yukarıdaki **Open in Colab** düğmesine tıklayıp [`demo.ipynb`](demo.ipynb) defterini çalıştırın; kayıtlı modeli canlı çalıştırır, il/ilçe bazında tahmin ve SHAP açıklamalarını grafikle gösterir.
- **Yerelde tek komut (~2 saniye, API anahtarı gerekmez):**
  ```bash
  python run_demo.py                   # 2026 canlı tahmin + 17 il özeti
  python run_demo.py --il İzmir        # seçili ilin tüm birimleri + SHAP etkenleri
  python run_demo.py --ilce Edremit    # tek ilçe detayı
  python run_demo.py --yil 2027        # 2027 erken ufuk tahmini
  python run_demo.py --test            # canlı tahmin + 27 otomatik test
  ```

Model, 17 ilin 123 birimi (142 ilçe) için hasattan bir yıl öncesine kadar verim (kg/ağaç) ve üretim (ton) tahmini yapar. Bu birimler ülke üretiminin ortalama %94,4'ünü, 17 ilin tamamı %98,1'ini karşılar. Veriler ve tahmin GitHub Actions ile her gün güncellenir.

## Son tahmin (Aralık 2026)

| Hasat | Tahmin tarihi | 123 birim toplamı | Aralık (P5–P95) | Not |
|---|---|---|---|---|
| **2026** | 1 Aralık | **4,06 Mt** | 3,19–4,36 Mt | TÜİK 2. tahminine (23.10.2026, 4,30 Mt) kalibre |
| **2027** | 1 Aralık (Y−1) | **2,35 Mt** | 1,92–4,66 Mt | Yalnız model; hasada ~1 yıl var |

TÜİK'in 25 Aralık 2026'da açıkladığı kesin ulusal rakam 4,30 Mt'dir ve 2. tahminle aynıdır. 2026 toplamı bu tahmine kalibre edildiği için toplamın tutması modelin başarısını göstermez; asıl sınav ilçelere dağılımdır.

**[Etkileşimli ilçe haritası](docs/harita/index.html):** dosyayı indirip tarayıcıda aç. İlçeye tıklayınca tahmin, aralık, 2004'ten beri üretim geçmişi ve tahmini belirleyen etkenler görünür.

Güncel tablolar:
- [Özet](data/model/tahmin_ozet.md): toplam, il, doğrulama
- [İlçe bazında](data/model/tahmin_ilce_ozet.md): 142 ilçe
- [Tahmin açıklaması](data/model/aciklama_ozet.md): hangi etkenlerin tahmini yukarı ya da aşağı çektiği (SHAP ve TÜİK kalibrasyonu)
- CSV dosyaları: `data/model/tahmin_<yıl>.csv` (birim), `tahmin_il_ozet.csv`, `tahmin_ilce_<yıl>.csv`

## Kurulum

Python 3.13 gerekir. Model kütüphanelerinin sürümleri sabittir, çünkü doğrulama sonuçları sürüme duyarlıdır.

```bash
git clone https://github.com/Apollous1592/olivecast-tr.git
cd olivecast-tr
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Figürler (`src/figurler*.py`) için ayrıca `matplotlib`, harita sınırlarını yeniden üretmek (`src/harita_sinirlar.py`) için `shapely` gerekir. Harita sınırlarının ham dosyaları: geoBoundaries [ADM1](https://www.geoboundaries.org/api/current/gbOpen/TUR/ADM1/) ve [ADM2](https://www.geoboundaries.org/api/current/gbOpen/TUR/ADM2/).

## Çalıştırma

```bash
python src/model_kaydet.py data/model/egitilmis/2026_kesim10    # kayıtlı modeli yükleyip tahmin (birkaç saniye)
python src/model_tahmin.py --genis --kayip l1 --sadece-tahmin   # bugünkü tarih için tahmin (~2 dk)
python src/model_tahmin.py --genis --kayip l1                   # tam doğrulama + tahmin (~30 dk)
```

`model_tahmin.py` çıktıları `data/model/` altına yazar ve oradaki dosyaları günceller. Veri indirme komutları ve günlük akış: [`src/README.md`](src/README.md). API anahtarı gerekmez.

## Test

```bash
python -m pytest tests/ -q
```

27 test: 23'ü tahmin tarihinden sonraki verinin modele sızmadığını, 4'ü rapor ve harita çıktılarının tutarlılığını denetler. Sızıntı testleri geçmezse günlük iş akışı tahmin üretmez.

## Model ne yapıyor?

```mermaid
flowchart LR
  A[TÜİK MEDAS<br/>ilçe üretim + ağaç sayısı<br/>2004–2025] --> D
  B[Hava ve iklim<br/>NASA POWER, ERA5-Land/ERA5,<br/>TerraClimate/SPEI, NAO/ENSO] --> C
  E[Uydu<br/>MODIS NDVI, LST, NPP] --> C
  F[ECMWF SEAS5<br/>51 üyeli mevsimsel tahmin] --> C
  C[Özellik üretimi<br/>tahmin tarihine göre:<br/>bilinen aylar gözlem,<br/>bilinmeyenler tahmin/klimatoloji] --> D
  D[XGBoost / HGB<br/>352 birimde eğitim<br/>hedef: kg/ağaç] --> G
  T[TÜİK resmi tahmini<br/>1. tahmin Mayıs, 2. tahmin Ekim] --> G
  G[Ulusal kalibrasyon<br/>Haziran'dan itibaren] --> H[Birim → il → ilçe<br/>üretim tahmini + aralık]
```

1. **Hedef:** Meyve veren ağaç başına verim (kg/ağaç). Üretim = verim × ağaç sayısı.
2. **Girdiler** (tahmin tarihinde bilinenler):
   - Geçmiş verimler (1–3 yıl önce, son 3 yıl ortalaması): var/yok yılı döngüsü en güçlü sinyaldir.
   - Dönemsel hava: önceki yaz ve sonbahar, kış soğuklaması ve yağışı, çiçeklenme (Nisan–Mayıs) sıcaklığı, yağışı ve radyasyonu, yaz sıcak günleri ve su açığı, kuraklık indeksi (SPEI).
   - Kış iklim indeksleri (NAO, Doğu Atlantik, ENSO).
3. **Tahmin tarihleri:** Hasattan önceki yılın 1 Ekim'inden hasat yılının 1 Aralık'ına kadar. Doğrulama yedi tarihte yapıldı: 1 Kasım ve 1 Aralık (Y−1), 1 Mart, 1 Haziran, 1 Eylül, 1 Kasım, 1 Aralık. Henüz gelmemiş aylar ECMWF mevsimsel tahmini ya da geçmiş yılların ortalamasıyla doldurulur.
4. **Model:** XGBoost ve HistGradientBoosting. Hiperparametreler 2012–2025 doğrulamasıyla seçildi. Eğitilmiş modeller `data/model/egitilmis/` altındadır (`.json`, `.joblib`, `meta.json`).
5. **TÜİK kalibrasyonu:** TÜİK'in Mayıs sonu (1. tahmin) ve Ekim sonu (2. tahmin) ulusal rakamları yayımlanınca toplam bu rakama ölçeklenir. İlçeler arası dağılım modelden gelir.

## Ne kadar doğru?

Genişleyen pencere doğrulaması, 2012–2025: her yıl yalnızca o tarihte bilinen verilerle eğitilen modelle tahmin edilir. 123 birim, 14 yılın ortalaması:

| Tahmin tarihi | Yöntem | Ton WAPE (model / son 3 yıl ort.) | Verim wMAPE (model / son 3 yıl ort.) | 17 il toplam hatası (medyan) |
|---|---|---|---|---|
| 1 Kasım (Y−1) – 1 Mart | model | 0,418 / 0,455 | 0,370 / 0,391 | %18,4 |
| 1 Haziran | model + TÜİK 1. tahmin | 0,422 / 0,444 | 0,335 / 0,377 | %19,8 |
| 1 Kasım – 1 Aralık | model + TÜİK 2. tahmin | **0,360** / 0,444 | **0,309** / 0,377 | **%2,4** |

- **Erken tahmin:** Son 3 yıl ortalamasına göre fark istatistiksel olarak anlamlı değildir (Ton WAPE, p = 0,17).
- **TÜİK 1. tahmini Ton WAPE'yi iyileştirmez:** 1 Haziran'da model tek başına 0,413, kalibrasyonla 0,422 verir. Kazanç yalnız verim wMAPE'de görünür.
- **Toplamdaki iyileşme TÜİK 2. tahmininden gelir:** Bu tahmin tek başına 17 il toplamını %1,2 medyan hatayla verir. Model bu toplamı ilçelere daha iyi dağıtır: aynı kalibrasyonla son 3 yıl ortalaması 0,385, model 0,360 (p = 0,022).
- **İlk model sürümünün kilitli testi (2023–2025):** v1, son 3 yıl ortalamasını geçemedi. TÜİK kalibrasyonu bu sonuçtan sonra eklendi ([Son Test](docs/raporlar/Son%20Test.md)).

Tam yöntem ve bütün deneyler: [`docs/Yontem.md`](docs/Yontem.md).

## Repo düzeni

| Klasör | İçerik |
|---|---|
| `src/` | **Operasyonel kod.** İndirme betikleri (`*_indir.py`), özellik üretimi (`ozellik_uret.py`), model (`model_tahmin.py`, `model_arama.py`, `tuik_kalibrasyon.py`, `ilce_tahmin.py`, `model_kaydet.py`). Ayrıntı: [`src/README.md`](src/README.md) |
| `src/deneyler/` | Model deneyleri ve 2023–2025 son testi (operasyonel hatta kullanılmaz) |
| `tests/` | Sızıntı ve çıktı tutarlılığı testleri |
| `data/model/` | **Sonuçlar:** güncel tahminler, doğrulama, eğitilmiş modeller (`egitilmis/`), v1 yedeği (`donmus/v1/`), deney çıktıları (`v2/`) |
| `data/processed/`, `data/il17/` | TÜİK MEDAS paneli (352 birim), 17 il / 123 birim kesiti, zeytinlik uydu indeksleri |
| `data/weather/`, `data/terraclimate/`, `data/indices/` | Hava, kuraklık ve iklim indeksleri |
| `data/ndvi/`, `data/modis/` | MODIS uydu verileri |
| `data/raw/` | TÜİK resmi tahmin serisi (`tuik_tahmin/`), FAOSTAT (`fao/`), CMIP6 (`cckp_cmip6/`) |
| `data/hazir/`, `sql/` | Hazır veri paketi (CSV ve PostgreSQL), örnek sorgular |
| `scripts/earth_engine/` | Google Earth Engine betiği (zeytinlik maskeli uydu indeksleri) |
| `docs/` | Yöntem, rehberler, çalışma raporları, figürler: [`docs/README.md`](docs/README.md) |
| `.github/workflows/` | Günlük güncelleme (`hava_verisi.yml`) |

## Veri kaynakları ve atıf

Veri dosyaları kendi kaynaklarının koşullarına tabidir; bu verileri kullanırken aşağıdaki kaynakları göster.

| Kaynak | Repodaki yer | Koşul |
|---|---|---|
| [TÜİK](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari) MEDAS ve Bitkisel Üretim bültenleri | `data/processed/`, `data/il17/`, `data/raw/tuik_tahmin/` | Kaynak gösterilerek izinsiz yeniden kullanılabilir |
| [NASA POWER](https://power.larc.nasa.gov/) | `data/weather/nasa_power*` | CC BY 4.0 |
| [Open-Meteo](https://open-meteo.com/en/licence): ERA5-Land, ERA5 (Copernicus C3S) ve ECMWF SEAS5 | `data/weather/openmeteo/` | CC BY 4.0 |
| TerraClimate ([Abatzoglou ve diğ., 2018](https://doi.org/10.1038/sdata.2017.191)) | `data/terraclimate/` | CC0 |
| MODIS [MOD13Q1](https://doi.org/10.5067/MODIS/MOD13Q1.061), [MOD11A2](https://doi.org/10.5067/MODIS/MOD11A2.061), [MOD17A3HGF](https://doi.org/10.5067/MODIS/MOD17A3HGF.061) v061 (NASA LP DAAC, ORNL DAAC servisi) | `data/ndvi/`, `data/modis/` | Kullanım ve yeniden dağıtım kısıtı yok |
| NOAA CPC ve PSL iklim indeksleri | `data/indices/` | Kamu malı (ABD) |
| [FAOSTAT](https://www.fao.org/contact-us/terms/db-terms-of-use) | `data/raw/fao/` | CC BY 4.0 |
| Dünya Bankası [CCKP](https://climateknowledgeportal.worldbank.org/), CMIP6 | `data/raw/cckp_cmip6/` | CC BY 4.0 |
| USGS Landsat 8/9, Copernicus Sentinel-2, CORINE 2018 (Google Earth Engine) | `data/processed/uydu_zeytinlik_aylik.csv.gz` | Açık; Copernicus atfı gerekir |
| [geoBoundaries](https://www.geoboundaries.org/) ([Runfola ve diğ., 2020](https://doi.org/10.1371/journal.pone.0231866)), © OpenStreetMap katkıcıları | `data/geo/`, `docs/harita/` | İlçe sınırları ODbL 1.0, il sınırları CC BY-SA 2.0 |
| [GeoNames](https://www.geonames.org/) | `data/points/` | CC BY 4.0 |
| [SoilGrids](https://docs.isric.org/globaldata/soilgrids/), [Mapzen Terrain](https://github.com/tilezen/joerd/blob/master/docs/attribution.md), [FMI polen yeniden analizi](https://doi.org/10.1038/s41597-024-03686-2) | `sql/09_hazir_veri_postgresql.sql.gz` | CC BY 4.0; Mapzen için kendi atıf listesi |
| UZZK ve IOC rekolte rakamları | `data/raw/tuik_tahmin/` | Kaynak bağlantısıyla alıntılanan rakamlar |

- Weather data by [Open-Meteo.com](https://open-meteo.com/).
- Contains modified Copernicus Climate Change Service information (2026) and modified Copernicus Sentinel data (2019–2026). Neither the European Commission nor ECMWF is responsible for any use that may be made of this information or data.
- Dosyalar kaynak verilerin birleştirilmiş, özetlenmiş ya da birimlere dağıtılmış hâlidir.
- Earth Engine'in ilçe tabloları FAO GAUL sınırlarını taşıdığı için repoda yoktur. Yeniden üretme: [Earth Engine Rehberi](docs/rehberler/Earth%20Engine%20Rehberi.md).

Kaynakça: [`docs/Yontem.md`](docs/Yontem.md#kaynaklar).

## Rapor ve atıf

Z. Taşçı ve A. Yaramış, "District-Level Olive Yield and Harvest Forecasting in Türkiye Using Open Agro-Climatic Data and Machine Learning," EE4197 Engineering Project Report, Department of Electrical and Electronics Engineering, Marmara University, Istanbul, December 2026.

Makine tarafından okunabilir atıf: [`CITATION.cff`](CITATION.cff). Raporun dayandığı sürümler:

| Rapor | Referans | İçerik |
|---|---|---|
| §4.3 | [`v1.0`](https://github.com/Apollous1592/olivecast-tr/releases/tag/v1.0) | Raporun dayandığı halka açık kod ve veri sürümü |
| §6.5 | `1b578c0` (özel geliştirme deposu) | TÜİK kesin rakamları öncesi kaydedilmiş 2026 ilçe tahminleri (4.12.2026) |

Bu depo halka açık `v1.0` sürümü olarak temiz başlangıçla yayımlanmıştır; üçüncü taraf telifli dosyalar, yeniden dağıtımı sınırlı ham tablolar ve kişisel veri içeren belgeler halka açık sürümün dışında bırakılmıştır.

## Gelecek çalışma

2026 ilçe skorlaması: TÜİK'in 2026 kesin ilçe tabloları MEDAS'ta yayımlandığında, 4 Aralık 2026'da kaydedilen 2026 ilçe tahminleri bu verilerle değerlendirilebilir.

## Lisans

Kod ve belgeler [MIT lisansı](LICENSE) altındadır. Veri dosyaları bu lisansın dışındadır ve yukarıdaki tabloda yazan koşullara tabidir.
