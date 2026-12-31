"""Collect existing and newly downloaded raw data in SQLite and PostgreSQL SQL.

python src/verileri_sql_topla.py --watch
No model fitting, QA exclusion, gap filling, or district averaging is performed.
"""
from __future__ import annotations
import argparse
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import time
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

ROOT=Path(__file__).resolve().parents[1]
EXT=ROOT/'data/external'
DB=ROOT/'data/olivecast_tum_veriler.sqlite'
SQL=ROOT/'sql'
TABLES={
 'birimler':'123 seçilmiş birim; koordinatlar ilçe merkezidir.',
 'uretim_il17':'17 il üretim paneli; yağlık ve sofralık ayrı satırlardır.',
 'hava_nasa_gunluk':'NASA POWER günlük verisi. PAR sütun birimini doğrulamadan kullanmayın.',
 'hava_nasa_aylik':'Önceden hazırlanmış NASA aylık özeti; kaynak sütun adları korunur.',
 'polen_fmi_nokta':'Eski koordinat listesine ait FMI sezon polen toplamı; 123 birimin tamamı değildir.',
 'polen_fmi_grid':'FMI Türkiye kutusundaki grid hücreleri; sezon polen toplamı.',
 'polen_cams_saatlik':'Eski nokta listesinde CAMS/Open-Meteo saatlik polen; boş değerler korunur.',
 'polen_cams_yillik':'Mevcut eski polen yıllık özet dosyası.',
 'modis_merkez':'Ham uydu patchinin orta pikseli: tüm bantlar ve ham dolgu/QA değerleri. Zeytinlik ortalaması değildir.',
 'modis_bantlar':'Kaynağın bant açıklaması, ölçeği, dolgu değeri ve birimi.',
 'arazi_2018':'CORINE 2018 bütün arazi sınıfları, ham poligon geometrisi; yalnız zeytinlikler seçilmedi.',
 'toprak_nokta':'İlçe merkezi hücresindeki ham toprak değeri ve ayrı ölçekli değer; belirsizlik sınırları dahil. Kaynak TIFF nodata yazmıyorsa nodata_mi NULL; sıfırlar temizlenmedi.',
 'rakim_nokta':'Mapzen karma kaynaklı DEM nokta yüksekliği; yalnız SRTM olarak etiketlenmemelidir.',
 'hava_era5_saatlik':'UTC saatlik ERA5-Land sıcaklık, çiy noktası ve dört toprak nemi katmanı. İlçe merkezi grid değerleri; bütün saatler korunur.',
 'ham_dosyalar':'Ham dosyaların tamamı SQL içinde BLOB olarak ve diskte dosya olarak saklanır; bütün uydu patch pikselleri burada korunur.',
 'indirme_durumu':'İndirme tamamlanma bilgisi; eksik kaynak tamamlanmış sayılmaz.',
 'kaynaklar':'Kaynak erişimi, kapsam, lisans ve bilinen sınırlamalar.',
 'tablo_sozlugu':'Tabloların kısa Türkçe açıklamaları.',
 'aktarim_kaydi':'Yeniden çalıştırmada aynı dosyayı ikinci kez yüklememek için kayıt.'}
SOIL={
 'clay':(10.,'%','g/kg'),'sand':(10.,'%','g/kg'),'silt':(10.,'%','g/kg'),
 'phh2o':(10.,'pH','pH x 10'),'soc':(10.,'g/kg','dg/kg'),
 'bdod':(100.,'kg/dm3','cg/cm3'),'cec':(10.,'cmol(c)/kg','mmol(c)/kg')}

def log(s):print(f'{dt.datetime.now().isoformat(timespec="seconds")} {s}',flush=True)
def quote(s):return '"'+s.replace('"','""')+'"'
def connect():
    if not DB.exists():
        shutil.copy2(ROOT/'data/processed/olive_medas.sqlite',DB)
    c=sqlite3.connect(DB,timeout=120)
    c.execute('PRAGMA journal_mode=WAL');c.execute('PRAGMA synchronous=NORMAL')
    c.executescript('''
    CREATE TABLE IF NOT EXISTS aktarim_kaydi(path TEXT PRIMARY KEY,sha256 TEXT,rows_loaded INTEGER,loaded_at TEXT);
    CREATE TABLE IF NOT EXISTS ham_dosyalar(path TEXT PRIMARY KEY,kaynak TEXT,url TEXT,sha256 TEXT,boyut INTEGER,
      indirildi_utc TEXT,metadata_json TEXT,icerik BLOB);
    CREATE TABLE IF NOT EXISTS modis_bantlar(urun TEXT,bant TEXT,aciklama TEXT,birim TEXT,olcek REAL,dolgu REAL,metadata_json TEXT,
      PRIMARY KEY(urun,bant));
    CREATE TABLE IF NOT EXISTS modis_merkez(urun TEXT,birim_id TEXT,tarih TEXT,bant TEXT,ham_deger REAL,
      deger REAL,dolgu_mu INTEGER,olcek REAL,birim TEXT,kaynak_dosya TEXT,
      PRIMARY KEY(urun,birim_id,tarih,bant));
    CREATE TABLE IF NOT EXISTS arazi_2018(object_id INTEGER PRIMARY KEY,kod INTEGER,alan_ha REAL,ozellik_json TEXT,
      geometri_json TEXT,kaynak_dosya TEXT);
    CREATE TABLE IF NOT EXISTS toprak_nokta(birim_id TEXT,degisken TEXT,derinlik TEXT,istatistik TEXT,ham_deger REAL,
      deger REAL,birim TEXT,ham_birim TEXT,bolen REAL,nodata_mi INTEGER,kaynak_dosya TEXT,
      PRIMARY KEY(birim_id,degisken,derinlik,istatistik));
    CREATE TABLE IF NOT EXISTS rakim_nokta(birim_id TEXT PRIMARY KEY,rakim_m REAL,nodata_mi INTEGER,kaynak_dosya TEXT);
    CREATE TABLE IF NOT EXISTS hava_era5_saatlik(birim_id TEXT,zaman_utc TEXT,temperature_2m REAL,dew_point_2m REAL,
      soil_moisture_0_to_7cm REAL,soil_moisture_7_to_28cm REAL,soil_moisture_28_to_100cm REAL,
      soil_moisture_100_to_255cm REAL,kaynak_dosya TEXT,PRIMARY KEY(birim_id,zaman_utc));
    CREATE TABLE IF NOT EXISTS indirme_durumu(kaynak TEXT PRIMARY KEY,tamam INTEGER,inen_dosya INTEGER,
      beklenen_dosya INTEGER,guncellendi_utc TEXT,detay_json TEXT);
    CREATE TABLE IF NOT EXISTS kaynaklar(kaynak TEXT PRIMARY KEY,bilgi_json TEXT);
    CREATE TABLE IF NOT EXISTS tablo_sozlugu(tablo TEXT PRIMARY KEY,aciklama TEXT);
    ''')
    c.executemany('INSERT OR REPLACE INTO tablo_sozlugu VALUES (?,?)',TABLES.items())
    c.execute('''UPDATE toprak_nokta SET nodata_mi=NULL WHERE nodata_mi=0 AND kaynak_dosya IN
      (SELECT path FROM ham_dosyalar WHERE kaynak='soilgrids' AND json_extract(metadata_json,'$.nodata') IS NULL)''')
    c.commit();return c

def saved(c,path,sha):
    row=c.execute('SELECT sha256 FROM aktarim_kaydi WHERE path=?',(path,)).fetchone()
    return row and row[0]==sha

def register(c,path,source,url='',meta=None,sha=None):
    rel=str(path.relative_to(ROOT.parent)).replace('\\','/')
    content=path.read_bytes();sha=sha or hashlib.sha256(content).hexdigest()
    if saved(c,rel,sha):return None
    m=meta or {}
    c.execute('INSERT OR REPLACE INTO ham_dosyalar VALUES (?,?,?,?,?,?,?,?)',
        (rel,source,url,sha,len(content),m.get('downloaded_at'),json.dumps(m,ensure_ascii=False),content))
    return rel,sha

def mark(c,rel,sha,rows):
    c.execute('INSERT OR REPLACE INTO aktarim_kaydi VALUES (?,?,?,?)',
              (rel,sha,rows,dt.datetime.now(dt.timezone.utc).isoformat()))

def csv_file(c,path,table,source):
    if not path.exists():return
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    rel=str(path.relative_to(ROOT.parent)).replace('\\','/')
    if saved(c,rel,sha):return
    rows=0
    c.execute(f'DROP TABLE IF EXISTS {quote(table)}');c.commit()
    for frame in pd.read_csv(path,chunksize=50000):
        # A formatting conversion only: source rows and missing entries are retained.
        frame.to_sql(table,c,if_exists='append',index=False,chunksize=5000)
        rows+=len(frame)
    register(c,path,source,sha=sha)
    mark(c,rel,sha,rows);c.commit();log(f'CSV {table}: {rows} rows')

def load_base(c):
    jobs=[(ROOT/'data/points/zeytin_il17_noktalar.csv','birimler','points'),
          (ROOT/'data/il17/olive_birim_panel_il17.csv','uretim_il17','tuik'),
          (ROOT/'data/weather/nasa_power_gunluk.csv.gz','hava_nasa_gunluk','nasa_power'),
          (ROOT/'data/weather/nasa_power_aylik.csv','hava_nasa_aylik','nasa_power')]
    old=ROOT.parent/'zeytin_polen/veri'
    for name,table in [('fmi_olive_spi_ilceler','polen_fmi_nokta'),('fmi_olive_spi_turkiye_grid','polen_fmi_grid'),
                       ('openmeteo_olive_pollen_saatlik','polen_cams_saatlik'),('openmeteo_olive_pollen_yillik','polen_cams_yillik')]:
        jobs.append((old/(name+'.csv'),table,'fmi_silam' if name.startswith('fmi') else 'cams_openmeteo'))
    for path,table,source in jobs:csv_file(c,path,table,source)
    for path in (old/'fmi_spi').glob('*.nc4'):
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        rel=str(path.relative_to(ROOT.parent)).replace('\\','/')
        if saved(c,rel,sha):continue
        key=register(c,path,'fmi_silam',
            'https://european-pollen-reanalysis.lake.fmi.fi/v_1.1/SPI_maps/'+path.name,
            dict(note='Previously downloaded full pollen map; original NetCDF retained'),sha)
        if key:mark(c,*key,0);c.commit()
    weather=ROOT/'data/weather/openmeteo'
    for path in weather.glob('*csv*') if weather.exists() else []:
        # Forecasts have separate tables; never append them to observed history.
        slug=path.name.removesuffix('.gz').removesuffix('.csv')
        slug=''.join(x if x.isalnum() else '_' for x in slug)
        csv_file(c,path,'openmeteo_'+slug,'openmeteo')
    for table,cols in [('birimler',['birim_id']),('uretim_il17',['birim_id','yil']),
                       ('hava_nasa_gunluk',['birim_id','tarih']),('hava_nasa_aylik',['birim_id','yil','ay'])]:
        names={x[1] for x in c.execute(f'PRAGMA table_info({quote(table)})')}
        if all(x in names for x in cols):
            c.execute(f'CREATE INDEX IF NOT EXISTS {quote("idx_"+table)} ON {quote(table)} ({",".join(map(quote,cols))})')
    c.commit()

def band_metadata(c):
    for path in EXT.glob('*_bands.json'):
        product=path.name.removesuffix('_bands.json')
        for b in json.loads(path.read_text())['bands']:
            c.execute('INSERT OR REPLACE INTO modis_bantlar VALUES (?,?,?,?,?,?,?)',
                (product,b['band'],b.get('description'),b.get('units'),float(b.get('scale_factor',1)),
                 float(b['fill_value']) if 'fill_value' in b else None,json.dumps(b,ensure_ascii=False)))
    c.commit()

def ingest(c,meta):
    path=ROOT/meta['file'];source=meta['source']
    existing_rel=str(path.relative_to(ROOT.parent)).replace('\\','/')
    if saved(c,existing_rel,meta['sha256']):return 0
    key=register(c,path,source,meta['url'],meta,meta['sha256'])
    if key is None:return 0
    rel,sha=key;rows=0
    if source.startswith('modis_'):
        with gzip.open(path,'rt',encoding='utf8') as f:j=json.load(f)
        bands={b[0]:b[1:] for b in c.execute('SELECT bant,olcek,dolgu,birim FROM modis_bantlar WHERE urun=?',(meta['product'],))}
        mid=(int(j['nrows'])//2)*int(j['ncols'])+int(j['ncols'])//2
        values=[]
        for record in j['subset']:
            scale,fill,unit=bands.get(record['band'],(1,None,None))
            raw=record['data'][mid];isfill=int(raw==fill) if raw is not None else 1
            # Retain fill sentinel in ham_deger; separate convenience value is NULL.
            scaled=None if isfill else raw*scale
            values.append((meta['product'],meta['birim_id'],record['calendar_date'],record['band'],raw,
                           scaled,isfill,scale,unit,rel))
        c.executemany('INSERT OR REPLACE INTO modis_merkez VALUES (?,?,?,?,?,?,?,?,?,?)',values);rows=len(values)
    elif source=='corine2018':
        with gzip.open(path,'rt',encoding='utf8') as f:j=json.load(f)
        values=[]
        for record in j['features']:
            p=record['properties'];oid=int(record.get('id',p['OBJECTID']))
            values.append((oid,int(p['Code_18']),p.get('Area_Ha'),json.dumps(p,ensure_ascii=False),
                           json.dumps(record.get('geometry'),ensure_ascii=False),rel))
        c.executemany('INSERT OR REPLACE INTO arazi_2018 VALUES (?,?,?,?,?,?)',values);rows=len(values)
    elif source=='soilgrids':
        prop=meta['property'];div,unit,rawunit=SOIL[prop]
        values=[]
        with rasterio.open(path) as ds:
            # Provider writes the nonstandard EPSG:152160 identifier; GDAL may
            # expose an empty CRS. The request explicitly used native IGH.
            try:
                transformer=Transformer.from_crs('EPSG:4326',ds.crs,always_xy=True)
            except Exception:
                transformer=Transformer.from_crs('EPSG:4326','+proj=igh +datum=WGS84 +units=m +no_defs',always_xy=True)
            coords=[transformer.transform(p.lon,p.lat) for p in POINTS.itertuples()]
            for point,sample in zip(POINTS.itertuples(),ds.sample(coords,masked=False)):
                raw=float(sample[0]);missing=int(raw==ds.nodata) if ds.nodata is not None else None
                values.append((point.birim_id,prop,meta['depth'],meta['statistic'],raw,None if missing else raw/div,
                               unit,rawunit,div,missing,rel))
        c.executemany('INSERT OR REPLACE INTO toprak_nokta VALUES (?,?,?,?,?,?,?,?,?,?,?)',values);rows=len(values)
    elif source=='terrain':
        points=POINTS[(POINTS.lat>=meta['south'])&(POINTS.lat<meta['north'])&
                      (POINTS.lon>=meta['west'])&(POINTS.lon<meta['east'])]
        if len(points):
            grid=np.frombuffer(gzip.decompress(path.read_bytes()),dtype='>i2').reshape(meta['height'],meta['width'])
            values=[]
            for p in points.itertuples():
                row=round((meta['north']-p.lat)*(meta['height']-1));col=round((p.lon-meta['west'])*(meta['width']-1))
                value=int(grid[row,col]);values.append((p.birim_id,value,int(value==-32768),rel))
            c.executemany('INSERT OR REPLACE INTO rakim_nokta VALUES (?,?,?,?)',values);rows=len(values)
    elif source=='era5_hourly':
        with gzip.open(path,'rt',encoding='utf8') as f:j=json.load(f)
        h=j['hourly'];names=['temperature_2m','dew_point_2m','soil_moisture_0_to_7cm',
                            'soil_moisture_7_to_28cm','soil_moisture_28_to_100cm','soil_moisture_100_to_255cm']
        values=[(meta['birim_id'],h['time'][i],*[h[n][i] for n in names],rel) for i in range(len(h['time']))]
        c.executemany('INSERT OR REPLACE INTO hava_era5_saatlik VALUES (?,?,?,?,?,?,?,?,?)',values);rows=len(values)
    mark(c,rel,sha,rows);c.commit();return 1

POINTS=pd.read_csv(ROOT/'data/points/zeytin_il17_noktalar.csv')

def update_status(c):
    for path in EXT.glob('status_*.json'):
        j=json.loads(path.read_text())
        c.execute('INSERT OR REPLACE INTO indirme_durumu VALUES (?,?,?,?,?,?)',
            (j['source'],int(j.get('complete',False)),j.get('completed'),j.get('total'),j.get('updated_at'),
             json.dumps(j,ensure_ascii=False)))
    path=EXT/'sources.json'
    if path.exists():
        j=json.loads(path.read_text())
        for source,info in j['sources'].items():
            c.execute('INSERT OR REPLACE INTO kaynaklar VALUES (?,?)',(source,json.dumps(info,ensure_ascii=False)))
        c.execute('INSERT OR REPLACE INTO kaynaklar VALUES (?,?)',('download_scope',json.dumps(j['scope'],ensure_ascii=False)))
    c.commit()

def snapshot(c):
    tables={r[0]:c.execute(f'SELECT COUNT(*) FROM {quote(r[0])}').fetchone()[0]
            for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()}
    totals=dict(at=dt.datetime.now(dt.timezone.utc).isoformat(),tables=tables,
                downloaded_bytes=c.execute('SELECT coalesce(SUM(boyut),0) FROM ham_dosyalar').fetchone()[0],
                registered_raw_files=c.execute('SELECT COUNT(*) FROM ham_dosyalar').fetchone()[0],
                sources=[dict(zip(['source','complete','files','expected'],r)) for r in
                         c.execute('SELECT kaynak,tamam,inen_dosya,beklenen_dosya FROM indirme_durumu')])
    tmp=EXT/'sql_ozet.json.part';tmp.write_text(json.dumps(totals,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(EXT/'sql_ozet.json')
    labels={'corine2018':'Arazi haritası (CORINE 2018)','terrain':'Yükseklik haritası',
            'soilgrids':'Toprak haritaları','MOD13Q1':'NDVI/EVI uydu arşivi',
            'MOD16A2GF':'Uydu su tüketimi arşivi','era5_hourly':'Saatlik geçmiş hava'}
    lines=['# İndirme ve SQL durumu','',f'Son kontrol: {dt.datetime.now().isoformat(timespec="seconds")} (bilgisayar saati).','',
           '| Kaynak | İnen / beklenen dosya | Durum |','|---|---:|---|']
    for row in totals['sources']:
        lines.append(f'| {labels.get(row["source"],row["source"])} | {row["files"]} / {row["expected"]} | '+
                     ('İndirme tamamlandı' if row['complete'] else 'Henüz tamamlanmadı')+' |')
    lines += ['', 'SQL dosyalar geldikçe güncellenir; indirme sayısı ile SQL sayısı aynı anda değişmeyebilir.', '',
              '| Veritabanındaki tablo | Satır |','|---|---:|---|']
    for name in ['uretim_il17','hava_nasa_gunluk','hava_era5_saatlik','modis_merkez','arazi_2018','toprak_nokta','rakim_nokta']:
        lines.append(f'| {name} | {tables.get(name,0):,} |')
    lines += ['',f'Ham dosya: {totals["registered_raw_files"]:,}. SQL içinde saklanan ham içerik: '+
              f'{totals["downloaded_bytes"]/1024**3:.2f} GiB.', '',
              'Bu tablo bir anlık durumdur. Yeni dosyalar geldikçe yaklaşık 45 saniyede bir yenilenir; SQL dışa aktarımı sırasında güncelleme bekleyebilir.', '',
              'Filtreleme, ağırlıklandırma ve model eğitimi yapılmadı. Ayrıntılar: [Veri Paketini Kullanma](../rehberler/Veri%20Paketini%20Kullanma.md).']
    (ROOT/'docs/raporlar/Indirme Durumu.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    return totals

def literal(value,postgres=False):
    if value is None:return 'NULL'
    if isinstance(value,bytes):
        return "decode('"+value.hex()+"','hex')" if postgres else "X'"+value.hex()+"'"
    if isinstance(value,(int,float)):
        if isinstance(value,float) and not math.isfinite(value):return 'NULL'
        return repr(value)
    return "'"+str(value).replace("'","''")+"'"

def export_sql(c):
    """PostgreSQL data dump. BLOB is explicitly BYTEA; no SQLite-only literals/views."""
    out=SQL/'olivecast_tum_veriler_postgresql.sql.gz';tmp=out.with_name(out.name+'.part')
    tables=c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    with gzip.open(tmp,'wt',encoding='utf8',compresslevel=1,newline='\n') as f:
        f.write('-- OliveCast-TR raw-data snapshot; import into an empty PostgreSQL database.\nBEGIN;\n')
        for (table,) in tables:
            cols=c.execute(f'PRAGMA table_info({quote(table)})').fetchall()
            defs=[];pk=[]
            for _,name,dtype,notnull,default,key in cols:
                dtype=dtype.upper()
                typ='BYTEA' if 'BLOB' in dtype else ('BIGINT' if 'INT' in dtype else
                     ('DOUBLE PRECISION' if any(x in dtype for x in ['REAL','FLOA','DOUB','NUM']) else 'TEXT'))
                defs.append(quote(name)+' '+typ+(' NOT NULL' if notnull else ''))
                if key:pk.append((key,name))
            if pk:defs.append('PRIMARY KEY ('+','.join(quote(n) for _,n in sorted(pk))+')')
            f.write(f'CREATE TABLE {quote(table)} ('+','.join(defs)+');\n')
        for (table,) in tables:
            cursor=c.execute(f'SELECT * FROM {quote(table)}')
            column_names=','.join(quote(col[0]) for col in cursor.description)
            for row in cursor:
                f.write(f'INSERT INTO {quote(table)} ({column_names}) VALUES ('+
                        ','.join(literal(value,True) for value in row)+');\n')
        f.write('COMMIT;\n')
        # Only new, portable helper views; original SQLite views are not translated silently.
        f.write((SQL/'07_ek_veri_gorunumler.sql').read_text(encoding='utf8'))
    tmp.replace(out);log(f'PostgreSQL snapshot: {out.stat().st_size:,} bytes')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--watch',action='store_true')
    parser.add_argument('--export',action='store_true');args=parser.parse_args()
    EXT.mkdir(parents=True,exist_ok=True);c=connect();load_base(c);last_export=0
    while True:
        band_metadata(c);added=0
        for path in sorted((EXT/'metadata').glob('*.json')):
            try:
                meta=json.loads(path.read_text());added+=ingest(c,meta)
            except Exception as exc:
                c.rollback();log(f'IMPORT FAILED {path.name}: {exc}')
        update_status(c)
        c.executescript((SQL/'07_ek_veri_gorunumler.sql').read_text(encoding='utf8'));c.commit()
        info=snapshot(c);log(f'SQL registered {info["registered_raw_files"]} raw files; newly imported={added}')
        hourly_status=EXT/'status_era5_hourly.json'
        hourly_running=hourly_status.exists() and not json.loads(hourly_status.read_text()).get('complete',False)
        finished=(EXT/'download_finished.json').exists() and not hourly_running
        if args.export or not last_export or finished or time.time()-last_export>3600:
            export_sql(c);last_export=time.time()
        if not args.watch or finished:break
        time.sleep(45)
    c.execute('PRAGMA wal_checkpoint(TRUNCATE)');c.close()

if __name__=='__main__':main()
