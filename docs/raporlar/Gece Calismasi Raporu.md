# Gece çalışması raporu — 12/13 Ekim 2026

Kısaca:
- Daha çok veri indirildi ve eğitim satırı ~3 katına çıkarıldı. Model araması yapıldı.
- Birim düzeyindeki hata ort3'e göre ~%11 düştü: wMAPE 0,386 → 0,343.
- Türkiye/17 il toplam rekoltesinde, Haziran'dan itibaren L1 kayıplı model ort3'ten açıkça iyi: yıllık medyan hata %13'e karşı %16. Varsayılan model (L2) toplamda ort3'e ancak yakın.
- Yeni hava ve uydu kaynaklarının çoğu ek bilgi taşımadı. Bilgi büyük ölçüde var/yok yılı döngüsünde.
- **2023–2025 son testine dokunulmadı.** Aşağıdaki bütün sayılar 2012–2022 genişleyen pencere doğrulamasından.

## 1. Ne yapıldı

**Veri (hepsi ücretsiz, anahtarsız)**

| Kaynak | Script | Kapsam | Not |
|---|---|---|---|
| 352 birimin koordinatı | `nokta_genislet.py` | 352 birim | GeoNames. Mevcut 123 noktada yöntem farkı medyan 0 km |
| NASA POWER (229 yeni birim) | `nasa_power_indir.py --yeni-birimler` | 352 × 2003-10 → 2026-10-09 | Günlük veri artık yıllık dosyalarda |
| NASA POWER ek | `nasa_power_ek_indir.py` | 352 birim | Özgül nem, VPD, uzun dalga, profil toprak ıslaklığı, ET |
| TerraClimate + SPEI | `terraclimate_indir.py` | 352 × 2003–2025 | 4 km su açığı, toprak suyu, PDSI, VPD, AET; SPEI-1/3/6/12 (1981–2010 referansı) |
| MODIS LST | `modis_ek_indir.py` | 123 × 2003→ | MOD11A2 gündüz/gece, 27.060 parça, 0 hata |
| MODIS nem indeksi | aynı | 123 × 2003→ | MOD13Q1 NIR–SWIR2, NDVI zeytin maskesiyle |
| MODIS NPP | aynı | 123 × yıllık | MOD17A3HGF |
| MODIS NDVI (229 yeni birim) | `ndvi_indir.py` | sürüyordu | Seçili modelde NDVI yok; sonucu etkilemiyor |

Literatürden seçilen değişkenler `docs/kaynaklar/literatur_zeytin_polen.md` dosyasında (madde 18–25) kaynaklarıyla listelendi:
- Aydın soğuklama ihtiyacı (~818 saat) → günlük min/max'tan **soğuklama saati**.
- Jaén: sonbahar, Ağustos ve Şubat minimum sıcaklıkları.
- Bailén: Ağustos ve Aralık yağışı.
- Lund tezi: SPEI ve su değişkenleri.
- Ramos ve diğ. 2025: kış LST ve NDMI.

**Model**
- **Geniş eğitim** (`model_tahmin.py --genis`): eğitim 352 birimde, doğrulama ve tahmin yine 17 ilin 123 biriminde. Aynı parametrelerle 1 Haziran kesiminde yıl ortalamalı wMAPE 0,329 → 0,324.
- **Model araması** (`model_arama.py`): yol haritandaki ızgaradan 30 HGB adayı ve 30 XGBoost adayı. Karar ölçüsü ortalama yıl bazlı wMAPE. En iyi 3'er aday × 5 özellik seti × 7 kesim, ayrıca HGB+XGB topluluğu. Sonuç `data/model/secili_model.json` dosyasında, `model_tahmin.py` bunu kullanıyor.
- **Aralık kalibrasyonu:** P10–P90 bir-yıl-dışarıda testinde 11 yılın yalnızca 7'sinde tutuyordu. P5–P95'e geçildi, şimdi 8–9/11 (~%80 hedefi).
- **Doğrulama özeti ve SHAP önemi:** `dogrulama_ozeti.py` ve `onem_analizi.py`.

## 2. Sonuçlar

**Birim düzeyi (123 birim, üretim ağırlıklı wMAPE, 2012–2022)**

| Kesim | naive | ort3 | Gecikme-GBM (123 birimle eğitim) | **Seçili model** | Seçilen |
|---|---|---|---|---|---|
| 1 Ekim (Y−1) | 0.417 | 0.398 | 0.369 | **0.356** | gecikme + hava, HGB+XGB topluluğu |
| 1 Kasım (Y−1) | 0.417 | 0.398 | 0.369 | **0.359** | gecikme, topluluk |
| 1 Mart | 0.417 | 0.398 | 0.369 | **0.354** | gecikme + hava, topluluk |
| 1 Haziran | 0.419 | 0.386 | 0.373 | **0.344** | gecikme + hava, XGB |
| 1 Eylül | 0.419 | 0.386 | 0.373 | **0.345** | gecikme + hava, XGB |
| 1 Ekim | 0.419 | 0.386 | 0.373 | **0.343** | gecikme + hava, XGB |
| 1 Kasım | 0.419 | 0.386 | 0.373 | **0.344** | gecikme + hava, XGB |

Senin yol haritandaki 2016–2022 bölmesinde yıl ortalaması: seçili model 0,376–0,380, ort3 0,429–0,430.

**Kaynak katkısı:** Her kesimde, ayarlanmış en iyi model ile yıl ortalamalı wMAPE.

| Özellik seti | 1 Ekim (Y−1) | 1 Haziran | 1 Ekim |
|---|---|---|---|
| yalnızca gecikmeler | 0.331 | 0.334 | 0.334 |
| + NASA hava, türetilmiş, literatür, indeksler | 0.330 | **0.324** | **0.324** |
| + TerraClimate/SPEI, NASA ek, MODIS LST/nem/NPP, NDVI | 0.330 | 0.326 | 0.329 |
| yalnızca su değişkenleri (literatür seti) | 0.332 | 0.334 | 0.332 |
| + il/Türkiye senkronu | 0.332 | 0.339 | 0.339 |

Okuma:
- Hava, ancak **çiçeklenme gözlendikten sonra** (≥ 1 Haziran) ölçülebilir katkı veriyor, yaklaşık %3.
- Literatürde güçlü çıkan su değişkenleri (SPEI, toprak suyu) ve uydu ürünleri bu veride ek bilgi taşımadı. MODIS LST ve nem indeksi, kapsam %100 iken bile katkı vermedi (0,3289 → 0,3288).
- Bilgi büyük ölçüde var/yok yılı döngüsünde, yani gecikmelerde.

**En önemli değişkenler (XGBoost SHAP, 1 Haziran ve 1 Ekim):** gecikmelerden sonra sırasıyla:
1. Kış Doğu Atlantik örüntüsü (EA, Ara–Şub).
2. **Önceki sonbaharın minimum sıcaklık anomalisi.** Jaén regresyonlarındaki sonbahar Tmin bulgusuyla örtüşüyor.
3. Çiçeklenme dönemi radyasyon ve Tmax anomalisi.
4. NAO, Niño 3.4 ve sonbahar toprak nemi.

Uyarı: 1 Ekim (Y−1) kesiminde NAO/Niño henüz gözlenmemiş kış aylarını kapsıyor. Bu aylar geçmiş yılların ortalamasıyla doldurulduğu için bu değişkenler orada büyük olasılıkla zaman eğilimi taşıyor.

**17 il toplamı (asıl rekolte sorusu)**

| | Seçili model | ort3 |
|---|---|---|
| Yıllık ortalama mutlak hata | %18–20 | %20–21 |
| Yıllık medyan mutlak hata | %16–19 | %16–17 |
| En kötü yıl | 2022 (rekor yıl, ~1,8 kat eksik tahmin) | 2022 |

Dürüst sonuç: birim düzeyindeki iyileşme toplam düzeyde küçülüyor. Model normal yıllarda toplamı ~%5–15 **fazla**, 2017 ve 2022 gibi bolluk yıllarını çok **eksik** tahmin ediyor. Nedeni kare hata kaybı: model koşullu ortalamayı öğreniyor, verim dağılımı da sağa çarpık.

**Denenen ama varsayılan yapılmayan alternatif: L1 (mutlak hata) kaybı.** Tam hat `--kayip l1` ile yeniden koşturuldu (2012–2022):

| ≥ 1 Haziran kesimleri | L2 (varsayılan) | L1 | ort3 |
|---|---|---|---|
| Birim wMAPE | **0,343–0,346** | 0,354–0,357 | 0,386 |
| 17 il toplam, yıllık ortalama hata | %18–19 | **%16** | %20 |
| 17 il toplam, yıllık medyan hata | %16–18 | **%13** | %16 |
| Toplam aralık kapsaması (bir-yıl-dışarıda) | 8–9/11 | 8–9/11 | 9/11 |

Erken kesimlerde (≤ 1 Mart) L1'in faydası yok; orada en iyi model L2 kalıyor.

Yorum:
- Birim haritası ya da birim düzeyi doğruluk için **L2**.
- Türkiye/17 il rekolte rakamı için, Haziran'dan itibaren **L1** belirgin biçimde daha iyi. Medyan hata ort3'ten ~3 puan düşük.

Yol haritanda ana karar ölçüsü birim düzeyinde yıl bazlı wMAPE olduğu için varsayılanı değiştirmedim. Rekolte (toplam) daha önemliyse `python src/model_tahmin.py --genis --kayip l1` yeterli. Workflow'da kalıcı yapmak için o adıma `--kayip l1` eklemek gerekiyor. **Karar senin.**

## 3. Güncel tahmin (12 Ekim 2026)

| Hasat yılı | Tahmin tarihi | 17 il üretimi | ~%80 aralık |
|---|---|---|---|
| 2026 | 1 Ekim (sezon gözlenmiş) | **2,53 Mt** | 1,89 – 4,49 Mt |
| 2027 | 1 Ekim 2026 (kış ECMWF senaryolu) | **2,59 Mt** | 2,07 – 4,73 Mt |

Karşılaştırma için son yıllar: 2022: 2,85, 2023: 1,43, 2024: 3,55, 2025: 2,31 Mt.

L1 modeli (`--kayip l1`) 2026 için **2,35 Mt** veriyor (aralık 1,86–4,38 Mt), yani L2'den ~%7 düşük. Bu fark, L2'nin normal yıllarda toplamı fazla tahmin etme eğilimiyle tutarlı. 2027 için L1'de en iyi model düz gecikme-HGB (2,97 Mt).

Aralığın üst ucu geniş, çünkü 2022 benzeri bir bolluk yılı doğrulamada gerçekten olmuş ve model onu kaçırmıştı. İl bazında değerler `data/model/tahmin_il_ozet.csv`, birim bazında `tahmin_2026.csv` ve `tahmin_2027.csv` dosyalarında.

## 4. Bulunan ve düzeltilen hatalar
- **TerraClimate kesit kutusu doğuda 37,6°'de bitiyordu.** O boylamın doğusundaki 2 birim için en yakın hücre sessizce kutunun kenarından seçilmişti. Kutu genişletildi ve noktaya 0,05°'den uzak hücre artık hata veriyor.
- **NASA `--guncelle` modu**, o çalıştırmada güncellenmeyen birimlerin son 45 günlük verisini siliyordu. Düzeltildi.
- **Paralel arama işçileri** ana süreçteki `GENIS` bayrağını görmüyordu. Böylece ağırlıksız eğitimin daha iyi olduğu ortaya çıktı: karekök(ağaç) ağırlığı ve küçük birim filtresi kaldırıldı (0,363 → 0,356).
- **NASA günlük dosyası** 352 birimle 69 MB oldu ve her hafta yeniden yazılacaktı. Veri yıllık dosyalara bölündü, gzip belirleyici hale getirildi; artık yalnızca içinde bulunulan yıl değişiyor. `nasa_power_gunluk.csv.gz` hazır paketin girdisi olan 12 Ekim anlık kopyasına döndürüldü (SHA eşleşiyor).
- **SPEI hesabı:** scipy'nin genel en çok olabilirlik uydurması çok yavaştı. Standart PWM log-lojistik yönteme geçildi. Kurak aylardaki aşırı z değerleri ±3 ile sınırlandı.
- **PDSI dosyası** sunucuda büyük harfle adlanıyordu (`PDSI`), istekler sessizce başarısız oluyordu. Düzeltildi ve bu tür NetCDF olmayan yanıtlar artık loglanıyor.
- **Workflow yarışı (run 5).** Kuyruktaki ikinci çalışma tetikleyen eski commit'ten başladığı için önceki çalışmanın yazdığı veri dosyalarında rebase çakışmasıyla düştü. Checkout artık güncel `main`'den yapılıyor. Kaydederken `-X theirs` kullanılıyor, yani yarış olursa bu çalışmanın ürettiği veri kazanıyor. Yerel deneme deposunda ikili dosya çakışmasıyla test edildi ([`3469675`](https://github.com/Apollous1592/olivecast-tr/commit/3469675)).
- **Workflow NASA adımı (run 6).** Yeni birim kalmayınca `--yeni-birimler` boş listeyi birleştirmeye çalışıp çöküyordu ve ardından gelen `--guncelle`'yi de engelliyordu. Adım `continue-on-error` olduğu için görünmüyordu. Artık indirme atlanıyor. NASA ek de 4 işçiyle paralel çalışıyor.

## 5. Açık kararlar ve sınırlar
1. **TÜİK yayın gecikmesi.** Senin paketin her zaman Y−2 kullanıyor. `model_tahmin.py` 1 Mart'tan sonra Y−1 kullanıyor. Yayın tarihi doğrulanana kadar Y−2'ye geçmek istersen `ufuk()` fonksiyonunda tek satır.
2. **L1 ya da L2:** yukarıda anlatıldı.
3. **2023–2025 son testi:** model ve özellikler dondurulduğunda bir kez açılmalı. Ben açmadım.
4. **Seçim yanlılığı:** 60 aday 11 yıl üzerinde seçildi. Doğrulama skorları gerçek performansı bir miktar iyimser gösterebilir; son test bu yüzden önemli.
5. **Kalite bitleri:** MODIS LST ve NDVI'de QA bitleri uygulanmadı, yalnızca dolgu ve aralık dışı değerler atıldı. Senin paketindeki sıkı kalite politikasıyla aynı değil. Bu nedenle `ek_` özellikleri ana modelde karantinada (`ana_model=0`).
6. **Zip boyutu:** hazır paket zip'i 53 MB, GitHub'ın 50 MB uyarı eşiğini geçiyor. Her yeniden üretim geçmişe ~53 MB ekler. Sık yenilenecekse Release ya da LFS düşünülmeli.
7. **ERA5-Land:** geçmiş Open-Meteo kotasıyla Actions'ta inmeye devam ediyor (ilk ~1/3 indi). Modele henüz bağlı değil.

## 6. Dosyalar
- Kod: `src/nokta_genislet.py`, `terraclimate_indir.py`, `nasa_power_ek_indir.py`, `modis_ek_indir.py`, `model_arama.py`, `dogrulama_ozeti.py`, `onem_analizi.py` ve güncellenen `model_tahmin.py`, `ozellik_uret.py`, `nasa_power_indir.py`, `ek_kaynak_paketle.py`, `veri_hazirlama_kontrol.py`.
- Çıktılar:
  - `data/model/`: arama_A/B, secili_model.json, dogrulama_ozeti.json, ozellik_onemi.csv, tahminler.
  - `data/terraclimate/`, `data/modis/`, `data/weather/nasa_power_*`.
  - `data/hazir/olivecast_hazir.sqlite.zip`: 35 tablo, `ek_` tabloları dahil.
- Workflow:
  - Her gün tahmin.
  - Pazartesi NASA, MODIS ve tam doğrulama.
  - Ocak–Mart pazartesilerinde TerraClimate.

## 7. Kaldığımız yer (13 Ekim 2026, ~01:30 TSİ)

**Tamamlanan ve main'de olan:** [`64e381c`](https://github.com/Apollous1592/olivecast-tr/commit/64e381c), [`80ea70e`](https://github.com/Apollous1592/olivecast-tr/commit/80ea70e), [`919612c`](https://github.com/Apollous1592/olivecast-tr/commit/919612c), [`3469675`](https://github.com/Apollous1592/olivecast-tr/commit/3469675) ve bu raporla gelen `--kayip l1` seçeneği.

**Yarım kalan**
- **229 yeni birimin NDVI'si.** İndirme %51'deydi ve commit'lenmedi. Seçili model NDVI kullanmadığı için sonuçları etkilemiyor. Workflow'daki NDVI adımı yeni birimlerin yalnızca son aylarını indirir. Tam seri gerekirse yerelde şu komut kaldığı yerden devam eder: `python src/ndvi_indir.py --noktalar data/points/zeytin_tum_noktalar.csv --isci 16` (~1,5 saat).
- **Actions:** run 6 başarılı. Run 7 (yarış ve NASA düzeltmeleriyle ilk çalışma) sürüyordu, sonucu kontrol edilmedi. Saat 04:20 UTC'deki zamanlanmış çalışma da düzeltilmiş workflow'la koşacak.

**Senin vermen gereken kararlar**
1. ~~L1 mi, L2 mi?~~ **Karar verildi (13 Ekim): L1.** Workflow `--kayip l1` ile çalışıyor. 2026 tahmini: 2,35 Mt (1,86–4,38 Mt).
2. **TÜİK yayın gecikmesi (Y−1 / Y−2).** Senin paketin Y−2, `model_tahmin.py` 1 Mart'tan sonra Y−1 kullanıyor.
3. **2023–2025 son testinin ne zaman açılacağı.** Model ve özellikler şu an dondurulabilir durumda.
4. **Hazır paket zip'inin (53 MB) nerede tutulacağı:** repo, Release ya da LFS.

**Sonraki mantıklı adımlar**
- ERA5-Land geçmişi tamamlanınca (Actions'ta kotayla iniyor) 9 km hava ile NASA'yı karşılaştırmak.
- Kasım–Aralık'ta yeni ECMWF tahminleri gelince 2027 çiçeklenme dönemi senaryolarını yeniden değerlendirmek.
- Kararlar verildikten sonra 2023–2025 son testini bir kez çalıştırmak.
