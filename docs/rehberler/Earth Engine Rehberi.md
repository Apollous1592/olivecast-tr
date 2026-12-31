# Earth Engine'den zeytinlik uydu verisini indirme

Amaç: zeytin bahçelerinin çiçeklenme ve meyve yükünü uydudan ölçmek. Her ilçenin yalnızca zeytinlik piksellerinde, her ay için şu indeksler hesaplanır:
- NDVI: yeşillik
- NDMI: bitki su durumu
- NDRE: klorofil (yalnızca Sentinel-2'de)
- parlaklık: çiçeklenme dönemindeki beyazlaşma

Betik: `scripts/earth_engine/zeytin_uydu.js`. Ücretsizdir; ticari olmayan, öğrenci ve araştırma kullanımı kapsamındadır.

**Deneyleri çalıştırmak için bu adımlar gerekmez.** Repodaki `data/processed/uydu_zeytinlik_aylik.csv.gz`, aynı tablolardan üretilmiş birim × yıl × ay ortalamalarını içerir ve `src/uydu_ozellik.py` ham dosya yoksa onu okur. Adımlar veriyi baştan üretmek ya da yeni yıl eklemek içindir.

## 1. Kayıt (bir kez, ~10 dk)
1. https://earthengine.google.com adresinde **Get started** ile Google hesabına giriş yap.
2. Bir **Google Cloud projesi** oluştur (örnek ad: `olivecast-tr`). Fatura bilgisi istenirse ticari olmayan kullanımı seç.
3. Kullanım türü olarak **Noncommercial / Unpaid usage** ve **Academia & Research (öğrenci)** seç, kısa formu doldur.
4. Onaydan sonra https://code.earthengine.google.com açılır; sağ üstte projenin seçili olduğunu kontrol et.

> Arayüz metinleri zamanla değişebilir; adımlar aynı mantıkta kalır.

## 2. Betiği çalıştırma
1. Code Editor'da **New → File** ile boş bir betik aç.
2. `scripts/earth_engine/zeytin_uydu.js` dosyasının tamamını kopyalayıp yapıştır.
3. Üst kısımdaki ayar `SENSOR = 'S2'` olarak kalsın. Bu ayar Sentinel-2'yi kullanır: 2019–2026, 20 m çözünürlük.
4. **Run**'a bas. Birkaç saniye içinde:
   - **Console**'da "Zeytinlik iceren ilce sayisi" görünür. 100'den fazla olmalı.
   - Haritada yeşil zeytinlik maskesi ve kırmızı ilçe sınırları çıkar.
   - "Kontrol: 2022 Mayis, 3 ilce" altında NDVI_mean, NDMI_mean gibi alanlar görünmeli.
5. Sağdaki **Tasks** sekmesinde her yıl için ayrı bir görev görünür (`olivecast_S2_2019` … `olivecast_S2_2026`). Her birinin yanındaki **RUN**'a, açılan pencerede yine **RUN**'a bas. Dosya Drive'daki `olivecast_ee` klasörüne yazılır. Görev 30 dakika ile birkaç saat arası sürebilir; tarayıcı kapatılabilir.
6. Bitince ayarı `SENSOR = 'L8'` yapıp 4. ve 5. adımları tekrarla. Bu ayar Landsat 8/9'u kullanır: 2013–2026, 30 m. Daha uzun geçmiş verir.

Görev "computation timed out" ya da "memory limit" hatası verirse yalnızca o yılın görevini yeniden çalıştır.

## 3. Dosyaları yerleştirme
1. Google Drive'da `olivecast_ee` klasöründeki CSV dosyalarını indirip yerelde `data/raw/earth_engine/` klasörüne koy.
2. Türetilmiş tabloyu yenile:

```bash
python src/uydu_ozellik.py --yaz
```

Ham CSV'ler `.gitignore` içindedir ve repoya eklenmez: FAO GAUL 2015 ilçe kod, ad ve koordinatlarını taşırlar ve GAUL lisansı yetkisiz kullanıcılara yeniden dağıtımı FAO'nun yazılı iznine bağlar.

## 4. Kullanım
- `src/uydu_ozellik.py` GAUL ilçelerini projenin birimleriyle eşler (önce ad, sonra koordinat) ve dönem özelliklerini üretir.
- Deneyler: `src/deneyler/v2_uydu.py`, `v3_il_tarama.py`, `v3_il_uydu.py`. Uydu indeksleri tahmini iyileştirmedi (`docs/Yontem.md`, 8c); operasyonel modelde kullanılmaz.

## Notlar ve sınırlar
- **Maskenin doğruluğu:** CORINE'in en küçük haritalama birimi 25 hektar. Küçük ve dağınık zeytinlikler maskede görünmeyebilir. Maske 2018 yılına ait; sonradan kurulan bahçeler dışarıda kalır.
- **FAO GAUL ilçe sınırları:** 2012 büyükşehir düzenlemesinden önceki sınırları içerebilir. Eşleme bu yüzden koordinatları da kullanır.
- **Seri uzunluğu:** Sentinel-2 serisi kısadır (2019'dan itibaren). Landsat serisi daha uzundur (tabloda 2015–2026).
