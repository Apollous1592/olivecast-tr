# OliveCast-TR — deney kampanyası raporu (4 Aralık 2026)

Ön kayıt: `Deney Protokolu 2026-12-04.md` (hipotezler ve kabul ölçütü deneylerden önce yazıldı; H7–H8 ekleri keşifseldir).
Ortam: repodaki sabit sürümler (Python 3.13, pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1, xgboost 3.4.1).
Doğrulama: repodaki seçili model kendi kodunla yeniden çalıştırıldı ve kayıtlı sonuçlar birebir üretildi
(1 Haziran 0,3569; 1 Kasım (Y−1) 0,3566). Tüm farklar 2012–2025 doğrulama yılları üzerinde eşleştirilmiştir.

## Özet
1. **Sızıntı bulundu ve düzeltildi.** h = 2 kesimlerinde (1 Ekim/1 Kasım Y−1, 1 Mart) doğrulama kodu eğitimde `yil < Y`
   kullanıyordu; Y−1 hedefi o tarihte yayımlanmamıştır. Doğru pencere (`yil ≤ Y−2`) ile skor üç kesimde de
   ~0,014 kötüleşiyor (mevcut ölçüt 0,356 → 0,371). Model yine ort3'ü geçiyor (0,371'e karşı 0,391).
2. **Ölçüt yukarı sapmayı ödüllendiriyor.** Mevcut wMAPE = Σ U·|y−ŷ| / Σ U·y (U = gerçek üretim) verimi y² ile
   ağırlıklandırıyor. Bütün tahminleri ×1,10 yapmak bu ölçütü -0,0093 "iyileştiriyor", ama
   17 il toplam hatasını ort. %20,8'den %25,0'a çıkarıyor. Doğal ölçüt ton wMAPE = Σ|U−Û| / ΣU önerilir.
3. **TÜİK 1. tahmin kalibrasyonunun kazancı ölçüt kaynaklı.** Ton ölçütünde 1 Haziran kalibrasyonu
   +0,0085 (2024 hariç +0,0249); 14 yılın yalnız 4'ünde iyi, kazancı 2024 ve 2022'den.
   Çarpan 14 yılın hepsinde ≥ 1,00 (iki basamağa yuvarlanmış; medyan ~1,08): TÜİK 1. tahmini sistematik iyimser, mevcut ölçüt de iyimserliği ödüllendiriyor.
   TÜİK 2. tahmin kalibrasyonu (1 Kasım) iki ölçütte de gerçek kazanç: ton ölçütünde -0,0547, 14 yılın 11'inde.
4. **Yeni model denemelerinin hiçbiri kabul ölçütünü geçmedi** (yıl özelliğini çıkarmak, komşu birim gecikmeleri,
   ağaç sayısı ağırlığı, LightGBM, tahmin birleştirme, birime özgü periyodisite katsayıları, iki yıllık telafi kuralı).
   Düzeltilmiş 1 Kasım (Y−1) kesiminde 87 özellikli model, tek parametreli "Y−2 verimini birimin uzun dönem ortalamasına
   yarı yarıya büz" kuralıyla eşdeğer (2015–2025: 0,3896'ya karşı 0,3909).

## Tablo
Fark = değişiklik − referans, yıllık wMAPE farklarının ortalaması; negatif = iyileşme. SE = sd/√n. Kabul eşiği −0,005.

| Grup | Deney | Ton ölçütü: fark ± SE | 2024 hariç | İyi yıl | Mevcut ölçüt: fark ± SE | İyi yıl |
|---|---|---|---|---|---|---|
| Düzeltme | Eğitim penceresi düzeltmesi, 1 Ekim (Y−1) | +0,0136 ± 0,0081 | +0,0175 | 4/14 | +0,0158 ± 0,0093 | 6/14 |
| Düzeltme | Eğitim penceresi düzeltmesi, 1 Kasım (Y−1) | +0,0107 ± 0,0068 | +0,0139 | 5/14 | +0,0139 ± 0,0092 | 5/14 |
| Düzeltme | Eğitim penceresi düzeltmesi, 1 Mart | +0,0125 ± 0,0108 | +0,0177 | 6/14 | +0,0144 ± 0,0119 | 7/14 |
| Model | H1 yıl özelliği çıkarıldı, 1 Haziran | +0,0002 ± 0,0020 | +0,0011 | 8/14 | -0,0006 ± 0,0014 | 8/14 |
| Model | H1 yıl özelliği çıkarıldı, 1 Kasım (Y−1) | +0,0006 ± 0,0024 | +0,0002 | 6/14 | -0,0010 ± 0,0016 | 8/14 |
| Model | H4 komşu birim gecikmeleri, 1 Haziran | -0,0006 ± 0,0025 | -0,0001 | 6/14 | +0,0004 ± 0,0019 | 5/14 |
| Model | H4 komşu birim gecikmeleri, 1 Kasım (Y−1) | -0,0001 ± 0,0015 | +0,0004 | 7/14 | -0,0008 ± 0,0013 | 7/14 |
| Model | H7 ağaç sayısı ağırlığı, 1 Haziran | +0,0015 ± 0,0050 | +0,0021 | 8/14 | +0,0022 ± 0,0065 | 6/14 |
| Model | H7 ağaç sayısı ağırlığı, 1 Kasım (Y−1) | +0,0003 ± 0,0076 | +0,0049 | 7/14 | +0,0042 ± 0,0069 | 5/14 |
| Model | LightGBM (ayarsız), 1 Haziran | +0,0174 ± 0,0112 | +0,0167 | 4/14 | +0,0223 ± 0,0079 | 2/14 |
| Model | LightGBM (ayarsız), 1 Kasım (Y−1) | +0,0112 ± 0,0072 | +0,0130 | 6/14 | +0,0131 ± 0,0058 | 4/14 |
| Ölçüt / kalibrasyon | H6 tahminler ×1,10, 1 Haziran | +0,0204 ± 0,0116 | +0,0251 | 5/14 | -0,0093 ± 0,0082 | 9/14 |
| Ölçüt / kalibrasyon | TÜİK 1. tahmin kalibrasyonu, 1 Haziran | +0,0085 ± 0,0223 | +0,0249 | 4/14 | -0,0220 ± 0,0170 | 8/14 |
| Ölçüt / kalibrasyon | TÜİK 2. tahmin kalibrasyonu, 1 Kasım | -0,0547 ± 0,0246 | -0,0388 | 11/14 | -0,0493 ± 0,0263 | 9/14 |

Ayrıca (2015–2025, iç içe seçim, ton ölçütü): tahmin birleştirme (model + ort3 + uzun dönem ortalama + Y−2)
1 Haziran −0,0068 ± 0,0067 (6/11 yıl, 2024 hariç −0,0016), 1 Kasım (Y−1) +0,0027 ± 0,0104 — reddedildi.
Birime özgü periyodisite katsayıları (kısmi havuzlama, 352 birim, log-Ridge): 1 Haziran 0,3647 → 0,3646 (mevcut ölçüt) — etkisiz.
İki yıllık telafi kuralı (y_t = m + β(m − y_(t−1))): her β > 0 kötüleştiriyor; birim düzeyinde telafi hipotezi reddedildi.

![Deney sonuçları](deney_sonuclari.png)

Şekil: Her satır bir değişikliğin birim wMAPE'ye etkisi (nokta: yıllık farkların ortalaması, çubuk: ±1,96 SE, n = 14 yıl).
Dolu nokta ton ölçütü, boş nokta repodaki mevcut ölçüt. Kesikli çizgi önceden kaydedilen kabul eşiği (−0,005).

## Hava neden ilçe düzeyinde katkı vermiyor (özet)
- Yıllık dalgalanmanın büyük kısmı ağacın iç döngüsü (var/yok yılı); model kararlarının ~%70'i geçmiş verimden.
- Hava etkisi gerçek ama bölgesel ve ortak: il×yıl ortalaması çıkarılınca hava anomalilerinin korelasyonu |ρ| ≤ 0,18'den ~0'a iniyor.
  Hatanın çoğu ilçeler arası dağılımda olduğundan hava orada bilgi taşımıyor.
- Ulusal düzeyde öğrenmek için ~21 bağımsız yıl var; ~60 adaylık taramada şans eseri güçlü ilişkiler çıkıyor
  (ön kayıtlı 5 hipotez 1983–2004'te 0/5 tekrarlandı).
- Hava verisi ilçe merkezi noktasından ve 9–50 km çözünürlükte; kritik çiçeklenme haftaları aylık özetlerde kayboluyor.
  Hedef (TÜİK ilçe verisi) ölçüm değil komisyon tahmini; sulama, çeşit ve ağaç yaşı bilgisi yok.

## Yapılamayanlar
- TabPFN (H5): model ağırlıkları Hugging Face'ten iner; bu makineden huggingface.co'ya erişilemedi. Denenmedi.
- 2023–2025 bağımsız değildir; buradaki keşifsel sonuçların (H7–H8, ölçüt bulgusu) bağımsız teyidi 2026 kesin verisidir.

## Bu branch'teki kod değişikliği
- `src/model_tahmin.py`: `egitim_penceresi(D, Y, kesim)` eklendi; doğrulama döngüleri bunu kullanıyor.
- `src/model_arama.py`: hiperparametre araması aynı pencereyi kullanıyor (seçim de sızıntıdan arınır).
- `tests/test_sizinti.py`: pencereyi kilitleyen 5 yeni test; 21/21 test geçiyor.
- Operasyonel tahmin etkilenmez: Y−1 verimi henüz yokken `y.notna()` süzgeci zaten doğru davranıyor.
