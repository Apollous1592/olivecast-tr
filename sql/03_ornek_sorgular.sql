-- Örnek analiz sorguları

-- 1) Yıllara göre ülke üretimi (ton), yağlık ve sofralık ayrı
SELECT yil,
       sum(uretim_ton) FILTER (WHERE tur = 'yaglik')   AS yaglik_ton,
       sum(uretim_ton) FILTER (WHERE tur = 'sofralik') AS sofralik_ton,
       sum(uretim_ton)                                 AS toplam_ton
FROM v_ulusal_yil GROUP BY yil ORDER BY yil;

-- 2) 2025'te en çok üreten 20 birim ve ülke payı
SELECT birim_adi, il, uretim_ton,
       round(100 * uretim_ton / sum(uretim_ton) OVER (), 1) AS pay_yuzde
FROM v_birim_toplam WHERE yil = 2025
ORDER BY uretim_ton DESC LIMIT 20;

-- 3) İki yıl öncesine göre değişim (periyodiklik): birim bazında verim, bir yıl ve iki yıl gecikmeli
SELECT birim_adi, yil, verim_kg_hesap,
       lag(verim_kg_hesap, 1) OVER w AS verim_t1,
       lag(verim_kg_hesap, 2) OVER w AS verim_t2
FROM v_birim_toplam
WINDOW w AS (PARTITION BY birim_id ORDER BY yil)
ORDER BY birim_adi, yil;

-- 4) Ağaç sayısında sıçrama bayrağı taşıyan satırlar (üretimde ilk 120 birim dışı kayıtlar dahil)
SELECT birim_adi, yil, agac_toplam
FROM v_birim_toplam WHERE bayrak_agac_sicrama = 1
ORDER BY birim_adi, yil;

-- 5) Veri kalitesi: yağlık ve sofralık verimi aynı olan ilçe-yıl çiftleri
SELECT count(*) FILTER (WHERE y.verim_kg_tuik = s.verim_kg_tuik) AS ayni_verim,
       count(*)                                                  AS cift_sayisi
FROM olive_panel y
JOIN olive_panel s ON s.kod = y.kod AND s.yil = y.yil AND s.tur = 'sofralik'
WHERE y.tur = 'yaglik' AND y.verim_kg_tuik IS NOT NULL AND s.verim_kg_tuik IS NOT NULL;

-- 6) Ham hücreye dönüş kontrolü: uzun tablo ile geniş tablo aynı üretim toplamını vermeli
SELECT (SELECT sum(deger) FROM olive_long WHERE gosterge = 'uretim_ton') AS uzun_toplam,
       (SELECT sum(uretim_ton) FROM olive_panel)                         AS genis_toplam;
