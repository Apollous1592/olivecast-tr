"""Independent invariants and raw-source spot checks for the preparation package.
No model training. Run after veri_hazirla.py finishes.
"""
import calendar
import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/hazir'
checks=[]


def check(name,passed,detail):
    checks.append(dict(kontrol=name,gecti=bool(passed),aciklama=detail))
    if not passed:
        raise AssertionError(name+': '+detail)


# Zamanla yeni gunler eklenen kaynaklar: ozet degisebilir, paketteki eski aylar degismemeli.
CANLI_KAYNAKLAR={'data/weather/nasa_power_gunluk.csv.gz'}


def nasa_paket_farki(c,path):
    """Paketteki tam kapsamali aylarin sicaklik ortalamasi ve yagis toplami guncel gunluk dosyadan yeniden hesaplanir."""
    p=pd.read_sql_query("SELECT birim_id,yil,ay,degisken,deger FROM hava_nasa_ay_kalite "
                        "WHERE degisken IN ('sicaklik_C','yagis_mm') AND gecerli_gun=beklenen_gun AND kalite='uygun'",c)
    p=p.pivot_table(index=['birim_id','yil','ay'],columns='degisken',values='deger')
    d=pd.read_csv(path,usecols=['birim_id','tarih','PRECTOTCORR','T2M'])
    t=pd.to_datetime(d.tarih)
    g=d.assign(yil=t.dt.year,ay=t.dt.month).groupby(['birim_id','yil','ay']).agg(sicaklik_C=('T2M','mean'),yagis_mm=('PRECTOTCORR','sum'))
    m=p.join(g,rsuffix='_guncel',how='inner')
    bad=~(np.isclose(m.sicaklik_C,m.sicaklik_C_guncel,atol=1e-6)&np.isclose(m.yagis_mm,m.yagis_mm_guncel,atol=1e-6))
    return len(p),int(bad.sum())+int(len(p)-len(m))


def main():
    c=sqlite3.connect((OUT/'olivecast_hazir.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    cfg=json.loads((ROOT/'config/veri_hazirlama.json').read_text(encoding='utf-8'))
    manifest=json.loads((OUT/'hazirlama_ozeti.json').read_text(encoding='utf-8'))
    t=pd.read_sql_query('SELECT * FROM hedef_panel',c)
    f=pd.read_sql_query('SELECT * FROM ozellik_panel',c)
    q=pd.read_sql_query('SELECT * FROM kalite_kontrolleri',c)
    check('SQLite bütünlüğü',c.execute('PRAGMA quick_check').fetchone()[0]=='ok','Veritabanı yapısı sağlam.')
    check('Tekil birim/yıl',len(t)==123*24 and not t.duplicated(['birim_id','yil']).any(),'123 birim × 24 yıl = 2.952 hedef/gelecek satırı.')
    check('Tekil birim/yıl/tahmin tarihi',len(f)==len(t)*3 and not f.duplicated(['birim_id','yil','senaryo']).any(),'8.856 özellik satırı; birleşmede çoğalma yok.')
    check('Gerçek hedef sayısı',int(t.hedef_var.sum())==2698,'2.698 gözlenen hedef; eksik sekiz yıl ve gelecek 246 satır ayrı.')
    check('Gelecek hedefler boş',t.loc[t.yil>2025,['uretim_ton','agac_veren','verim_kg_agac']].isna().all().all(),'Gelecek için üretim/ağaç/verim uydurulmadı.')
    old=pd.read_csv(ROOT/'data/il17/olive_birim_panel_il17.csv')
    rawtotal=old[old.tur.eq('toplam')].set_index(['birim_id','yil']).uretim_ton
    selected=t[t.hedef_var.eq(1)].set_index(['birim_id','yil']).uretim_ton
    check('Üretim kaynağıyla bire bir',np.allclose(selected.sort_index(),rawtotal.sort_index()),'Tüm mevcut hedefler kaynak toplam satırıyla aynı; türler iki kez sayılmadı.')
    exact=t.set_index(['birim_id','yil'])
    for k in [2,3,4]:
        expected=np.array([exact.uretim_ton.get((r.birim_id,r.yil-k),np.nan) for r in t.itertuples()])
        check(f'{k} yıllık gecikme',np.allclose(t[f'uretim_ton_lag{k}'],expected,equal_nan=True),'Eksik yılda sonraki/önceki mevcut satıra atlama yok.')
    forbidden={'uretim_ton','agac_veren','agac_toplam','verim_kg_agac','uretim_ton_2004_2025','il_ici_pay'}
    check('Hedef özelliğe sızmıyor',not forbidden.intersection(f.columns),'Tahmin edilen yılın hedef/ağaç/verim değeri özellik tablosunda yok.')
    check('Ana modelde karantina',not any(x.startswith(('era5__','uydu','toprak','polen','par_')) for x in [r[1] for r in c.execute('PRAGMA table_info(v_ana_ozellikler)')]),'Kapsaması/temsili doğrulanmamış kaynaklar ana özellik görünümünde yok.')
    future=c.execute("SELECT COUNT(*) FROM ozellik_kapsama WHERE durum='uygun' AND bitis>veri_son_tarih").fetchone()[0]
    check('Gelecek hava gözlemi yok',future==0,'Dolu her pencere veri kesim tarihinde veya daha önce bitiyor.')
    after=c.execute("SELECT COUNT(*) FROM ozellik_kapsama WHERE durum='tahmin_tarihinden_sonra' AND kapsama IS NOT NULL").fetchone()[0]
    check('Erken pencere boş',after==0,'Henüz başlamamış pencere sıfır kapsama gibi sunulmadı.')
    folds=pd.read_sql_query('SELECT * FROM zaman_bolmeleri',c)
    for fold,g in folds.groupby('fold'):
        train=g[g.rol.eq('egitim')].yil
        valid=g[~g.rol.eq('egitim')].yil
        check(f'Zaman sırası {fold}',train.max()<valid.min(),'Eğitim yılları değerlendirme yıllarından önce.')
    check('Son test eğitimden ayrı',not folds[folds.rol.eq('egitim')].yil.isin([2023,2024,2025]).any(),'2023–2025 hiçbir ağırlık/ayar eğitim döneminde yok.')
    w=pd.read_sql_query('SELECT * FROM cv_agirliklari',c)
    for name in ['agirlik_esit','agirlik_uretim_kok','agirlik_il_esit']:
        check('Normalleşme '+name,np.allclose(w.groupby('fold')[name].mean(),1),'Her eğitim bölümünde ortalama ağırlık 1.')
    # Independent recomputation of one fold's weight base from target rows only.
    years=folds[(folds.fold.eq('cv_2016'))&folds.rol.eq('egitim')].yil
    base=t[t.yil.isin(years)&t.hedef_kullanilabilir.eq(1)].groupby('birim_id').uretim_ton.mean()
    measured=w[w.fold.eq('cv_2016')].set_index('birim_id').egitim_uretim_ort
    check('Ağırlık geçmişi doğrulaması',np.allclose(base.sort_index(),measured.sort_index()),'2016 bölümünde yalnız 2008–2015 üretimi kullanıldı.')
    # Sum, mean and denominator independently recomputed from one raw daily month.
    d=pd.read_csv(ROOT/'data/weather/nasa_power_gunluk.csv.gz',usecols=['birim_id','tarih','PRECTOTCORR','T2M'])
    sample=d[d.birim_id.eq('K1256')&d.tarih.str.startswith('2020-02')]
    rain=c.execute("SELECT deger,gecerli_gun,beklenen_gun FROM hava_nasa_ay_kalite WHERE birim_id='K1256' AND yil=2020 AND ay=2 AND degisken='yagis_mm'").fetchone()
    temp=c.execute("SELECT deger FROM hava_nasa_ay_kalite WHERE birim_id='K1256' AND yil=2020 AND ay=2 AND degisken='sicaklik_C'").fetchone()[0]
    check('Ham yağış ve artık yıl',rain[1]==rain[2]==29 and np.isclose(rain[0],sample.PRECTOTCORR.sum()),'Şubat2020:29 gün; yağış ortalaması yerine toplam kullanıldı.')
    check('Ham sıcaklık örneği',np.isclose(temp,sample.T2M.mean()),'Çine Şubat2020 ortalaması ham günlük kaynaktan doğrulandı.')
    u=pd.read_sql_query('SELECT * FROM uydu_merkez_kalite',c)
    invalid_et=u[u.urun.eq('MOD16A2GF')&u.bant.isin(['ET_500m','PET_500m','LE_500m','PLE_500m'])&u.ham_deger.gt(32700)]
    check('ET özel dolgu kodları',invalid_et.temiz_deger.isna().all(),'32767 dışındaki >32700 özel kodlar da sayısal ölçüm olarak kullanılmıyor.')
    check('Uydu mekânsal karantina',u.ana_model.eq(0).all(),'Merkez piksel kalitesi iyi olsa da otomatik zeytinlik özelliği olmadı.')
    soil=pd.read_sql_query('SELECT * FROM toprak_kalite',c)
    check('Toprak şüpheli sıfırlar',soil.loc[soil.ham_deger.eq(0),'temiz_deger'].isna().all(),'Ham sıfır korunuyor; temiz aday değer boş.')
    pol=pd.read_sql_query('SELECT * FROM polen_fmi_123',c)
    check('FMI eşleme tekilliği',len(pol)==123*38 and not pol.duplicated(['birim_id','yil']).any(),'123 birim × 38 yıl; aynı hücreyi paylaşmak satır çarpımı yaratmadı.')
    for path,digest in manifest['input_sha256'].items():
        rel=path.replace('\\','/')
        source_path=ROOT.joinpath(*rel.split('/'))
        same=hashlib.sha256(source_path.read_bytes()).hexdigest()==digest
        if not same and rel in CANLI_KAYNAKLAR:
            n,diff=nasa_paket_farki(c,ROOT/rel)
            check('Kaynak korunması '+path+' (sonradan güncellendi)',diff==0 and n>30000,
                  f'Dosya paketten sonra GitHub Actions ile güncellendi; paketteki {n} tam ayın sıcaklık ve yağış değeri güncel dosyadan aynen üretildi ({diff} fark).')
        else:
            check('Kaynak korunması '+path,same,'Hazırlama sırasında kaynak dosyanın içeriği değişmedi.')
    check('Kod/ayar sürümü',hashlib.sha256((ROOT/'src/veri_hazirla.py').read_bytes()).hexdigest()==manifest['kod_sha256'] and hashlib.sha256((ROOT/'config/veri_hazirlama.json').read_bytes()).hexdigest()==manifest['ayar_sha256'],'Paketin kod ve ayar kontrol kodları eşleşiyor.')
    check('Eğitim yapılmadı',manifest['model_egitildi'] is False,'İşlem yalnız veri hazırlama ve kontrol içeriyor.')
    (OUT/'bagimsiz_kontrol.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    known=t[t.yil<=2025]
    download=pd.read_sql_query('SELECT kaynak,tamam,inen_dosya,beklenen_dosya FROM indirme_anlik_durum',c)
    lines=['# Veri hazırlama kontrolü','',f"Hazırlama zamanı (UTC): {manifest['hazirlandi_utc']}",'',
      '**Durum: temel veri paketi kullanılabilir; bütün kaynaklarla eğitim için henüz tamamlanmış değil.** Model eğitilmedi.','',
      f'- {len(checks)} bağımsız kontrol geçti. SQLite yapısı, tüm hedefler, gecikmeler, zaman sınırları, ağırlık geçmişi ve ham dosya korunması doğrulandı.',
      f'- 123 birim,17 il;2004–2025 için {len(known)} beklenen satır;{int(known.hedef_var.sum())} mevcut hedef;8 eksik Nilüfer yılı.',
      '- 2026/2027 için246 boş hedef satırı;3 tarih senaryosuyla8.856 özellik satırı.',
      f'- Kaynakların hazırlanma anındaki durumu aşağıda. Sonraki indirmeler bu kopyada kendiliğinden görünmez.','',
      '| Kaynak | SQL’e geçen dosya | Beklenen | İndirme tamam mı? |','|---|---:|---:|---|']
    lines.extend(f"| {r.kaynak} | {r.inen_dosya} | {r.beklenen_dosya} | {'Evet' if r.tamam else 'Hayır'} |" for r in download.itertuples())
    lines.extend(['','## Henüz çözülmeyenler','',
      '- Ağaç sıçramaları:229 kayıt inceleme bayraklı; otomatik silinmedi.',
      '- Toprak:104/123 merkez tüm katmanlarda sıfır. Dosyalarda noData etiketi yok; şüpheli sıfırlar karantinada.',
      '- Uydu/toprak/rakım:ilçe merkezleri zeytinlik ortalaması değil. CORINE223 ve harmonize sınırlarla alan ağırlığı yapılmalı.',
      '- ERA5/MODIS tarihsel indirmesi sürüyor; eksik yıllar boş. ERA5 ana özellik görünümüne henüz alınmadı.',
      '- PAR birimi doğrulanmadı; özellik olarak kullanılmıyor.',
      '- FMI123 noktaya açık grid eşlemesi hazır; sezon toplamı ve MOD16A2GF yıl sonu gap-fill erken aynı-yıl tahminine uygun değil.',
      '- TÜİK yayın tarihleri ve tarihsel hava/uydu yayın sürümleri arşivlenmemiş. Paket geriye dönük benzetimdir; operasyonel doğruluk iddiası değildir.',
      '- 17 il/123 birim seçimi tüm tarihsel üretime dayanıyor. Bu kapsamın performansı ülke geneline genellenemez.','',
      'Ağırlıklar ve tuning adayları hazır; henüz hiçbirinin daha başarılı olduğu ölçülmedi.','',
      'Yol haritası: [Veri Hazirlama ve Model Yol Haritasi.md](Veri%20Hazirlama%20ve%20Model%20Yol%20Haritasi.md).'])
    (ROOT/'docs/raporlar/Veri Hazirlama Kontrolu.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(f'{len(checks)} independent checks passed. No model training.')
    print(download.to_string(index=False))
    print('QA flags:',q[['kural','sonuc','sayi']].to_string(index=False))
    c.close()


if __name__=='__main__':main()
