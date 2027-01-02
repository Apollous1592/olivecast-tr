# OliveCast-TR tahmin ozeti (2027-01-02)

## Operasyonel tahmin (17 il, 123 birim)

| Hedef yil | Tahmin tarihi | Model | Dogrulama wMAPE (ort3) | Uretim tahmini (ton) | Aralik (~%80) | Hava girdisi |
|---|---|---|---|---|---|---|
| 2027 | 1 | `arama / secili` | 0.415 (0.411) | 2,347,992 | 1,915,006 - 4,661,856 | hava ozelligi yok (gecikme+senkron) |
| 2028 | -11 | `gecikme+hava+ndvi / ham` | 0.388 (0.411) | 0 | 0 - 0 | gozlem + ECMWF SEAS5 2027-01 (51 uye) + klimatoloji |

TUIK kalibrasyonu (v2; birim tahminleri ulusal degisim TUIK'in en guncel resmi tahminine esitlenecek sekilde olceklenir, src/tuik_kalibrasyon.py):

- 2027: yok
- 2028: yok

Uretim = verim tahmini x son bilinen meyve veren agac sayisi. Aralik: ECMWF uye senaryolari x ayni duzeydeki (il / toplam) dogrulama yillarinin gercek/tahmin orani, P5-P95 (bir-yil-disarida testte ~%80 kapsama).

Hava modeli (mevsimsel tahmine duyarli alternatif):

- 2027: bu kesimde dogrulanmis hava modeli yok (secili set hava ozelligi icermiyor; alternatif icin --tam)
- 2028: `gecikme+hava+ndvi / ham` wMAPE 0.388, uretim 0 ton

## Il bazinda

| yil | il | uretim_tahmin_ton | uretim_alt_ton | uretim_ust_ton |
|---|---|---|---|---|
| 2027 | Adana | 38157 | 16855 | 89713 |
| 2027 | Antalya | 75345 | 49726 | 101128 |
| 2027 | Aydın | 407276 | 267758 | 811412 |
| 2027 | Balıkesir | 158020 | 100528 | 384919 |
| 2027 | Bursa | 128251 | 80322 | 263222 |
| 2027 | Denizli | 26779 | 18128 | 44487 |
| 2027 | Gaziantep | 70939 | 10987 | 112403 |
| 2027 | Hatay | 216859 | 127124 | 405249 |
| 2027 | Kahramanmaraş | 15077 | 4487 | 27181 |
| 2027 | Kilis | 40381 | 15746 | 67476 |
| 2027 | Manisa | 323228 | 185784 | 658426 |
| 2027 | Mersin | 198424 | 126009 | 633680 |
| 2027 | Muğla | 177609 | 52382 | 414965 |
| 2027 | Osmaniye | 42199 | 25586 | 64408 |
| 2027 | Tekirdağ | 8601 | 2838 | 15312 |
| 2027 | Çanakkale | 89585 | 46325 | 225544 |
| 2027 | İzmir | 331260 | 171638 | 898459 |
| 2028 | Adana | 0 | 0 | 0 |
| 2028 | Antalya | 0 | 0 | 0 |
| 2028 | Aydın | 0 | 0 | 0 |
| 2028 | Balıkesir | 0 | 0 | 0 |
| 2028 | Bursa | 0 | 0 | 0 |
| 2028 | Denizli | 0 | 0 | 0 |
| 2028 | Gaziantep | 0 | 0 | 0 |
| 2028 | Hatay | 0 | 0 | 0 |
| 2028 | Kahramanmaraş | 0 | 0 | 0 |
| 2028 | Kilis | 0 | 0 | 0 |
| 2028 | Manisa | 0 | 0 | 0 |
| 2028 | Mersin | 0 | 0 | 0 |
| 2028 | Muğla | 0 | 0 | 0 |
| 2028 | Osmaniye | 0 | 0 | 0 |
| 2028 | Tekirdağ | 0 | 0 | 0 |
| 2028 | Çanakkale | 0 | 0 | 0 |
| 2028 | İzmir | 0 | 0 | 0 |

## Dogrulama (2012-2025, uretim agirlikli wMAPE, dusuk = iyi)

Bilinmeyen aylar klimatolojiyle dolduruldu. Model adi: `ozellik seti / hedef` (oran = log(verim/ort3)).

| model | -11 | 1 Kasim (Y-1) | 1 Aralik (Y-1) | 1 | 1 Mart | 1 Haziran | 1 Eylul | 1 Kasim | 1 Aralik |
|---|---|---|---|---|---|---|---|---|---|
| arama / secili | nan | 0.415 | 0.415 | 0.415 | 0.415 | 0.4 | 0.401 | 0.401 | 0.401 |
| arama / secili+tuik | nan | nan | nan | nan | nan | 0.344 | 0.342 | 0.295 | 0.295 |
| gecikme / ham | 0.408 | 0.408 | 0.408 | 0.408 | 0.408 | 0.421 | 0.421 | 0.421 | 0.421 |
| gecikme / ham+tuik | nan | nan | nan | nan | nan | 0.352 | 0.351 | 0.3 | 0.3 |
| gecikme+hava / ham | 0.391 | nan | nan | nan | nan | nan | nan | nan | nan |
| gecikme+hava+ndvi / ham | 0.388 | nan | nan | nan | nan | nan | nan | nan | nan |
| gecikme+senkron / ham | 0.392 | nan | nan | nan | nan | nan | nan | nan | nan |
| gecikme+su / ham | 0.406 | nan | nan | nan | nan | nan | nan | nan | nan |
| gecikme+tum / ham | 0.393 | nan | nan | nan | nan | nan | nan | nan | nan |
| naive | 0.402 | 0.402 | 0.402 | 0.402 | 0.402 | 0.48 | 0.48 | 0.48 | 0.48 |
| ort3 | 0.411 | 0.411 | 0.411 | 0.411 | 0.411 | 0.397 | 0.397 | 0.397 | 0.397 |

## 17 il toplam uretiminde hata (2012-2025)

Her kesimde operasyonel (yoksa en iyi) modelin birim tahminleri toplanir; yil bazinda |tahmin/gercek - 1| ortalamasi.

| kesim | model | ort_mutlak_hata_pct | ort3_mutlak_hata_pct | en_kotu_yil | en_kotu_hata_pct |
|---|---|---|---|---|---|
| -11 | gecikme+hava+ndvi / ham | 19.9 | 21.0 | 2022 | 53.1 |
| 1 Kasim (Y-1) | arama / secili | 21.4 | 21.0 | 2022 | 57.8 |
| 1 Aralik (Y-1) | arama / secili | 21.4 | 21.0 | 2022 | 57.8 |
| 1 | arama / secili | 21.4 | 21.0 | 2022 | 57.8 |
| 1 Mart | arama / secili | 21.4 | 21.0 | 2022 | 57.8 |
| 1 Haziran | arama / secili+tuik | 22.3 | 23.0 | 2018 | 56.8 |
| 1 Eylul | arama / secili+tuik | 22.7 | 23.0 | 2018 | 56.8 |
| 1 Kasim | arama / secili+tuik | 5.4 | 23.0 | 2020 | 27.2 |
| 1 Aralik | arama / secili+tuik | 5.4 | 23.0 | 2020 | 27.2 |
