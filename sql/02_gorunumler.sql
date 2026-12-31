-- Analiz görünümleri (01_sema_ve_yukle.sql çalıştırıldıktan sonra)

-- Yağlık + sofralık toplamı, ilçe kodu x yıl. Verim = 1000 * üretim / meyve veren ağaç.
CREATE OR REPLACE VIEW v_panel_toplam AS
SELECT kod, il, ilce, yil,
       sum(agac_veren)    AS agac_veren,
       sum(agac_vermeyen) AS agac_vermeyen,
       sum(uretim_ton)    AS uretim_ton,
       round(1000 * sum(uretim_ton) / NULLIF(sum(agac_veren), 0), 2) AS verim_kg
FROM olive_panel
GROUP BY kod, il, ilce, yil;

-- Sınır değişiklikleri düzeltilmiş birim x yıl (modelleme için ana tablo)
CREATE OR REPLACE VIEW v_birim_toplam AS
SELECT il, birim_id, birim_adi, yil, n_uye,
       agac_veren, agac_vermeyen, agac_toplam, uretim_ton, verim_kg_hesap,
       bayrak_agac_sicrama
FROM olive_birim_panel
WHERE tur = 'toplam';

-- İl x yıl x tür
CREATE OR REPLACE VIEW v_il_yil AS
SELECT il, yil, tur,
       sum(uretim_ton)    AS uretim_ton,
       sum(agac_veren)    AS agac_veren,
       round(1000 * sum(uretim_ton) / NULLIF(sum(agac_veren), 0), 2) AS verim_kg
FROM olive_panel
GROUP BY il, yil, tur;

-- Ülke toplamı x yıl x tür. TÜİK ilçe toplamları yuvarlak ulusal toplamlara oturtulmuş olabilir.
CREATE OR REPLACE VIEW v_ulusal_yil AS
SELECT yil, tur,
       count(DISTINCT kod) AS ilce_sayisi,
       sum(uretim_ton)     AS uretim_ton,
       sum(agac_veren)     AS agac_veren
FROM olive_panel
GROUP BY yil, tur;
