# Yöntem (Materyal ve Yöntem taslağı)

Bu not, OliveCast-TR çalışmasının yöntemini makaledeki "Materyal ve Yöntem" bölümüne aktarılacak sırayla ve yeniden üretilebilir ayrıntıda belgeler. Her adımın yanında onu uygulayan kod dosyası verilmiştir. Sayısal sonuçlar `docs/raporlar/Gece Calismasi Raporu.md` ve `data/model/` altındadır.

---

## 1. Çalışma alanı ve analiz birimi

**1.1 Kapsam.** Türkiye zeytin üretiminin yaklaşık %98'ini sağlayan 17 il seçilmiştir. Bu illerde il içi üretim payı %2'nin altında kalan ilçeler elenmiş, geriye 123 analiz birimi kalmıştır. Sınır değişikliği nedeniyle birleştirilen ilçeler (örneğin Aydın Merkez–Efeler) tek birim olarak ele alınmış ve kendi `birim_id` değerini korumuştur.
- Kod: `src/tuik_medas_duzenle.py`, `src/birim_esle.py`.
- Seçim tablosu: `data/il17/birim_secim.csv`.

**1.2 Geniş eğitim kümesi.** TÜİK MEDAS'ın tam panelindeki 352 birim modelin eğitiminde kullanılmıştır. Değerlendirme yalnızca 17 ilin 123 biriminde yapılmıştır. Gerekçe şudur: veri setinde yalnızca 22 bağımsız hasat yılı bulunduğundan sınırlayıcı etken satır sayısıdır. Ek birimler, modelin hava ve verim ilişkisini daha geniş bir iklim çeşitliliğinden öğrenmesini sağlar (bkz. 5.4).
- Kod: `src/model_tahmin.py --genis`.

**1.3 Birim koordinatları.** İlk 123 birim için mevcut koordinatlar kullanılmıştır: GeoNames ilçe merkezi, birleşik birimlerde elle seçilen merkez. Ek 229 birim GeoNames TR dökümünden il içinde ad eşlemesiyle konumlandırılmıştır. Öncelik sırası şöyledir:
1. "Merkez" ilçelerde PPLA (il merkezi).
2. PPLA2 (ilçe merkezi).
3. ADM2.
4. En kalabalık PPL.

Birleşik birimlerde üye ilçelerin ortalaması alınmıştır. Yöntem mevcut 123 noktaya uygulandığında medyan konum farkı 0 km çıkmıştır.
- Kod: `src/nokta_genislet.py`.
- Çıktı: `data/points/zeytin_tum_noktalar.csv`.

## 2. Hedef değişken

**2.1 Tanım.** Hedef değişken, birim ve hasat yılı başına meyve veren ağaç başına verimdir (kg/ağaç):

$$y_{b,Y} = \frac{1000 \cdot \text{Üretim}_{b,Y}\ (\text{ton})}{\text{Meyve veren ağaç}_{b,Y}}$$

Üretim olarak TÜİK'in "toplam" türü (yağlık + sofralık) kullanılmıştır. Türler ayrı örnek olarak çoğaltılmamıştır.

**2.2 Üretim tahmini.** Üretim tahmini, verim tahmininin tahmin anında bilinen son ağaç sayısıyla çarpılmasıyla elde edilir:

$$\hat{\text{Üretim}}_{b,Y} = \hat y_{b,Y}\cdot \text{Ağaç}_{b,Y-h} / 1000$$

**2.3 Dönemler.** Hasat yılları 2004–2025'tir. v1'de model seçimi ve doğrulama 2012–2022 yıllarında yapılmış, 2023–2025 son test için kilitli tutulmuştur (bkz. 8b). Son test açıldıktan sonra v2'de seçim ve doğrulama 2012–2025'i kapsar; 2023–2025 artık bağımsız değildir. Bağımsız ölçüt 2026 hasadıdır (TÜİK kesin verisi, 25.12.2026).

## 3. Veri kaynakları

| Kaynak | Değişkenler | Çözünürlük | Dönem | Kod |
|---|---|---|---|---|
| FAOSTAT QCL (Olives, Türkiye) | Ulusal üretim, alan, verim | Ulusal, yıllık | 1961–2024 | `data/raw/fao/` |
| TÜİK MEDAS bitkisel üretim | Üretim, meyve veren / vermeyen ağaç | İlçe, yıllık | 2004–2025 | `tuik_medas_duzenle.py` |
| NASA POWER (MERRA-2/CERES) | T2M, Tmax, Tmin, yağış, radyasyon, nem, rüzgâr, toprak ıslaklığı | ~0,5°, günlük | 2003-10 → | `nasa_power_indir.py` |
| NASA POWER ek | Özgül nem, çiy noktası, uzun dalga radyasyon, profil toprak ıslaklığı, ET | ~0,5°, günlük | 2003-10 → | `nasa_power_ek_indir.py` |
| TerraClimate (Abatzoglou ve diğ., 2018) | Su açığı, AET, PET, toprak suyu, PDSI, VPD | ~4 km, aylık | 1981–2025 | `terraclimate_indir.py` |
| MODIS MOD13Q1 v061 (Didan, 2021) | NDVI, NIR, SWIR2 | 250 m, 16 günlük | 2003 → | `ndvi_indir.py`, `modis_ek_indir.py` |
| MODIS MOD11A2 v061 | Gündüz/gece yüzey sıcaklığı (LST) | 1 km, 8 günlük | 2003 → | `modis_ek_indir.py` |
| MODIS MOD17A3HGF v061 | Net birincil üretim (NPP) | 500 m, yıllık | 2003 → | `modis_ek_indir.py` |
| NOAA CPC / PSL | NAO, EA, EA/WR, SCA, POL, Niño 3.4 | Aylık indeks | 1990 → | `iklim_indeks_indir.py` |
| TÜİK Bitkisel Üretim 1. ve 2. Tahmini, kesin veri; UZZK, IOC | Ulusal zeytin üretimi tahmini ve yayın tarihi | Ulusal | 2010–2026 | `data/raw/tuik_tahmin/`, `tuik_kalibrasyon.py` |
| Landsat 8/9 C2 L2, Sentinel-2 SR (Google Earth Engine), CORINE 2018 zeytinlik maskesi | NDVI, NDMI, parlaklık (+ S2'de NDRE), aylık | GAUL ilçesi (111) | L8 2015–2026, S2 2019–2026 | `scripts/earth_engine/zeytin_uydu.js`, `uydu_ozellik.py`; repoda birim düzeyinde türetilmiş tablo: `data/processed/uydu_zeytinlik_aylik.csv.gz` |
| ECMWF SEAS5 (Open-Meteo) | 51 üye günlük tahmin (217 gün); 6 aylık anomaliler | ~36 km | Güncel | `hava_veri_indir.py` |
| ERA5-Land (Muñoz-Sabater ve diğ., 2021; Open-Meteo arşivi, `models=era5_land`) | Günlük Tmax, Tmin, Tort | ~9 km (0,1°), günlük | 2003-10 → 2026-10-06 | `hava_veri_indir.py` |
| ERA5 (Hersbach ve diğ., 2020; Open-Meteo arşivi, `models=era5`) | Günlük yağış, FAO-56 Penman–Monteith ET0, kısa dalga radyasyon toplamı, en yüksek 10 m rüzgâr | ~25 km (0,25°), günlük | 2003-10 → 2026-10-06 | `hava_veri_indir.py` |

Uydu ürünleri ORNL DAAC MODIS Web Service üzerinden, her birim merkezinin ±2 km penceresinden indirilmiştir.

Open-Meteo geçmiş dosyası (`data/weather/openmeteo/hava_gunluk_gecmis.csv.gz`, 123 birim, ilçe merkezi noktası) iki modelden birleştirilmiştir. Open-Meteo arşiv API'si `models=era5_land` ile yağış, ET0, radyasyon ve rüzgârı `null` döndürür (30.11.2026'da sınandı); bu değişkenler aynı noktada `models=era5` ile ayrı istenir. Satırdaki `model_sicaklik` ve `model_yagis_et0_rad_ruzgar` sütunları kullanılan modeli, `indirme_durumu.json` içindeki `degisken_modeli` değişken–model eşlemesini yazar. ERA5 ET0'ı Open-Meteo'nun ERA5 alanlarından hesapladığı FAO-56 Penman–Monteith değeridir; NASA POWER aylık tablosundaki `et0_hs_mm` ise Hargreaves–Samani'dir. Aylık özette (`hava_aylik.csv`) yağış ve ET0 toplamı yalnız en az (ay günü − 1) geçerli gün varsa hesaplanır, aksi halde boştur; `yagis_eksik_orani` ve `et0_eksik_orani` eksik gün payını verir. Bu dosya model özelliklerine girmez (operasyonel hava özellikleri NASA POWER'dandır); teşhis ve karşılaştırma içindir.

## 4. Ön işleme ve özellik üretimi

**4.1 Aylık özetler** (`nasa_power_indir.aylik`). Günlük NASA verisinden ay bazında şu değerler hesaplanmıştır:
- ortalamalar (T, Tmax, Tmin, radyasyon, toprak ıslaklığı) ve toplamlar (yağış);
- don günü (Tmin < 0 °C) ve sıcak gün sayıları (Tmax ≥ 30 / 35 °C);
- Hargreaves–Samani referans evapotranspirasyonu:
  $ET_0 = 0.0023 \cdot 0.408 \cdot R_a (T+17.8)\sqrt{T_{max}-T_{min}}$.
  Burada $R_a$, FAO-56 denklem 21 ile hesaplanan atmosfer dışı radyasyondur.
- su açığı ($P - ET_0$) ve büyüme derece-günü ($\sum \max(0, T-10)$);
- soğuklama göstergeleri: ortalama sıcaklığı ≤ 7,2 / 12,5 °C olan gün sayısı ve 7,2 °C altında geçen saat. Saat, günlük sıcaklığın Tmin ile Tmax arasında sinüs eğrisi izlediği varsayımıyla hesaplanmıştır (Linvill, 1990): eşik $T_e$ için $h = \frac{24}{\pi}\arccos\left(\frac{T_{max}+T_{min}-2T_e}{T_{max}-T_{min}}\right)$.

Yalnızca en az (ay günü − 1) geçerli günü olan aylar "gözlenmiş" sayılmıştır.

**4.2 SPEI** (`terraclimate_indir.spei`). Su dengesi $D = P - PET$ (TerraClimate) için k = 1, 3, 6 ve 12 aylık kayan toplamlar alınmıştır. Her birim ve takvim ayı için 1981–2010 referans döneminde üç parametreli log-lojistik dağılım, olasılık ağırlıklı momentlerle (PWM) uydurulmuştur (Vicente-Serrano ve diğ., 2010). Elde edilen olasılıklar standart normale dönüştürülmüştür. Kurak aylarda D dağılımı çok dar kaldığından, aşırı z değerleri yaygın uygulamaya uygun olarak ±3 ile sınırlandırılmıştır.

**4.3 NDVI ve nem indeksi** (`ndvi_indir.py`, `modis_ek_indir.py`). İlçe merkezi kentsel olduğu için pencerenin tamamı yerine "zeytin benzeri" pikseller seçilmiştir. Seçim ölçütleri:
- uzun dönem ortalama NDVI 0,2–0,6 arasında olmalı;
- aylık klimatoloji genliği (mevsimsel salınım) adaylar içinde medyanın altında kalmalı. Bu ölçüt her zaman yeşil kalan çok yıllık örtüyü seçer, tek yıllık tarlaları ve yapılaşmış alanı dışarıda bırakır.

Maske birim başına bir kez ve tam seriden hesaplanır.
- **Nem indeksi:** $(NIR - SWIR_2)/(NIR + SWIR_2)$, aynı maskeyle hesaplanmıştır.
- **LST:** penceredeki geçerli piksellerin ortalaması.
- **Sınırlılık:** MODIS QA bitleri uygulanmamış, yalnızca dolgu ve geçerli aralık dışı değerler atılmıştır.

**4.4 Tahmin tarihi (kesim) ve sızıntısız doldurma** (`ozellik_uret.py`). Her hedef yıl Y için aylar şu indeksle numaralandırılmıştır:

$$m = (\text{yıl} - Y)\cdot 12 + \text{ay}$$

Bu indekste Haziran (Y−1) = −6, Ocak (Y) = 1, Ekim (Y) = 10'dur. Tahmin tarihi bir *kesim* κ ile tanımlanır: m < κ olan aylar gözlenmiş kabul edilir. Gözlenmemiş aylar (m ≥ κ) iki yoldan biriyle doldurulur:
- **Geçmiş doğrulamada:** birimin aynı takvim ayı için *yalnızca önceki yılların* ortalamasıyla (genişleyen klimatoloji). Böylece gelecek bilgisi sızmaz.
- **Operasyonel tahminde:** ECMWF SEAS5 senaryolarıyla (bkz. 4.5).

Değerlendirilen kesimler: 1 Ekim ve 1 Kasım (Y−1), 1 Mart, 1 Haziran, 1 Eylül, 1 Ekim ve 1 Kasım (Y).

**4.5 Mevsimsel senaryolar: delta yöntemi** (`ozellik_uret.senaryo_aylik`). Her gelecek ay için birimin geçmiş yıllardaki günlük verisi kaydırılmış, ardından aylık özetler yeniden hesaplanıp yıllar üzerinden ortalanmıştır:
- Sıcaklıklar: $T' = T + \Delta T$.
- Yağış: $P' = P\cdot r$.
- Radyasyon ve toprak nemi: anomali eklenmiştir.

$\Delta T$ ve r, ECMWF'nin kendi hindcast iklimine göre verdiği aylık anomalilerden alınmıştır. Bu, model sapmasını ortadan kaldırır. 51 üyenin her biri için üye ortalaması ile topluluk ortalaması arasındaki fark anomaliye eklenmiş, böylece 51 senaryo elde edilmiştir.

**4.6 Dönem özellikleri.** Özellikler zeytin fenolojisine göre tanımlanan dönemlerde toplanmıştır:
- önceki yaz (Haz–Ağu, Y−1; çiçek tomurcuğu oluşumu) ve önceki sonbahar (Eyl–Eki, Y−1);
- kış (Kas Y−1 – Şub Y; soğuklama);
- Mart;
- çiçeklenme (Nis–May);
- yaz (Haz–Ağu; çekirdek sertleşmesi ve sıcak stresi);
- sonbahar (Eyl–Eki; yağ birikimi);
- su yılı (Eki Y−1 – Eyl Y).

Literatürden alınan ek özellikler:
- sonbahar, Ağustos ve Şubat minimum sıcaklığı ile Ağustos ve Aralık yağışı (Jaén ve Bailén çalışmaları);
- soğuklama saati (Aydın için ~818 saat soğuklama ihtiyacı bildirilmiştir; Çolakoğlu ve Tunalıoğlu, 2010);
- Şubat SPEI-6, Mayıs ve Ağustos SPEI-3, Eylül SPEI-12.

Her özellik için ayrıca bir anomali sürümü (`_an`) üretilmiştir: değer eksi aynı özelliğin yalnızca klimatolojiyle hesaplanmış değeri. Bu, birimler arası iklim farklarını ayırır ve sızıntı içermez.

**4.7 Gecikmeli verim (var/yok yılı).** Gecikme özellikleri $y_{b,Y-h}, y_{b,Y-h-1}, y_{b,Y-h-2}$ ve bunların ortalaması (ort3) ile $\log(1+\text{Ağaç}_{b,Y-h})$'dir. TÜİK ilçe verisinin Y−1 yılı için ilkbaharda yayımlandığı varsayılmıştır: κ ≤ 4 ise h = 2, aksi halde h = 1. Bu varsayım doğrulanmamıştır (bkz. 8). Kategorik il kodu ve yıl da modele eklenmiştir.

## 5. Model

**5.1 Algoritmalar.** İki gradyan artırmalı karar ağacı yöntemi kullanılmıştır: scikit-learn `HistGradientBoostingRegressor` (HGB, il kodu kategorik) ve XGBoost `XGBRegressor` (`tree_method="hist"`). Rastgelelik tohumu 42'dir.

**5.2 Doğrulama tasarımı.** Genişleyen pencere kullanılmıştır: her doğrulama yılı Y ∈ {2012, …, 2022} için model yalnızca Y'den önceki yıllarla (2006 ≤ yıl < Y) eğitilmiş, Y yılının 123 birimi tahmin edilmiştir. Aynı yılın birimleri hiçbir zaman eğitim ve test arasında bölünmemiş, rastgele satır bölmesi yapılmamıştır.

**5.3 Başarı ölçütleri.**
- Üretim ağırlıklı ortalama mutlak yüzde hata: $\text{wMAPE} = \sum_i w_i |y_i - \hat y_i| / \sum_i w_i y_i$, burada $w_i$ birimin o yılki üretimidir.
- Karar ölçüsü yıl bazlı wMAPE'nin ortalamasıdır. Toplu wMAPE yanında raporlanmıştır.
- 17 il toplam üretimi için yıllık mutlak yüzde hata $|\hat U_Y / U_Y - 1|$ (ortalama ve medyan).
- Proje yol haritasındaki 2016–2022 bölmesi için de ayrıca raporlanmıştır.

Karşılaştırma modelleri: geçen yılın verimi (naive) ve son 3 yıl ortalaması (ort3).

**5.4 Model araması** (`model_arama.py`). Arama iki aşamada yapılmıştır:
- **A. Hiperparametre.** HGB ızgarası şu değerlerden oluşur: öğrenme hızı {0,03; 0,06; 0,1}, yaprak sayısı {7, 15, 31}, yaprak başına en az örnek {20, 40, 80}, L2 {0, 1, 10}, iterasyon {100, 250, 500}. Bu ızgaradan rastgele 30 aday seçilmiştir. XGBoost için 30 rastgele aday üretilmiştir: öğrenme hızı {0,02; 0,04; 0,08}, derinlik {2, 3, 4, 6}, `min_child_weight` {5, 20, 50}, alt örnekleme ve sütun oranı {0,4–1,0}, λ {0, 1, 10}, ağaç sayısı {150, 300, 600}. Adaylar "gecikme + hava" özellik setiyle, iki temsilci kesimde (1 Kasım Y−1 ve 1 Haziran) değerlendirilmiştir.
- **B. Seçim.** Her motorun en iyi 3 adayı × 5 özellik seti (gecikme; +hava; +tüm kaynaklar; yalnız su değişkenleri; +il/Türkiye senkronu) × 7 kesim karşılaştırılmıştır. Ayrıca en iyi HGB ve XGB tahminlerinin aritmetik ortalaması (topluluk) denenmiştir.

Her kesimde yıl ortalamalı wMAPE'si en düşük yapılandırma seçilmiştir. Sonuç:
- 1 Haziran ve sonrası: gecikme + hava, XGBoost (öğrenme hızı 0,02; derinlik 3; 150 ağaç; sütun oranı 0,7).
- Daha erken kesimler: HGB + XGB topluluğu.

**5.5 Eğitim ağırlığı ve kayıp fonksiyonu.** İki ağırlıklandırma denenmiştir: karekök(ağaç sayısı) ağırlığı ve küçük birimleri (< 2.000 ağaç) dışlamak. İkisi de doğrulama hatasını artırdığı için tüm satırlar eşit ağırlıkla kullanılmıştır.

Kare hata (L2) kaybı koşullu ortalamayı tahmin eder. Verim dağılımı sağa çarpık olduğu için bu, tipik yıllarda toplam üretimin sistematik olarak fazla tahmin edilmesine yol açmıştır: gerçek/tahmin oranının medyanı ≈ 0,85–0,93. Mutlak hata (L1) kaybı ise koşullu medyanı tahmin eder ve wMAPE'nin mutlak hata yapısıyla uyumludur. 1 Haziran ve sonraki kesimlerde L1 kaybı:
- birim wMAPE'yi biraz kötüleştirmiştir: 0,343–0,346'dan 0,354–0,357'ye;
- 17 il toplam hatasının yıllık medyanını iyileştirmiştir: %16–18'den %13'e (ort3: %16).

Çalışmanın birincil çıktısı il ve ülke rekoltesi olduğundan operasyonel model L1 kaybıyla kurulmuştur (`--kayip l1`). Erken kesimlerde L1 fayda sağlamadığından seçim otomatik olarak L2 gecikme modeline döner.

## 6. Belirsizlik aralıkları

Aralık iki kaynağı birleştirir:
1. **Hava belirsizliği:** 51 ECMWF üyesiyle elde edilen tahminlerin dağılımı.
2. **Model belirsizliği:** doğrulama yıllarında aynı toplama düzeyindeki gerçek/tahmin oranları.

İl ve toplam düzeyinde her senaryo toplamı her oranla çarpılmış ve elde edilen karışımın 5. ve 95. yüzdelikleri alınmıştır. Yüzdelikler bir-yıl-dışarıda testiyle kalibre edilmiştir: her doğrulama yılı için aralık diğer yılların oranlarından kurulmuş, gerçek değerin bu aralığa düştüğü yıl sayılmıştır.
- P10–P90 yalnızca 7/11 yılı kapsamıştır.
- P5–P95 8–9/11 yılı kapsamıştır (~%80 hedefi). Kullanılan aralık budur.

Kod: `model_tahmin.operasyonel`, `dogrulama_ozeti.py`.

**Kaçırılan yıllar ve rejime koşullu aralık (`src/deneyler/v3_aralik.py`).** 17 il toplamında bir-yıl-dışarıda P5–P95 aralığı aşağıdaki yılları kaçırmıştır:
- **TÜİK öncesi kesimler** (1 Ekim Y−1 – 1 Mart): Her kesimde aynı yıllar, 2022, 2023 ve 2024. Hepsi sert rejim yılıdır ve iki yönlüdür: gerçek/tahmin oranı 2022 ve 2024'te ≈2,0, 2023'te ≈0,8'dir. Aralık ise ≈0,82–1,60'tır.
- **TÜİK 1. tahminiyle kalibre edilen kesimler:** 2018, 2022 ve 2023. Bunlar TÜİK 1. tahmininin kendi büyük hatalarının olduğu yıllardır.

Ulusal oynaklık kalıcıdır: |Δlog P| öz-korelasyonu 1963–2025'te +0,79, 2004–2025'te +0,61'dir. Ancak bilinen son ulusal değişimin büyüklüğü modelin toplam hatasıyla zayıf ilişkilidir (ρ = 0,01–0,44, n = 14). Hatayı bu oynaklıkla ölçekleyen aralık (z = e/σ_Y), sert rejim yıllarını kapsamış, ama sakin yıllarda (2014–2017) fazla daralıp onları kaçırmıştır. Winkler skoru (α = 0,10) altı kesimin beşinde kötüleşmiş, yalnız 1 Ekim (Y−1)'de 1,80'den 1,64'e iyileşmiştir. İkisinin genişini almak 14/14 kapsar, ama aralığı 2–2,5 kat genişletir. Bu nedenle aralık kurulumu değiştirilmemiştir. Aralıklar rejim değişimini hesaba katmaz: sert rejim yıllarında gerçek değer aralığın dışına düşebilir. Bu sınırlılık raporlanır.

## 7. Açıklanabilirlik

Seçilen XGBoost modeli 2006–2022 verisiyle yeniden eğitilmiş, ardından 123 birim için ağaç tabanlı SHAP katkıları hesaplanmıştır (`pred_contribs`; Lundberg ve diğ., 2020). Özellikler ortalama |SHAP| değerine göre sıralanmıştır (kod: `onem_analizi.py`; çıktı: `data/model/ozellik_onemi.csv`).

## 8. Varsayımlar ve sınırlılıklar
1. **TÜİK yayın takvimi:** Y−1 verisinin ilkbaharda yayımlandığı varsayımı doğrulanmamıştır. Hazır veri paketi daha temkinli olarak Y−2 kullanır.
2. **Geriye dönük benzetim:** Hava ve uydu verilerinin tarihsel yayın sürümleri arşivlenmemiştir. Doğrulama gerçek zamanlı bir tahmin denemesi değil, geriye dönük bir benzetimdir.
3. **Mevsimsel tahmin geçmişi yok:** Geçmiş yıllar için mevsimsel tahmin arşivi bulunmadığından doğrulamada gelecek aylar klimatolojiyle doldurulmuştur. Bu, operasyonel tahminin doğruluğunu temkinli tarafta tahmin eder.
4. **Seçim yanlılığı:** 60 aday üzerinde seçim yapılmıştır (v1'de 11, v2'de 14 doğrulama yılı). Doğrulama skorları bu nedenle iyimser olabilir; gerçek performans 2023–2025 son testinde belirgin biçimde düşük çıkmıştır (bkz. 8b).
5. **Kapsam:** 17 il ve 123 birim, tüm tarihsel üretime bakılarak seçilmiştir. Sonuçlar ülkenin tamamına genellenemez.
6. **Sulama ve polen yok:** İlçelerin sulanan zeytinlik oranı ve atmosferik polen ölçümü modelde yoktur. Sulama verim düzeyini ve su stresine duyarlılığı değiştirir (Özaltaş, 2008). Polen, Türkiye'de verimle güçlü ilişki gösterse de (Kemalpaşa, 2020–2022, r = 0,95) yalnızca üç yıllık tek noktalı seri vardır (Özaltaş, 2024); bölgesel model için kullanılabilir değildir.
7. **Uydu verisinin temsili:** Uydu özellikleri ilçe merkezi çevresindeki 4×4 km pencereyi temsil eder, ilçenin tüm zeytinliklerini değil.
8. **Hedef değişken idari bir tahmindir.** TÜİK ilçe zeytin üretimi ve ağaç sayısı ölçüm değil, il ve ilçe tarım müdürlüklerinin idari kayıtlara (ÇKS vb.) ve teknik personelin gözlemine dayanarak İstatistik Bilgi Sistemi'ne girdiği tahminlerdir. Bu bilgi Tarım ve Orman Bakanlığı istatistik metaverisine dayanır (istatistik.tarimorman.gov.tr, Sayfa/Detay/2347); sayfa 14.12.2026'da erişilemediği için doğrudan teyit edilmemiştir. Metaveri ilçe değerlerinin il tahmininden dağıtıldığını söylemez. Yani ilçeler arası dağıtım hatası yalnızca bir dağıtım artefaktı olarak açıklanamaz, ama raporlama gürültüsü de içerir. 2015 öncesinde verimin bir önceki yılla aynı bildirildiği ilçe-yıl oranının yüksek olması bu niteliğe işaret eder.

## 8b. Son test (2023–2025), model v1
Seçili model (L1, geniş eğitim) 13.10.2026'da donduruldu (`data/model/donmus/v1/`, commit `3539ee0`) ve `src/deneyler/son_test.py` ile o güne kadar hiçbir kararda kullanılmamış 2023–2025 yıllarında, doğrulamadaki genişleyen pencereyle sınandı. Tablolar: `docs/raporlar/Son Test.md`.

**Sonuç.** Model test yıllarında basit ölçütleri geçemedi. Birim wMAPE 0,48–0,50 (doğrulamada 0,35–0,37). Aynı yıllarda son 3 yılın ortalaması 0,42–0,44, hasattan önceki ekim–mart kesimlerinde bilinen son yılın (Y−2) verimi 0,37 verdi. 17 il toplamında hata, 1 Kasım (Y−1) kesiminde 2023 için +%40, 2024 için −%51, 2025 için −%7'dir.

**Neden.** 17 ilin ortalama verimi 2010–2021 arasında 8–15 kg/ağaç bandındaydı. 2022'de 18,7, 2024'te 22,3 kg/ağaçla eğitim aralığının dışına çıktı ve aradaki 2023 (9,1) ile birlikte çok güçlü bir iki yıllık periyodisite oluştu. Ağaç tabanlı modeller (HGB, XGBoost) eğitimde görülen hedef aralığının dışına tahmin üretemez ve ortalamaya çeker. 2024'ü yarı düzeyinde tahmin etmesinin, 2023'ü ise fazla tahmin etmesinin ana nedeni budur. Aynı rejimde iki yıl önceki verim faz olarak doğru olduğundan Y−2 naif tahmini daha iyi sonuç vermiştir.

**Değerlendirmenin sınırı.** Bu sonuçtan sonra 2023–2025'e bakılarak yapılan değişikliklerin bu yıllardaki skoru iyimser olacaktır. Bundan sonraki sürümler için bağımsız ölçüt 2026 hasadıdır (TÜİK, 2027 ilkbaharı). v1'in test skoru makalede değiştirilmeden raporlanır.

## 8c. Model v2
v1'in son testteki başarısızlığından sonra (8b) aynı rolling-origin düzeninde (2012–2025, eğitim yıl < Y) şu varyantlar denendi. Seçim, 2024 hariç yıl ortalaması birim wMAPE ile yapıldı. 2023–2025 artık bağımsız olmadığından skorlar iyimserdir.

| Deneme | Betik | 1 Kasım (Y−1) | 1 Haziran | Sonuç |
|---|---|---|---|---|
| v1 (L2 / L1) | — | 0,352 / 0,357 | 0,351 / 0,361 | Referans |
| Oransal hedef: çapa ort3, son 4 yıl, aynı faz (Y−2, Y−4) | `v2_deney.py` | 0,362–0,385 | 0,377–0,401 | Daha kötü |
| İki yıllık periyodisite özellikleri (birim, il, Türkiye fazı) | `v2_deney.py` | 0,349 | 0,357 | Etkisiz |
| Önceki yılın çiçeklenme anomalisi (Nis–May Y−1) | `v2_deney.py` | **0,347** | 0,354 | Küçük kazanç (yalnız Y−1) |
| Log ölçekli Ridge, Ridge + XGBoost artığı | `v2_nn.py` | 0,375–0,393 | 0,488–0,491 | Daha kötü |
| Sinir ağı (PyTorch; birim/il gömme, MLP, L1, 3 tohum) | `v2_nn.py` | 0,400–0,427 | 0,433–0,445 | Daha kötü |
| Yakınlık ağırlığı (yarı ömür 2–8 yıl) | — | 0,356–0,369 | 0,352–0,376 | Etkisiz |
| Havanın ağırlığını artırma: artık modeli ve XGBoost özellik ağırlığı ×3/×10 | `v2_hava.py` | 0,356–0,414 | 0,352–0,412 | Daha kötü |
| GDD tabanlı dinamik çiçeklenme penceresi (±7 gün; sıcak, kuru, yağışlı gün, nem, radyasyon, rüzgâr, çiçeklenme tarihi sapması) | `v2_fenoloji.py` | — | 0,357 (kalibrasyonlu 0,335) | Etkisiz |
| Huber kaybı (XGBoost pseudo-Huber, eğim 2 ve 5) | `v2_fenoloji.py` | — | 0,360–0,372 (kalibrasyonlu 0,330–0,337) | Tutarsız: 1 Haziran'da −0,006, 1 Ekim'de +0,004; reddedildi |
| Çekirdek özellik seti: gecikmeler + kış soğuklaması + çiçeklenme sıcaklığı (15 özellik); geniş: + yaz kuraklığı ve yağış (25) | `v2_secim.py` | 0,357 / 0,355 | 0,359 / 0,358 | 87 özellikle eşdeğer; hava değişkenlerinin çoğu gürültü, kazanç yok |
| Daha sıkı düzenlileştirme (daha sığ ağaç, daha büyük yaprak) | `v2_secim.py` | 0,362 | 0,358 | Daha kötü |
| Uç yıllara örneklem ağırlığı (1 + abs(log(verim/ort3))) | `v2_secim.py` | 0,368 | 0,370 | Daha kötü (normal yıllar bozuluyor) |
| Genç ağaç payı ve ağaç sayısı büyümesi; bağıl nem (kış, çiçeklenme, yaz, önceki çiçeklenme) | `v2_secim.py` | 0,358 | 0,358–0,359 | Etkisiz |
| Random Forest; seçili model + Random Forest ortalaması | `v2_secim.py` | 0,353 / 0,353 | 0,354 / 0,353 | Tutarlı ama eşiğin altında (2024 hariç, TÜİK kalibrasyonlu: −0,002 ile −0,005); 1 Kasım'da toplam hata %20,2'den %21,3'e çıkıyor. Reddedildi; bir sonraki sürüm için aday |
| Zeytinlik maskeli Landsat 8/9 indeksleri (GEE, CORINE 223; NDVI, NDMI, parlaklık; ilkbahar, çiçeklenme, yaz, sonbahar, önceki yaz; anomaliler) | `v2_uydu.py` | 0,357 | 0,359–0,360 (kalibrasyonlu 0,335–0,336) | Etkisiz (±0,002). Seri 2015'te başlıyor, birimlerin ~%70'ini (üretimin %85'ini) kapsıyor |
| Birim kişiliği: uzun dönem seviye, periyodisite genliği, faz düzeni, il içi göreli verim, beklenen faz (sızıntısız, genişleyen pencere) | `v3_birim.py` | 0,356 (−0,002 ± 0,001) | 0,359 (+0,001 ± 0,001) | Etkisiz; model bu bilgiyi gecikmelerden zaten çıkarıyor |
| Seçili model + Random Forest ortalaması (ikinci, bağımsız çalıştırma) | `v3_birim.py` | 0,353 (−0,005 ± 0,004) | 0,353 (−0,005 ± 0,004); kalibrasyonlu −0,003 ± 0,002 | Bütün kesimlerde aynı yönde, 14 yılın 8–11'inde iyi; eşiğin altında. Karar 2026 kesin verisine bırakıldı |
| **TÜİK kalibrasyonu** (1. tahmin; 1 Kasım'da 2. tahmin) | `v2_tuik.py` | — | **0,330** | Seçildi |
| TÜİK tahmini özellik olarak | `v2_tuik.py` | — | 0,355 | Etkisiz |

**Bulgular.**
1. **Rejim değişimi.** Birimlerin yıllık log verim değişiminin ortalaması (senkron var/yok yılı göstergesi) 2008–2022 arasında ±0,33'ü aşmamıştır. 2023, 2024 ve 2025'te sırasıyla −0,52, +0,68 ve −0,38 olmuştur. Ülke genelinde senkronize, eşi görülmemiş bir periyodisite oluşmuştur.
2. **Hava anomalileri.** 2023'te Nisan–Mayıs yağışı 115 mm (+1,5σ), radyasyon 19,7 MJ m⁻² (−2,8σ; kaydın en düşüğü) ve sıcaklık −1,0σ olmuştur. Bu soğuk, yağışlı ve bulutlu çiçeklenme, meyve tutumunun bozulmasıyla uyumludur. 2024'te kayıtların en sıcak kışı (+2,0σ) ve sıcak, güneşli bir çiçeklenme (+1,7σ) yaşanmıştır. Bir önceki yıl ürün taşımayan ağaçlarda rekor verim alınmıştır. 2005–2025'te çiçeklenme yağışı ile aynı yılın verim değişimi arasında r = −0,42, bir sonraki yılınki arasında r = +0,33 bulunmuştur. Ancak eğitim döneminde benzer uçta bir yıl bulunmadığından modeller bu ilişkiyi öğrenememiştir.
3. **Model yapısı sınır değildir.** Hedef dönüşümleri, doğrusal ve sinir ağı modelleri ile havanın ağırlığını zorlamak v1'i geçememiştir. Birim düzeyinde hava, periyodisite bilgisine göre gürültülü kalmaktadır. Kazanç ancak yeni bilgiyle sağlanmıştır.
4. **TÜİK resmi tahmini.** TÜİK 1. tahmini (Mayıs sonu) 2013–2025'te kesin rakamdan ortalama %21 sapmıştır (2018: +53, 2022: −41, 2023: +47, 2024: −23). 2. tahmini (Ekim sonu) ise %2,5 sapmıştır. Birim tahminleri, modelin ima ettiği ulusal değişim TÜİK'in değişimine eşitlenecek biçimde tek bir çarpanla ölçeklenmiştir (`tuik_kalibrasyon.py`). Bu yöntemde ulusal düzey TÜİK'ten, birimler arası dağılım modelden gelir. Sonuçlar:

| Tahmin tarihi | Yöntem | Birim wMAPE | 17 il toplamı 2023 / 2024 / 2025 |
|---|---|---|---|
| 1 Haziran | v1 | 0,351 | +72 / −47 / −9 |
| 1 Haziran | TÜİK oranı her birime uygulanırsa | 0,463 | +53 / −22 / −5 |
| 1 Haziran | v1 + TÜİK 1. tahmin kalibrasyonu | **0,330** | +54 / −22 / −6 |
| 1 Kasım | v1 + TÜİK 2. tahmin kalibrasyonu | **0,306** | −7 / −3 / +3 |

**Hava ve uydu neden ilçe düzeyinde katkı vermiyor?** 2016–2025 birim-yıl verisinde, verimin son 3 yıl ortalamasından log-sapmasıyla Spearman korelasyonu hesaplandı:
- **Tüm sapmayla:** Hava ve uydu anomalilerinde korelasyonlar zayıf ama sıfırdan farklı (|ρ| ≤ 0,18). Örnekler: yaz parlaklığı +0,18, yaz NDVI −0,15, kış yağışı +0,15, çiçeklenme yağışı −0,13.
- **İlin o yılki ortalama sapması çıkarılınca:** Bu korelasyonlar sıfıra iniyor (|ρ| ≤ 0,02). İl içinde sinyal taşıyan tek özellikler önceki yaz NDVI (+0,08) ve son verim / 3 yıl ortalaması (+0,12).

Yani hava ve uydu bilgisi bölgesel ve yıllık ortak dalgalanmayı taşır, birimler arasındaki farkı açıklamaz. Ortak dalgalanmayı TÜİK kalibrasyonu zaten belirlediği için, kalibrasyondan sonra bu değişkenlerin katkısı kalmamaktadır. Kalibrasyonsuz tahminde ise ~10 yıllık seriyle zayıf ilişkiler güvenilir öğrenilememektedir. Seçili modele uydu özellikleri eklendiğinde SHAP payları geçmiş verim %70, hava ve iklim %28, uydu %2 olmuştur. Bol yıllarda yaz NDVI'ının düşük olması, meyve yükünün vejetatif gelişimi bastırmasıyla uyumludur.

**Ulusal (makro) model ve ön kayıtlı hava testi.** FAOSTAT Türkiye zeytin serisi (1961–2024; 2010–2024'te TÜİK kesin verisiyle birebir aynı) incelendiğinde, 2022 sonrasındaki senkron ve sert var/yok yılı rejiminin 1990'larda da yaşandığı görülmüştür. 1994–2003 üretimi her yıl yaklaşık 0,5 ile 1,8 Mt arasında gidip gelmiştir. 2004–2021 görece sakin bir dönemdir.

1. **Yalnız geçmiş üretimle ulusal tahmin.** 2012–2025'te en iyi sonuç "iki yıl önceki üretim" tahminiyle alınmıştır (ortalama %18,6, medyan %14,8). Otoregresif modeller daha kötüdür (%20,7–28,3). Bu düzey, ilçe modelinin toplamı (%20,2) ve TÜİK 1. tahmini (~%21) ile benzerdir.
2. **Keşif taraması.** 2005–2025'te (n = 21) ~60 hava anomalisi, bu tahminin log-sapmasıyla tarandı. En güçlü ilişkiler Mart donu (ρ = +0,57), Mart sıcaklığı (−0,45) ve sonbahar Tmin (−0,37) çıkmıştır.
3. **Ön kayıt.** Beş hipotez (`docs/raporlar/Makro Hipotezler.md`), NASA POWER verisi 1981'e uzatılmadan önce kaydedilmiştir.
4. **Bağımsız test.** Hipotezler 1983–2004'te (n = 22) test edilmiştir. Hiçbiri tekrarlanmamıştır (ρ = −0,12 ile +0,15; Holm düzeltmesinden sonra 0/5).

Ulusal düzeyde hava, yalnız geçmiş üretime dayanan tahmine öngörü gücü katmamaktadır; keşif dönemindeki ilişkiler rastlantısaldır. TÜİK tahmini yokken (Ekim Y−1 – Mart) ilçe tahminlerini "iki yıl önceki üretim" ulusal tahminine kalibre etmek de sonucu kötüleştirmiştir: 2024 hariç wMAPE 0,342'den 0,351–0,362'ye, toplam hata %20'den %21–22'ye çıkmıştır. Sonuçlar `data/model/v2/makro_hipotez_testi.csv` dosyasındadır.

**Ölçüm gücü, seviye/dağıtım ayrışımı ve uzun seriden seviye (dış teşhis önerisinin sınanması, `v2_teshis.py`).**
- **Ölçüm gücü.** Yıl blok bootstrap (2.000 tekrar) ile wMAPE'nin mutlak düzeyinin standart hatası ~0,03'tür. İki yöntemin aynı yıllardaki *eşleştirilmiş* farkının standart hatası ise ~0,016–0,020'dir. 14 doğrulama yılıyla yaklaşık ±0,03'ten küçük farklar istatistiksel olarak ayırt edilemez. Bu yüzden 0,005 eşiği istatistiksel değil, pratik önem eşiği olarak yorumlanmalıdır. Bu kısıt TÜİK kalibrasyonunu da kapsar: 1 Haziran'daki kazanç −0,022 ± 0,016'dır.
- **Seviye ve dağıtım.** Ulusal toplam her yıl gerçek değere sabitlendiğinde kalan hata, yani birimlere dağıtım hatası, seçili modelde 0,313–0,315'tir. Bu değer son 3 yıl ortalamasında 0,348, iki yıl önceki verimde 0,358'dir. Toplam hata 0,356–0,358 olduğundan seviyenin payı ~0,04'tür; hatanın büyük kısmı dağıtımdadır ve dağıtım hatası bütün tahmin tarihlerinde aynı düzeydedir.
- **Uzun seriden seviye.** Ulusal seviye FAOSTAT 1963..Y−1 serisi üzerinde log-AR(2) + trend ile tahmin edilmiştir. Y−1 için o tarihte bilinen TÜİK tahmini kullanılmıştır, bu nedenle sızıntı yoktur. Bu seviye birim tahminleriyle karıştırılmıştır.
  - Sert rejim yıllarında (2022–2025) hata 0,006–0,030 azalmış, sakin yıllarda (2012–2021) 0,002–0,013 artmıştır. Net fark −0,004 ile +0,002 arasındadır (SE 0,008–0,025).
  - Yalnız son bilinen ulusal değişim büyükken (|log| ≥ 0,4) AR(2)'ye geçen rejim kuralı 2024'ü belirgin biçimde iyileştirmiş (−0,24), 2025'i aynı ölçüde bozmuştur (+0,15). Net −0,006 ± 0,020'dir.

  Uzun seri, döngünün genliğini açıklar ama yıl bazında yönünü güvenilir biçimde öngörmez. Bu yüzden operasyonel modele eklenmemiştir.

**Dağıtım hatasının ablasyonu ve kapalı form model (`v3_dogrusal.py`).** Dağıtım hatası (ulusal toplam gerçeğe sabitlenmiş) üç modelde karşılaştırılmıştır: seçili tam model (87 özellik), yalnız gecikme özellikli model (`gecikme|ham`) ve 5 katsayılı log-doğrusal Ridge modeli M_log: log(y+0,5) ~ log(lag1..3+0,5), log(ort3+0,5), log(1+ağaç), 352 birimde genişleyen pencereyle eğitilmiştir.

| Tahmin tarihi | Tam model | + TÜİK | Yalnız gecikme | M_log (5 katsayı) |
|---|---|---|---|---|
| 1 Ekim (Y−1), h = 2 | 0,313 | – | 0,318 | 0,319 |
| 1 Haziran, h = 1 | 0,313 | 0,313 | 0,318 | 0,315 |
| 1 Kasım, h = 1 | 0,314 | 0,314 | 0,318 | 0,315 |

- TÜİK kalibrasyonu dağıtımı hiç değiştirmez (tek bir ulusal çarpandır); kazancının tamamı seviyededir.
- Hava, uydu ve iklim indekslerinin dağıtıma katkısı ~0,005'tir; eşleştirilmiş fark SE'sinin (~0,016) altında kalır.
- Beş katsayılı log-doğrusal model, ağaç tabanlı tam modelden yıl ortalamasında yalnız ~0,002 kötüdür. Havuzlanmış 2024 hariç ölçüde fark büyür (0,314'e karşı 0,310), h = 2'de M_log yalnız gecikme modelinin de gerisinde kalır.
- Dağıtım hatası tahmin tarihine göre düzdür (0,313–0,315): sezon içinde gelen hava bilgisi ilçeler arası dağılımı iyileştirmez; sezon içi kazanç yalnızca ulusal seviyeden (TÜİK) gelir.
- M_log katsayıları (h = 1, 14 yılın ortalaması): lag1 +0,26, lag2 +0,29, lag3 −0,08, ort3 +0,25, ağaç +0,02. lag1, lag2, lag3 ve ağaç katsayılarının işareti 14 yılın hepsinde aynıdır; ort3'ün bir yılda işareti değişir (lag'larla eşdoğrusal).

Sonuç: birim düzeyindeki öngörülebilir bilgi neredeyse tamamen kendi verim geçmişinden gelir ve az parametreli bir modelle yakalanabilir. Operasyonel model değiştirilmemiştir; M_log makalede yorumlanabilir referans model olarak raporlanır. Bağımsız bir dış analiz (farklı özellik kodlamasıyla) aynı sonuca ulaşmıştır (M_log 0,311, tam model 0,313).

**İl düzeyi: ödül ve aranan veri.** Ulusal toplam yerine her ilin toplamı gerçeğe sabitlenseydi birim hatası 0,313'ten 0,205'e inerdi (yıl ortalaması; 2024 hariç 0,207). Yani il düzeyindeki bilgi potansiyel olarak değerlidir. Ulusal toplam sabitken kalan il×yıl artığı üzerinde yapılan testler:
- Artığın %16'sı illerin kalıcı sapmasıdır (Gaziantep −0,46, Kahramanmaraş −0,24 log, yani fazla tahmin). İl ritim özellikleri (il verimi Y−h−1, faz) ile artık arasında ρ = 0,24 bulunmuştur. Bununla birlikte, geçmiş artıkların büzülmüş ortalamasıyla ve lag2 ile yapılan sızıntısız il düzeltmesinin farkı −0,004 ile +0,006 arasında kalmıştır (SE 0,003–0,008).
- Earth Engine indekslerinin il ortalaması artıkla ilişkilidir: Sentinel-2 ilkbahar NDMI ρ = 0,39, il içinde 0,28; anomalisinde il içinde 0,38. Katsayı her yıl yalnız geçmiş yıllardan öğrenildiğinde düzeltmenin farkı −0,001 ile +0,004 arasındadır ve yılların ancak yarısında iyileşme sağlanır. Sentinel-2'de yalnızca 3–4 test yılı vardır.
- İl bazında rekolte tahmini kaynakları taranmıştır. UZZK Ulusal Rekolte Tespit Heyeti (Ekim sonu) 15 il için ton cinsinden tahmin yayımlar. ZZİB çalışma raporlarında yeniden basılan tablolar 2018, 2020 ve 2021'de TÜİK il rakamlarıyla birebir aynıdır (yayın Nisan'da, kesin rakam sonrası), dolayısıyla hedefin kendisidir. 2022 tablosu ise ulusal toplamı tutturmasına rağmen il düzeyinde %30–60 sapmıştır (Manisa +%48, Muğla +%60). İzmir Ticaret Borsası heyeti (Eylül) yalnızca 2005–2007 ve 2013 için bulunmuştur. TARSİM'in il×zeytin hasar istatistiği, TEPGE ve USDA'nın il kırılımı bulunamamıştır.

Sonuç: il düzeyinde gerçek ve mekânsal olarak organize bir sinyal vardır (komşu illerde artık korelasyonu pozitiftir), ancak mevcut kamuya açık verilerle sızıntısız biçimde yakalanamamaktadır. Tarihli UZZK il tahminleri ileriye dönük olarak arşivlenmelidir (2026 Ekim açıklamasından itibaren); birkaç yıl sonra 1 Kasım tahmininde il kalibrasyonu olarak sınanabilir.

**Baseline tablosu ve hata analizi (`v3_hata_analizi.py`; model eğitilmez).** Kayıtlı doğrulama tahminleri (2012–2025, 123 birim) üzerinden RMSE, MAE ve R² (kg/ağaç, bütün birim-yıllar) ile havuzlanmış ve yıl ortalaması wMAPE hesaplanmıştır. İl düzeyinde birim tahminleri meyve veren ağaç sayısıyla ağırlıklandırılarak il verimine toplanmıştır (17 il × 14 yıl = 238). Naive t−1 yalnızca Y−1 verimi bilinen kesimlerde (h = 1) tanımlıdır.

| Düzey, 1 Haziran | Yöntem | RMSE | MAE | R² | wMAPE havuz | wMAPE yıl ort. |
|---|---|---|---|---|---|---|
| Birim | Naive t−1 | 9,26 | 6,86 | −0,28 | 0,480 | 0,478 |
| Birim | Naive t−2 | 8,22 | 6,15 | −0,01 | 0,402 | 0,400 |
| Birim | Son 3 yıl ortalaması (ort3) | 7,59 | 5,80 | 0,14 | 0,397 | 0,377 |
| Birim | Yalnız gecikme, varsayılan model | 8,00 | 6,02 | 0,04 | 0,421 | 0,390 |
| Birim | Seçili model | 7,44 | 5,52 | 0,17 | 0,400 | 0,357 |
| Birim | Seçili model + TÜİK 1. tahmin | 6,93 | 5,35 | 0,28 | 0,344 | 0,335 |
| İl | Naive t−2 | 6,10 | 4,50 | 0,10 | 0,330 | 0,316 |
| İl | ort3 | 5,96 | 4,60 | 0,14 | 0,345 | 0,315 |
| İl | Seçili model | 5,84 | 4,43 | 0,17 | 0,350 | 0,303 |
| İl | Seçili model + TÜİK 1. tahmin | 5,34 | 4,20 | 0,31 | 0,295 | 0,286 |
| İl, 1 Kasım | Seçili model + TÜİK 2. tahmin | 4,55 | 3,61 | 0,50 | 0,225 | 0,233 |

- **Periyodisite.** Naive t−2, t−1'den belirgin biçimde iyidir (R² −0,01'e karşı −0,28): iki yıl önceki verim faz olarak doğrudur.
- **Model ve ort3.** Seçili model yıl ortalamasında ort3'ü 1 Haziran'da 0,021 ± 0,014, 1 Kasım (Y−1)'de 0,034 ± 0,017 farkla geçer ve 14 yılın 11'inde daha iyidir. Havuzlanmış wMAPE'de fark kaybolur (0,400'e karşı 0,397), çünkü bu ölçüye hâkim olan 2024'te model ort3'ten 0,088 kötüdür. Ağaç tabanlı model rekor yıla ekstrapolasyon yapamaz. RMSE ve R² de modelden yanadır, ama kazanç ılımlıdır (R² 0,17'ye karşı 0,14).
- **Hatanın yeri.** Mutlak üretim hatası 2024 (1,9 Mt; net −1,8 Mt, eksik tahmin), 2022, 2018 ve 2023'te; illerde ise Aydın, Manisa, İzmir ve Balıkesir'de yoğunlaşır. En hatalı 20 birim-yıl, birim-yılların %1,2'si olmasına karşın toplam hatanın %14,6'sını taşır. Bunların 7'si Manisa Akhisar'dır; geri kalanlar Mersin Mut ve Tarsus, Muğla Milas gibi büyük ve var/yok yılı genliği çok yüksek birimlerdir (Akhisar 3–23 kg/ağaç). Model bu birimlerde genliği ortalamaya çeker.
- **TÜİK kayıt anomalisi.** Meyve veren ağaç sayısının önceki yıla göre %20'den fazla değiştiği birim-yıllar tüm birim-yılların %9'u, mutlak hatanın %7,9'udur. En hatalı 20 içinde 3'tür (Saruhanlı 2024 +%55, Milas 2021 −%56, Köprübaşı 2024 +%29): hatanın %13,9'u. Kalan 17 birim-yılda ağaç sayısı sabittir, hata tarımsal (verim) şoktur. Üretimde %20'yi aşan değişim tüm birim-yılların %67'sinde görülür ve zeytinde olağandır.
- **Ekstrapolasyon testi (oransal hedef).** Hedefin, o tarihe kadarki eğitim verisinin %99'luk yüzdeliğini aştığı 19 birim-yılda ham hedef (MAE 26,9 kg/ağaç), log(verim/ort3) hedefi (26,2) ve ort3 (21,7) üçü de büyük ölçüde eksik tahmin eder. Oransal hedef ekstrapolasyon sorununu çözmez.

**Sonraki tek değişkenli deney için adaylar (kanıta göre sıralı).**
1. **C) İki aşamalı hiyerarşik yapı.** Tavanı en yüksek adaydır: il toplamı doğru bilinirse birim hatası 0,313'ten 0,205'e iner. Ancak il düzeyini iklim ve uydu ile tahmin etmenin bütün denenen biçimleri kazanç vermemiştir: ön kayıtlı ulusal hava testi 0/5, il artığına uydu düzeltmesi −0,001 ile +0,004 arası, AR(2) ulusal seviye net −0,004 ile +0,002 arası. Bu yapıda çalışan tek üst düzey bilgi TÜİK tahminidir. Denenmemiş biçimi, il serisi üzerinde az parametreli ayrı bir il modeli ve dağıtımın birim modelinden alınmasıdır. Beklenen kazanç belirsizdir.
2. **A) Özellik budama ve düzenlileştirme.** 15 özellikli çekirdek set 87 özellikle eşdeğerdir (0,357–0,359). Daha sıkı düzenlileştirme kötüleştirmiştir (0,362). 5 katsayılı log Ridge 0,365'tir: ort3'ü geçer ama modeli geçemez. Yorumlanabilirlik kazandırır, doğruluk kazandırması beklenmez.
3. **B) Hedef dönüşümü.** Dört oransal hedef varyantı 0,362–0,401 vermiştir; hepsi daha kötüdür. Yukarıdaki test, ekstrapolasyonu da düzeltmediğini göstermektedir. Beklenen kazanç yoktur.

**C adayı, iki aşamalı hiyerarşik yapı (`v3_hiyerarsik.py`; negatif sonuç).**
- **1. aşama, il modeli.** Hedef log(il verimi), Ridge regresyonu (eğitim aralığının dışına çıkabilir). Özellikler: il faz gecikmeleri log(Y−h), log(Y−h−1), log(Y−h−3) ve 3 il düzeyi hava değişkeni, en fazla 6 katsayı + sabit.
- **Hava seçimi.** Her doğrulama yılında yalnız eğitim yıllarında, yalnız gecikmeli Ridge'in artığıyla |Spearman| en yüksek 3 aday seçilir. Aday havuzu: anomali değişkenleri ve iklim indeksleri; eğitimde sabit kalan adaylar dışarıda bırakılır. Ölçekleme ve Ridge alfa'sı (eğitimin son 3 yılı üzerinde iç genişleyen pencereyle {0,1; 1; 10; 100} arasından) yalnız eğitim katmanında fit edilir.
- **2. aşama, dağıtım.** Seçili modelin kayıtlı birim tahminleri her ilde tek çarpanla ölçeklenir; il ortalaması (ağırlık: Y−h meyve veren ağaç, tahmin anında bilinir) il modeline eşitlenir.

| 1 Haziran | Birim RMSE | MAE | R² | wMAPE havuz | wMAPE yıl ort. | İl wMAPE yıl ort. |
|---|---|---|---|---|---|---|
| ort3 | 7,59 | 5,80 | 0,14 | 0,397 | 0,377 | 0,315 |
| Seçili model | 7,44 | 5,52 | 0,17 | 0,400 | **0,357** | **0,303** |
| Hiyerarşik | 7,62 | 5,57 | 0,13 | 0,420 | 0,374 | 0,308 |
| Seçili model + TÜİK | 6,93 | 5,35 | 0,28 | 0,344 | **0,335** | **0,286** |
| Hiyerarşik + TÜİK | 7,21 | 5,56 | 0,22 | 0,353 | 0,346 | 0,298 |

- **Sonuç.** Fark yıl ortalamasında 1 Haziran'da +0,017 ± 0,008 (14 yılın 3'ünde iyileşme), TÜİK kalibrasyonlu +0,011 ± 0,008, 1 Kasım (Y−1)'de +0,017 ± 0,009. Kabul eşiği sağlanmadığı için operasyonel modele alınmamıştır.
- **Odaklı kontrol** (birim wMAPE, 1 Haziran):
  - 2024: model 0,572, hiyerarşik 0,587; TÜİK kalibrasyonlu 0,350 → 0,338.
  - 2022: 0,540 → 0,588. 2018: 0,457 → 0,504.
  - Manisa: 0,466 → 0,488; TÜİK kalibrasyonlu 0,379 → 0,353. Manisa Akhisar TÜİK kalibrasyonlu 0,393 → 0,348.
  - Aydın: 0,386 → 0,394. İzmir: 0,430 → 0,459.
  - Doğrusal il modeli TÜİK ile birlikte 2024'te ve Manisa'da küçük kazanç sağlar, ama var yıllarını (2018, 2022) ve İzmir'i bozar.
- **Neden.**
  1. Ridge il modeli, seçili modelin kendi il toplamından daha iyi bir il seviyesi vermez (il wMAPE 0,308'e karşı 0,303). Ağaç modeli il fazını birim gecikmelerinden zaten çıkarmaktadır.
  2. İç seçimde alfa çoğu yıl 100'dür, yani model güçlü büzülmeyle il ortalamasına çekilir. Seçilen hava değişkenleri yıldan yıla değişir: çiçeklenme radyasyonu, Niño, NAO, önceki yaz sıcaklığı. Bu kararsızlık, il düzeyinde kararlı bir hava sinyali olmadığını gösterir; 8c'deki il artığı bulgularıyla tutarlıdır.
  3. Eğitimde yalnızca 17 il × 6–19 yıl vardır.

**Uç hava olayları ve faz etkileşimi (`v3_uc_olay.py`, `v3_uc_olay_faz.py`; teşhis).**
- **Mevcut özellikler.** Hava özellikleri dönem toplamı ya da ortalamasıdır, ama bir kısmı günlük eşik sayımıdır: don günü (Tmin < 0), Tmax ≥ 30 / ≥ 35 gün, Tort ≤ 7,2 / ≤ 12,5 gün, soğuklama saati. Ağaç modeline ham değer ve birimin genişleyen klimatolojisine göre simetrik anomali olarak girer. Daha uç eşikler (Tmin < −5 / −7, çiçeklenmede Tmax > 32, yazda Tmax > 38) ve faz etkileşimi tanımlı değildir.
- **Veri.** Günlük NASA POWER ve ERA5-Land kullanılmıştır. Bu teşhis yapıldığında repodaki Open-Meteo dosyasında yalnız sıcaklık vardı; yağış ve ET0 bütün dönemde boştu ve aylık tabloda boş günlerin toplamı 0'a dönmüştü (modelde kullanılmadığından sonuçları etkilemez). Kök neden (30.11.2026'da sınandı): Open-Meteo arşiv API'si `models=era5_land` ile yağış, ET0, radyasyon ve rüzgârı hem günlük hem saatlik olarak `null` döndürür; yalnız sıcaklık, çiy noktası, nem, kar derinliği ve toprak nemi/sıcaklığı doludur. Değişken adları doğrudur: `models=era5` aynı değişkenleri dolu verir. Yağış ve ET0 olayları bu yüzden yalnız NASA POWER'dan hesaplanmıştır.
  - **Düzeltme (30.11.2026).** `hava_veri_indir.py` sıcaklığı ERA5-Land'den, yağış/ET0/radyasyon/rüzgârı ERA5'ten ayrı isteklerle alır (bölüm 3). Ham önbellek anahtarı `gecmis_v2_<model>_...` oldu; eski boş yanıtlar kullanılmaz. Aylık toplamlar eksik günü 0 saymaz (en az ay günü − 1 geçerli gün; `*_eksik_orani`). Yeniden indirmede ERA5-Land Tort aynı çıktı, ama Tmin/Tmax Open-Meteo'nun günlük uç değer hesabı değiştiği için biraz farklıdır (Çine 2015–2026: Tmin ortalama −0,10 °C, en çok −1,6 °C; Tmax +0,02 °C). Bu yüzden eski sıcaklıklar da yeniden indirilir ve buradaki ERA5 don sayımları yeni dosyada az farklı çıkabilir.
  - **Doğrulama (NASA POWER, aylık, birim bazında Pearson r).** Aydın'ın 11 birimi, 2003-10 → 2026-10 (276 ay): yağış r = 0,89–0,94 (medyan 0,92), ERA5/NASA ortalama oranı 0,72–1,23 (medyan 1,05); ET0 r = 0,99 (ERA5 FAO-56 PM / NASA Hargreaves oranı medyan 1,06); Tort r = 0,998. Manisa Akhisar, Balıkesir Edremit, Gaziantep Nizip, Aydın Çine, 2021: yağış r = 0,97–0,98. Günlük dosyada boş değer yoktur. Tam aylarda yağış toplamı boş kalmaz; 0 mm aylar gerçek kuru aylardır (Temmuz–Eylül, Aralık 2015; NASA aynı aylarda ≤ 0,12 mm).
  - **Tam yeniden indirme (bekliyor).** Ücretsiz API kotası saatte ~11 birime izin verdiğinden 123 birimlik v2 indirmesi yerel bilgisayardan, kaldığı yerden birkaç günde tamamlanır ve tek commit'te pushlanır: `python src/hava_veri_indir.py --noktalar data/points/zeytin_il17_noktalar.csv --sadece-gecmis --bitis 2026-10-06 --yayinla` (kota dolunca aynı komut ertesi gün yeniden çalıştırılır). Günlük iş akışı geçmişi kendiliğinden yeniden indirmez. Kısmi indirme günlük ya da aylık CSV yazmaz; `--yayinla` ve iş akışının kopyalama adımı yalnız bütün birimler bittiğinde `data/weather/openmeteo/` altına yazar, daha az birimli bir dosya mevcut 123 birimlik dosyanın üzerine yazılmaz. O zamana kadar repodaki günlük dosya eski sürümdür (yağış/ET0 boş, `model` sütunu), `hava_aylik.csv` ise bu dosyadan yeni kuralla üretilmiştir (yağış/ET0 boş, sahte 0 yok).
- **Çöküş kümesi.** Artık log((y+0,5)/(tahmin+0,5)), 1 Kasım, TÜİK'siz, büyük birimler (n = 868). En negatif artıklı 20 birim-yıl iki kümede toplanır: Gaziantep, Kilis ve Kahramanmaraş 2016–2017 ile Aydın, Muğla ve İzmir 2018 ve 2020.
  - Bu çöküşlerde sert don gün sayısı biraz yüksektir: Tmin < −7, NASA'da p = 0,010; Tmin < −5, NASA'da p = 0,033, ERA5'te p = 0,023. Hiçbiri Bonferroni eşiğini (0,0008) geçmez ve farkı güneydoğu kümesi taşır.
  - Çiçeklenme sıcak şoku (Tmax > 32 / > 35, p = 0,63–0,94), çiçeklenme yağışı ve yaz sıcağı (Tmax > 38) ayrışmaz.
- **Faz etkileşimi.** Birim-yıllar havuzlandığında soğuk gün ve yaz ET0'ı da anlamlı görünür, ancak yıl etkisi çıkarılınca kaybolur; bunlar yıl ortak şokunun izidir.
  - Yıl etkisi çıkarıldıktan sonra yalnız sert kış donu kalır. Var yılında (Y−1 verimi birimin son 3 yıl ortalamasının altında) Tmin < −7 gün sayısı ile artık arasında ρ = −0,18 (p < 0,001); ilişki 12 yılın 11'inde ve 9 ilin 8'inde negatiftir. Yok yılında ρ = −0,03'tür.
  - Modelin zaten gördüğü don günü (Tmin < 0) özelliği de artıkla ilişkili kalır (var yılında −0,15, yok yılında −0,11). Model mevcut don bilgisini tam kullanmamaktadır.
  - ERA5-Land, Tmin < −5 için ilişkiyi havuzda doğrular (−0,17), ama yıl bazında işareti tutarsızdır (6/12). Tmin < −7 günleri ERA5 ilçe merkezi noktasında çok seyrektir.
- **Sonuç.** Çöküş yılları günlük uç eşiklerle net ayrışmaz. Tek tutarlı sinyal, var yılında sert kış donunun asimetrik etkisidir. Etki büyüklüğü artık varyansının ~%3'üdür.

**Soğuklama senaryo analizi (`v3_soguklama_senaryo.py`; maruziyet analizi, verim tahmini değil).**
- **Yöntem.** Eşikler Gündeşli ve Küden (2020) çeşit ihtiyaçları (346–552 saat) ile Aydın için bildirilen 818 saattir.
  - **A) Delta yöntemi (ana analiz):** 2016–2025 kışlarının (123 birim, günlük NASA POWER) Tmin/Tmax değerlerine +1, +2, +3 °C eklenir ve soğuklama yeniden hesaplanır. Günlük dağılım ve yıllar arası değişkenlik korunur.
  - **B) Eğilim yöntemi (kontrol):** Her birimde 1982–2026 soğuklamasına Theil-Sen doğrusu uydurulur ve beklenen değerin eşiği geçtiği yıl bulunur.
- **Isınma hızı.** 17 il kış ortalama sıcaklığı 1982–2026'da on yılda +0,52 °C artmıştır (%95 GA +0,27 / +0,74). Bu hızla +1 °C yaklaşık 2045'e, +2 °C yaklaşık 2064'e karşılık gelir.

| Senaryo | 17 il ort. soğuklama (saat) | Memecik (520) altı birim-kış | Domat (552) altı birim-kış | Ortalaması Memecik eşiği altına düşen birimlerin üretim payı |
|---|---|---|---|---|
| 2016–2025 gözlenen | 1.077 | %12 | %14 | %3 |
| +1 °C (~2045) | 907 | %20 | %24 | %12 |
| +2 °C (~2064) | 749 | %34 | %35 | %26 |
| +3 °C | 607 | %47 | %49 | %55 |

- **İllere göre** (ortalama soğuklama, gözlenen → +1 → +2 °C):
  - Muğla 674 → 535 → 422, Çanakkale 742 → 582 → 444, Antalya 761 → 624 → 502, İzmir 799 → 651 → 519. Bu dört il +2 °C'de Memecik ve Ayvalık ihtiyacı düzeyine iner; Muğla ve İzmir'de ana çeşit Memecik'tir.
  - Aydın (1.120 → 946 → 786), Manisa (1.280 → 1.108 → 940) ve iç/güneydoğu illeri (Denizli, Gaziantep, Kilis, Kahramanmaraş) +3 °C'de bile çeşit eşiklerinin üzerinde kalır.
- **Eğilim yöntemi.** Beklenen soğuklaması Memecik eşiğinin altında olan birim sayısı bugün 12'dir; 2027–2050 arasında 21 birim daha eklenir. Bunlar ağırlıkla Muğla, Çanakkale, Antalya ve İzmir'dedir. Delta yöntemiyle tutarlıdır.
- **Yorum.** Soğuklama riski kıyı Ege ve Akdeniz ilçelerinde yoğunlaşır, büyük üretim merkezlerinde (Aydın, Manisa) bu yüzyılın ortasına kadar sınırlı kalır. Üretim ağırlıklı maruziyet bugün %3'tür; +2 °C'de dörtte bire çıkar.
- **Sınırlılıklar.**
  - Çeşit eşikleri tek bir bahçede iki yılda ölçülmüştür; literatürde aynı çeşit için çok farklı değerler bildirilmiştir.
  - Bu çalışmanın soğuklaması günlük min/max'tan sinüs yaklaşımıyla hesaplanır, ölçülen saatlik değerlerle birebir karşılaştırılamaz.
  - ~0,5° ızgara ilçe içi yükselti farklarını yansıtmaz.
  - Eğilim uzatması iklim modeli projeksiyonu değildir.
  - Soğuklama azalmasının verime etkisi henüz verilerde görülmediğinden (bkz. önceki paragraf), senaryo maruziyeti gösterir, verim kaybı tahmin etmez.

**Soğuklama: CMIP6 senaryoları (`v3_soguklama_cmip6.py`; maruziyet analizi).**
- **Veri.** World Bank Climate Change Knowledge Portal (CCKP), CMIP6 0,25° bias-düzeltilmiş ve ölçeklenmiş, 27 modelden oluşan topluluk. Aylık Tmin ve Tmax anomalileri, referans 1995–2014. Senaryolar SSP1-2.6, SSP2-4.5 ve SSP5-8.5; dönemler 2020–2039, 2040–2059 ve 2080–2099; topluluk medyanı ile %10 ve %90 dilimleri.
- **Yöntem.** 1995–2014 kışlarının günlük NASA POWER Tmin/Tmax değerlerine, birimin en yakın 0,25° hücresinde o ayın anomalisi eklenmiş ve soğuklama yeniden hesaplanmıştır. Referans dönemler birebir eşleşir. Birim noktalarındaki anomaliler `data/raw/cckp_cmip6/anomali_birim.csv` dosyasındadır; netCDF dosyaları repoya alınmaz. Kaynak gösterimi: World Bank CCKP; CMIP6 verisi CC BY-SA 4.0.

| Senaryo, dönem | Kış ΔTmin / ΔTmax (°C) | 17 il ort. soğuklama (saat) | Memecik (520) altı birim-kış | Memecik altı üretim payı: medyan (%10–%90) |
|---|---|---|---|---|
| Gözlenen 1995–2014 | — | 1.232 | %7 | %3 |
| Gözlenen 2016–2025 | — | 1.076 | %12 | %3 |
| SSP1-2.6, 2040–2059 | +0,9 / +1,3 | 1.036 | %13 | %5 (3–15) |
| SSP1-2.6, 2080–2099 | +1,0 / +1,3 | 1.026 | %13 | %5 (3–21) |
| SSP2-4.5, 2040–2059 | +1,1 / +1,4 | 1.007 | %14 | %7 (3–17) |
| SSP2-4.5, 2080–2099 | +1,8 / +2,2 | 883 | %21 | %13 (5–36) |
| SSP5-8.5, 2040–2059 | +1,5 / +1,9 | 941 | %17 | %12 (3–22) |
| SSP5-8.5, 2080–2099 | +3,7 / +4,4 | 602 | %45 | %41 (21–71) |

- **Tutarlılık.** CMIP6 2020–2039 medyanı (SSP2-4.5: 1.078 saat) gözlenen 2016–2025 değeriyle (1.076) örtüşür. Modeller bugüne kadarki kış ısınmasını yakalamaktadır. Marmara'da (Çanakkale, Balıkesir, Tekirdağ) gözlenen düşüş model medyanından hızlıdır.
- **Eğilim uzatmasıyla karşılaştırma.** Gözlenen 1982–2026 kış eğilimi (+0,52 °C/10 yıl) SSP2-4.5 topluluk medyanından hızlıdır. Bu yüzden eğilime dayalı "+2 °C ≈ 2064" varsayımı SSP2-4.5'e göre iyimser değil kötümserdir. +2 °C ancak SSP2-4.5'in sonunda ya da SSP5-8.5'in yüzyıl ortasında aşılır.
- **İller (SSP2-4.5, 2080–2099 medyan).**
  - Muğla 511, Antalya 593, Çanakkale 642, Hatay 639 ve İzmir 648 saat. Muğla Memecik ihtiyacı düzeyine iner.
  - Aydın 927, Manisa 1.104, Denizli 1.257, Gaziantep 1.263 saat; eşiklerin üzerinde kalır.
  - SSP5-8.5'te 2080–2099'da 17 il ortalaması 602 saate, Memecik altı üretim payı %41'e çıkar.
- **Yorum.**
  - SSP1-2.6 ve SSP2-4.5'te yüzyıl ortasına kadar soğuklama riski kıyı Ege/Akdeniz ilçeleriyle sınırlı kalır; üretim ağırlıklı maruziyet %5–7'dir.
  - Büyük maruziyet yalnızca yüksek emisyon senaryosunda yüzyıl sonunda ortaya çıkar.
  - Model belirsizliği (%10–%90) yüzyıl ortasında bile maruziyeti %3 ile %17–22 arasında değiştirecek kadar geniştir.
- **Sınırlılıklar.** Önceki paragraftakiler geçerlidir: çeşit eşiklerinin belirsizliği, sinüs yaklaşımı, ızgara çözünürlüğü, verim etkisinin henüz görülmemesi. Ek olarak:
  - Delta yöntemi gün içi ve günler arası değişkenliğin değişmediğini varsayar; yalnızca aylık ortalama kayma uygulanır.
  - CMIP6 tasmin değeri CCKP'de tasmax ve günlük sıcaklık aralığından türetilmiştir.

**Literatür yönteminin yeniden üretimi: Ramos ve diğ. (2025), Jaén (`v3_ramos.py`).**
- **Kurulum.** Ramos ve diğ. belediye üretimini Şubat'ta tahmin eder ve hata < %26 bildirir. Model: varsayılan Gauss çekirdekli SVM, önceki yıl üretimi, kış yağışları, kış sıcaklığı ve Landsat indeksleri. Doğrulama: her yıl dışarıda bırakılır, ama sonraki yıllar eğitimde kalır. Aykırı 19 belediye değerlendirme hatasına göre çıkarılmıştır.
- **Bu çalışmadaki benzeri.** 1 Mart tahmini, aynı değişken türleri: y(Y−1), mevcut ve önceki kış yağışı (Kasım–Şubat), kış Tmin, MODIS kış NDVI. Algoritmalar: SVR (RBF, varsayılan) ve Random Forest. Eğitim 352 birimde, değerlendirme 123 birimde (2012–2025, 1.720 birim-yıl). y(Y−1), TÜİK ilçe verisiyle 1 Mart'ta bilinmez; yani bu model, bizim 1 Mart modelimizden fazla bilgi kullanır. Oracle Data Mining varsayılanları ve değişkenlerin düşük–orta–yüksek sınıflara ayrılması birebir kopyalanmamıştır.

| Yöntem | RMSE | MAE | R² | wMAPE havuz | wMAPE yıl ort. |
|---|---|---|---|---|---|
| Naive t−1 | 9,26 | 6,86 | −0,28 | 0,480 | 0,478 |
| ort3 | 7,59 | 5,80 | 0,14 | 0,397 | 0,377 |
| Seçili model, 1 Mart | 7,53 | 5,55 | 0,15 | 0,404 | 0,356 |
| Seçili model, 1 Haziran | 7,44 | 5,52 | 0,17 | 0,400 | 0,357 |
| Ramos benzeri SVR, yılı dışarıda bırak | 8,33 | 6,27 | −0,04 | 0,445 | 0,417 |
| Ramos benzeri SVR, genişleyen pencere | 8,29 | 6,25 | −0,03 | 0,439 | 0,414 |
| Ramos benzeri RF, yılı dışarıda bırak | 8,50 | 6,47 | −0,08 | 0,434 | 0,418 |
| Ramos benzeri RF, genişleyen pencere | 8,47 | 6,46 | −0,07 | 0,435 | 0,418 |

- **Doğruluk.** Literatür yöntemi Türkiye verisinde ort3'ü geçemez. Seçili modelden yıl ortalamasında 0,058 ± 0,018 (SVR) ve 0,061 ± 0,021 (RF) kötüdür; 14 yılın yalnız 4'ünde daha iyidir.
- **Doğrulama tasarımı.** Bu az değişkenli modelde gelecek yılları eğitimde tutmak skoru belirgin biçimde iyileştirmemiştir (SVR'de genişleyen pencere eksi yılı dışarıda bırak: −0,003 ± 0,011). Tasarımın iyimserliği büyük ölçüde değişken ve aykırı seçiminin test yıllarına bakılarak yapılmasından beklenir.
- **Aykırı ayıklama.** Değerlendirme hatasına göre en kötü 19 birim çıkarılınca SVR'nin yıl ortalaması 0,417'den 0,402'ye iner. Aynı birimler çıkarıldığında seçili model 0,340'tır. Bu adım skoru iyileştirir ama yöntemin sıralamasını değiştirmez.

**Kış soğuklaması: 45 yıllık eğilim ve verimle ilişki (`v3_soguklama.py`; teşhis).**
- **Veri ve tanım.** Günlük NASA POWER, 123 birim, kış = Kasım (Y−1) – Şubat. Soğuklama: 7,2 °C altında geçen saat (min/max sinüs yaklaşımı). Aydın için bildirilen ihtiyaç ~818 saattir (Çolakoğlu ve Tunalıoğlu, 2010).
- **Eğilim.** 17 il ortalaması 1982–2026'da on yılda −94 saat azalmıştır (%95 GA −141 / −43; Mann-Kendall p = 0,0003). On yıllık ortalamalar 1.321 (1982–1991), 1.291, 1.260, 1.160 ve 968 saattir (2022–2026). 818 saatin altında kalan birim-kış payı %14'ten %38'e çıkmıştır. 1982–1991 ile 2016–2025 arasında bütün illerde soğuklama azalmıştır (−%12 Kahramanmaraş ile −%31 Tekirdağ arası); Muğla, Çanakkale, Antalya ve İzmir'in ortalaması artık 818 saatin altındadır. 122 birimin 121'inde 2004–2025 eğilimi negatiftir.
- **Verimle ilişki (2005–2025).**
  - Birim düzeyinde, yıl etkisi çıkarılınca soğuklama anomalisi yok yılında verim sapmasıyla pozitif ilişkilidir: ρ = +0,12; 21 yılın 18'inde pozitif. Var yılında ilişki yoktur (ρ = −0,01).
  - 818 saat altı kışlar, aynı birimin diğer kışlarına göre verim farkı göstermez (log fark −0,006; 62 birim iki durumu da yaşamıştır).
  - Seçili modelin artığı soğuklamayla ilişkisizdir (ρ = 0,00); model bu bilgiyi zaten kullanmaktadır.
  - Birimler arasında soğuklama eğilimi ile verim eğilimi ilişkisizdir (ρ = +0,10, p = 0,28).
  - Ulusal seride (1983–2024) soğuklama anomalisi ile yıllık üretim değişimi arasında, periyodisite çıkarıldıktan sonra ilişki yoktur (ρ = −0,02).
- **Çeşit eşikleri.** Çukurova gen kaynağı bahçesinde (2016–2017) ölçülen ihtiyaçlar, 7,2 °C altı saat olarak: Adana Topağı 346, Gemlik 410, Ayvalık 509, Memecik 520, Domat 552 (Gündeşli ve Küden, 2020). Bu değerler Aydın için bildirilen 818 saatin oldukça altındadır. Bu çalışmanın birim-kış soğuklaması (min/max sinüs yaklaşımı; ölçüm yöntemi farklı olduğundan karşılaştırma yaklaşıktır) en yüksek ihtiyacın (Domat, 552 saat) altında kalma payı:
  - 1982–1991: %7; 2012–2021: %11; 2022–2026: %18.
  - 2016–2025'te 552 saat altı birim-kışlar İzmir, Antalya, Muğla ve Çanakkale'de yoğunlaşır.
  - Kışların büyük çoğunluğu hâlâ çeşit ihtiyacının üzerindedir. Bu, soğuklama azalmasının verime etkisinin henüz görünmemesiyle tutarlıdır.
- **Sonuç.** Isınmanın soğuklamayı azalttığı açıktır. Ancak bu azalmanın verime etkisi henüz verilerde görünmemektedir; yalnızca yok yıllarında küçük ama tutarlı bir etki vardır. Olası nedenler:
  1. Eşik çeşide göre değişir (Memecik, Ayvalık, Gemlik); 818 saat Aydın için bildirilmiş tek bir değerdir.
  2. Saat yöntemi, zeytin için önerilen dinamik soğuklama modeline göre kaba bir yaklaşımdır.
  3. ~0,5° ızgara ilçe içindeki yükselti farklarını yansıtmaz.
  4. Etki, eşiğin kalıcı olarak altına inen birimlerde gelecekte ortaya çıkabilir.

**Anlamlılık, beceri skoru, mekânsal bağımlılık ve periyodisite gücü (`v3_istatistik.py`).**
- **Beceri skoru ve Diebold–Mariano testi.** Beceri skoru SS = 1 − MSE_model / MSE_ref olarak hesaplanmıştır. HLN düzeltmeli Diebold–Mariano testinde (Harvey ve diğ., 1997; h = 1, t₁₃) kayıp farkı yıl düzeyinde alınmıştır: o yılın wMAPE'si, 14 yıl. Aynı yılın birimleri bağımsız olmadığından birim-yıl düzeyinde test yapılmamıştır.

| Tahmin tarihi, model | Referans | SS (MSE) | HLN-DM | p | Daha iyi yıl |
|---|---|---|---|---|---|
| 1 Haziran, model | Naive t−1 | 0,35 | −3,34 | 0,005 | 11/14 |
| 1 Haziran, model | Naive t−2 | 0,18 | −1,43 | 0,18 | 11/14 |
| 1 Haziran, model | ort3 | 0,04 | −1,36 | 0,20 | 11/14 |
| 1 Kasım (Y−1), model | ort3 | 0,14 | −1,93 | 0,08 | 11/14 |
| 1 Haziran, + TÜİK 1. tahmin | ort3 | 0,17 | −3,64 | 0,003 | 12/14 |
| 1 Kasım, + TÜİK 2. tahmin | Naive t−2 | 0,44 | −3,56 | 0,004 | 12/14 |
| 1 Kasım, + TÜİK 2. tahmin | ort3 | 0,35 | −3,25 | 0,006 | 11/14 |

  TÜİK kalibrasyonu olmadan model, naive t−1'i anlamlı biçimde geçer. Naive t−2 ve ort3'e göre beceri skoru pozitiftir ve 14 yılın 10–11'inde daha iyidir, ancak fark 14 yılla %5 düzeyinde anlamlı değildir (p = 0,08–0,21). TÜİK kalibrasyonuyla model bütün naive yöntemleri anlamlı biçimde geçer.
- **Moran's I.** Model artığı her yıl mekânsal olarak otokorelasyonludur. Komşuluk: en yakın 5 birim. Ortalama I = 0,34 (beklenen ≈ −0,01); 14 yılın 14'ünde p < 0,05. TÜİK kalibrasyonu bunu değiştirmez (0,34), çünkü kalibrasyon yalnızca ulusal düzeyi düzeltir. Komşu ilçelerin hataları birlikte hareket eder; bu, il düzeyindeki ortak şok bulgusuyla tutarlıdır ve birim-yıl düzeyindeki testlerin etkin örneklem büyüklüğünün nominalden küçük olduğunu gösterir.
- **İki yıllık dalgalanma indeksi** (ABI = ortalama |y_t − y_{t−1}| / (y_t + y_{t−1}), 2004–2025). Medyan değerler: ilçe 0,243, il 0,228, 17 il toplamı 0,136. 17 ilin 14'ünde ilçe medyanı il değerinden yüksektir. Periyodisite toplulaştırmayla zayıflar (Maselli ve diğ., 2012 ile uyumlu). Birimin ABI'si ortalama mutlak log hatasıyla güçlü biçimde ilişkilidir (ρ = +0,59, n = 123). Hata, var/yok salınımı en sert birimlerde yoğunlaşır: Aydın (ilçe medyanı 0,36), İzmir (0,34), Gaziantep ve Kilis (0,31).

**Ölçü seçimi ve 2024'ün etkisi.** Bu belgede aksi belirtilmedikçe wMAPE, *yıl ortalamasıdır*: her doğrulama yılının üretim ağırlıklı wMAPE'sinin ortalaması alınır ve 2024 dahildir. *Havuzlanmış* wMAPE ise bütün birim-yılları üretimle ağırlıklandırır. Bu ölçüde rekor üretim yılı 2024 (3,75 Mt) baskın hale gelir. Seçili modelin iki ölçüdeki değerleri:

| Tahmin tarihi, yöntem | Yıl ort. (2024 dahil) | Yıl ort. (2024 hariç) | Havuzlanmış (2024 dahil) | Havuzlanmış (2024 hariç) |
|---|---|---|---|---|
| 1 Kasım (Y−1), model | 0,358 | 0,342 | 0,407 | 0,368 |
| 1 Haziran, model | 0,358 | 0,341 | 0,401 | 0,358 |
| 1 Haziran, + TÜİK 1. tahmin | 0,335 | 0,334 | 0,344 | 0,343 |
| 1 Kasım, model | 0,358 | 0,342 | 0,401 | 0,358 |
| 1 Kasım, + TÜİK 2. tahmin | 0,309 | 0,313 | 0,295 | 0,305 |

TÜİK 1. tahmin kalibrasyonunun kazancı büyük ölçüde 2024'ten gelir. 1 Haziran'da kazanç yıl ortalamasında 2024 dahil −0,022, hariç −0,007'dir; havuzlanmış ölçüde −0,056 ve −0,015'tir. 2. tahmin kalibrasyonunun kazancı 2024 hariç de belirgindir (−0,029).

**TÜİK kalibrasyonsuz model, h = 1 kesimleri (`v3_kesim_tablosu.py`; model eğitilmez).** Kayıtlı doğrulama tahminleri, 2012–2025, 123 birim, n = 1.720 birim-yıl. Üç kesimde de Y−1 verimi bilinir; aradaki fark yalnız Haziran sonrası hava bilgisidir. RMSE ve MAE kg/ağaç; toplam hata 17 il üretim toplamının mutlak yüzde hatasıdır.

| Kesim | Yöntem | RMSE | MAE | R² | wMAPE yıl ort. | 2024 hariç | wMAPE havuz | Toplam hata ort. / medyan | 2024 toplam hata |
|---|---|---|---|---|---|---|---|---|---|
| 1 Haziran | Seçili model | 7,44 | 5,52 | 0,17 | 0,357 | 0,340 | 0,400 | %20,8 / %15,7 | −%51,0 |
| 1 Eylül | Seçili model | 7,46 | 5,54 | 0,17 | 0,358 | 0,341 | 0,401 | %20,9 / %15,8 | −%51,1 |
| 1 Kasım | Seçili model | 7,46 | 5,54 | 0,17 | 0,358 | 0,341 | 0,401 | %20,9 / %15,9 | −%51,2 |
| (her üçü) | ort3 | 7,59 | 5,80 | 0,14 | 0,377 | 0,369 | 0,397 | %23,0 / %17,1 | −%41,4 |
| 1 Haziran | + TÜİK 1. tahmin | 6,93 | 5,35 | 0,28 | 0,335 | 0,334 | 0,344 | %22,3 / %19,9 | −%21,8 |
| 1 Kasım | + TÜİK 2. tahmin | 6,13 | 4,68 | 0,44 | 0,308 | 0,312 | 0,295 | %5,4 / %2,4 | −%3,0 |

Kalibrasyonsuz model Haziran'dan Kasım'a iyileşmez; yaz ve sonbahar havası doğrulamada ek bilgi taşımaz. Haziran sonrasındaki bütün kazanç TÜİK tahminlerinden gelir.

**Conformal tahmin aralıkları, birim düzeyi (`v3_conformal.py`; model eğitilmez, operasyonel aralık değişmedi).**
- **Kurulum.** Kayıtlı doğrulama tahminleri; 1 Haziran'da TÜİK'siz seçili model, 1 Kasım'da seçili model + TÜİK 2. tahmin. Her test yılı t için kalibrasyon yalnız t'den önceki doğrulama yıllarının artıklarını kullanır; en az 3 yıl gerektiği için test yılları 2015–2025'tir (11 yıl × 123 birim = 1.353). Alt sınır 0'a kırpılır. Sızıntı (kalibrasyon yılı < t, ölçekte yalnız ≤ t−1 verimi) ve NaN kontrolleri `assert` ile güvenceye alınmıştır.
- **Yöntemler.**
  - Gauss: f ± z·σ; σ, geçmiş artıkların RMS'idir.
  - Sabit conformal: genişleyen pencerede |r|'nin sonlu örneklem düzeltmeli kuantili.
  - Ölçek-normalize: skor |r| / s_u; s_u, birimin t−1'e kadarki verimlerinin ölçekli MAD'idir. Alt taban, o yılın birimler arası 10. yüzdeliğidir. Kalibrasyon skorları da kendi yıllarında bilinen ölçekle normalize edilir.
  - ACI: ölçek-normalize skorlar üzerinde, yıllık toplu güncelleme ve γ = 0,1 (ayarlanmamıştır).
  - \* Ardışık fark: Akhisar teşhisinden **sonra** eklenmiştir. s_u = birimin geçmiş ardışık yıl farklarının medyanı (|y_s − y_(s−1)|).
- Genişlik ve Winkler skoru kg/ağaç cinsindendir; Winkler'in α'sı nominal düzeyden gelir. Kapsam, birim-yılların ağırlıksız oranıdır.

| Kesim | Düzey | Yöntem | Kapsam | Yıl min–max | 2024 | Üretim ağırlıklı | Genişlik | Winkler |
|---|---|---|---|---|---|---|---|---|
| 1 Haziran | %80 | Gauss (geçmiş RMS) | 0,77 | 0,41–0,91 | 0,41 | 0,65 | 16,0 | 27,5 |
| 1 Haziran | %80 | Conformal, sabit genişlik | 0,72 | 0,39–0,88 | 0,39 | 0,61 | 14,5 | 27,9 |
| 1 Haziran | %80 | Ölçek-normalize (MAD) | 0,77 | 0,44–0,95 | 0,44 | 0,66 | 18,0 | 27,7 |
| 1 Haziran | %80 | Ölçek-normalize + ACI | 0,77 | 0,44–0,95 | 0,44 | 0,67 | 18,1 | 27,9 |
| 1 Haziran | %80 | Ölçek-normalize (ardışık fark)* | 0,77 | 0,46–0,92 | 0,46 | 0,68 | 18,8 | 28,2 |
| 1 Haziran | %90 | Gauss (geçmiş RMS) | 0,87 | 0,56–0,98 | 0,56 | 0,75 | 20,1 | 34,9 |
| 1 Haziran | %90 | Conformal, sabit genişlik | 0,85 | 0,50–0,97 | 0,50 | 0,72 | 18,9 | 35,9 |
| 1 Haziran | %90 | Ölçek-normalize (MAD) | 0,90 | 0,64–0,98 | 0,64 | 0,80 | 24,5 | 33,9 |
| 1 Haziran | %90 | Ölçek-normalize + ACI | 0,89 | 0,61–0,98 | 0,61 | 0,79 | 24,2 | 34,4 |
| 1 Haziran | %90 | Ölçek-normalize (ardışık fark)* | 0,90 | 0,64–0,98 | 0,64 | 0,82 | 25,7 | 34,6 |
| 1 Kasım | %80 | Gauss (geçmiş RMS) | 0,81 | 0,64–0,94 | 0,72 | 0,77 | 14,9 | 21,7 |
| 1 Kasım | %80 | Conformal, sabit genişlik | 0,76 | 0,58–0,92 | 0,66 | 0,72 | 13,6 | 21,8 |
| 1 Kasım | %80 | Ölçek-normalize (MAD) | 0,82 | 0,67–0,95 | 0,75 | 0,77 | 18,1 | 23,8 |
| 1 Kasım | %80 | Ölçek-normalize + ACI | 0,81 | 0,67–0,94 | 0,72 | 0,76 | 17,6 | 23,7 |
| 1 Kasım | %80 | Ölçek-normalize (ardışık fark)* | 0,82 | 0,68–0,94 | 0,80 | 0,80 | 18,5 | 24,4 |
| 1 Kasım | %90 | Gauss (geçmiş RMS) | 0,90 | 0,77–0,97 | 0,82 | 0,85 | 18,9 | 26,8 |
| 1 Kasım | %90 | Conformal, sabit genişlik | 0,88 | 0,74–0,96 | 0,79 | 0,83 | 17,6 | 26,9 |
| 1 Kasım | %90 | Ölçek-normalize (MAD) | 0,92 | 0,77–0,99 | 0,89 | 0,89 | 24,0 | 29,6 |
| 1 Kasım | %90 | Ölçek-normalize + ACI | 0,92 | 0,76–0,99 | 0,87 | 0,88 | 23,4 | 29,5 |
| 1 Kasım | %90 | Ölçek-normalize (ardışık fark)* | 0,93 | 0,80–0,98 | 0,89 | 0,91 | 26,0 | 31,0 |

| Kesim, %80 | Grup | Sabit: kapsam / genişlik | Gauss | Ölçek-normalize (MAD) | Ölçek-normalize (ardışık fark)* |
|---|---|---|---|---|---|
| 1 Haziran | Manisa Akhisar (n = 11) | 0,64 / 14,6 | 0,64 / 16,1 | 0,45 / 11,5 | 0,36 / 10,0 |
| 1 Haziran | Manisa (Akhisar hariç) (n = 66) | 0,74 / 14,6 | 0,76 / 16,1 | 0,73 / 14,4 | 0,77 / 16,9 |
| 1 Haziran | Aydın (n = 176) | 0,65 / 14,6 | 0,73 / 16,1 | 0,76 / 20,6 | 0,86 / 25,3 |
| 1 Haziran | İzmir (n = 176) | 0,64 / 14,6 | 0,67 / 16,1 | 0,84 / 22,9 | 0,88 / 26,8 |
| 1 Haziran | Diğer (n = 924) | 0,75 / 14,5 | 0,79 / 16,0 | 0,76 / 16,9 | 0,74 / 16,3 |
| 1 Haziran | Ölçeği düşük üçte bir (n = 451) | 0,80 / 14,5 | 0,86 / 16,0 | 0,61 / 10,2 | 0,69 / 13,3 |
| 1 Haziran | Ölçeği orta üçte bir (n = 451) | 0,73 / 14,5 | 0,78 / 16,0 | 0,82 / 17,3 | 0,80 / 18,3 |
| 1 Haziran | Ölçeği yüksek üçte bir (n = 451) | 0,63 / 14,6 | 0,66 / 16,1 | 0,88 / 26,4 | 0,83 / 24,8 |
| 1 Kasım | Manisa Akhisar (n = 11) | 0,91 / 13,6 | 0,91 / 14,9 | 0,73 / 11,4 | 0,64 / 9,6 |
| 1 Kasım | Manisa (Akhisar hariç) (n = 66) | 0,80 / 13,7 | 0,85 / 15,0 | 0,79 / 14,4 | 0,82 / 16,6 |
| 1 Kasım | Aydın (n = 176) | 0,74 / 13,7 | 0,78 / 15,0 | 0,85 / 20,6 | 0,91 / 25,3 |
| 1 Kasım | İzmir (n = 176) | 0,68 / 13,7 | 0,75 / 15,0 | 0,89 / 23,0 | 0,92 / 26,6 |
| 1 Kasım | Diğer (n = 924) | 0,78 / 13,6 | 0,83 / 14,9 | 0,81 / 17,0 | 0,79 / 16,0 |
| 1 Kasım | Ölçeği düşük üçte bir (n = 451) | 0,81 / 13,6 | 0,86 / 14,9 | 0,65 / 10,2 | 0,73 / 13,0 |
| 1 Kasım | Ölçeği orta üçte bir (n = 451) | 0,78 / 13,6 | 0,82 / 14,9 | 0,88 / 17,2 | 0,86 / 17,9 |
| 1 Kasım | Ölçeği yüksek üçte bir (n = 451) | 0,70 / 13,6 | 0,76 / 15,0 | 0,94 / 26,8 | 0,88 / 24,7 |


- **Kapsam.** Hiçbir yöntem 1 Haziran'da nominal düzeye ulaşmaz (%80 için 0,72–0,77). Yıllar arası yayılma çok büyüktür: en kötü yıl 2024 (0,39–0,46), ardından 2022 (0,55–0,60). Hata yıl ortak şokundan gelir. Bu yüzden birim-yıllar değiştirilebilir (exchangeable) değildir; etkin örneklem 123 × 11 değil, 11 yıla yakındır. Conformal'ın marjinal kapsam güvencesi bu yapıda geçerli değildir. Sabit conformal, Gauss'tan daha az kapsar, çünkü RMS ağır kuyrukla şişer ve Gauss aralığını genişletir. Üretim ağırlıklı kapsam 1 Haziran'da 0,08–0,12, 1 Kasım'da 0,02–0,05 daha düşüktür: büyük birimler daha sık kaçırılır.
- **Keskinlik ve Winkler.** Ortalama Winkler skorunda yöntemler arasındaki fark küçüktür: %80'de Gauss en iyidir (27,5 ve 21,7). %90'da 1 Haziran'da ölçek-normalize (33,9), 1 Kasım'da Gauss (26,8) öndedir. Ölçek-normalize yöntem 2024 Winkler'ini belirgin düşürür (1 Haziran %90: 96,4 → 66,5), ama aralığı sabit conformal'a göre %24–36 genişletir.
- **Birim heterojenliği.** Ölçek-normalize yöntem Aydın ve İzmir'de kapsamı toparlar (1 Haziran %80: 0,65 → 0,76 ve 0,64 → 0,84). **Manisa Akhisar'da ise kapsamı düşürür** (0,64 → 0,45; 1 Kasım 0,91 → 0,73). Nedeni şudur: Akhisar 2010–2017'de 5–7 kg/ağaçlık düz bir dönem geçirmiştir. Bu yüzden geçmiş ölçeği küçüktür (2017–2021'de MAD 2,1–3,4; 2020'de birimlerin en düşük %6'sı). Oysa 2018'den sonra sert var/yok salınımına girmiştir (19 → 6,5 → 16 → 12 → 21 → 5,7 → 23). Sonradan denenen ardışık fark ölçeği de bunu düzeltmez (0,36), çünkü sorun ölçünün türü değil, rejim değişimidir. Ölçek üçte birlerine bakıldığında ölçekleme dengesizliği tersine çevirir: sabit genişlikte yüksek ölçekli birimler az kapsanırken (0,63), ölçek-normalize yöntemde düşük ölçekliler az kapsanır (0,61). Artık, birim oynaklığıyla orantılı değil, ondan daha yavaş büyür.
- **ACI.** 11 yıllık güncellemede α_t (nominal 0,20) 0,16–0,22 aralığında kalır; etkisi ihmal edilebilir düzeydedir.
- **Uyarı.** Seçili modelin hiperparametreleri 2012–2025 doğrulama yıllarıyla seçilmiştir. Bu yüzden artıklar hafif iyimser olabilir; gerçek kapsam tablodakinden biraz düşük olabilir.
- **Sonuç.** Hiçbir yöntem bütün ölçütlerde baskın değildir. Ölçek-normalize conformal, il düzeyindeki dengesizliği ve 2024 skorunu iyileştirir, ama düşük ölçekli birimleri ve Akhisar'ı kötüleştirir. Ortalama Winkler'de Gauss'u geçmez. Operasyonel aralık değiştirilmemiştir.

**v2 operasyonel düzen.** 1 Ekim (Y−1) – 1 Mart arasındaki tahminlerde v1 modeli kullanılır. TÜİK tahmini yayımlandıktan ve Y−1 birim verimleri bilindikten sonra (1 Haziran ve sonrası) kalibrasyon uygulanır. Belirsizlik aralıkları kalibre edilmemiş modelin doğrulama artıklarından türetildiği için temkinlidir (geniştir). Eğitilmiş modeller `data/model/egitilmis/<yıl>_kesim<k>/` altında XGBoost JSON ve scikit-learn joblib dosyaları olarak saklanır. Her model, özellik listesi ve kalibrasyon çarpanıyla birlikte `meta.json` içinde belgelenir. `python src/model_kaydet.py <dizin>` raporla aynı tahmini üretir.

**Hiperparametre araması (v2).** `model_arama.py` 2012–2025 için yeniden çalıştırılmıştır (`--son-yil 2025 --haric 2024`; 30 HGB ve 30 XGBoost adayı). Seçim ölçütü, 2024 hariç yıl ortalaması wMAPE'dir. Seçilen yapılandırmalar v1'e çok yakındır; aynı yıllarda operasyonel L1 kaybıyla fark 0,004'ten küçüktür. v1'in seçimi ve arama tabloları `data/model/donmus/v1/` altında saklanır. Doğrulama yılları artık `secili_model.json` dosyasından okunur. v2 doğrulaması ve aralık artıkları 2012–2025'i kapsar.

**v2 doğrulaması (2012–2025, `dogrulama_ozeti.py`).** h = 2 satırları (1 Ekim/1 Kasım Y−1, 1 Mart) 4.12.2026 eğitim penceresi düzeltmesinden sonraki değerlerdir (bkz. 8d); düzeltmeden önce 0,356–0,358 idi.

| Tahmin tarihi | Model | Birim wMAPE (yıl ort.) | 2024 hariç | 17 il toplam hatası (ort. / medyan) | P5–P95 kapsama | ort3 wMAPE |
|---|---|---|---|---|---|---|
| 1 Ekim (Y−1) | seçili | 0,372 | 0,360 | %21,8 / %20,2 | 11/14 | 0,391 |
| 1 Kasım (Y−1) | seçili | 0,370 | 0,360 | %21,4 / %18,4 | 11/14 | 0,391 |
| 1 Mart | seçili | 0,370 | 0,360 | %21,4 / %18,4 | 11/14 | 0,391 |
| 1 Haziran | seçili + TÜİK 1. tahmin | 0,335 | 0,334 | %22,3 / %19,8 | 11/14 | 0,377 |
| 1 Ekim | seçili + TÜİK 1. tahmin | 0,333 | 0,332 | %22,7 / %19,9 | 11/14 | 0,377 |
| 1 Kasım | seçili + TÜİK 2. tahmin | 0,309 | 0,313 | %5,4 / %2,4 | 11/14 | 0,377 |

**Aralıklar.** Kalibrasyon uygulandığında aralık, kalibrasyonlu geriye dönük tahminlerin gerçek/tahmin oranlarından kurulur. Haziran–Ekim arasında bu oranlar TÜİK 1. tahmininin kendi hatalarını taşır: 0,64 (2018) ile 1,68 (2022) arası. Bu yüzden aralık geniştir ve bu genişlik gerçekçidir. 2. tahminden sonra oranlar 0,93–1,07 bandına daralır.

**Reddedilen düzeltme.** TÜİK 1. tahmini 2013–2021'de çoğunlukla iyimserdir. Genişleyen pencereyle hesaplanan medyan oranla yapılan sapma düzeltmesi, 17 il toplam hatasını %22,3'ten %19,7'ye indirmiş, ancak birim wMAPE'yi 0,335'ten 0,354'e kötüleştirmiş ve 2024 hatasını −22'den −33'e çıkarmıştır. Bu nedenle uygulanmamıştır.

**Özellik önemi (v2, SHAP, `ozellik_onemi.csv`).** 1 Ekim (Y−1) tahmininde en önemli özellikler lag1, ort3, kış NAO'su ve kış yağışıdır. Haziran ve sonrasında lag2 en üste çıkar (iki yıllık periyodisite); onu sonbahar ve kış minimum sıcaklık anomalileri ile çiçeklenme radyasyonu izler.

**Gerçek zamanlı test (2026).** TÜİK 1. tahmini (21.05.2026) ülke geneli için +%55,7 (3,81 Mt), 2. tahmini (23.10.2026, press 58008) +%75,5 (4,30 Mt) öngörmüştür. 2. tahmin geçmişte kesin rakamdan ortalama %2,5 sapmıştır. Hava verisi ise 2026 Nisan–Mayıs döneminin kayıtların en yağışlı (145 mm) ve en serin (14,9 °C) çiçeklenmesi olduğunu gösteriyordu; 2023 örüntüsüne benzeyen bu durum zayıf bir yıla işaret ediyordu. TÜİK 2. tahmini bu beklentiyi doğrulamamıştır. UZZK de 2026/27 için 4,03 Mt zeytin ve 588 bin ton zeytinyağı beklediğini açıklamıştır (basına yansıması 15.11.2026). Bu, TÜİK 2. tahmininin (4,30 Mt) %6 altındadır; modelin 17 il tahmini (4,06 Mt) iki resmî rakamın arasında kalır. Kesin veri (25.12.2026) 2. tahmini teyit ederse 2026, aşağıdaki sonuçları verecektir:

| 17 il toplamı (2026, 1 Ekim–30 Ekim tahmini) | Üretim (t) | 2. tahmine göre |
|---|---|---|
| Son 3 yıl ortalaması (ort3) | 2.480.234 | −%39 |
| İki yıl önceki verim (Y−2 naif) | 3.634.967 | −%11 |
| v2, kalibrasyonsuz (seçili model) | 2.275.965 | −%44 |
| v2 + TÜİK 1. tahmini | 3.603.902 | −%11 |
| **v2 + TÜİK 2. tahmini (operasyonel, 30.10.2026)** | **4.062.597** (P5–P95: 3,20–4,34 Mt) | — |

Ön yorum: 2022–2026'da senkronize iki yıllık periyodisite sürmektedir: bol, kıt, bol, kıt, bol. Model, yalnız başına bu rejimin genliğini yine ciddi biçimde düşük tahmin etmiştir. Çiçeklenme yağışı ve bulutluluk tek başına güvenilir bir "kıt yıl" sinyali değildir; 2011 ve 2026 bunun karşı örnekleridir. TÜİK tahminleriyle kalibrasyon, bu rejimde en büyük kazancı sağlamaktadır. Kesin değerlendirme TÜİK kesin verisi ve ilçe verisi (2027) yayımlandığında yapılacaktır.

## 8d. Eğitim penceresi düzeltmesi ve ölçüt bulgusu (4 Aralık 2026)

Ayrıntı ve ön kayıt: `docs/raporlar/Deney Kampanyasi 2026-12-04.md`, `Deney Protokolu 2026-12-04.md`.

**Eğitim penceresi sızıntısı.**
- **Sorun.** Doğrulamada Y yılının modeli `yil < Y` satırlarıyla eğitiliyordu. h = 2 tahmin tarihlerinde (1 Ekim/1 Kasım Y−1, 1 Mart) Y−1 yılının hedefi o tarihte yayımlanmamıştır, ama eğitime giriyordu.
- **Düzeltme.** `model_tahmin.egitim_penceresi` eğitimi `yil ≤ Y − h` ile sınırlar; `model_arama.py` aynı pencereyi kullanır. Sızıntı testleri pencereyi ve bütün kesimlerin seçili modelini kilitler (22 test).
- **Etki.**
  - h = 2 tahmin tarihlerinde birim wMAPE 0,356–0,358'den 0,370–0,372'ye çıkmıştır; 2024 hariç değerler 0,339–0,342'den 0,360'a.
  - 17 il toplam hatası medyanı %15–17'den %18–20'ye yükselmiştir. Model yine son 3 yıl ortalamasını geçer (0,391).
  - h = 1 tarihleri değişmez.
  - Operasyonel tahmin etkilenmez: Y−1 verimi yokken eğitim satırları zaten süzülür.
- **Model araması.** Düzeltilmiş pencereyle yeniden çalıştırılmıştır. h = 2 seçimleri değişmiştir: 2024 hariç 0,330–0,332 (sızıntılı) yerine 0,348–0,349; ort3 0,384. h = 1 seçimleri ve parametreleri aynıdır. Eski seçim `data/model/donmus/v2_pencere_oncesi/` altında saklanır.
- **Etkilenen eski deneyler.** 8c'deki h = 2 sonuçları (1 Kasım (Y−1) sütunu, v3_hiyerarsik kesim −1) eski pencereyle üretilmiştir. Karşılaştırmalar aynı pencereyle eşleştirildiği için sıralamaları geçerlidir, ama mutlak değerler ~0,014 iyimserdir.

**Ölçüt bulgusu.**
- **Neden.** Belgedeki wMAPE = Σ U·|y − ŷ| / Σ U·y (U = gerçek üretim = ağaç × verim), verimi y² ile ağırlıklandırır. Bayes-optimal nokta tahmini yukarı kayar.
- **Örnek.** Bütün tahminleri ×1,10 yapmak bu ölçütü 0,3569'dan 0,3476'ya "iyileştirir", ama 17 il toplam hatasını %20,8'den %25,0'a çıkarır.
- **Doğal ölçüt.** Ton wMAPE = Σ|U − Û| / ΣU (Û = ağaç × tahmin). Bu ölçütte:
  - TÜİK 1. tahmin kalibrasyonu 1 Haziran'da kazanç değil kayıptır: 0,413 → 0,422.
  - TÜİK 2. tahmin kalibrasyonu gerçek kazançtır: 1 Kasım'da 0,415 → 0,360.
- **Literatürle ilişki.**
  - Ton wMAPE, klasik WAPE'dir (MAD/ortalama; Kolassa ve Schütz, 2007). Mutlak hatayı minimize ettiği için optimal nokta tahmini medyandır; sağa çarpık dağılımda bu, ortalamanın altında kalır.
  - Belgedeki mevcut ölçüt bundan farklıdır: mutlak hata ağaç sayısının yanında verimin kendisiyle (U = ağaç × y) bir kez daha ağırlıklandırılır. Ağırlığı y ile orantılı mutlak kaybın optimumu, y ile ağırlıklı medyandır ve medyanın üzerindedir. Yukarı sapma ödülü bu ek ağırlıktan doğar; klasik WAPE'nin bir özelliği değildir.
  - Nokta tahmini ile değerlendirme ölçütünün tutarlılığı için: Gneiting (2011).
- **Karar.** Model seçim ölçütü bu sürümde değiştirilmemiştir. Ton ölçütü ikinci birincil ölçüt olarak raporlanır. 1. tahmin kalibrasyonunun operasyonel kullanımı 2026 kesin verisiyle yeniden değerlendirilecektir.

**Aralık kesimleri.** `model_arama.py` 0 ve 12 kesimlerini (1 Aralık) aramaz. Aralık'ta doğrulama `arama|secili` üretmediği için operasyonel aralık hesabı boş artıkla duruyor ve günlük tahmin 1 Aralık'tan beri güncellenmiyordu. `secili_yukle`, aramada olmayan kesime aynı ufuktaki en yakın önceki (yoksa sonraki) kesimin seçimini verir: 12 → 11, 0 → −1.

## 8e. Zaman serisi temel modelleri, sıfır eğitim (`v3_tsfm.py`, 12 Aralık 2026)

- **Modeller.** Chronos-2 (Amazon, Apache-2.0) iki biçimde: her birim ayrı, ve 294 birim tek grup (`cross_learning`, grup dikkati). TiRex (NX-AI, tek değişkenli). TabPFN v2 regresörü (Prior Labs), seçili modelin gecikme özellikleriyle tablo regresyonu olarak.
- **Düzen.** Aynı ileriye dönük düzen (2012–2025, yalnız Y−h ve öncesi; 8d'deki düzeltilmiş pencere). Kovaryat verilmemiştir: zaman serisi modellerine yalnız verim geçmişi, TabPFN'e gecikme özellikleri.
- **Karşılaştırma.** Kayıtlı seçili modelle (h = 2: 1 Kasım (Y−1); h = 1: 1 Haziran, TÜİK'siz) ve iki modelin eşit ağırlıklı ortalamasıyla yapılmıştır. Serisi 2012'de başlayan bir birimin 3–4 erken yılı (< 3 yıllık geçmiş) bütün yöntemlerden çıkarılmıştır.
- **Ortam.** TabPFN-2.5 ağırlıkları lisans onayı gerektirdiğinden v2 kullanılmıştır. CPU'da ~5.700 eğitim satırı için ön eğitim sınırı açıkça kaldırılmış, alt örneklem yapılmamıştır.

| Tahmin tarihi | Yöntem | wMAPE yıl ort. (mevcut) | Fark ± SE | Daha iyi yıl | Ton wMAPE | Fark ± SE |
|---|---|---|---|---|---|---|
| 1 Kasım (Y−1) | Seçili model | 0,370 | — | — | 0,418 | — |
| 1 Kasım (Y−1) | Chronos-2, grup | 0,367 | −0,003 ± 0,014 | 5/14 | 0,423 | +0,005 ± 0,016 |
| 1 Kasım (Y−1) | TiRex | 0,375 | +0,004 ± 0,015 | 4/14 | 0,436 | +0,018 ± 0,018 |
| 1 Kasım (Y−1) | TabPFN v2 | 0,355 | −0,016 ± 0,020 | 8/14 | 0,432 | +0,014 ± 0,024 |
| 1 Kasım (Y−1) | **Ortalama: seçili + Chronos-2 grup** | **0,358** | **−0,013 ± 0,006** | **9/14** | **0,409** | **−0,009 ± 0,008** |
| 1 Kasım (Y−1) | Ortalama: seçili + TabPFN | 0,354 | −0,017 ± 0,010 | 9/14 | 0,416 | −0,002 ± 0,012 |
| 1 Haziran | Seçili model | 0,357 | — | — | 0,413 | — |
| 1 Haziran | Chronos-2, grup | 0,380 | +0,023 ± 0,016 | 5/14 | 0,446 | +0,033 ± 0,016 |
| 1 Haziran | TiRex / TabPFN v2 | 0,397 / 0,401 | +0,040 / +0,044 | 5 / 4 | 0,468 / 0,494 | +0,055 / +0,081 |
| 1 Haziran | Ortalama: seçili + Chronos-2 grup | 0,354 | −0,003 ± 0,008 | 7/14 | 0,416 | +0,003 ± 0,009 |

- **Tek başına.** Temel modellerin hiçbiri seçili modeli anlamlı biçimde geçmez. 1 Haziran'da hepsi ort3'ün (0,377) bile gerisindedir.
  - Chronos-2'de seriler arası öğrenme (grup), tek seriye göre her iki tarihte daha iyidir (1 Kasım (Y−1): 0,367'ye karşı 0,378; 1 Haziran: 0,380'e karşı 0,391).
  - TabPFN'in 1 Kasım (Y−1)'deki mevcut ölçüt kazancı ton ölçütünde kayba döner (+0,014). Bu, 8d'deki yukarı sapma ödülüyle tutarlıdır.
- **Topluluk.** Seçili model ile Chronos-2 grup ortalaması 1 Kasım (Y−1)'de iki ölçütte de iyileştirir: mevcut −0,013 ± 0,006 ve 14 yılın 9'u (2024 hariç −0,009); ton −0,009 ± 0,008.
  - Ön kayıtlı kabul ölçütünün yalnız bu kesimdeki koşullarını sağlar. 1 Haziran'da etkisizdir (mevcut −0,003, ton +0,003). HLN-DM p = 0,08 (mevcut) ve 0,30 (ton).
  - Kullanıcının TimesFM denemesindeki örüntüyle aynıdır: topluluk kazancı yalnız erken tahminde görülür.
  - Operasyonel modele alınmamıştır. Random Forest topluluğu gibi 2026 kesin verisiyle bağımsız olarak sınanacak adaydır.
- **Hava kovaryatları (Chronos-2 grup + 7 anomali).** Kovaryatlar: önceki yaz sıcak günleri, kış soğuklaması, Mart donu, çiçeklenme Tmax ve yağışı, yaz sıcak günleri, su yılı yağışı.
  - Her yılın değeri, seçili modelin o tahmin tarihinde gördüğü özelliktir; gözlenmemiş aylar ECMWF tahmini ya da klimatolojiyle doldurulur.
  - Geçmiş yıllar geçmiş kovaryat, Y−h+1..Y yılları gelecekte bilinen kovaryat olarak verilmiştir. 2004–2005 anomalileri eksiktir; Chronos-2 eksik kovaryatı kabul eder.

| Tahmin tarihi | Yöntem | wMAPE (mevcut) | Fark ± SE | Daha iyi yıl | Ton wMAPE | Fark ± SE |
|---|---|---|---|---|---|---|
| 1 Kasım (Y−1) | Chronos-2 grup, havasız / havalı | 0,367 / 0,375 | −0,003 / +0,005 | 5 / 4 | 0,423 / 0,428 | +0,005 / +0,010 |
| 1 Kasım (Y−1) | Ortalama: seçili + Chronos-2, havasız / havalı | 0,358 / 0,363 | −0,013 / −0,007 ± 0,004 | 9 / 9 | 0,409 / 0,412 | −0,009 / −0,006 |
| 1 Haziran | Chronos-2 grup, havasız / havalı | 0,380 / 0,366 | +0,023 / +0,009 | 5 / 6 | 0,446 / 0,431 | +0,033 / +0,018 |
| 1 Haziran | Ortalama: seçili + Chronos-2, havasız / havalı | 0,354 / 0,349 | −0,003 / −0,008 ± 0,007 | 7 / 8 | 0,416 / 0,410 | +0,003 / −0,003 ± 0,008 |

  - **1 Kasım (Y−1).** Hava kovaryatı Chronos-2'yi bozar (0,367 → 0,375). O tarihte hedef yılın havası büyük ölçüde klimatoloji ve mevsimsel tahmindir; kovaryat gürültü ekler. Kullanıcının TimesFM denemesindeki "hava kovaryatı bozdu" bulgusuyla aynıdır.
  - **1 Haziran.** Hava kovaryatı yardım eder (0,380 → 0,366). Kış ve ilkbahar havası gözlenmiştir ve grup dikkati bölgesel-yıllık hava sinyalini birimler arasında paylaşabilir.
  - **Kabul.** 1 Haziran'daki havalı topluluk mevcut ölçütte −0,008 (8/14 yıl, 2024 hariç −0,006) verir. Ton ölçütündeki kazanç (−0,003) kabul eşiğinin altındadır. Bu nedenle 1 Haziran için de yalnız aday olarak kaydedilmiştir.

## 9. Yeniden üretilebilirlik
- **Sızıntı testleri** (`tests/test_sizinti.py`, 22 test) GitHub Actions'ta her gün modelden önce çalışır; testler geçmezse tahmin üretilmez. Testler şunları doğrular:
  - Kesim sonrasındaki aylarda gözlem verisi değiştirilince özellikler değişmez. Kontrol testi olarak, kesim öncesi değiştirilince değiştikleri de doğrulanır.
  - Gecikmeler ufuk içindeki yılları kullanmaz.
  - TÜİK tahmini yayın tarihinden önce, Y−1 kesin verisi yayımlanmadan da kullanılmaz.

  Testler 30.10.2026'da bir sızıntı buldu. 1 Ekim (Y−1) kesiminde hedef yılın Eylül–Ekim klimatolojisi, henüz gözlenmemiş Y−1 Ekim'ini içeriyordu. Düzeltmeden sonra bu kesimde birim wMAPE 0,3560'tan 0,3563'e çıktı; diğer kesimler değişmedi.
- **TÜİK otomasyonu:** TÜİK bülten zinciri `src/tuik_bulten_kontrol.py` ile her gün kontrol edilir. Yeni 1. tahmin, 2. tahmin ya da kesin bülten varsa zeytin satırı otomatik eklenir.
- Bütün indirmeler anahtarsız, açık kaynaklardandır. Ham yanıtlar önbelleğe alınır, indirmeler kaldığı yerden devam eder.
- GitHub Actions iş akışı (`.github/workflows/hava_verisi.yml`) verileri her gün günceller ve tahmini yeniler. Tam doğrulama pazartesileri yapılır.
- Tam yeniden üretim:
  ```bash
  python src/model_arama.py --genis        # model seçimi (~40 dk)
  python src/model_tahmin.py --genis --kayip l1
  python src/dogrulama_ozeti.py
  python src/onem_analizi.py --genis --kesim=-2,6,10
  ```
- Ortam: Python 3.13, pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1, xgboost 3.4.1, scipy 1.18.1 (`requirements.txt` ve iş akışında sabit). Sonuçlar kütüphane sürümüne duyarlıdır. 2.11.2026'daki tam doğrulama, sürümleri sabitlenmemiş Python 3.11 ortamında çalıştı ve aynı veriyle birim wMAPE'yi 0,358'den 0,373'e çıkardı (havuzlanmış 0,401'den 0,416'ya). Belgedeki bütün sonuçlar yukarıdaki sabit ortamda üretilmiştir. Aynı incelemede NASA POWER'ın ön sürüm verisinde Eylül–Ekim 2026 için hatalı yağış değerleri görüldü (Adana: 702 ve 1239 mm); sonraki güncelleme bunları düzeltti (32 ve 78 mm). Bu değerler yalnızca 2026 tahminini etkiler, doğrulamayı etkilemez.

## Kaynaklar
- Abatzoglou, J. T., Dobrowski, S. Z., Parks, S. A., Hegewisch, K. C. (2018). TerraClimate, a high-resolution global dataset of monthly climate and climatic water balance from 1958–2015. *Scientific Data*, 5, 170191. doi:10.1038/sdata.2017.191
- Allen, R. G., Pereira, L. S., Raes, D., Smith, M. (1998). *Crop evapotranspiration* (FAO Irrigation and Drainage Paper 56). FAO.
- Çolakoğlu, A. C., Tunalıoğlu, R. (2010). Aydın ilinde zeytin üretimi ile iklim verileri arasındaki ilişkilerin belirlenmesi. *ADÜ Ziraat Fakültesi Dergisi*, 7(1), 71–77.
- Gneiting, T. (2011). Making and evaluating point forecasts. *Journal of the American Statistical Association*, 106(494), 746–762.
- Gündeşli, M. A., Küden, A. (2020). Çukurova zeytin gen kaynağı bahçesinde çeşitlerin soğuklama gereksinimi (2016–2017). Aktaran: zeytin.net, "Zeytinde soğuklama gereksinimi".
- Kolassa, S., Schütz, W. (2007). Advantages of the MAD/Mean ratio over the MAPE. *Foresight*, 6, 40–43.
- de Melo-Abreu, J. P. ve diğ. (2004). Modelling olive flowering date using chilling for dormancy release and thermal time. *Agricultural and Forest Meteorology*, 125, 121–127.
- Didan, K. (2021). MOD13Q1 MODIS/Terra Vegetation Indices 16-Day L3 Global 250m SIN Grid V061. NASA LP DAAC. doi:10.5067/MODIS/MOD13Q1.061
- Hersbach, H. ve diğ. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society*, 146, 1999–2049. doi:10.1002/qj.3803
- Hargreaves, G. H., Samani, Z. A. (1985). Reference crop evapotranspiration from temperature. *Applied Engineering in Agriculture*, 1(2), 96–99.
- Linvill, D. E. (1990). Calculating chilling hours and chill units from daily maximum and minimum temperature observations. *HortScience*, 25(1), 14–16.
- Lundberg, S. M. ve diğ. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2, 56–67.
- Özaltaş, M. (2008). *Dünyada ve Türkiye'de zeytin sulaması üzerinde bir inceleme* (Yüksek lisans tezi). Ege Üniversitesi Fen Bilimleri Enstitüsü, İzmir.
- Özaltaş, M. (2024). *Zeytinde biyoiklimsel modele dayalı verim tahmini* (Doktora tezi). Ege Üniversitesi Fen Bilimleri Enstitüsü, İzmir.
- Muñoz-Sabater, J. ve diğ. (2021). ERA5-Land: a state-of-the-art global reanalysis dataset for land applications. *Earth System Science Data*, 13, 4349–4383. doi:10.5194/essd-13-4349-2021
- Ramos ve diğ. (2025). Improving early prediction of crop yield in Spanish olive groves using satellite imagery and machine learning. PMC11734994.
- Vicente-Serrano, S. M., Beguería, S., López-Moreno, J. I. (2010). A multiscalar drought index sensitive to global warming: the Standardized Precipitation Evapotranspiration Index. *Journal of Climate*, 23, 1696–1718.
- Wan, Z., Hook, S., Hulley, G. (2021). MOD11A2 MODIS/Terra Land Surface Temperature/Emissivity 8-Day L3 Global 1km SIN Grid V061. doi:10.5067/MODIS/MOD11A2.061
- Diğer veri kaynakları ve zeytin–iklim literatürü: `docs/kaynaklar/literatur_zeytin_polen.md`.
