# OliveCast-TR veri paketi

Repoda hazır paketin CSV ve PostgreSQL kopyaları bulunur; SQLite dosyası boyutu nedeniyle repoda tutulmaz. [Kısa rehber](GitHub%20Hazir%20Paket.md) bu kopyaların nasıl açılacağını gösterir. Aşağıdaki ham veritabanı ve canlı indirme açıklamaları, bu dosyaların bulunduğu yerel çalışma ortamı içindir. Büyük ham veritabanı repoya eklenmedi.

## Hazırlanmış paket ve yol haritası

Ham indirme veritabanının yanında `data/hazir/olivecast_hazir.sqlite` artık üretim hedefini, geçmiş üretim bilgilerini, tarih sınırına göre hava özelliklerini, kalite işaretlerini ve ileride kullanılacak yıl bölmelerini içerir. Model eğitilmedi. Yeni paket canlı indirmeyi kendiliğinden izlemez.

[Veri hazırlama ve model yol haritası](../raporlar/Veri%20Hazirlama%20ve%20Model%20Yol%20Haritasi.md) ağırlıklandırma ve tuning sırasını anlatır. [Kontrol raporu](../raporlar/Veri%20Hazirlama%20Kontrolu.md) kullanılabilir ve bekleyen verileri gösterir. Hazır sorular `sql/10_hazir_veri_sorgulari.sql`, hazırlanmış PostgreSQL kopyası `sql/09_hazir_veri_postgresql.sql.gz` dosyasındadır; bu kopya ayrı ve boş bir veritabanına yüklenir. SQL sözdizimi ve örnek veri blokları kontrol edildi; gerçek PostgreSQL sunucusuna yükleme yapılmadı.

İndirmeler ilerledikten sonra proje klasöründeki **Veri Paketini Yenile.cmd** dosyasını çift tıklayarak hazırlama ve kontrol işlemlerini tekrar çalıştırabilirsin. Hazır paketi kullanıyorsan yenileme öncesinde onu açan programı kapat. Ham indirme paketini kapatmak gerekmez. Hazırlama, bilgisayarda mevcut Python/pandas/numpy kurulumunu kullanır.

## Başlamak için

`data/olivecast_tum_veriler.sqlite` tek dosyalık veritabanıdır. SQLite destekleyen bir programda dosyayı açıp tabloları görebilirsin. İnternet veya sunucu gerekmez. İndirme devam ederken yeni dosyalar veritabanına eklenir.

`sql/08_kolay_sorgular.sql` içinde hazır sorular var. İstediğin `SELECT` satırlarını çalıştırınca sonuç bir tablo olarak gelir; bu sorgular veriyi değiştirmez.

İlk sorgu:

```sql
SELECT tablo, aciklama FROM tablo_sozlugu;
```

Bu, her tablonun ne içerdiğini açıklar. İndirmeyi görmek için:

```sql
SELECT * FROM v_veri_indirme_durumu;
```

`tamam = 1` o kaynak için istenen dosyaların indiğini; `0` henüz tamamlanmadığını gösterir. SQL'e aktarım indirmeyi bir süre geriden takip edebilir. Hata/kota varsa `indirme_durumu.detay_json` içinde yazılır.

## Hangi veri nerede?

| Tablo | İçerik |
|---|---|
| `birimler` | 123 birimin adı, ili, kimliği ve mevcut merkez koordinatı |
| `uretim_il17` | 2004–2025 üretim, ağaç sayıları ve verim; yağlık/sofralık ayrı |
| `olive_long`, `olive_panel`, `olive_birim_panel` | Önceki TÜİK paketinin tüm tabloları |
| `hava_nasa_gunluk`, `hava_nasa_aylik` | İndirilmiş NASA hava, radyasyon ve toprak ıslaklığı verileri |
| `hava_era5_saatlik` | Sıcaklık, çiy noktası, dört derinlikte hacimsel toprak nemi; saatler UTC |
| `polen_fmi_nokta`, `polen_fmi_grid` | FMI zeytin poleni sezon toplamı, mevcut nokta/grid verisi |
| `polen_cams_saatlik`, `polen_cams_yillik` | Önceki CAMS/Open-Meteo polen verisi |
| `modis_merkez`, `modis_bantlar` | Uydu patchinin orta pikseli ve bantların açıklamaları |
| `arazi_2018` | CORINE arazi kodları ve ham poligonları; zeytinlik kodu 223 |
| `toprak_nokta` | Toprak özelliği, derinlik, tahmin ortalaması/alt-üst belirsizlik sınırı |
| `rakim_nokta` | Mevcut koordinatlardaki yükseklik |
| `ham_dosyalar` | İndirilen dosyaların tam içeriği, kaynak adresi, boyutu ve kontrol kodu |
| `kaynaklar`, `indirme_durumu` | Kaynak bilgisi ve tamamlanma durumu |

`birim_id` aynı yeri tanımlayan ortak anahtardır. Yağlık ve sofralık satırlarını birleştirirken yıl ve türü dikkate almak gerekir. Eski polen dosyalarının nokta listesi 123 birimin tamamını kapsamaz; isimden otomatik eşleştirme yapılmadı.

## Ham veriler korunuyor

Yeni indirmelerde arazi sınıfı veya kalite elemesi, eksik doldurma, yıllık ortalama, üretim ağırlığı veya model eğitimi yapılmadı. Önceden hazırlanmış aylık/yıllık tablolar da kendi adlarıyla duruyor.

- Uydu verisi 2004–2025 için, mevcut ilçe merkezi koordinatlarının her yönünde 1 km kapsayan küçük patchler olarak isteniyor. Tüm bantlar, kalite işaretleri ve patch pikselleri sıkıştırılmış ham dosyada korunuyor. `modis_merkez` yalnız okumayı kolaylaştıran orta piksel tablosudur; **zeytinlik ortalaması değildir**.
- Arazi ve toprak haritaları 123 koordinatı kapsayan geniş kutu için indirildi: batı 25.409°, güney 35.402°, doğu 38.498°, kuzey 41.114°. Kutu dış sınırla çakışan poligonlar bütün olarak gelir. Bunlar yalnız 17 ilin kesin sınırlarıyla kesilmiş veriler değildir; komşu bölgeler de vardır.
- Yükseklik için bu kutuyu örten 98 adet bir derecelik Mapzen Terrain karosu indirildi. Kaynak karma DEM'dir; bütünüyle NASA SRTM diye etiketlemiyoruz.
- Toprak 250 m doğal gridde, 7 özellik × 6 derinlik × 3 istatistik = 126 harita olarak isteniyor. Bazı kaynak dosyalarında projeksiyon/noData etiketi eksik geliyor. Gerçek istek projeksiyonu Homolosine (`+proj=igh +datum=WGS84 +units=m +no_defs`); ayrı kayıtta korunuyor. noData etiketi yoksa `nodata_mi` bilinmeyen anlamında `NULL`; sıfır değerler ham hâliyle korunur. Yerleşim merkezlerindeki bu değerleri sonradan incelemek gerekir.
- `ham_deger` kaynağın sayısıdır; `deger` varsa yalnız birim ölçeği uygulanmış ayrı kolay okuma sütunudur. Uydu dolgu işareti ham sütunda durur; kolay okuma sütunu bu durumda boş olabilir. Satır silinmez.
- NASA `par_W_ort` adı önceki dosyadan aynen korundu; bu isim tek başına W/m² birimini doğrulamaz. NASA `GWETROOT/GWETTOP` toprak ıslaklığı ile ERA5 hacimsel toprak nemi aynı ölçü değildir.
- Geçmiş hava ve geleceğe ait tahminler ayrı tablolara aktarılır; aynı seri içinde birleştirilmez.

## PostgreSQL için

`sql/olivecast_tum_veriler_postgresql.sql.gz`, dosyanın üretildiği andaki SQL kopyasıdır. İndirmeler sürerken yaklaşık saatte bir ve işler bittiğinde güncellenir. `.gz` sıkıştırmasını açıp boş bir PostgreSQL veritabanına yüklenebilir. SQLite'taki ham dosya içeriği burada `BYTEA` olarak saklanır. Eski SQLite'a özgü görünümler çevrilmez; yeni kolay okuma görünümleri eklenir.

SQL kopyası ile canlı SQLite aynı anda oluşturulmadığından satır sayıları farklı olabilir; en güncel aktarım özeti `data/external/sql_ozet.json` içinde yer alır. Aktif SQLite kopyalanacaksa dosya kilidi veya SQLite yedekleme yöntemi kullanılmalı; çalışan veritabanının yanındaki `-wal` dosyası silinmemeli.

Ham dosyalar ayrıca `data/external/raw/` içinde durur. SQL paketinden çıkarılan dosyanın `sha256` değeriyle aynı olduğu doğrulanabilir. Büyük haritalar SQL içinde dosya içeriği olarak saklanır; her raster hücresi milyonlarca ayrı satıra dönüştürülmedi. Sonraki coğrafi işlemler için tam haritalar elde kalır.

Önceden indirilmiş 38 yıllık FMI polen haritaları ve kaynakta sağlanan tüm yıllar ortalaması da `ham_dosyalar` içinde NetCDF dosyası olarak saklanır. PostgreSQL şeması ve örnek veri satırları sözdizimi denetiminden geçti; gerçek bir PostgreSQL sunucusuna yükleme denemesi yapılmadı.

## İndirme ve devam etme

Bilgisayar açık kaldıkça arka plandaki indirme ve SQL toplama işlemleri çalışır. Open-Meteo kota bildirirse saatlik indirme bekleyip tekrar dener. Kapanma veya bağlantı sorunu olursa aynı indirme tekrar başlatılabilir; tamamlanmış dosyalar yeniden indirilmez. Durum ve hata kayıtları `data/external/logs/` altındadır.

Earth Engine/CDSE erişimi yapılandırılmadığı için Sentinel-2 henüz indirilmiyor. ERA5 saatlik için CDS hesabı yerine erişilebilir Open-Meteo yolu kullanılıyor.

GitHub'da devam eden eski Open-Meteo günlük/tahmin indirmesinin yeni dosyaları bilgisayardaki `data/weather/openmeteo/` klasörüne alınmadan bu SQLite paketinde görünmez. Toplayıcı mevcut yerel dosyaları kullanır; GitHub'dan otomatik eşitleme yapmaz.

## GitHub Actions ile gelen ek kaynaklar (`ek_` tabloları)

`src/ek_kaynak_paketle.py`, hazırlama ve kontrolden sonra pakete ayrı tablolar ekler. Mevcut tablolara ve `v_ana_ozellikler` görünümüne dokunmaz. Eklenen her özellik `ozellik_sozlugu` içinde `ana_model = 0`, yani karantinada.

| Tablo | İçerik |
|---|---|
| `ek_ndvi_modis_aylik` | MODIS MOD13Q1 NDVI, 2003→, ilçe merkezi ±2 km, "zeytin benzeri" piksel maskesi. QA bitleri uygulanmadı |
| `ek_iklim_indeksleri_aylik` | NAO, EA, EA/WR, SCA, POL, Niño 3.4 |
| `ek_nasa_turetilmis_aylik` | Hargreaves ET0, su açığı, GDD10, ≤7,2 / ≤12,5 °C gün, ≥30 °C gün (aday eşikler) |
| `ek_ecmwf_anomali`, `ek_ecmwf_uye_aylik` | ECMWF SEAS5 güncel mevsimsel tahmin: 6 ay anomali, 51 üye (~7 ay) |
| `ek_ozellik_panel` | Birim × yıl × senaryo; dönem özellikleri ve birime göre anomalileri (`_an`). Kesim, senaryonun `veri_son_tarih` değerinden önceki son tam aydır. Sonraki aylar yalnız önceki yılların aynı ay ortalamasıyla doldurulur |
| `ek_terraclimate_aylik` | TerraClimate ~4 km su açığı, toprak suyu, PDSI, VPD, AET ve SPEI-1/3/6/12 (352 birim) |
| `ek_nasa_ek_aylik` | NASA POWER özgül nem, VPD, uzun dalga, profil toprak ıslaklığı, ET (352 birim) |
| `ek_modis_ek_aylik`, `ek_modis_npp_yillik` | MODIS LST gündüz/gece, NIR–SWIR2 nem indeksi, yıllık NPP |
| `ek_noktalar_tum` | 352 birim koordinatı (`il17`: mevcut 123 nokta aynen; `genis`: GeoNames eşlemesi) |
| `ek_model_tahmin` | `model_tahmin.py --genis` 2026/2027 birim tahminleri (seçili model, ~%80 aralık) |
| `ek_kaynak_kaydi` | Girdi dosyaları ve SHA-256 |

Örnek: `SELECT o.*, e.* FROM v_ana_ozellikler o JOIN ek_ozellik_panel e USING (birim_id, yil, senaryo)`.

`data/weather/nasa_power_gunluk.csv.gz` paketin girdisi olarak 12 Ekim 2026 anlık kopyasına döndürüldü ve artık güncellenmiyor (SHA özeti manifestle eşleşir). Canlı NASA verisi 352 birim için yıllık dosyalarda: `data/weather/nasa_power_gunluk/<yıl>.csv.gz`. Kontrol scripti, dosya ileride yine değişirse paketteki tam kapsamlı bütün ayların sıcaklık ve yağış değerlerini güncel dosyadan yeniden hesaplar ve tek bir farkta hata verir.

## Kaynaklar

- [ORNL TESViS MODIS veri servisi](https://modis.ornl.gov/data/modis_webservice.html), servis DOI: 10.3334/ORNLDAAC/1600. MOD13Q1 ve MOD16A2GF; sağlayıcı yanıtındaki sürüm bilgisi korunur, yanıt açıkça belirtmiyorsa Collection 6.1 varsayılmaz.
- [Copernicus CORINE 2018](https://land.copernicus.eu/en/products/corine-land-cover/clc2018), EEA; açık Copernicus veri politikası.
- [ISRIC SoilGrids](https://docs.isric.org/globaldata/soilgrids/), CC BY 4.0. [Birim dönüşümleri](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html).
- [Mapzen Terrain açık AWS arşivi](https://registry.opendata.aws/terrain-tiles/), [atıf bilgileri](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).
- [Open-Meteo tarihsel hava API'si](https://open-meteo.com/en/docs/historical-weather-api), ERA5-Land, araştırma amaçlı ücretsiz uç nokta.
- [NASA POWER](https://power.larc.nasa.gov/), [TÜİK MEDAS](https://biruni.tuik.gov.tr/medas/).
- [FMI polen yeniden analizi yayını](https://doi.org/10.1038/s41597-024-03686-2), önceki indirilen polen dosyaları.
