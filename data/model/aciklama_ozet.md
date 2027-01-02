# Tahmin açıklaması

Her birimin tahmini = **taban** (modelin ortalama verimi) + **etken katkıları** (kg/ağaç, XGBoost TreeSHAP) + **TÜİK kalibrasyonu**. Pozitif değer tahmini yukarı, negatif aşağı çeker. Türkiye ve il değerleri meyve veren ağaç sayısıyla ağırlıklı ortalamadır. Birim ayrıntısı ve en etkili üç değişken: `aciklama_<yıl>.csv`.

## 2026 hasadı (tahmin tarihi 2026-12-31, model `arama|secili`)

Türkiye (17 il) ortalaması: taban 11.0 kg/ağaç → son tahmin 24.9 kg/ağaç. TÜİK: TÜİK 2. tahmin 2026-10-23.

| Etken grubu | Katkı (kg/ağaç) |
|---|---|
| Geçmiş verim (var/yok yılı) | +2.4 |
| Ağaç sayısı, trend, il | +0.5 |
| Önceki yaz–sonbahar | -0.2 |
| Kış | +0.1 |
| Çiçeklenme | +0.1 |
| Yaz–sonbahar | +0.1 |
| TÜİK kalibrasyonu | +10.9 |

| İl | Taban | Geçmiş verim (var/yok yılı) | Ağaç sayısı, trend, il | Önceki yaz–sonbahar | Kış | Çiçeklenme | Yaz–sonbahar | TÜİK | Tahmin |
|---|---|---|---|---|---|---|---|---|---|
| Çanakkale | 11.1 | +4.7 | +0.5 | -0.2 | +0.9 | +0.1 | +0.0 | +13.3 | 30.4 |
| İzmir | 11.1 | +4.9 | +0.4 | -0.2 | +0.2 | +0.1 | +0.1 | +12.9 | 29.4 |
| Mersin | 11.0 | +4.5 | +0.5 | -0.2 | -0.1 | +0.1 | +0.0 | +12.4 | 28.4 |
| Aydın | 11.1 | +4.0 | +0.5 | -0.2 | -0.0 | +0.1 | +0.1 | +12.1 | 27.5 |
| Balıkesir | 11.0 | +3.2 | +0.6 | -0.2 | +0.0 | +0.0 | +0.1 | +11.5 | 26.3 |
| Adana | 11.1 | +2.6 | +0.6 | -0.2 | +0.2 | +0.1 | +0.1 | +11.2 | 25.5 |
| Manisa | 11.0 | +2.7 | +0.6 | -0.2 | -0.1 | +0.0 | +0.1 | +11.0 | 25.2 |
| Bursa | 11.1 | +2.1 | +0.6 | -0.1 | +0.5 | -0.0 | +0.0 | +11.0 | 25.1 |
| Hatay | 11.1 | +1.5 | +0.5 | -0.2 | -0.1 | +0.1 | +0.1 | +10.1 | 23.0 |
| Denizli | 11.0 | +1.7 | +0.5 | -0.1 | -0.2 | +0.0 | +0.1 | +10.0 | 22.9 |
| Antalya | 11.1 | +1.1 | +0.4 | -0.1 | +0.1 | +0.1 | +0.1 | +9.8 | 22.5 |
| Osmaniye | 11.1 | +1.0 | +0.6 | -0.1 | -0.1 | +0.0 | +0.1 | +9.8 | 22.4 |
| Tekirdağ | 11.1 | -0.1 | +0.6 | -0.1 | +0.1 | -0.1 | +0.1 | +9.1 | 20.7 |
| Muğla | 11.1 | -0.2 | +0.5 | -0.1 | +0.2 | +0.1 | +0.1 | +9.0 | 20.6 |
| Kilis | 11.1 | -0.7 | +0.6 | -0.1 | -0.1 | +0.0 | +0.1 | +8.5 | 19.3 |
| Gaziantep | 11.1 | -1.8 | +0.6 | -0.1 | -0.2 | -0.0 | +0.0 | +7.5 | 17.1 |
| Kahramanmaraş | 11.1 | -1.9 | +0.7 | -0.1 | -0.2 | -0.1 | +0.0 | +7.4 | 16.9 |

## 2027 hasadı (tahmin tarihi 2027-01-02, model `arama|secili`)

Türkiye (17 il) ortalaması: taban 10.8 kg/ağaç → son tahmin 14.4 kg/ağaç. Katkılar topluluğun XGBoost üyesine aittir.

| Etken grubu | Katkı (kg/ağaç) |
|---|---|
| Geçmiş verim (var/yok yılı) | +1.8 |
| Ağaç sayısı, trend, il | +1.5 |
| Önceki yaz–sonbahar | +0.0 |
| Kış | +0.0 |
| Çiçeklenme | +0.0 |
| Yaz–sonbahar | +0.0 |
| TÜİK kalibrasyonu | +0.0 |

| İl | Taban | Geçmiş verim (var/yok yılı) | Ağaç sayısı, trend, il | Önceki yaz–sonbahar | Kış | Çiçeklenme | Yaz–sonbahar | TÜİK | Tahmin |
|---|---|---|---|---|---|---|---|---|---|
| İzmir | 10.8 | +5.1 | +1.8 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 18.9 |
| Aydın | 10.8 | +4.5 | +1.7 | +0.0 | +0.0 | +0.0 | +0.0 | -0.0 | 18.3 |
| Çanakkale | 10.8 | +4.4 | +1.9 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 18.1 |
| Mersin | 10.8 | +4.6 | +1.5 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 17.7 |
| Hatay | 10.8 | +2.4 | +1.6 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 15.4 |
| Balıkesir | 10.8 | +2.9 | +1.5 | +0.0 | +0.0 | +0.0 | +0.0 | -0.0 | 15.3 |
| Antalya | 10.8 | +1.5 | +1.6 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 14.7 |
| Denizli | 10.8 | +0.9 | +1.4 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 13.6 |
| Manisa | 10.8 | +0.7 | +1.5 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 12.8 |
| Muğla | 10.8 | -0.3 | +1.5 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 12.3 |
| Adana | 10.8 | +0.3 | +1.5 | +0.0 | +0.0 | +0.0 | +0.0 | -0.0 | 12.2 |
| Bursa | 10.8 | +0.0 | +1.4 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 11.1 |
| Kilis | 10.8 | -2.5 | +1.3 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 9.1 |
| Tekirdağ | 10.8 | -2.8 | +1.3 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 8.9 |
| Osmaniye | 10.8 | -1.8 | +1.3 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 8.5 |
| Gaziantep | 10.8 | -2.7 | +1.3 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 7.9 |
| Kahramanmaraş | 10.8 | -3.1 | +1.3 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | 7.8 |

## 2028

Seçili model yalnız HGB; yerleşik SHAP yok.
