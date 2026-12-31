-- Both SQLite and PostgreSQL. No filtering, filling, weighting or district averaging.
DROP VIEW IF EXISTS v_veri_indirme_durumu;
CREATE VIEW v_veri_indirme_durumu AS
SELECT kaynak, tamam, inen_dosya, beklenen_dosya, guncellendi_utc FROM indirme_durumu;

DROP VIEW IF EXISTS v_modis_okunur;
CREATE VIEW v_modis_okunur AS
SELECT m.urun, b.il, b.birim_adi, m.birim_id, m.tarih, m.bant,
       m.ham_deger, m.deger, m.birim, m.dolgu_mu, m.kaynak_dosya
FROM modis_merkez m LEFT JOIN birimler b ON b.birim_id=m.birim_id;

DROP VIEW IF EXISTS v_toprak_okunur;
CREATE VIEW v_toprak_okunur AS
SELECT b.il, b.birim_adi, t.birim_id, t.degisken, t.derinlik, t.istatistik,
       t.ham_deger, t.deger, t.birim, t.nodata_mi, t.kaynak_dosya
FROM toprak_nokta t LEFT JOIN birimler b ON b.birim_id=t.birim_id;
