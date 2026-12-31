# Veri hazırlama kontrolü

Hazırlama zamanı (UTC): 2026-10-12T17:46:59.834375+00:00

**Durum: temel veri paketi kullanılabilir; bütün kaynaklarla eğitim için henüz tamamlanmış değil.** Model eğitilmedi.

- 37 bağımsız kontrol geçti. SQLite yapısı, tüm hedefler, gecikmeler, zaman sınırları, ağırlık geçmişi ve ham dosya korunması doğrulandı.
- 123 birim,17 il;2004–2025 için 2706 beklenen satır;2698 mevcut hedef;8 eksik Nilüfer yılı.
- 2026/2027 için246 boş hedef satırı;3 tarih senaryosuyla8.856 özellik satırı.
- Kaynakların hazırlanma anındaki durumu aşağıda. Sonraki indirmeler bu kopyada kendiliğinden görünmez.

| Kaynak | SQL’e geçen dosya | Beklenen | İndirme tamam mı? |
|---|---:|---:|---|
| corine2018 | 404 | 404 | Evet |
| era5_hourly | 320 | 2706 | Hayır |
| MOD13Q1 | 270 | 6273 | Hayır |
| MOD16A2GF | 380 | 12546 | Hayır |
| soilgrids | 126 | 126 | Evet |
| terrain | 98 | 98 | Evet |

## Henüz çözülmeyenler

- Ağaç sıçramaları:229 kayıt inceleme bayraklı; otomatik silinmedi.
- Toprak:104/123 merkez tüm katmanlarda sıfır. Dosyalarda noData etiketi yok; şüpheli sıfırlar karantinada.
- Uydu/toprak/rakım:ilçe merkezleri zeytinlik ortalaması değil. CORINE223 ve harmonize sınırlarla alan ağırlığı yapılmalı.
- ERA5/MODIS tarihsel indirmesi sürüyor; eksik yıllar boş. ERA5 ana özellik görünümüne henüz alınmadı.
- PAR birimi doğrulanmadı; özellik olarak kullanılmıyor.
- FMI123 noktaya açık grid eşlemesi hazır; sezon toplamı ve MOD16A2GF yıl sonu gap-fill erken aynı-yıl tahminine uygun değil.
- TÜİK yayın tarihleri ve tarihsel hava/uydu yayın sürümleri arşivlenmemiş. Paket geriye dönük benzetimdir; operasyonel doğruluk iddiası değildir.
- 17 il/123 birim seçimi tüm tarihsel üretime dayanıyor. Bu kapsamın performansı ülke geneline genellenemez.

Ağırlıklar ve tuning adayları hazır; henüz hiçbirinin daha başarılı olduğu ölçülmedi.

Yol haritası: [Veri Hazirlama ve Model Yol Haritasi.md](Veri%20Hazirlama%20ve%20Model%20Yol%20Haritasi.md).
