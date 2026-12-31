# OliveCast-TR: veriden tahmine giden yol

**Başlangıç paketi hazırlandı; model eğitimi yapılmadı.** İndirme sürüyor. Hazırlanan paket, mevcut dosyaların ayrı bir kopyasıdır; ham dosyalar ve indirme veritabanı korunur.

Ana dosya: `data/hazir/olivecast_hazir.sqlite`. Aynı tabloların PostgreSQL kopyası: `sql/09_hazir_veri_postgresql.sql.gz`. Son kontrol özeti: `data/hazir/hazirlama_ozeti.json` ve `docs/raporlar/Veri Hazirlama Kontrolu.md`.

## 1. Önce doğru satırı tanımlıyoruz

Bir satır **birim + hasat yılı** olacak. Birleşmiş ilçeler kendi `birim_id` değerini koruyacak. Üretim için mevcut **toplam** türü kullanıldı: yağlık ve sofralık zaten bunun içinde. Üçünü tekrar toplamayacağız.

2004–2025 için 123 × 22 = 2.706 beklenen satır var. 2.698'inin hedefi mevcut. Bursa Nilüfer'in 2004–2011 yılları kaynakta yok; sekiz eksik satır boş bırakıldı. 2026 ve 2027 için 246 boş hedef satırı da ileride tahmin eklemek üzere oluşturuldu. Gelecek üretim değeri uydurulmadı.

Üretim ton, ağaç sayısı adet. Birim verimi `1000 × toplam üretim / toplam meyve veren ağaç`; ilçe verimlerini basitçe ortalamayacağız. Kaynaktaki 229 ağaç sıçraması işaretlendi, silinmedi: gerçek dikim/söküm mü, kayıt/sınır değişikliği mi incelenecek.

## 2. Filtreleme kuralları

| Veri | Şimdi uygulanan / hazırlanmış kural | Modele giriş koşulu |
|---|---|---|
| TÜİK | Tekil anahtar, toplam–tür eşitliği, ağaç denkliği, negatif değer ve eksik yıl kontrolü | Hedef mevcut; önceki yıl bilgisi tahmin tarihinde yayımlanmış olmalı |
| NASA günlük | Fiziksel sınır ve min–ortalama–max kontrolü; her değişkenin geçerli gün sayısı ayrı | Ayda en az %95 geçerli gün; eksik yağış/radyasyon sıfır sayılmaz |
| ERA5 saatlik | Sıcaklık/çiy noktası ve 0–1 hacimsel nem kontrolü, geçerli saat oranı | Ayda en az %95 geçerli saat; indirilmemiş yıllar boş |
| NDVI/EVI | Kaynağın dolgu ve geçerli aralığı; piksel güvenilirliği ve ayrıntılı kalite bitleri | Önce kalite, sonra zeytinlik alanı; merkez piksel ana modele kapalı |
| MODIS ET/PET | Dolgu/aralık ve ET kalite bitleri; 8 günlük dönem sonu kaydı | Zeytinlik alanı + yayın tarihi; yıllık gap-fill ürünü aynı yılın erken tahmininde kullanılmaz |
| SoilGrids | Birim dönüşümleri; sıfır/negatif/şüpheli noData ayrı işaretlenir | Merkezdeki şüpheli sıfırlar kullanılmaz; zeytinlik alanlarından yeniden özet gerekir |
| Polen | FMI gridinden 123 birime mesafesi kayıtlı eşleme; CAMS kapsama kontrolü | Yıllık sezon toplamı erken tahminde kullanılamaz; yayın ve mekânsal temsil doğrulanmalı |

%95 başlangıç kalite kuralıdır; modelin en iyi sonucu değildir. Eksik değer doldurma, uç değer eşikleri, ölçekleme veya özellik seçimi henüz yapılmadı. Bunlar ileride yalnız eğitim yıllarında öğrenilecek. Gerçek kuraklık/don gibi uç olaylar sırf nadir diye silinmeyecek.

NASA `GWETROOT/GWETTOP` 0–1 **ıslaklık indeksi**, ERA5 ise **hacimsel toprak nemi**. Ayrı sütunlarda tutuluyor. NASA'nın eski `par_W_ort` adı birim kanıtı değil; PAR birimi doğrulanana kadar özellik üretilmedi. NASA günlük tarihler yerel güneş zamanı (LST), ERA5 aylık özetleri UTC; günlük olay eşlemesi yapılmadan bunları aynı gün/saat diye yorumlamayacağız.

## 3. Birleştirme ve tahmin tarihi

Üç ayrı tahmin senaryosu hazırlandı: **1 Ocak, 31 Mayıs, 31 Ağustos**. Her birinin kendi veri kesim tarihi var. Başlangıçta hava için 10 günlük gecikme payı kondu; bu, kaynağın tarihsel yayın arşivinin yerini tutmaz. Gelecekteki tarih ve eksik kaynaklar hazır sayılmıyor.

Hava özellikleri önceki takvim yılı, önceki sonbahar, kış, ilkbahar ve yaz pencerelerinde üretilir. Pencereler takvim temelli başlangıç tanımlarıdır; 17 ilin gerçek çiçeklenme dönemi aynı varsayılmadı. Tamamlanmış aylardan özet alınır; tahmin tarihinden sonraki gözlemler kullanılmaz. Örneğin 31 Mayıs tahmininde 10 günlük tampon nedeniyle ilkbaharın Mart–Nisan kısmı, 31 Ağustos tahmininde yazın Haziran–Temmuz kısmı kullanılır. Kapsama tablosunda planlanan bitiş, kullanılan bitiş, kısalma işareti ve geçerli ölçüm sayısı ayrı gösterilir. Güncel kısmi ayı kullanmak için sonraki sürümde günlük pencere hesabı eklenebilir.

Sıcaklık/nem ortalaması geçerli gün veya saat sayısıyla; yağış ve enerji toplamı gözlenen ölçümlerden hesaplanır. Don günleri, ≥35°C günleri ve <1 mm yağışlı günler aday göstergelerdir. Soğuklanma ve ısı birikimi için çeşit/bölgeye uygun eşikler literatürden seçilecek; şimdilik biyolojik bir eşik uydurulmadı.

TÜİK'in yıllara göre yayın tarihi henüz doğrulanmadığından temel pakette **Y−2, Y−3, Y−4** üretim/ağaç/verim bilgileri var. Y−1, tarihsel yayın kaydı doğrulanınca açılabilir. Tahmin edilen yılın gerçek ağaç sayısı, verimi ve üretimi özellik tablosunda yok. Koordinat dosyasındaki 2004–2025 toplam üretim ve il içi pay da özellik/ağırlık hesabına girmiyor.

## 4. Ağırlıkları nasıl vereceğiz?

| Ağırlık türü | Kural |
|---|---|
| Zeytinlik alanı | Önce harmonize ilçe sınırları + CORINE 223 kesişimi. Geçerli pikselin kesişen zeytinlik alanı kadar ağırlık: `Σ(alan × değer) / Σ(geçerli alan)`. Toplam alan kapsaması ayrıca raporlanır. |
| Gün/saat | Aylık ortalamaları geçerli ölçüm sayısıyla birleştiriyoruz. Boş günler sıfır veya eşit dolu ay sayılmıyor. |
| Eğitim satırı | İlk seçenek her ilçeye eşit ağırlık. Alternatifler: illere eşit katkı veya eğitim dönemindeki ortalama üretimin karekökü. Karekökün %95 tavanı ve normalleştirmesi yalnız o eğitim bölümünden hesaplanır. |
| Hata ölçümü | Ana ölçü ton üzerinden `wMAPE = Σ|gerçek − tahmin| / Σgerçek`. Buraya yeniden üretim ağırlığı çarpmıyoruz. Yanında ilçe MAE, il ve yıl bazlı hata/bias gösterilir. Sıfır paydalı grupta wMAPE boş raporlanır. |
| Veri kaynağı | “Hava %40, uydu %30” gibi elle oran vermiyoruz. Kaynakları sırayla ekleyip geçmiş doğrulama yıllarındaki katkıyı ölçüyoruz. |
| Birden çok model | İleride gerekirse karışım oranları sadece geçmiş doğrulama tahminlerinden bulunur; 2023–2025 sonucuna göre ayarlanmaz. |

Alan ağırlığı şu anda hesaplanmış değildir. Elimizde geniş kutudaki CORINE poligonları ve küçük uydu patchleri var; bunlar bütün ilçenin zeytinliklerini temsil etmiyor. Öncelik **ilçe sınırlarını ve birleşik üyeleri eşlemek**, ardından zeytinliklerden uydu/toprak/rakım özetini almak. 2018 arazi maskesini 2004'e uygulamak geçmişte bilinemeyen arazi bilgisini taşıyabilir; tarihsel CORINE dönemleri veya açıkça etiketlenmiş sabit-maske karşılaştırması gerekir.

## 5. Model ve tuning sırası — sonra çalıştırılacak

1. **Veri tamamlanması:** İndirmeyi bitir, hazırlama paketini yenile; eksik kaynak/yıl ve zeytinlik alan kapsamını kontrol et. Tamamlanma sadece dosya sayısı değil, temsil ve kalite demek.
2. **Basit referanslar:** Aynı tarihte mevcut son üretim, iki yıl önceki üretim ve geçmiş üç yıl ortalaması. Üretim ve kg/ağaç hedefleri ayrı denenecek; kg/ağaçtan ton hesaplarken tahmin tarihinde bilinen/tahmin edilen ağaç sayısı kullanılacak.
3. **Kaynak katkısı:** Üretim geçmişi → hava → kaliteli zeytinlik NDVI/EVI → ET/toprak/rakım → polen. Her eklemede aynı ilçe/yıl kümesiyle karşılaştırma; ayrıca kapsama yüzünden kaybedilen satırlar raporu.
4. **Yıl bazlı doğrulama:** İlk eğitim yılı 2008. 2016–2022'nin her biri için yalnız önceki yıllarla eğitilmiş bir doğrulama bölümü hazır. Aynı yılın ilçeleri eğitim ve doğrulamaya dağılmıyor. Rastgele satır bölmesi yok.
5. **Sınırlı arama:** Önce tek bir boosting modeli; örneğin öğrenme hızı `{0.03,0.06,0.1}`, yaprak `{7,15,31}`, yaprak başına örnek `{20,40,80}`, L2 `{0,1,10}`, iterasyon `{100,250,500}`. Başlangıç bütçesi 30 aday; gerekirse yalnız geliştirme sonuçlarıyla genişletilir. Üç ağırlık seçeneği ve az sayıda özellik grubu aynı zaman bölmeleriyle değerlendirilir. Her tahmin tarihi ayrı deneydir.
6. **Kararı sabitle:** Ortalama yıl bazlı wMAPE ana karar ölçüsü; kötü yıl, il bazlı sapma ve ilçe hatası birlikte değerlendirilir. Özellik doldurma/ölçekleme/seçimi her bölümün eğitiminde yapılır. En iyi model, özellikler ve ağırlıklar dondurulduktan sonra 2023–2025 son test açılır.
7. **Gelecek tahmini:** 2026/2027 gerçek hava verisiymiş gibi uzun vade değer eklenmez. Yakın vadede arşivlenen hava tahminleri, mevsimlikte ensemble/senaryolar, kapsam dışındaki aylar için yalnız önceki eğitim yıllarından iklim referansı kullanılır. Bir yılın tamamı için kesin hava öngörüsü yok; üretim aralığı ve senaryolar sunulur.

2023–2025 testi **her yıl güncellenen bir yıllık tahmin** içindir. Üç yılı tek tarihte tahmin etmek ayrı deneydir; sonraki test yıllarının gerçek üretimini önceki yıl girdisi olarak kullanamaz. 17 il/123 birim geçmişin tümüne bakılarak seçildiği için sonuç bu sabit kapsama aittir; ülkenin tamamı veya yeni ilçeler için doğruluk iddiası değildir. Sayısız saat/piksel bulunması, bağımsız 22 hasat yılı olduğu gerçeğini değiştirmez.

## 6. SQL dosyasında neye bakacağım?

| Tablo / görünüm | Anlamı |
|---|---|
| `hedef_panel` | Doğru üretim hedefi, eksik yıllar, gecikmeli üretim ve ağaç bilgileri |
| `v_panel_okunur` | Hedefi ve hava özelliklerini bir arada inceleme |
| `v_ana_ozellikler` | Ana model için seçilmiş özellikler; gerçek hedef/ağaç sayısı yok |
| `ozellik_kapsama` | Hangi özellik neden boş? Veri mi eksik, tahmin tarihi mi erken? |
| `hava_nasa_ay_kalite`, `hava_era5_ay_kalite` | Ay bazında temiz değer, gözlenen özet ve kapsama |
| `uydu_merkez_kalite`, `toprak_kalite`, `rakim_kalite` | Ham değeri korunan, kalite işaretli ve mekânsal doğrulama bekleyen ölçümler |
| `polen_fmi_123`, `polen_cams_kapsama` | Polen eşleşmesi ve eksik sezon/saatler |
| `zaman_bolmeleri`, `cv_agirliklari` | Hangi yıl eğitim/test? Ağırlık hangi geçmişten hesaplandı? |
| `kalite_kontrolleri`, `hazirlama_kaydi` | Kontrol sonuçları, kaynak anı, dosya ve ayar kontrol kodları |

Hazır sorular `sql/10_hazir_veri_sorgulari.sql` dosyasında. Bu paket canlı indirmeyi kendiliğinden izlemez; yeni dosyalar geldikten sonra proje klasöründeki **Veri Paketini Yenile.cmd** dosyasına çift tıklayarak hazırlama ve kontrolü yenileyebilirsin. Hazır SQLite dosyasını açan programı önce kapat. Ham SQL toplayıcısı çalışmaya devam ediyor. PostgreSQL kopyasının şeması ve örnek INSERT blokları sözdizimi denetiminden geçti; gerçek PostgreSQL sunucusuna yükleme yapılmadı.

## Yöntem kaynakları

Kalite bitlerinin anlamı [MOD13Q1](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13Q1) ve [MOD16A2GF](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD16A2GF) belgelerinden kontrol edildi. ET/PET dönem toplamı, LE/PLE dönem ortalamasıdır; son dönem 5/6 gündür ve MOD16A2GF yıl sonu gap-fill ürünüdür. Buradaki sıkı kabul politikası bizim başlangıç kararımızdır; ORNL yanıtında Collection sürümü doğrulanmadan 6.1 diye etiketlenmedi.

[SoilGrids birim ve belirsizlik tanımları](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html): Q0.05/Q0.95 belirsizlik sınırıdır, ek örnek değildir; kaynak şehir ve su gibi alanları maskeleyebilir. Yerel TIFF'lerde sıfır/noData anlamı kesinleşmediği için şüpheli sıfırlar karantinada.

[Scikit-learn veri sızıntısı rehberi](https://scikit-learn.org/stable/common_pitfalls.html) ve [zaman serisi bölmeleri](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html): dönüşümler eğitimden öğrenilir, gelecekle eğitim yapılmaz. Bizim panelde bölme satır sırasından değil hasat yılından yapılır. [NASA POWER PAR yöntemi](https://power.larc.nasa.gov/docs/methodology/energy-fluxes/derived-parameters/) ve [ORNL servis açıklaması](https://modis.ornl.gov/data/modis_webservice.html) kaynak/provenans kaydını destekler.
