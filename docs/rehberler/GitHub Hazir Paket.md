# GitHub'daki hazır veri paketi

Bu paket 12 Ekim 2026, **20:46 Türkiye saati** itibarıyla hazırlanmış verilerin kopyasıdır. 17 il ve 123 birimi kapsar. İndirmeler bilgisayarda sürüyor; sonraki dosyalar bu kopyaya kendiliğinden eklenmez. Model eğitilmedi.

SQLite dosyası (288 MB, ZIP hâli 53 MB) boyutu nedeniyle repoda tutulmaz. Tablolar repoda iki biçimde bulunur: ana paneller `data/hazir/*.csv.gz`, 22 tablo ve dört görünümün tamamı `sql/09_hazir_veri_postgresql.sql.gz`. `ek_` ile başlayan ek tabloların kaynağı `data/` altındaki güncel CSV dosyalarıdır.

## CSV ile okumak

```python
import pandas as pd
hedef = pd.read_csv("data/hazir/hedef_panel.csv.gz")
ozellik = pd.read_csv("data/hazir/ozellik_panel.csv.gz")
```

## PostgreSQL ile açmak

1. Boş bir veritabanı oluştur ve `sql/09_hazir_veri_postgresql.sql.gz` dosyasını içine yükle (komut: [`sql/README_sql.md`](../../sql/README_sql.md)).
2. DBeaver'da bu veritabanına bağlan.
3. **Tables → hedef_panel → Data** üretim verilerini; **Views → v_panel_okunur** birleşmiş okunur veriyi gösterir.
4. `sql/10_hazir_veri_sorgulari.sql` dosyasını aç. Bağlantıyı seçip istediğin sorgunun içinde **Ctrl+Enter** bas.

Yalnız bakacaksan bağlantının **Security → Read-only connection** ayarını açabilirsin. DBeaver Community resmî indirmesi: [dbeaver.io](https://dbeaver.io/download/).

## Pakette neler var?

| Dosya/klasör | İçerik |
|---|---|
| `data/hazir/*.csv.gz` | Hedef/özellik panelleri, kapsama, ağırlıklar, yıl bölmeleri ve sözlükler |
| `data/hazir/hazirlama_ozeti.json` | Hazırlama zamanı, kaynakların kontrol kodları ve satır sayıları |
| `data/hazir/github_paket_ozeti.json` | Repoda tutulmayan SQLite paketinin SHA-256 değeri, boyutu ve tablo satır sayıları |
| `data/hazir/bagimsiz_kontrol.json` | Hazırlama sırasında geçen 37 kontrolün sonuçları |
| `sql/09_hazir_veri_postgresql.sql.gz` | 22 tablo, dört görünüm: üretim, geçmiş üretim bilgileri, hava özellikleri, kalite ve tarih sınırları. Ayrı, boş bir veritabanına yüklenir |
| `config/veri_hazirlama.json`, `src/veri_hazirla.py` | Hazırlama kuralları ve yeniden üretme kodu |

2004–2025 için 2.698 gözlenen hedef var; Nilüfer'in sekiz eksik yılı boş. 2026–2027 satırları gelecekteki tahminler için hazırlanmış **boş hedeflerdir**, yapılmış tahmin değildir. Üç tarih senaryosunda 8.856 özellik satırı vardır. Eksik veya temsil gücü doğrulanmamış kaynaklar işaretlenmiştir; her kaynak modelde kullanıma hazır değildir. [Kontrol raporu](../raporlar/Veri%20Hazirlama%20Kontrolu.md) ayrıntıyı gösterir.

PostgreSQL dosyasının sözdizimi kontrol edildi; gerçek PostgreSQL sunucusuna yükleme denenmedi.

## Yeniden hazırlamak ve yeni veri indirmek

CSV ve SQL kopyalarını incelemek için ham veritabanı veya indirme işlemi gerekmez. Projeyi geliştirmek için repoyu indirip bağımlılıkları `requirements.txt` üzerinden kurabilirsin.

Tam ham indirme veritabanı, büyük raster dosyaları ve yerel DBeaver kurulumu bu repoda yoktur. Hazırlama kodunu yeniden çalıştırmak için `data/olivecast_tum_veriler.sqlite` ham veritabanı ve kodun kullandığı kaynak dosyaları bilgisayarda bulunmalıdır. Bu girdiler olmadan **Veri Paketini Yenile.cmd** çalıştırılmaz. Betik `olivecast_hazir.sqlite` ve ZIP dosyasını yerelde üretir; ikisi de `.gitignore` içindedir.

Yeni açık veri indirmeleri için `src/ek_veri_indir.py` (MODIS, CORINE, SoilGrids, yükseklik), `src/saatlik_veri_indir.py` (ERA5-Land), `src/polen_veri_indir.py` ve `src/nasa_power_indir.py` bulunur. İndirilen yerel verilerin SQL'e toplanması `src/verileri_sql_topla.py` ile yapılır. [Veri kullanım rehberi](../rehberler/Veri%20Paketini%20Kullanma.md) kapsamı ve kaynakları açıklar.

[Yol haritası](../raporlar/Veri%20Hazirlama%20ve%20Model%20Yol%20Haritasi.md), filtreleme, birleştirme, ağırlıklandırma ve daha sonraki model ayarı sırasını anlatır. Bu paylaşım model eğitimi çalıştırmaz.
