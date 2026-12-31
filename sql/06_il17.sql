-- En buyuk 17 il (2004-2025 toplam uretim), il icinde uretimi dusuk (<%2) birimler elenmis: 123 birim.
-- 01_sema_ve_yukle.sql'den sonra calistir. Secim listesi: birim_secim.csv
CREATE OR REPLACE VIEW v_il17_birim AS
SELECT * FROM olive_birim_panel
WHERE birim_id IN ('K1256','G_Aydin_Merkez_Efeler','K1206','K1479','K1498','K1348','K1637','K1640','K1968','K1435','K1957','K1542','K1807','K2000','K1724','K1497','K1178','K1682','K1461','K1181','K1612','K1563','K1677','K1280','K1611','K1128','K1826','K1703','K1432','K1477','K1521','K1776','K1118','K1470','K1606','K1590','K1965','K1634','G_Manisa_Merkez_Sehzadeler_Yunusemre_','K1294','K1161','K1216','K1928','K1384','K1310','K1171','K1131','G_Hatay_Antakya_Iskenderun','K1591','K1382','K1468','K1721','K1792','K1585','K1289','K1887','K1528','G_Mugla_Mentese_Fethiye','K1719','K1197','K1742','K1488','K1695','K1536','K1665','K1621','K1311','G_Mersin_Merkez_Akdeniz_Mezitli_Toroslar_Yenisehir_','K1366','K1343','K1554','K1530','K1420','K1832','K1434','K1829','K1160','K1326','K1293','K1180','K1230','K1408','G_Antalya_Merkez_Muratpasa_Kepez_Konyaalti_Aksu_Dosemealti_','K1616','K1512','K1451','K1337','K1126','K1492','K1546','K1841','K1549','K1844','K1415','K1956','K1560','K1423','K2029','K1743','K2028','G_Adana_Seyhan_Yuregir_Saricam_Cukurova','K1219','K1437','K1486','K1734','K1806','K1476','K2024','K2025','K2023','K1426','K1597','G_Denizli_Merkez_Pamukkale','K1214','K1371','K1670','K1888','K1769','G_Kahramanmaras_Merkez','K1694','K1136','K1570','K1652');

CREATE OR REPLACE VIEW v_il17_il_yil AS
SELECT tur, il, yil, SUM(uretim_ton) AS uretim_ton, SUM(agac_veren) AS agac_veren,
       ROUND(1000.0 * SUM(uretim_ton) / NULLIF(SUM(agac_veren),0), 2) AS verim_kg_agac
FROM v_il17_birim GROUP BY tur, il, yil;

CREATE OR REPLACE VIEW v_il17_yil AS
SELECT tur, yil, SUM(uretim_ton) AS uretim_ton, SUM(agac_veren) AS agac_veren,
       ROUND(1000.0 * SUM(uretim_ton) / NULLIF(SUM(agac_veren),0), 2) AS verim_kg_agac
FROM v_il17_birim GROUP BY tur, yil;

SELECT COUNT(DISTINCT birim_id) AS birim_sayisi, COUNT(DISTINCT il) AS il_sayisi FROM v_il17_birim;  -- 123 ve 17 beklenir
