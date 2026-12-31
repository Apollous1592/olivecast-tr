-- Import 09_hazir_veri_postgresql.sql.gz into an EMPTY separate PostgreSQL database,
-- or open a locally built data/hazir/olivecast_hazir.sqlite (not the raw download database).

-- 1. What is in this package?
SELECT tablo, aciklama, anahtar FROM tablo_sozlugu ORDER BY tablo;

-- 2. Why did a quality check flag a source?
SELECT kural, sonuc, sayi, aciklama FROM kalite_kontrolleri;

-- 3. Missing historical production: never treated as zero.
SELECT * FROM v_hedef_eksikleri WHERE yil <= 2025;

-- 4. Read one unit/year/scenario (includes target only for inspection).
SELECT birim_id, il, ilce, yil, senaryo, hedef_uretim_ton,
       uretim_ton_lag2, gecmis_uretim_3y_ort,
       nasa__kis__yagis_mm, nasa__kis__sicaklik_C
FROM v_panel_okunur WHERE yil = 2022 AND senaryo = 'mayis_sonu'
ORDER BY il, ilce;

-- 5. Find why a weather feature is empty.
SELECT * FROM ozellik_kapsama
WHERE yil = 2022 AND senaryo = 'mayis_sonu' AND durum <> 'uygun'
ORDER BY kaynak, birim_id, pencere, degisken LIMIT 40;

-- 6. Training and validation years for one fold.
SELECT * FROM zaman_bolmeleri WHERE fold = 'cv_2022' ORDER BY yil;

-- 7. Candidate weights: all derived from this fold's training years only.
SELECT birim_id, il, hesapta_son_yil, egitim_hedef_sayi,
       agirlik_esit, agirlik_uretim_kok, agirlik_il_esit
FROM cv_agirliklari WHERE fold = 'cv_2022' ORDER BY il, birim_id;

-- 8. Satellite reasons. Numeric quality alone is not olive-grove representativeness.
SELECT urun, bant, kalite_nedeni, COUNT(*) AS satir
FROM uydu_merkez_kalite GROUP BY urun, bant, kalite_nedeni;

-- 9. Future year frames have no fabricated production target.
SELECT birim_id, il, ilce, yil, uretim_ton, hedef_durum
FROM hedef_panel WHERE yil >= 2026;

-- 10. Feature-only view: actual target/current-year tree count never included.
SELECT * FROM v_ana_ozellikler
WHERE yil = 2025 AND senaryo = 'agustos_sonu' LIMIT 5;
