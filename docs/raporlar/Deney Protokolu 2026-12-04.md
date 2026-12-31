# Ön kayıt — OliveCast-TR model deney kampanyası
Yazıldı: 2026-12-04T11:55 (deneylerden önce)

## Ölçüt
- Birincil: birim wMAPE yıl ortalaması (123 birim, ağırlık = gerçek üretim), doğrulama 2012–2025, genişleyen pencere.
- Birincil kesimler: -1 (1 Kasım Y-1, h=2) ve 6 (1 Haziran, h=1, TÜİK'siz). İkincil: 6 ve 11 + TÜİK kalibrasyonu.
- Raporlanan: yıl bazlı eşleştirilmiş fark (yeni − referans), ortalama ± SE (sd/√n), 2024 hariç ortalama, iyileşen yıl sayısı.
- Not: 2023–2025 bağımsız değildir (v1 son testi açıldı); bağımsız hakem 2026 kesin verisidir.

## Kabul ölçütü (önceden)
Fark ≤ −0,005 VE ≥ 9/14 yılda iyileşme VE 2024 hariç ortalama da negatif VE her iki birincil kesimde aynı yön.
Hepsi sağlanmazsa "reddedildi"; olumsuz sonuçlar da raporlanır.

## Hipotezler
H1 (yıl özelliği): Ağaç modelleri `yil` özelliğinde test yılını son eğitim yılının yaprağına atar; böylece son yılın
   ortak şokunu ileri taşır. Senkron var/yok rejiminde bu şok ters işaretlidir. `yil` çıkarılınca hata azalır
   (özellikle 2018, 2022–2025).
H2 (eğitim penceresi, h=2): Kesim ≤ 4'te kod eğitimde `yil < Y` kullanıyor; Y−1 hedefi tahmin tarihinde yayımlanmamıştır.
   Doğru pencere `yil ≤ Y−2`. Bu bir düzeltmedir; skor kötüleşebilir. Fark ne olursa raporlanır.
H3 (iki yıllık toplam / telafi): y_t + y_(t−1) daha kararlıdır; y_t = Ŝ − y_(t−1) biçimli tahmin ort3 ve M_log'u geçer.
H4 (mekânsal komşular): En yakın k birimin gecikmeli log-sapmaları dağıtım hatasını azaltır.
H5 (TabPFN): Küçük tablo verisi için önceden eğitilmiş model, aynı özelliklerle GBDT'yi geçer (kurulabilirse).
H6 (ölçüt teşhisi): wMAPE ağırlığı gerçek üretim olduğundan Bayes-optimal nokta tahmini "boyut-yanlı medyan"dır
   (medyandan yüksek). Yukarı ölçekleme skoru iyileştirirse bu model iyileşmesi DEĞİL ölçüt özelliğidir; ayrı raporlanır.


## Ek (yazıldı 2026-12-04T11:58, H7 çalıştırılmadan önce; H1–H6 sonuçlarından SONRA — yani keşifsel)
Bulgu: mevcut ölçüt Σ U·|y−ŷ| / Σ U·y (U = gerçek üretim) verimi y² ile ağırlıklandırır ve yukarı sapmayı ödüllendirir.
Doğal ölçüt (ikinci birincil ölçüt olarak eklendi): ton wMAPE = Σ A·|y−ŷ| / Σ A·y = Σ|U−Û| / ΣU (A = meyve veren ağaç).
H7: L1 kaybıyla eğitimde örneklem ağırlığı = ağaç sayısı, kaybı ton ölçütüne hizalar; ton wMAPE'yi düşürür.
H8: TÜİK 1. tahmin kalibrasyonunun kısmi uygulanması (çarpan^λ, λ iç içe seçim) ton ölçütünde λ=1'i geçer.
Kabul ölçütü aynı (ton ölçütüyle); keşifsel olduğu için 2026 verisiyle teyit gerekir.
