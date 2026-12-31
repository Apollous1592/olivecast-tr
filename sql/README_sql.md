# Zeytin paneli: SQL kurulumu

Kaynak: TÜİK MEDAS, dört CSV dışa aktarımı (yağlık/sofralık, 2004–2025, 389 ilçe kodu).
Kayma kontrolü: ham dosyalardaki 45.544 dolu hücre, `olive_long` tablosundaki 45.544 satırla anahtar (kod, yıl, tür, gösterge) ve değer bazında karşılaştırıldı. Fark yok.

## Hızlı yol
Hazır veri paketinin tamamı için: `gunzip -c 09_hazir_veri_postgresql.sql.gz | psql -d zeytin` (boş veritabanına). Ana paneller CSV olarak: `../data/hazir/*.csv.gz`.

## Adım adım yol (şema + CSV)
    psql -d zeytin -f 01_sema_ve_yukle.sql     # tablolar, anahtarlar, CSV yükleme
    psql -d zeytin -f 02_gorunumler.sql        # v_panel_toplam, v_birim_toplam, v_il_yil, v_ulusal_yil
    psql -d zeytin -f 03_ornek_sorgular.sql    # örnek sorgular

`01_sema_ve_yukle.sql` bu klasörden çalıştırılmalı; CSV'ler `../data/processed/` içinde aranır.

## Tablolar
| Tablo | Satır | Anahtar |
|---|---|---|
| ilce | 389 | kod |
| ilce_eslesme | 389 | kod |
| olive_long | 45.544 | tur, kod, yil, gosterge |
| olive_panel | 11.386 | tur, kod, yil |
| olive_birim_panel | 17.247 | tur, birim_id, yil |

Modelleme için ana tablo: `v_birim_toplam` (sınır değişiklikleri birleştirilmiş birimler, yağlık + sofralık toplamı).
SQLite kullanmak istersen `../data/processed/olive_medas.sqlite` aynı tabloları içerir.
