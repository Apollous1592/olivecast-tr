"""Build a reproducible, separate analysis package. Never fit a model or write raw DB.

python src/veri_hazirla.py
Daily NASA data retain local-solar-day labels; ERA5 monthly summaries use UTC.
The package is a historical simulation, not a verified point-in-time backtest.
"""
from __future__ import annotations
import argparse
import calendar
import datetime as dt
import gzip
import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/hazir'
CONFIG = ROOT / 'config/veri_hazirlama.json'
RAW = ROOT / 'data/olivecast_tum_veriler.sqlite'
RECORDS = []
DICTIONARY = []


def log(s):
    print(s, flush=True)


def qa(kural, sonuc, sayi, aciklama):
    RECORDS.append(dict(kural=kural, sonuc=sonuc, sayi=int(sayi), aciklama=aciklama))


def save(c, name, df, keys, description):
    if keys and df.duplicated(keys).any():
        raise ValueError(f'{name}: duplicate keys {keys}')
    df.to_sql(name, c, if_exists='replace', index=False, chunksize=2000)
    if keys:
        c.execute(f'CREATE UNIQUE INDEX "pk_{name}" ON "{name}" (' + ','.join('"'+k+'"' for k in keys) + ')')
    DICTIONARY.append(dict(tablo=name, aciklama=description, anahtar=','.join(keys)))


def prepare_targets(raw, out, cfg):
    b = pd.read_sql_query('SELECT birim_id,il,ilce,lat,lon,bolge,koordinat_kaynagi,birlesik_uyeler FROM birimler', raw)
    p = pd.read_sql_query('SELECT * FROM uretim_il17', raw)
    assert len(b) == 123 and b.birim_id.is_unique
    assert not p.duplicated(['birim_id', 'yil', 'tur']).any()
    total = p[p.tur.eq('toplam')].copy()
    parts = p[~p.tur.eq('toplam')].groupby(['birim_id','yil'])[['uretim_ton','agac_veren','agac_vermeyen']].sum(min_count=1)
    delta = total.set_index(['birim_id','yil'])[parts.columns].subtract(parts)
    assert np.isclose(delta.to_numpy(), 0, equal_nan=False).all()
    qa('tur_toplam_esitligi', 'gecti', len(total), 'Toplam = yaglik + sofralik; toplam ikinci kez toplanmadi.')
    save(out, 'birimler', b, ['birim_id'], '123 birim; all-period production/share columns intentionally excluded.')
    save(out, 'uretim_turleri', p, ['birim_id','yil','tur'], 'Original type-level target panel for reference; not stacked as extra training samples.')
    spine = pd.MultiIndex.from_product([b.birim_id, range(cfg['ilk_hedef_yil'], cfg['son_tahmin_yil']+1)], names=['birim_id','yil']).to_frame(index=False)
    cols = ['birim_id','yil','uretim_ton','agac_veren','agac_vermeyen','agac_toplam','n_uye','bayrak_agac_sicrama']
    t = spine.merge(total[cols], on=['birim_id','yil'], how='left', validate='one_to_one').merge(b, on='birim_id', validate='many_to_one')
    t['hedef_var'] = t.uretim_ton.notna().astype(int)
    bad = (t[['uretim_ton','agac_veren','agac_vermeyen','agac_toplam']] < 0).any(axis=1)
    t['hedef_kullanilabilir'] = (t.hedef_var.eq(1) & ~bad).astype(int)
    t['hedef_durum'] = np.select([t.yil.gt(cfg['son_gecmis_yil']), ~t.hedef_var.astype(bool), bad], ['gelecek_hedef','kaynakta_yok','negatif_deger'], default='mevcut')
    t['verim_kg_agac'] = (t.uretim_ton*1000/t.agac_veren.where(t.agac_veren.gt(0)))
    t['agac_denklem_hatasi'] = (t.agac_toplam-(t.agac_veren+t.agac_vermeyen)).abs().gt(0.01).astype(int)
    assert t.agac_denklem_hatasi.sum() == 0
    t['tarih_bolumu'] = np.select([t.yil.isin(cfg['son_test_yillari']), t.yil.gt(cfg['son_gecmis_yil']), t.yil.lt(cfg['ilk_egitim_yil'])], ['kilitli_test','gelecek','gecmis_ozellik_icin'], default='gelistirme')
    t = t.sort_values(['birim_id','yil']).reset_index(drop=True)
    # Exact-year grid includes missing rows. No shift over available-only years.
    for k in range(cfg['tuik_gecikme_yil'], cfg['tuik_gecikme_yil']+3):
        for var in ['uretim_ton','agac_veren','verim_kg_agac']:
            t[f'{var}_lag{k}'] = t.groupby('birim_id', sort=False)[var].shift(k)
    prior = [f'uretim_ton_lag{k}' for k in range(cfg['tuik_gecikme_yil'], cfg['tuik_gecikme_yil']+3)]
    t['gecmis_uretim_3y_ort'] = t[prior].mean(axis=1).where(t[prior].notna().all(axis=1))
    t['gecmis_uretim_3y_sayi'] = t[prior].notna().sum(axis=1)
    t['son_hedef_bilgi_yili'] = t.yil-cfg['tuik_gecikme_yil']
    t['tuik_vintage_dogrulandi'] = int(cfg['tuik_yayin_tarihi_dogrulandi'])
    qa('eksik_hedef_yili', 'isaretlendi', ((t.yil<=2025)&t.hedef_var.eq(0)).sum(), 'Nilüfer 2004-2011; eksik hedef sifirla doldurulmadi.')
    qa('agac_sicrama', 'inceleme', total.bayrak_agac_sicrama.sum(), 'Onceki paketin >1.25 veya <0.8 degisim bayragi; otomatik aykiri elemesi yok.')
    save(out, 'hedef_panel', t, ['birim_id','yil'], 'One row per unit/year. Targets and current-year tree counts are labels, never features.')
    return b, t


WEATHER = {
    'T2M': ('sicaklik_C', 'mean', -90, 65),
    'T2M_MAX': ('tmax_C', 'max', -90, 65),
    'T2M_MIN': ('tmin_C', 'min', -90, 65),
    'PRECTOTCORR': ('yagis_mm', 'sum', 0, None),
    'ALLSKY_SFC_SW_DWN': ('radyasyon_MJ_m2', 'sum', 0, None),
    'CLRSKY_SFC_SW_DWN': ('acik_gok_rad_MJ_m2', 'sum', 0, None),
    'RH2M': ('bagil_nem_pct', 'mean', 0, 100),
    'WS2M': ('ruzgar_m_s', 'mean', 0, None),
    'GWETROOT': ('kok_islaklik_indeksi', 'mean', 0, 1),
    'GWETTOP': ('ust_islaklik_indeksi', 'mean', 0, 1)
}


def nasa_monthly(raw, out, cfg):
    d = pd.read_sql_query('SELECT * FROM hava_nasa_gunluk', raw)
    assert not d.duplicated(['birim_id','tarih']).any()
    d['date'] = pd.to_datetime(d.tarih, errors='raise')
    d['yil'] = d.date.dt.year; d['ay'] = d.date.dt.month
    for source, (name, agg, low, high) in WEATHER.items():
        v = pd.to_numeric(d[source], errors='coerce')
        bad = v.lt(low) | (v.gt(high) if high is not None else False)
        qa('nasa_aralik_'+source, 'isaretlendi' if bad.any() else 'gecti', bad.sum(), 'Fiziksel genis aralik; aykiri dagilim esigi ogrenilmedi.')
        d[source] = v.mask(bad)
    inconsistent = d.T2M_MIN.gt(d.T2M_MAX) | d.T2M.gt(d.T2M_MAX+0.1) | d.T2M.lt(d.T2M_MIN-0.1)
    qa('nasa_sicaklik_sirasi', 'isaretlendi' if inconsistent.any() else 'gecti', inconsistent.sum(), 'min <= ortalama <= max; bu uc degisken tutarsiz gunde bos.')
    d.loc[inconsistent, ['T2M','T2M_MAX','T2M_MIN']] = np.nan
    d['don_gunu'] = d.T2M_MIN.lt(0).astype(float).where(d.T2M_MIN.notna())
    d['sicak35_gunu'] = d.T2M_MAX.ge(35).astype(float).where(d.T2M_MAX.notna())
    d['kurak1mm_gunu'] = d.PRECTOTCORR.lt(1).astype(float).where(d.PRECTOTCORR.notna())
    variables = {k:(v[0],v[1]) for k,v in WEATHER.items()}
    variables.update({k:(k,'sum') for k in ['don_gunu','sicak35_gunu','kurak1mm_gunu']})
    rows=[]
    for (bid,y,m), g in d.groupby(['birim_id','yil','ay'], sort=False):
        expected = calendar.monthrange(int(y),int(m))[1]
        for src,(name,agg) in variables.items():
            valid=int(g[src].count()); obs=None
            if valid:
                obs=float(g[src].sum(min_count=1) if agg=='sum' else getattr(g[src],agg)())
            coverage=valid/expected
            rows.append(dict(birim_id=bid,yil=int(y),ay=int(m),degisken=name,toplama=agg,
                gozlenen_ozet=obs,deger=obs if coverage>=cfg['gunluk_min_kapsama'] else None,
                gecerli_gun=valid,beklenen_gun=expected,kapsama=coverage,
                gun_zamani='NASA_LST',kalite='uygun' if coverage>=cfg['gunluk_min_kapsama'] else 'eksik_kapsama'))
    result=pd.DataFrame(rows)
    save(out,'hava_nasa_ay_kalite',result,['birim_id','yil','ay','degisken'],'Daily-source monthly summaries with valid-day denominators. PAR excluded pending units.')
    qa('par_birim_dogrulama','bekliyor',d.ALLSKY_SFC_PAR_TOT.notna().sum(),'Legacy par_W_ort is not proof of units; no PAR feature made.')
    return result


def era5_monthly(raw, out, cfg):
    # SQL aggregation avoids reading millions of hourly rows into memory.
    names=['temperature_2m','dew_point_2m','soil_moisture_0_to_7cm','soil_moisture_7_to_28cm','soil_moisture_28_to_100cm','soil_moisture_100_to_255cm']
    expr=[]
    for col in names:
        low,high=(-90,65) if 'temperature' in col or 'dew_point' in col else (0,1)
        cond=f'"{col}" BETWEEN {low} AND {high}'
        expr.extend([f'SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS "{col}_n"',f'AVG(CASE WHEN {cond} THEN "{col}" END) AS "{col}_ort"'])
    query='SELECT birim_id,CAST(substr(zaman_utc,1,4) AS INTEGER) yil,CAST(substr(zaman_utc,6,2) AS INTEGER) ay,COUNT(*) satir,'+','.join(expr)+' FROM hava_era5_saatlik GROUP BY birim_id,yil,ay'
    m=pd.read_sql_query(query,raw)
    rows=[]
    for r in m.to_dict('records'):
        expected=24*calendar.monthrange(r['yil'],r['ay'])[1]
        assert r['satir']<=expected
        for name in names:
            n=int(r[name+'_n']);coverage=n/expected; v=r[name+'_ort']
            rows.append(dict(birim_id=r['birim_id'],yil=r['yil'],ay=r['ay'],degisken=name,
                gozlenen_ozet=v,deger=v if coverage>=cfg['saatlik_min_kapsama'] else None,
                gecerli_saat=n,beklenen_saat=expected,kapsama=coverage,gun_zamani='UTC',
                kalite='uygun' if coverage>=cfg['saatlik_min_kapsama'] else 'eksik_kapsama'))
    result=pd.DataFrame(rows)
    save(out,'hava_era5_ay_kalite',result,['birim_id','yil','ay','degisken'],'Partial download retained; missing months never zero. UTC, volumetric moisture distinct from NASA wetness.')
    return result


def windows(year):
    return {
        'onceki_takvim': (dt.date(year-1,1,1),dt.date(year-1,12,31)),
        'onceki_sonbahar': (dt.date(year-1,10,1),dt.date(year-1,12,31)),
        'kis': (dt.date(year,1,1),dt.date(year,2,calendar.monthrange(year,2)[1])),
        'ilkbahar': (dt.date(year,3,1),dt.date(year,5,31)),
        'yaz': (dt.date(year,6,1),dt.date(year,8,31))
    }


def make_features(out, b, target, nasa, era, cfg, today):
    core=[f'{v}_lag{k}' for k in range(cfg['tuik_gecikme_yil'],cfg['tuik_gecikme_yil']+3) for v in ['uretim_ton','agac_veren','verim_kg_agac']]+['gecmis_uretim_3y_ort']
    feature_rows=[];coverage_rows=[];dictionary=[]
    for col in core:
        dictionary.append(dict(ozellik=col,kaynak='TUIK',grup='gecmis_uretim',ana_model=1,aciklama='Exact-year lag; unknown publication vintage, conservative two-year gap.'))
    index={}
    for source, frame, countcol, expectedcol in [('nasa',nasa,'gecerli_gun','beklenen_gun'),('era5',era,'gecerli_saat','beklenen_saat')]:
        for key,g in frame.groupby(['birim_id','degisken']):
            index[(source,*key)]={int(r['yil'])*100+int(r['ay']):(r['deger'],int(r[countcol])) for r in g.to_dict('records')}
    variable_list=[('nasa',v[0],v[1]) for v in WEATHER.values()]+[('nasa',v,'sum') for v in ['don_gunu','sicak35_gunu','kurak1mm_gunu']]+[('era5',v,'mean') for v in era.degisken.unique()]
    for rec in target.to_dict('records'):
        bid,y=rec['birim_id'],int(rec['yil'])
        for scenario,issue in cfg['senaryolar'].items():
            issue_date=dt.date(y,issue['ay'],issue['gun'])
            cutoff=min(issue_date-dt.timedelta(days=issue['veri_gecikmesi_gun']),today)
            row=dict(birim_id=bid,yil=y,senaryo=scenario,il=rec['il'],ilce=rec['ilce'],
                tahmin_tarihi=issue_date.isoformat(),veri_son_tarih=cutoff.isoformat(),
                tahmin_tarihi_geldi=int(issue_date<=today),son_hedef_bilgi_yili=rec['son_hedef_bilgi_yili'],
                tuik_vintage_dogrulandi=rec['tuik_vintage_dogrulandi'],tarih_bolumu=rec['tarih_bolumu'],
                lat=rec['lat'],lon=rec['lon'],bolge=rec['bolge'])
            row.update({col:rec[col] for col in core})
            for win,(start,end) in windows(y).items():
                # Completed calendar months only. Early issuance shortens an active
                # window instead of either using future days or discarding March/April.
                last_complete=cutoff if cutoff.day==calendar.monthrange(cutoff.year,cutoff.month)[1] else cutoff.replace(day=1)-dt.timedelta(days=1)
                used_end=min(end,last_complete)
                known=used_end>=start
                days=(used_end-start).days+1 if known else (end-start).days+1
                months=[]
                current=start
                while known and current<=used_end:
                    months.append(current.year*100+current.month)
                    current=dt.date(current.year+int(current.month==12),1 if current.month==12 else current.month+1,1)
                for source,var,agg in variable_list:
                    col=f'{source}__{win}__{var}'
                    g=index.get((source,bid,var));n=0;value=None
                    if known and g is not None:
                        sub=[g.get(m,(None,0)) for m in months]
                        n=sum(count for _,count in sub)
                        if all(pd.notna(v) for v,_ in sub):
                            values=[v for v,_ in sub]
                            if agg=='sum':value=float(sum(values))
                            elif agg=='min':value=float(min(values))
                            elif agg=='max':value=float(max(values))
                            else:value=float(sum(v*count for v,count in sub)/n) if n else None
                    expected=days*(24 if source=='era5' else 1)
                    coverage=n/expected if known else None
                    state='tahmin_tarihinden_sonra' if not known else ('uygun' if value is not None else 'eksik_kapsama')
                    row[col]=value
                    coverage_rows.append(dict(birim_id=bid,yil=y,senaryo=scenario,kaynak=source,pencere=win,
                        degisken=var,baslangic=start.isoformat(),bitis=used_end.isoformat() if known else end.isoformat(),
                        planlanan_bitis=end.isoformat(),pencere_kisaldi=int(known and used_end<end),veri_son_tarih=cutoff.isoformat(),
                        gecerli_adet=n,beklenen_adet=expected,kapsama=coverage,durum=state))
                    if bid==b.birim_id.iloc[0] and y==cfg['ilk_hedef_yil'] and scenario==next(iter(cfg['senaryolar'])):
                        dictionary.append(dict(ozellik=col,kaynak=source,grup=win,ana_model=int(source=='nasa'),aciklama='Complete-window aggregate, coverage gated, no future observations.'))
            row['gecmis_uretim_hazir']=int(pd.notna(row[core[0]]) and pd.notna(row['gecmis_uretim_3y_ort']))
            feature_rows.append(row)
    f=pd.DataFrame(feature_rows);coverage=pd.DataFrame(coverage_rows)
    save(out,'ozellik_panel',f,['birim_id','yil','senaryo'],'Features only; labels/current-year trees excluded. ERA5 optional due partial coverage.')
    save(out,'ozellik_kapsama',coverage,['birim_id','yil','senaryo','kaynak','pencere','degisken'],'Window cutoff and observation denominator per feature; blank future windows are intentional.')
    save(out,'ozellik_sozlugu',pd.DataFrame(dictionary),['ozellik'],'Explicit feature whitelist, source grouping and main-model defaults.')
    out.executescript('''
    CREATE VIEW v_panel_okunur AS SELECT f.*,h.uretim_ton AS hedef_uretim_ton,h.hedef_durum,h.hedef_kullanilabilir
      FROM ozellik_panel f LEFT JOIN hedef_panel h USING(birim_id,yil);
    CREATE VIEW v_hedef_eksikleri AS SELECT birim_id,il,ilce,yil,hedef_durum FROM hedef_panel WHERE hedef_var=0;
    CREATE VIEW v_hava_eksikleri AS SELECT kaynak,pencere,yil,senaryo,COUNT(*) AS eksik_degisken_satiri
      FROM ozellik_kapsama WHERE durum='eksik_kapsama' GROUP BY kaynak,pencere,yil,senaryo;
    ''')
    maincols=[x['ozellik'] for x in dictionary if x['ana_model']==1]
    # User-friendly modeling view contains only approved core features and identity columns.
    out.execute('CREATE VIEW v_ana_ozellikler AS SELECT birim_id,yil,senaryo,il,ilce,tahmin_tarihi,veri_son_tarih,tahmin_tarihi_geldi,tarih_bolumu,'+','.join('"'+s+'"' for s in maincols)+' FROM ozellik_panel')
    return f,coverage


def prepare_aux(raw,out,b):
    mod=pd.read_sql_query('SELECT * FROM modis_merkez',raw)
    bands=pd.read_sql_query('SELECT * FROM modis_bantlar',raw)
    metadata={(r.urun,r.bant):json.loads(r.metadata_json) for r in bands.itertuples()}
    lookup=mod.set_index(['urun','birim_id','tarih','bant']).ham_deger.to_dict()
    clean=[]
    for r in mod.itertuples():
        m=metadata[(r.urun,r.bant)]; limits=re.fullmatch(r'\s*(-?\d+(?:\.\d+)?) to (-?\d+(?:\.\d+)?)\s*',m.get('valid_range',''))
        reasons=[];valid=pd.notna(r.ham_deger)
        if not valid:reasons.append('eksik')
        elif r.dolgu_mu:reasons.append('dolgu');valid=False
        elif limits and not float(limits[1])<=r.ham_deger<=float(limits[2]):reasons.append('gecerli_aralik_disi');valid=False
        key=(r.urun,r.birim_id,r.tarih)
        science=r.bant in ['250m_16_days_NDVI','250m_16_days_EVI','ET_500m','PET_500m','LE_500m','PLE_500m']
        if science and valid:
            if r.urun=='MOD13Q1':
                pr=lookup.get((*key,'250m_16_days_pixel_reliability'))
                detail=lookup.get((*key,'250m_16_days_VI_Quality'))
                if pr!=0:reasons.append('piksel_guvenilirligi_siki_kural');valid=False
                if detail is None or pd.isna(detail) or not 0<=detail<=65534:
                    reasons.append('qa_eksik');valid=False
                else:
                    q=int(detail)
                    if (q&3)!=0 or ((q>>2)&15) not in [0,1,2,4] or ((q>>6)&3)==3 or (q&(1<<8)) or (q&(1<<10)) or ((q>>11)&7)!=1 or (q&(1<<14)) or (q&(1<<15)):
                        reasons.append('detayli_qa_siki_kural');valid=False
            else:
                etq=lookup.get((*key,'ET_QC_500m'))
                if etq is None or pd.isna(etq) or not 0<=etq<=254:
                    reasons.append('qa_eksik');valid=False
                else:
                    q=int(etq)
                    if (q&1)!=0 or (q&4) or ((q>>3)&3)!=0 or ((q>>5)&7)>1:
                        reasons.append('et_qa_siki_kural');valid=False
        end=min(dt.date.fromisoformat(r.tarih)+dt.timedelta(days=15 if r.urun=='MOD13Q1' else 7),dt.date(int(r.tarih[:4]),12,31))
        clean.append(dict(urun=r.urun,birim_id=r.birim_id,tarih=r.tarih,bant=r.bant,ham_deger=r.ham_deger,
            deger=r.deger,temiz_deger=r.deger if valid else None,gecerli=int(valid),kalite_nedeni=';'.join(reasons) or 'sayisal_qa_uygun',
            kompozit_son_tarih=end.isoformat(),ana_model=0,konum='ilce_merkezi',
            yayin_kisit='yil_sonu_gapfill_ayni_yil_erken_tahmine_yasak' if r.urun=='MOD16A2GF' else 'surum_ve_yayin_vintage_dogrulanmadi',kaynak_dosya=r.kaynak_dosya))
    result=pd.DataFrame(clean)
    save(out,'uydu_merkez_kalite',result,['urun','birim_id','tarih','bant'],'Strict candidate QA; no rows discarded. Center pixels quarantined from olive-area model.')
    soil=pd.read_sql_query('SELECT * FROM toprak_nokta',raw)
    zero=soil.ham_deger.eq(0);negative=soil.ham_deger.lt(0)
    invalid=soil.nodata_mi.eq(1)|negative|(soil.degisken.eq('phh2o') & (~soil.deger.between(0.01,14)))
    invalid |= soil.degisken.isin(['clay','sand','silt']) & (~soil.deger.between(0,100))
    soil['kalite_nedeni']=np.select([invalid,zero & soil.nodata_mi.isna(),soil.nodata_mi.isna()],['gecersiz_veya_dolgu','sifir_maskesi_belirsiz','nodata_etiketi_yok'],default='sayisal_uygun')
    soil['temiz_deger']=soil.deger.mask(invalid|zero)
    soil['ana_model']=0;soil['konum']='ilce_merkezi'
    save(out,'toprak_kalite',soil,['birim_id','degisken','derinlik','istatistik'],'Zero values quarantined conservatively; quantiles are uncertainty, not independent samples.')
    dem=pd.read_sql_query('SELECT * FROM rakim_nokta',raw)
    dem['temiz_rakim_m']=dem.rakim_m.mask(dem.nodata_mi.eq(1));dem['ana_model']=0
    save(out,'rakim_kalite',dem,['birim_id'],'Center elevation retained; not an olive-area elevation/slope average.')
    corine=pd.read_sql_query('SELECT kod,COUNT(*) poligon_sayisi,SUM(alan_ha) tam_poligon_alan_ha FROM arazi_2018 GROUP BY kod',raw)
    corine['kesim']='genis_kutu_tam_poligon';corine['birimlere_dagitildi']=0
    save(out,'arazi_envanter',corine,['kod'],'Full polygon counts/areas, not district acreage; class223 olive mask ready for future boundary intersection.')
    qa('toprak_sifir_suphesi','karantina',zero.sum(),'104/123 merkez tum katmanlarda sifir; arazi maskesi/coğrafi temsil gerekli.')
    qa('uydu_merkez_temsili','karantina',len(result),'Strict numeric QA alone does not turn district center into olive-grove measurement.')


def pollen(raw,out,b,cfg):
    grid=pd.read_sql_query('SELECT * FROM polen_fmi_grid',raw)
    cells=grid[['lat','lon']].drop_duplicates().reset_index(drop=True)
    lat=np.radians(cells.lat.to_numpy());lon=np.radians(cells.lon.to_numpy())
    mappings=[]
    for r in b.itertuples():
        la,lo=math.radians(r.lat),math.radians(r.lon)
        hav=np.sin((lat-la)/2)**2+np.cos(la)*np.cos(lat)*np.sin((lon-lo)/2)**2
        i=int(np.argmin(hav));dist=6371*2*np.arcsin(np.sqrt(np.clip(hav[i],0,1)))
        cell=cells.iloc[i]
        mappings.append(dict(birim_id=r.birim_id,hucre_lat=cell.lat,hucre_lon=cell.lon,merkeze_mesafe_km=float(dist),yontem='en_yakin_grid_merkez_proxy',ana_model=0))
    mp=pd.DataFrame(mappings)
    pol=mp.merge(grid.rename(columns={'lat':'hucre_lat','lon':'hucre_lon'}),on=['hucre_lat','hucre_lon'],how='left',validate='many_to_many')
    assert not pol.duplicated(['birim_id','yil']).any()
    pol['temiz_spi']=pol.spi.where(pol.spi.ge(0))
    pol['yayin_vintage_dogrulandi']=0
    save(out,'polen_fmi_eslesme',mp,['birim_id'],'Deterministic nearest-grid mapping for all123; not area-weighted, not silently matched by names.')
    save(out,'polen_fmi_123',pol,['birim_id','yil'],'1985-2022 modelled annual pollen index; future/full-season information excluded from early forecast features.')
    cams=pd.read_sql_query('''SELECT il,ilce,CAST(substr(zaman,1,4) AS INTEGER) yil,COUNT(*) saat_satiri,
      COUNT(olive_pollen) gecerli_saat,MIN(zaman) baslangic,MAX(zaman) bitis,
      SUM(CASE WHEN olive_pollen>=0 THEN olive_pollen END) gozlenen_saat_toplami,
      SUM(CASE WHEN olive_pollen<0 THEN 1 ELSE 0 END) negatif_saat FROM polen_cams_saatlik GROUP BY il,ilce,yil''',raw)
    cams['beklenen_saat']=cams.yil.map(lambda y:8784 if calendar.isleap(y) else 8760)
    cams['kapsama']=cams.gecerli_saat/cams.beklenen_saat
    cams['ana_model']=0
    # Only exact names + province where unique; never fuzzy names or pooled merged centers.
    cams=cams.merge(b[['birim_id','il','ilce']],on=['il','ilce'],how='left',validate='many_to_one')
    save(out,'polen_cams_kapsama',cams,['il','ilce','yil'],'Old26-point list. Partial2023 and unavailable hours retained; yearly index not used as early feature.')
    return pol


def folds(out,target,cfg):
    rows=[];weights=[]
    for valyear in cfg['dogrulama_yillari']+ [2023]:
        fold='son_test' if valyear==2023 else 'cv_'+str(valyear)
        trainend=2022 if valyear==2023 else valyear-1
        for year in range(cfg['ilk_egitim_yil'],trainend+1):rows.append(dict(fold=fold,yil=year,rol='egitim'))
        for year in (cfg['son_test_yillari'] if valyear==2023 else [valyear]):rows.append(dict(fold=fold,yil=year,rol='test' if valyear==2023 else 'dogrulama'))
        train=target[target.yil.between(cfg['ilk_egitim_yil'],trainend)&target.hedef_kullanilabilir.eq(1)]
        base=train.groupby(['birim_id','il']).agg(egitim_uretim_ort=('uretim_ton','mean'),egitim_hedef_sayi=('uretim_ton','count')).reset_index()
        base['fold']=fold;base['hesapta_son_yil']=trainend
        # All weight transforms derive only from this fold's training targets.
        base['agirlik_esit']=1.0
        val=np.sqrt(base.egitim_uretim_ort.clip(lower=0))
        cap=float(val.quantile(.95));val=val.clip(upper=cap)
        base['agirlik_uretim_kok']=val/val.mean() if val.mean()>0 else 1.0
        num=base.groupby('il').birim_id.transform('count')
        base['agirlik_il_esit']=(1/num)/(1/num).mean()
        base['uretim_kok_tavan95']=cap
        weights.append(base)
    save(out,'zaman_bolmeleri',pd.DataFrame(rows),['fold','yil'],'All districts of a year stay in one split; final2023-25 untouched for tuning. Annual rolling forecasting only.')
    save(out,'cv_agirliklari',pd.concat(weights,ignore_index=True),['fold','birim_id'],'Candidate training weights from each fold training years only; mean normalized1. No winner selected.')


def export_pg(c,path):
    def literal(v):
        if v is None:return 'NULL'
        if isinstance(v,(float,int)):
            return str(v) if math.isfinite(v) else 'NULL'
        return "'"+str(v).replace("'","''")+"'"
    tables=c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
    with gzip.open(path,'wt',encoding='utf-8') as f:
        f.write('-- Prepared-data snapshot. Import into a SEPARATE, empty PostgreSQL database. No model fitting.\nBEGIN;\n')
        for (name,) in tables:
            info=c.execute(f'PRAGMA table_info("{name}")').fetchall()
            cols=[]
            for x in info:
                typ='DOUBLE PRECISION' if x[2].upper()=='REAL' else ('BIGINT' if x[2].upper()=='INTEGER' else 'TEXT')
                cols.append('"'+x[1]+'" '+typ)
            f.write(f'CREATE TABLE "{name}" ('+','.join(cols)+');\n')
            colnames=','.join('"'+x[1]+'"' for x in info)
            cur=c.execute(f'SELECT * FROM "{name}"')
            while batch:=cur.fetchmany(500):
                f.write(f'INSERT INTO "{name}" ({colnames}) VALUES\n'+',\n'.join('('+','.join(literal(v) for v in row)+')' for row in batch)+';\n')
        for (sql,) in c.execute("SELECT sql FROM sqlite_master WHERE type IN ('index','view') AND sql IS NOT NULL ORDER BY type,name"):
            f.write(sql+';\n')
        f.write('COMMIT;\n')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--bugun',default=dt.date.today().isoformat());a=ap.parse_args()
    today=dt.date.fromisoformat(a.bugun);cfg=json.loads(CONFIG.read_text(encoding='utf-8'))
    OUT.mkdir(parents=True,exist_ok=True)
    temp=OUT/'olivecast_hazir.yeni.sqlite'
    if temp.exists():temp.unlink()
    raw=sqlite3.connect(RAW.resolve().as_uri()+'?mode=ro',uri=True,timeout=120)
    raw.execute('PRAGMA query_only=ON');raw.execute('BEGIN')
    out=sqlite3.connect(temp)
    log('Target spine and exact-year lags')
    b,target=prepare_targets(raw,out,cfg)
    log('NASA daily quality -> monthly summaries')
    nasa=nasa_monthly(raw,out,cfg)
    log('ERA5 hourly -> monthly valid-hour summaries')
    era=era5_monthly(raw,out,cfg)
    log('Satellite/static QA, pollen grid mapping')
    prepare_aux(raw,out,b);pol=pollen(raw,out,b,cfg)
    status=pd.read_sql_query('SELECT * FROM indirme_durumu',raw)
    save(out,'indirme_anlik_durum',status,['kaynak'],'Raw DB snapshot at preparation time, not live download status.')
    source_stamp=raw.execute('SELECT COUNT(*),MAX(loaded_at) FROM aktarim_kaydi').fetchone()
    raw.rollback();raw.close()
    log('Cutoff-aware feature joining and training-weight candidates')
    f,cov=make_features(out,b,target,nasa,era,cfg,today)
    folds(out,target,cfg)
    qa('join_satir_sayisi','gecti',len(f),'123 units x24years x3scenarios; no Cartesian multiplication.')
    known=cov[cov.durum.eq('uygun')]
    assert (known.bitis<=known.veri_son_tarih).all()
    qa('gelecek_gozlem_sizmasi','gecti',len(known),'Every non-null weather window ends by allowed cutoff.')
    save(out,'kalite_kontrolleri',pd.DataFrame(RECORDS),['kural'],'Passed checks, quarantines and unresolved metadata, no model-result-based deletion.')
    save(out,'tablo_sozlugu',pd.DataFrame(DICTIONARY),['tablo'],'Human-readable table purposes and keys.')
    save(out,'hazirlama_ayarlari',pd.DataFrame([dict(anahtar=k,deger=json.dumps(v,ensure_ascii=False)) for k,v in cfg.items()]),['anahtar'],'Frozen starting rules; not tuned hyperparameters.')
    manifest=dict(hazirlandi_utc=dt.datetime.now(dt.timezone.utc).isoformat(),bugun=today.isoformat(),
        kaynak_db=str(RAW),kaynak_dosya_sayisi=source_stamp[0],son_aktarim_utc=source_stamp[1],
        ayar_sha256=hashlib.sha256(CONFIG.read_bytes()).hexdigest(),kod_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        hedef_satir=len(target),gecmis_hedef=int(target.hedef_var.sum()),eksik_gecmis_hedef=int(((target.yil<=2025)&target.hedef_var.eq(0)).sum()),
        gelecek_hedef=int(target.yil.gt(2025).sum()),ozellik_satir=len(f),polen_satir=len(pol),
        model_egitildi=False,vintage_dogrulandi=False,
        notlar=['Static and satellite center samples quarantined.','Partial sources are flagged, not zero filled.','NASA PAR unit unverified.','Historical release vintages and TUIK release dates unavailable.'],
        input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'data/points/zeytin_il17_noktalar.csv',ROOT/'data/il17/olive_birim_panel_il17.csv',ROOT/'data/weather/nasa_power_gunluk.csv.gz']})
    out.commit()
    assert out.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    save(out,'hazirlama_kaydi',pd.DataFrame([dict(anahtar=k,deger=json.dumps(v,ensure_ascii=False)) for k,v in manifest.items()]),['anahtar'],'Input hashes, code/config hashes and source snapshot stamp.')
    # Dictionary entry is updated after later summary tables were created.
    pd.DataFrame(DICTIONARY).to_sql('tablo_sozlugu',out,if_exists='replace',index=False)
    out.execute('CREATE UNIQUE INDEX pk_tablo_sozlugu ON tablo_sozlugu(tablo)')
    out.commit()
    log('Export prepared PostgreSQL SQL and easy-to-read CSVs')
    export_pg(out,ROOT/'sql/09_hazir_veri_postgresql.sql.gz')
    for name in ['hedef_panel','ozellik_panel','ozellik_kapsama','zaman_bolmeleri','cv_agirliklari','kalite_kontrolleri','ozellik_sozlugu']:
        pd.read_sql_query(f'SELECT * FROM "{name}"',out).to_csv(OUT/(name+'.csv.gz'),index=False,compression='gzip',encoding='utf-8')
    out.close();temp.replace(OUT/'olivecast_hazir.sqlite')
    (OUT/'hazirlama_ozeti.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    log(json.dumps(manifest,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
