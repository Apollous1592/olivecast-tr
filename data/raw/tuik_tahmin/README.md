# Resmi zeytin rekolte tahminleri (TÜİK / UZZK / IOC), 2010–2026

`zeytin_tahminleri.csv` dosyası, Türkiye zeytin üretimi için sezon içinde açıklanan resmi tahminleri ve kesinleşmiş değerleri bir arada tutar. Tahmin modelinde özellik olarak kullanılmak üzere hazırlandı. Veriler 13 Ekim 2026'da toplandı.

## Kolonlar
| kolon | açıklama |
|---|---|
| `yil` | Hasat yılı. IOC ve UZZK sezonu `yil/yil+1` bu yıla bağlanır (ör. 2024/25 → 2024). |
| `kaynak` | `TÜİK`, `TÜİK MEDAS`, `UZZK` veya `IOC` |
| `tahmin_turu` | `1_tahmin`, `2_tahmin`, `3_tahmin`, `kesin`, `uzzk_toplam`, `uzzk_sofra`, `uzzk_yag`, `ioc`. **Ek değer:** `uzzk_toplam`, UZZK'nın toplam dane zeytin tahmini için eklendi. |
| `yayin_tarihi` | ISO tarih. Gün bilinmiyorsa `YYYY-MM`, hiç bilinmiyorsa boş. Ayrıntısı `not` kolonunda. |
| `zeytin_ton` | Miktar (ton). `tur` = `zeytinyagi` ise zeytinyağı tonu, `sofralik` ise sofralık zeytin tonudur. |
| `degisim_pct` | Önceki yıla göre % değişim. Değer, TÜİK tablosundaki önceki yıl rakamına göre hesaplanır. TÜİK dışı satırlarda boş. |
| `tur` | `toplam`, `yaglik`, `sofralik` veya `zeytinyagi` |
| `url` | Rakamın alındığı birincil kaynak |
| `not` | Tablo ve satır bilgisi, bülten metnindeki zeytin cümlesi (birebir), belirsizlik işaretleri |

## Kapsam
- **TÜİK 1. tahmin, 2. tahmin ve kesin (2010–2025, 2026 için yalnız 1. tahmin):** Hepsi birincil kaynaktan alındı. Kaynak, TÜİK veri portalı API'sindeki bülten (`https://veriportali.tuik.gov.tr/tr/press/<id>`). Rakamlar her bültendeki "Meyveler, içecek ve baharat bitkileri üretim miktarları" xls tablosunun Zeytin satırından okundu. Bülten metni zeytinden ayrıca söz ediyorsa o cümle `not` kolonuna kopyalandı. 2015–2020 bültenlerinin metninde zeytin geçmez, rakam yalnızca tablodadır.
  - Yayın takvimi şöyle değişti:
    - 2010–2012: 1. tahmin ağustos sonunda, 2. tahmin aralık başında yayımlandı.
    - 2013'ten beri: 1. tahmin mayıs sonunda, 2. tahmin ekim sonunda, kesin veri aralık sonunda yayımlanıyor.
    - 2010 ve 2011'in kesin verileri ertesi yılın mart ayında yayımlandı.
  - **3. tahmin hiç yayımlanmadı.** Bülten zincirinde (2006–2026) yalnız 1. tahmin, 2. tahmin ve "İstatistikleri" bültenleri var.
  - 2026: 2. tahmin 23.10.2026'da yayımlandı (4,30 Mt, +%75,5; 30.10.2026'da eklendi). Kesin veri 25.12.2026'da bekleniyor.
  - Görevde örnek verilen `...-2024-53450` adresi aslında GSYH bültenidir. 2024 1. tahmininin kimliği **53449**.
- **TÜİK MEDAS yağlık/sofralık kesin (2010–2025):** Bültenlerde bu ayrım yok. Değerler repodaki `data/processed/olive_long.csv` dosyasından ilçe toplamı olarak alındı. Her yıl yağlık ile sofralığın toplamı, bültendeki kesin toplamla birebir aynı.
- **UZZK (2018–2025):** Bu tahminler "Zeytin ve Zeytinyağı Rekoltesi Ulusal Resmi Tespit Heyeti" tarafından, UZZK koordinatörlüğünde hazırlanıyor ve genellikle ekim–kasım aylarında açıklanıyor. Kaynaklar EZZİB çalışma raporlarındaki il tabloları ile basındır.
  - 2019 rakamları yuvarlanmış ve ikincil kaynaktan (TİM notu) geldiği için **belirsiz** işaretli.
  - 2023'te sofralık zeytin rakamı bulunamadı. 2019'da zeytinyağı rakamı bulunamadı.
  - Yayın tarihi kesin olarak yalnız 2024 (24.10) ve 2025 (23.10) için biliniyor. 2022 için yalnızca 03.11 tarihli haber var.
- **IOC (ürün yılları 2018/19–2025/26):** Aralık oturumunda yayımlanan denge tabloları (`NNN-HO-YYYY.pdf` zeytinyağı, `NNN-OT-YYYY.pdf` sofralık). Her PDF üç satır verir: `estimated` (sezon içi tahmin), `provisional` ve `final`. Hangisi olduğu `not` kolonunda yazar.

## Kullanırken dikkat
- **Güncelleme:** 30.10.2026'dan itibaren `src/tuik_bulten_kontrol.py` her gün TÜİK bülten zincirini kontrol eder ve yeni TÜİK satırlarını (yalnız `toplam`) otomatik ekler. UZZK ve IOC satırları elle eklenir.
- **Bilgi sızıntısı:** 2018'den bu yana TÜİK 2. tahmini UZZK heyetinin rakamıyla aynı veya çok yakın. Kesin değer de çoğu yıl 2. tahminle aynı. 2020'deki kesin değer (1.316.626 t) UZZK rakamına (1.316.850 t) eşitlendi. Bu nedenle haziranda verilecek bir tahmin için yalnızca `1_tahmin` sızıntısız bir özelliktir. `2_tahmin` ve `uzzk_*` ekim sonrası bilgidir.
- 1. tahmin yıl içi değişimi kötü yakalar. 2013–2025 arasında ortalama mutlak hata %21. En büyük sapmalar: 2018'de %+53, 2022'de %−41, 2023'te %+47.
- TÜİK sonradan geçmiş yıl rakamlarını revize edebilir. Bu dosyadaki kesin değerler bültende ilk yayımlanan rakamlardır. 2010–2025 için bunlar MEDAS'taki güncel değerlerle aynı.
- Kapsanmayanlar: IOC'nin 2010–2017 tahminleri, UZZK'nın 2018 öncesi tahminleri ve TEPGE raporları. TEPGE, TÜİK rakamlarını tekrar ettiği için alınmadı.
