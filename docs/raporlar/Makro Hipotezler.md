# Ulusal (makro) hava hipotezleri: ön kayıt

**Tarih:** 30.10.2026. Bu dosya, 1981–2003 hava verisi indirilmeden ve incelenmeden önce yazılmıştır.

**Bağlam.**
- Ulusal zeytin üretiminde (FAOSTAT / TÜİK) yalnız geçmiş üretimle kurulan en iyi tahmin "iki yıl önceki üretim"dir. Bu tahmin 2012–2025'te ortalama %18,6 hata yapar.
- 2005–2025'te (n = 21) ~60 hava anomalisi, bu tahminin log-sapmasıyla (log P_Y − log P_{Y−2}) tarandı. En güçlü ilişkiler çoklu karşılaştırma altında anlamlı değildir.
- Bu nedenle aşağıdaki hipotezler, bağımsız 1983–2004 döneminde sınanacaktır.

**Hedef.** log P_Y − log P_{Y−2} (Türkiye zeytin üretimi, FAOSTAT).

**Özellikler.** 17 il zeytin birimlerinin 2010–2020 ortalama üretimiyle ağırlıklandırılmış anomaliler (`ozellik_uret.ozellikler`, kesim 11). Kaynak NASA POWER (1981–2003, `data/weather/nasa_power_1981/`).

| Hipotez | Özellik | Beklenen yön | 2005–2025 ρ |
|---|---|---|---|
| H1 | `mart_don_an` (Mart don günü) | + | +0,47 |
| H2 | `mart_t_an` (Mart sıcaklığı) | − | −0,40 |
| H3 | `sonb_tmin_an` (Eylül–Ekim minimum sıcaklık) | − | −0,33 |
| H4 | `oyaz_sicak35_an` (önceki yaz 35 °C üstü gün) | + | +0,33 |
| H5 | `cicek_sicak30_an` (Nisan–Mayıs 30 °C üstü gün) | − | −0,31 |

**Test.**
- Spearman ρ, 1983–2004 (n = 22), beklenen yönde tek yönlü, α = 0,05.
- Holm düzeltmesi (5 test) uygulanır.
- Holm düzeltmesinden sonra en az bir hipotez geçerse makro model bu değişkenlerle kurulur. Hiçbiri geçmezse ulusal makro modelde hava kullanılmaz ve sonuç olduğu gibi raporlanır.

## Sonuç (30.10.2026, test sonrası eklendi)

| Hipotez | Keşif 2005–2025 ρ | Test 1983–2004 ρ | Tek yönlü p |
|---|---|---|---|
| H1 Mart donu | +0,57 | +0,05 | 0,42 |
| H2 Mart sıcaklığı | −0,45 | +0,01 | 0,51 |
| H3 Sonbahar Tmin | −0,37 | −0,12 | 0,29 |
| H4 Önceki yaz 35 °C | +0,31 | +0,05 | 0,41 |
| H5 Çiçeklenme 30 °C | −0,36 | +0,15 | 0,75 |

Holm düzeltmesiyle geçen hipotez yoktur. Ulusal makro modelde hava kullanılmaz.
