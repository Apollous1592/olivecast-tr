-- TÜİK MEDAS zeytin paneli: PostgreSQL şeması ve yükleme
-- Çalıştırma (bu klasörden):  psql -d zeytin -f 01_sema_ve_yukle.sql
-- CSV'ler ../data/processed/ içinde, UTF-8, ayraç virgül, ondalık nokta.
-- Sütun sırası CSV başlıklarıyla birebir aynıdır; \copy sütunları adıyla verir, böylece kayma olmaz.

DROP VIEW  IF EXISTS v_ulusal_yil, v_il_yil, v_panel_toplam, v_birim_toplam CASCADE;
DROP TABLE IF EXISTS olive_long, olive_panel, olive_birim_panel, ilce_eslesme, ilce CASCADE;

-- Her ilçe kodunun yaşam süresi (kod = TÜİK ilçe kodu)
CREATE TABLE ilce (
    kod               integer PRIMARY KEY,
    il                text    NOT NULL,
    ilce              text    NOT NULL,
    ilk_yil           smallint,
    son_yil           smallint,
    yil_sayisi        smallint,
    toplam_uretim_ton numeric
);

-- İlçe kodu -> sınır değişikliği öncesi birim eşlemesi (halef ilçeler birleştirildi)
CREATE TABLE ilce_eslesme (
    kod       integer PRIMARY KEY REFERENCES ilce(kod),
    il        text    NOT NULL,
    ilce      text    NOT NULL,
    birim_id  text    NOT NULL,
    birim_adi text    NOT NULL,
    grup_mu   smallint NOT NULL CHECK (grup_mu IN (0,1))
);

-- Uzun (tidy) biçim: her satır bir ham hücre. 45.544 satır.
CREATE TABLE olive_long (
    tur      text     NOT NULL CHECK (tur IN ('yaglik','sofralik')),
    il       text     NOT NULL,
    ilce     text     NOT NULL,
    kod      integer  NOT NULL REFERENCES ilce(kod),
    yil      smallint NOT NULL,
    gosterge text     NOT NULL CHECK (gosterge IN ('agac_veren','agac_vermeyen','uretim_ton','verim_kg')),
    deger    numeric,
    PRIMARY KEY (tur, kod, yil, gosterge)
);

-- Geniş biçim: ilçe x yıl x tür başına tek satır. 11.386 satır.
CREATE TABLE olive_panel (
    tur                            text     NOT NULL CHECK (tur IN ('yaglik','sofralik')),
    il                             text     NOT NULL,
    ilce                           text     NOT NULL,
    kod                            integer  NOT NULL REFERENCES ilce(kod),
    yil                            smallint NOT NULL,
    agac_veren                     numeric,
    agac_vermeyen                  numeric,
    uretim_ton                     numeric,
    verim_kg_tuik                  numeric,
    verim_kg_hesap                 numeric,
    bayrak_uretim_var_agac_sifir   smallint,
    bayrak_agac_var_uretim_sifir   smallint,
    bayrak_verim_onceki_yilla_ayni smallint,
    PRIMARY KEY (tur, kod, yil)
);

-- Sınır değişiklikleri birleştirilmiş birim paneli (tur = yaglik / sofralik / toplam)
CREATE TABLE olive_birim_panel (
    tur                 text     NOT NULL CHECK (tur IN ('yaglik','sofralik','toplam')),
    il                  text     NOT NULL,
    birim_id            text     NOT NULL,
    birim_adi           text     NOT NULL,
    yil                 smallint NOT NULL,
    n_uye               numeric,   -- CSV'de '2.0' yazıyor; yüklemeden sonra smallint'e çevrilir
    agac_veren          numeric,
    agac_vermeyen       numeric,
    agac_toplam         numeric,
    uretim_ton          numeric,
    verim_kg_hesap      numeric,
    agac_degisim_oran   numeric,
    bayrak_agac_sicrama smallint,
    PRIMARY KEY (tur, birim_id, yil)
);

\copy ilce (kod,il,ilce,ilk_yil,son_yil,yil_sayisi,toplam_uretim_ton) FROM '../data/processed/ilce_omur.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy ilce_eslesme (kod,il,ilce,birim_id,birim_adi,grup_mu) FROM '../data/processed/ilce_eslesme.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy olive_long (tur,il,ilce,kod,yil,gosterge,deger) FROM '../data/processed/olive_long.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy olive_panel (tur,il,ilce,kod,yil,agac_veren,agac_vermeyen,uretim_ton,verim_kg_tuik,verim_kg_hesap,bayrak_uretim_var_agac_sifir,bayrak_agac_var_uretim_sifir,bayrak_verim_onceki_yilla_ayni) FROM '../data/processed/olive_panel.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy olive_birim_panel (tur,il,birim_id,birim_adi,yil,n_uye,agac_veren,agac_vermeyen,agac_toplam,uretim_ton,verim_kg_hesap,agac_degisim_oran,bayrak_agac_sicrama) FROM '../data/processed/olive_birim_panel.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

ALTER TABLE olive_birim_panel ALTER COLUMN n_uye TYPE smallint USING n_uye::smallint;

CREATE INDEX ix_long_yil_gosterge ON olive_long (yil, gosterge);
CREATE INDEX ix_panel_kod_yil     ON olive_panel (kod, yil);
CREATE INDEX ix_panel_il_yil      ON olive_panel (il, yil);
CREATE INDEX ix_birim_yil         ON olive_birim_panel (birim_id, yil);
ANALYZE;

-- Yükleme kontrolü: beklenen 389 / 389 / 45544 / 11386 / 17247
SELECT 'ilce' AS tablo, count(*) AS satir FROM ilce
UNION ALL SELECT 'ilce_eslesme',     count(*) FROM ilce_eslesme
UNION ALL SELECT 'olive_long',       count(*) FROM olive_long
UNION ALL SELECT 'olive_panel',      count(*) FROM olive_panel
UNION ALL SELECT 'olive_birim_panel',count(*) FROM olive_birim_panel;
