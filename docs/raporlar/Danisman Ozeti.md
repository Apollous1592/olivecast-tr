# OliveCast-TR: danışman özeti (12 Aralık 2026)

**Amaç.** Türkiye'de zeytin üretiminin %98'ini yapan 17 ilde (123 birim, 142 ilçe) zeytin verimini (kg/ağaç) ve üretimini hasattan ~1 yıl önceden başlayarak tahmin etmek.

**Veri.**
- TÜİK MEDAS ilçe paneli (2004–2025).
- TÜİK resmî rekolte tahminleri (2010–2026).
- FAOSTAT ulusal seri (1961–2024).
- NASA POWER ve ERA5-Land günlük hava; ECMWF SEAS5 mevsimsel tahmin.
- TerraClimate/SPEI, MODIS, Earth Engine Landsat/Sentinel-2 (zeytinlik maskeli), iklim indeksleri.

**Yöntem.**
- XGBoost/HGB; eğitim 352 birimde.
- Tahmin tarihine göre sızıntısız özellikler: henüz yaşanmamış aylar ECMWF ya da klimatolojiyle doldurulur.
- Kayan pencere doğrulaması (2012–2025).
- Haziran'dan itibaren ulusal toplam TÜİK'in resmî tahminine kalibre edilir; ilçeler arası dağılım modelden gelir.
- Sistem GitHub Actions ile her gün otomatik çalışır: 22 sızıntı testi, TÜİK bülten takibi, SHAP açıklamaları, etkileşimli ilçe haritası.

**Sonuçlar** (birim wMAPE, düşük = iyi):

| Tahmin tarihi | Model | Son 3 yıl ort. | 17 il toplam hatası (medyan) |
|---|---|---|---|
| Ekim (Y−1) – Mart | 0,370 | 0,391 | %18–20 |
| Haziran – Ekim (+ TÜİK 1. tahmin) | 0,333 | 0,377 | %20 |
| Kasım (+ TÜİK 2. tahmin) | 0,309 | 0,377 | %2 |

2026 tahmini (17 il): 4,06 Mt (P5–P95: 3,19–4,36). Kesin veri Aralık 2026'da gelecek.

**Ana bulgular.**
1. **Periyodisite baskın.** Verimin öngörülebilir kısmı periyodisitedir; 2026 ve 2027 tahminlerinde etken gruplarının toplam katkısının ~%70'i geçmiş verimlerden gelir (tek tek değişkenlerin ortalama |SHAP| payıyla ölçülürse %55, 1 Haziran modeli).
2. **Hava ve uydu sinyali bölgesel-yıllıktır.** Verim sapmasıyla korelasyon en fazla 0,18'dir; il içindeki ortak hareket çıkarılınca sıfıra iner. İlçeler arasındaki farkı açıklamazlar.
3. **Ulusal düzeyde hava, geçmiş üretime ek katkı vermez.** 2005–2025'te güçlü görünen 5 hava ilişkisi (Mart donu ρ = +0,57 gibi) ön kayıt altında bağımsız 1983–2004 döneminde test edildi; hiçbiri tekrarlanmadı (0/5).
4. **Senkron var/yok yılı rejimi.** 2022'den beri görülen rejim 1990'larda da vardı. 2004–2021 sönümlü bir dönemdir; v1'in 2023–2025 son testindeki başarısızlığı (2024: −%50) bundan kaynaklanır.
5. **Hata dağılımı.** Hatanın büyük kısmı (0,315/0,358) birimler arası dağıtımdadır; ulusal seviye ancak sahada ölçüm yapan TÜİK tahminiyle düzelir.
6. **Ölçüm gücü.** 14 doğrulama yılıyla iki yöntem arasındaki farkın standart hatası ~0,016–0,020'dir; daha küçük iyileşmeler istatistiksel olarak gösterilemez.
7. **Hatanın yeri il düzeyi.** İl toplamları önceden bilinseydi birim hatası 0,313'ten 0,205'e inerdi. İl×yıl artığı gerçek ve mekânsal olarak organize bir sinyaldir: komşu illerde birlikte hareket eder, iki yıllık ritmi vardır. Sentinel-2 ilkbahar NDMI ile ρ = 0,39 ilişkilidir, ama geçmiş yıllardan öğrenilen il düzeltmeleri sızıntısız testte kazanç vermemiştir. UZZK il rekolte tablosu ya TÜİK rakamının kendisidir ya da (2022) il düzeyinde %30–60 sapmıştır.
8. **Basit model neredeyse yeterli.** Beş katsayılı log-doğrusal model (lag1–3, ort3, ağaç), 87 özellikli ağaç modelinin dağıtım hatasına ~0,002 yaklaşır. Hava, uydu ve iklim indekslerinin dağıtıma katkısı ~0,005'tir (SE altında). Sezon içinde gelen bilginin tamamı ulusal seviyeden (TÜİK) gelir.
9. **Zaman serisi temel modelleri tek başına yetmiyor, toplulukta küçük katkı veriyor.** Chronos-2, TiRex ve TabPFN v2 sıfır eğitimle, aynı ileriye dönük düzende denendi.
   - **Tek başına:** Hiçbiri seçili modeli anlamlı biçimde geçmiyor; 1 Haziran'da hepsi son 3 yıl ortalamasının gerisinde.
   - **Topluluk:** Seçili model ile Chronos-2'nin (294 seri birlikte, seriler arası öğrenme) ortalaması 1 Kasım (Y−1)'de birim wMAPE'yi 0,370'ten 0,358'e indiriyor (14 yılın 9'unda iyi, p = 0,08).
   - **Hava kovaryatı:** Erken tahminde bozuyor, Haziran'da yardım ediyor.
   - **Sonuç:** Kısa yıllık seride bu modeller periyodisiteden öteye bilgi taşımıyor. Kazanç, seriler arası paylaşımdan ve topluluktan geliyor.
10. **Negatif sonuçlar.** ~30 deneme (sinir ağı, Random Forest, özellik seçimi, ağırlıklandırma, Huber, fenolojik pencere, uydu, makro model, birim kişiliği, rejime koşullu aralık, il düzeltmesi, hiyerarşik il modeli, literatür yönteminin yeniden üretimi) yöntem belgesinde kayıtlıdır.

**İklim değişikliği maruziyeti (kış soğuklaması).** Tahmin modelinden ayrı, uzun vadeli bir soru: ısınma zeytinin çiçeklenmesi için gereken kış soğuğunu ne kadar tehdit ediyor?
- **Gözlenen değişim:** 17 ilde kış ortalama sıcaklığı 1982–2026'da on yılda +0,5 °C arttı. Soğuklama (7,2 °C altı saat) 1.321 saatten (1982–1991) 968 saate (2022–2026) indi. Düşüş 17 ilin hepsinde var.
- **Çeşit eşikleri:** Gemlik 410, Ayvalık 509, Memecik 520, Domat 552 saat (Gündeşli ve Küden, 2020). Bugün kışların ~%85'i bu eşiklerin üzerinde.
- **Verimde etki:** Soğuklama azalmasının verime etkisi henüz görünmüyor; yalnızca yok yıllarında küçük ama tutarlı bir ilişki var. Model bu bilgiyi zaten kullanıyor. Kışların çoğunun hâlâ eşiğin üstünde olması bunu açıklıyor.
- **CMIP6 senaryoları** (27 model, World Bank CCKP; 1995–2014'e göre delta yöntemi): Memecik eşiği altında kalan birimlerin üretim payı bugün %3.

| Senaryo | 2040–2059 | 2080–2099 |
|---|---|---|
| SSP1-2.6 (düşük emisyon) | %5 | %5 |
| SSP2-4.5 (orta) | %7 (3–17) | %13 (5–36) |
| SSP5-8.5 (yüksek) | %12 (3–22) | %41 (21–71) |

Parantez içi: model topluluğunun %10–%90 aralığı.
- **Nerede:** Risk kıyı Ege ve Akdeniz ilçelerinde (Muğla, Antalya, İzmir, Çanakkale) yoğunlaşıyor. Büyük üretim merkezleri Aydın ve Manisa ile iç iller yüksek emisyon dışında eşiğin üzerinde kalıyor.
- **Sınırlılık:** Bu bir maruziyet analizi, verim kaybı tahmini değil. Çeşit eşikleri tek bir bahçede iki yılda ölçülmüş.

**Sıradaki adımlar.**
- 25.12.2026: TÜİK 2026 kesin verisiyle bağımsız test; Random Forest ve Chronos-2 topluluklarının kararı.
- 2025 Genel Tarım Sayımı (2026'nın ikinci yarısı): ilçe sulama, ağaç yaşı ve çeşit bilgisi, birimin sabit niteliği olarak.
- UZZK'nın Ekim il tahminleri tarihli olarak arşivlenecek.

**Sınırlılıklar.** İlçe düzeyinde sulama, ağaç yaşı ve çeşit bilgisi yoktur. 2025 Genel Tarım Sayımı sonuçları (2026'nın ikinci yarısı) bu açığı kapatabilir.

**Ayrıntı.** `docs/Yontem.md` (makale formatında yöntem ve tüm deneyler), `README.md`, `docs/harita/index.html`.
