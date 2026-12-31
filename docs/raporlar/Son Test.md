# Son test (2023–2025): model v1

Model 2026-10-13 tarihinde donduruldu (commit `3539ee0`, kayıp l1, geniş eğitim True). Seçim ve geliştirme yalnız 2012–2022 ile yapıldı; 2023–2025 bu test öncesinde hiçbir kararda kullanılmadı. Eğitim her test yılı Y için yıl < Y (genişleyen pencere), değerlendirme 17 il / 123 birim. Bilinmeyen aylar doğrulamadaki gibi klimatolojiyle doldurulur.

Bundan sonra 2023–2025'e bakılarak yapılan her değişikliğin bu yıllardaki skoru iyimserdir; bağımsız ölçüt artık 2026 hasadıdır (TÜİK 2027 ilkbaharı).

## Birim düzeyi wMAPE (üretim ağırlıklı)

| Tahmin tarihi | Model | Doğrulama 2012–22 | Test 2023–25 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| 1 Ekim (Y-1) | Seçili model (L1) | 0.365 | **0.485** | 0.358 | 0.567 | 0.351 |
| 1 Ekim (Y-1) | Yalnız gecikme GBM | 0.365 | **0.497** | 0.592 | 0.583 | 0.269 |
| 1 Ekim (Y-1) | Son 3 yıl ort. | 0.398 | **0.436** | 0.455 | 0.483 | 0.324 |
| 1 Ekim (Y-1) | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.417 | **0.371** | 0.555 | 0.296 | 0.466 |
| 1 Kasim (Y-1) | Seçili model (L1) | 0.371 | **0.482** | 0.365 | 0.572 | 0.328 |
| 1 Kasim (Y-1) | Yalnız gecikme GBM | 0.365 | **0.497** | 0.592 | 0.583 | 0.269 |
| 1 Kasim (Y-1) | Son 3 yıl ort. | 0.398 | **0.436** | 0.455 | 0.483 | 0.324 |
| 1 Kasim (Y-1) | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.417 | **0.371** | 0.555 | 0.296 | 0.466 |
| 1 Mart | Seçili model (L1) | 0.371 | **0.500** | 0.406 | 0.547 | 0.431 |
| 1 Mart | Yalnız gecikme GBM | 0.365 | **0.497** | 0.592 | 0.583 | 0.269 |
| 1 Mart | Son 3 yıl ort. | 0.398 | **0.436** | 0.455 | 0.483 | 0.324 |
| 1 Mart | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.417 | **0.371** | 0.555 | 0.296 | 0.466 |
| 1 Haziran | Seçili model (L1) | 0.356 | **0.497** | 0.434 | 0.566 | 0.369 |
| 1 Haziran | Yalnız gecikme GBM | 0.373 | **0.519** | 0.626 | 0.610 | 0.277 |
| 1 Haziran | Son 3 yıl ort. | 0.386 | **0.421** | 0.408 | 0.483 | 0.285 |
| 1 Haziran | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.419 | **0.607** | 0.797 | 0.628 | 0.484 |
| 1 Eylul | Seçili model (L1) | 0.356 | **0.495** | 0.435 | 0.566 | 0.362 |
| 1 Eylul | Yalnız gecikme GBM | 0.373 | **0.519** | 0.626 | 0.610 | 0.277 |
| 1 Eylul | Son 3 yıl ort. | 0.386 | **0.421** | 0.408 | 0.483 | 0.285 |
| 1 Eylul | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.419 | **0.607** | 0.797 | 0.628 | 0.484 |
| 1 Ekim | Seçili model (L1) | 0.354 | **0.497** | 0.433 | 0.566 | 0.367 |
| 1 Ekim | Yalnız gecikme GBM | 0.373 | **0.519** | 0.626 | 0.610 | 0.277 |
| 1 Ekim | Son 3 yıl ort. | 0.386 | **0.421** | 0.408 | 0.483 | 0.285 |
| 1 Ekim | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.419 | **0.607** | 0.797 | 0.628 | 0.484 |
| 1 Kasim | Seçili model (L1) | 0.357 | **0.494** | 0.429 | 0.565 | 0.361 |
| 1 Kasim | Yalnız gecikme GBM | 0.373 | **0.519** | 0.626 | 0.610 | 0.277 |
| 1 Kasim | Son 3 yıl ort. | 0.386 | **0.421** | 0.408 | 0.483 | 0.285 |
| 1 Kasim | Bilinen son yıl (kesim ≤ 1 Mart: Y−2) | 0.419 | **0.607** | 0.797 | 0.628 | 0.484 |

## 17 il toplam üretim (ton) ve hata

| Tahmin tarihi | Yıl | Gerçek | Seçili model | Hata % | Son 3 yıl ort. | Hata % |
|---|---|---|---|---|---|---|
| 1 Ekim (Y-1) | 2023 | 1,427,223 | 1,946,340 | +36.4 | 1,551,278 | +8.7 |
| 1 Ekim (Y-1) | 2024 | 3,549,102 | 1,733,881 | -51.1 | 2,043,703 | -42.4 |
| 1 Ekim (Y-1) | 2025 | 2,314,747 | 2,030,852 | -12.3 | 2,124,132 | -8.2 |
| 1 Kasim (Y-1) | 2023 | 1,427,223 | 1,993,417 | +39.7 | 1,551,278 | +8.7 |
| 1 Kasim (Y-1) | 2024 | 3,549,102 | 1,725,870 | -51.4 | 2,043,703 | -42.4 |
| 1 Kasim (Y-1) | 2025 | 2,314,747 | 2,145,389 | -7.3 | 2,124,132 | -8.2 |
| 1 Mart | 2023 | 1,427,223 | 2,029,146 | +42.2 | 1,551,278 | +8.7 |
| 1 Mart | 2024 | 3,549,102 | 1,823,694 | -48.6 | 2,043,703 | -42.4 |
| 1 Mart | 2025 | 2,314,747 | 1,675,733 | -27.6 | 2,124,132 | -8.2 |
| 1 Haziran | 2023 | 1,427,223 | 2,276,220 | +59.5 | 2,003,707 | +40.4 |
| 1 Haziran | 2024 | 3,549,102 | 1,755,714 | -50.5 | 2,078,331 | -41.4 |
| 1 Haziran | 2025 | 2,314,747 | 1,966,328 | -15.1 | 2,721,833 | +17.6 |
| 1 Eylul | 2023 | 1,427,223 | 2,276,198 | +59.5 | 2,003,707 | +40.4 |
| 1 Eylul | 2024 | 3,549,102 | 1,754,472 | -50.6 | 2,078,331 | -41.4 |
| 1 Eylul | 2025 | 2,314,747 | 2,001,050 | -13.6 | 2,721,833 | +17.6 |
| 1 Ekim | 2023 | 1,427,223 | 2,261,392 | +58.4 | 2,003,707 | +40.4 |
| 1 Ekim | 2024 | 3,549,102 | 1,755,578 | -50.5 | 2,078,331 | -41.4 |
| 1 Ekim | 2025 | 2,314,747 | 1,969,125 | -14.9 | 2,721,833 | +17.6 |
| 1 Kasim | 2023 | 1,427,223 | 2,261,711 | +58.5 | 2,003,707 | +40.4 |
| 1 Kasim | 2024 | 3,549,102 | 1,761,894 | -50.4 | 2,078,331 | -41.4 |
| 1 Kasim | 2025 | 2,314,747 | 2,008,488 | -13.2 | 2,721,833 | +17.6 |
