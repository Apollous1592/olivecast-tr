-- Her seferinde bir SELECT sorgusunu çalıştır. Bu sorgular veriyi değiştirmez.

-- 1. Hangi tabloda ne var?
SELECT tablo, aciklama FROM tablo_sozlugu ORDER BY tablo;

-- 2. Hangi indirmeler bitti? tamam=1 bitti, 0 henüz bitmedi.
SELECT * FROM v_veri_indirme_durumu ORDER BY kaynak;

-- 3. Projedeki birimler ve ilçe merkezi koordinatları.
SELECT il, birim_adi, birim_id, lat, lon FROM birimler ORDER BY il, birim_adi;

-- 4. İlk uydu kayıtları. Ham değer ve eksik veri işaretleri korunur.
-- deger ölçeklidir; bu pikseller zeytinlik ortalaması değildir.
SELECT * FROM v_modis_okunur ORDER BY tarih, birim_id, bant LIMIT 30;

-- 5. Merkez hücrelerindeki 0-5 cm toprak pH tahmini.
-- Bu yalnız sorgu örneğidir; diğer özellik ve derinlikler veritabanında durur.
SELECT il, birim_adi, deger, birim, nodata_mi FROM v_toprak_okunur
WHERE degisken='phh2o' AND derinlik='0-5cm' AND istatistik='mean';

-- 6. Arazi sınıflarının poligon sayıları; 223 zeytinliktir.
-- Bu sayılar ağaç veya ulusal üretim alanı değildir; indirilen poligon sayısıdır.
SELECT kod, COUNT(*) AS poligon_sayisi FROM arazi_2018 GROUP BY kod ORDER BY kod;

-- 7. Bir birimin günlük NASA verisi.
SELECT * FROM hava_nasa_gunluk WHERE birim_id='K1256' ORDER BY tarih LIMIT 30;

-- 8. Ham arşiv: bütün uydu patch pikselleri ve harita dosyaları SQL'de de durur.
SELECT kaynak, path, boyut, sha256 FROM ham_dosyalar ORDER BY kaynak, path LIMIT 30;
