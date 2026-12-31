"""Public data downloader. Keeps all requested bands, classes and QA values.

Run: python src/ek_veri_indir.py
Resume: run the same command; completed, validated files are reused.
Spatial scope is recorded explicitly; point patches are NOT olive-grove means.
"""
from __future__ import annotations
import concurrent.futures as cf
import contextlib
import datetime as dt
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time
import requests
import pandas as pd
import rasterio
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'external'
RAW = OUT / 'raw'
META = OUT / 'metadata'
POINTS = pd.read_csv(ROOT / 'data/points/zeytin_il17_noktalar.csv')
BBOX = [round(POINTS.lon.min()-.5, 3), round(POINTS.lat.min()-.5, 3),
        round(POINTS.lon.max()+.5, 3), round(POINTS.lat.max()+.5, 3)]
ORNL = 'https://modis.ornl.gov/rst/api/v1'
CLC = 'https://image.discomap.eea.europa.eu/arcgis/rest/services/Corine/CLC2018_LAEA/MapServer/0'
LOCK = threading.Lock()
ORNL_LIMIT = threading.BoundedSemaphore(4)
COUNTS = {}

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def log(message):
    with LOCK:
        print(f'{now()} {message}', flush=True)

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')
    tmp.replace(path)

def get(url, params=None, tries=4):
    error = None
    for attempt in range(tries):
        try:
            with ORNL_LIMIT if url.startswith(ORNL) else contextlib.nullcontext():
                r = requests.get(url, params=params, timeout=(20,180),
                                 headers={'Accept':'application/json', 'User-Agent':'OliveCast-TR academic data collection'})
            if r.status_code == 429:
                time.sleep(min(120, max(15, int(r.headers.get('Retry-After', '30')))))
                continue
            r.raise_for_status()
            return r
        except (requests.RequestException, ValueError) as exc:
            error = exc
            time.sleep(min(30, 3*(attempt+1)))
    raise RuntimeError(f'{url}: {error or "rate limited"}')

def download(job):
    rel, url, params, kind, extra = job
    dest = RAW / rel
    manifest = META / (rel.replace('/', '__') + '.json')
    if dest.exists() and manifest.exists():
        return 'cached'
    try:
        r = get(url, params)
        content = r.content
        if kind == 'json':
            j = r.json()
            if 'error' in j:
                raise ValueError(str(j['error']))
            if 'modis' in extra['source']:
                if not j.get('subset'):
                    raise ValueError('Empty MODIS subset')
                actual_dates = {x['modis_date'] for x in j['subset']}
                expected_dates = set(extra['expected_dates'])
                if actual_dates != expected_dates:
                    raise ValueError(f'MODIS dates: expected {len(expected_dates)}, got {len(actual_dates)}')
            if extra['source'] == 'corine2018':
                ids = [int(x.get('id',x.get('properties',{}).get('OBJECTID'))) for x in j.get('features',[])]
                if set(ids) != set(extra['expected_ids']) or len(ids) != len(set(ids)):
                    raise ValueError('CORINE missing, duplicate or truncated feature page')
            content = gzip.compress(content, compresslevel=6, mtime=0)
        elif kind == 'tif':
            if content[:2] not in (b'II', b'MM'):
                raise ValueError(content[:500].decode(errors='replace'))
            with rasterio.io.MemoryFile(content) as mem:
                with mem.open() as ds:
                    extra = dict(extra, width=ds.width,height=ds.height,crs=str(ds.crs),
                                 nodata=ds.nodata, bounds=list(ds.bounds), transform=list(ds.transform))
        elif kind == 'hgt':
            raw = gzip.decompress(content)
            n = math.isqrt(len(raw)//2)
            if n*n*2 != len(raw):
                raise ValueError('Invalid HGT byte count')
            extra = dict(extra, width=n, height=n, nodata=-32768)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name+'.part')
        tmp.write_bytes(content)
        tmp.replace(dest)
        atomic_json(manifest, dict(extra, file=str(dest.relative_to(ROOT)).replace('\\','/'),
            url=r.url, downloaded_at=now(), bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))
        return 'downloaded'
    except Exception as exc:
        log(f'FAILED {rel}: {str(exc)[:220]}')
        atomic_json(manifest.with_name(manifest.name+'.error'), dict(file=rel,error=str(exc),at=now()))
        return 'failed'

def status(source, done, total, complete=False):
    atomic_json(OUT / f'status_{source}.json', dict(source=source, completed=done,total=total,
        complete=complete, updated_at=now(), requested_bbox_wgs84=BBOX))

def execute(source, jobs, workers=2):
    done=0; failed=0
    status(source,0,len(jobs))
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(download, jobs):
            done += result != 'failed'
            failed += result == 'failed'
            if (done+failed)%10 == 0 or done+failed==len(jobs):
                status(source,done,len(jobs))
                log(f'{source}: {done}/{len(jobs)}, errors={failed}')
    status(source,done,len(jobs), complete=failed==0)
    return failed

def terrain():
    # Full degree tiles covering the whole requested regional bounding box.
    jobs=[]
    for lat in range(math.floor(BBOX[1]),math.floor(BBOX[3])+1):
        for lon in range(math.floor(BBOX[0]),math.floor(BBOX[2])+1):
            name=f'N{lat:02d}E{lon:03d}'
            jobs.append((f'terrain/{name}.hgt.gz',
                f'https://s3.amazonaws.com/elevation-tiles-prod/skadi/N{lat:02d}/{name}.hgt.gz',None,'hgt',
                dict(source='terrain',tile=name,west=lon,south=lat,east=lon+1,north=lat+1,
                     attribution='Mapzen Terrain Tiles; USGS SRTM/GMTED2010, EU-DEM and other sources; see sources.json')))
    return execute('terrain',jobs,4)

def soil():
    # Native grid, no coarsening, all six depths; mean and uncertainty bounds.
    transformer=Transformer.from_crs('EPSG:4326','+proj=igh +datum=WGS84 +units=m +no_defs',always_xy=True)
    xs=[];ys=[]
    for lat in [BBOX[1]+i*(BBOX[3]-BBOX[1])/20 for i in range(21)]:
        for lon in [BBOX[0],BBOX[2]]:
            x,y=transformer.transform(lon,lat);xs.append(x);ys.append(y)
    for lon in [BBOX[0]+i*(BBOX[2]-BBOX[0])/20 for i in range(21)]:
        for lat in [BBOX[1],BBOX[3]]:
            x,y=transformer.transform(lon,lat);xs.append(x);ys.append(y)
    box=[math.floor(min(xs)/250)*250,math.floor(min(ys)/250)*250,
         math.ceil(max(xs)/250)*250,math.ceil(max(ys)/250)*250]
    jobs=[]
    for prop in ['clay','sand','silt','phh2o','soc','bdod','cec']:
        for depth in ['0-5cm','5-15cm','15-30cm','30-60cm','60-100cm','100-200cm']:
            for statistic in ['mean','Q0.05','Q0.95']:
                coverage=f'{prop}_{depth}_{statistic}'
                params=[('map',f'/map/{prop}.map'),('SERVICE','WCS'),('VERSION','2.0.1'),
                    ('REQUEST','GetCoverage'),('COVERAGEID',coverage),('FORMAT','GEOTIFF_INT16'),
                    ('SUBSET',f'X({box[0]},{box[2]})'),('SUBSET',f'Y({box[1]},{box[3]})'),
                    ('SUBSETTINGCRS','http://www.opengis.net/def/crs/EPSG/0/152160'),
                    ('OUTPUTCRS','http://www.opengis.net/def/crs/EPSG/0/152160')]
                jobs.append((f'soilgrids/{coverage}.tif','https://maps.isric.org/mapserv',params,'tif',
                    dict(source='soilgrids',property=prop,depth=depth,statistic=statistic,
                         requested_bbox_wgs84=BBOX, native_bbox=box,
                         license='CC BY 4.0', resolution_m=250)))
    return execute('soilgrids',jobs,2)

def corine():
    params=dict(where='1=1',geometry=','.join(map(str,BBOX)),geometryType='esriGeometryEnvelope',
                inSR=4326,spatialRel='esriSpatialRelIntersects',returnIdsOnly='true',f='json')
    idsfile=OUT/'corine2018_ids.json'
    if idsfile.exists():
        ids=json.loads(idsfile.read_text())['objectIds']
    else:
        j=get(CLC+'/query',params).json()
        if 'error' in j or not j.get('objectIds'):raise ValueError(j)
        atomic_json(idsfile,j);ids=j['objectIds']
    ids=sorted(set(ids));jobs=[]
    # All land-cover classes; polygons intersecting box are returned whole.
    for i in range(0,len(ids),500):
        batch=ids[i:i+500]
        jobs.append((f'corine2018/page_{i//500:05d}.geojson.gz',CLC+'/query',
            dict(objectIds=','.join(map(str,batch)),outFields='*',returnGeometry='true',outSR=4326,f='geojson'),
            'json',dict(source='corine2018',year=2018,expected_ids=batch,
                        requested_bbox_wgs84=BBOX,license='Copernicus full/open/free data policy')))
    return execute('corine2018',jobs,3)

def modis(product):
    meta=OUT/f'{product}_bands.json'
    if not meta.exists():atomic_json(meta,get(f'{ORNL}/{product}/bands').json())
    jobs=[]
    point_batches=[]
    for point in POINTS.to_dict('records'):
        datesfile=OUT/f'{product}_dates_{point["birim_id"]}.json'
        if not datesfile.exists():
            atomic_json(datesfile,get(f'{ORNL}/{product}/dates',dict(latitude=point['lat'],longitude=point['lon'])).json())
        dates=json.loads(datesfile.read_text())['dates']
        dates=[d['modis_date'] for d in dates if '2004-01-01'<=d['calendar_date']<='2025-12-31']
        batches=[dates[i:i+10] for i in range(0,len(dates),10)]
        point_batches.append((point,batches))
    # Rotate across all 123 units so an interrupted download is explicit, not hidden.
    for batch_index in range(max(len(b) for _,b in point_batches)):
        for point,batches in point_batches:
            if batch_index >= len(batches):continue
            batch=batches[batch_index]
            params=dict(latitude=point['lat'],longitude=point['lon'],startDate=batch[0],endDate=batch[-1],
                        kmAboveBelow=1,kmLeftRight=1)
            rel=f'modis/{product}/{point["birim_id"]}_{batch[0]}_{batch[-1]}.json.gz'
            jobs.append((rel,f'{ORNL}/{product}/subset',params,'json',
                dict(source='modis_'+product, product=product,birim_id=point['birim_id'],
                     point_lat=point['lat'],point_lon=point['lon'],expected_dates=batch,
                     patch_km_above_below=1,patch_km_left_right=1,
                     spatial_meaning='District-center patch, not olive-grove average',
                     collection='Not explicitly identified in REST response; preserve provider metadata',
                     license='NASA/ORNL publicly accessible; cite product and ORNL TESViS')))
    return execute(product,jobs,4)

def main():
    OUT.mkdir(parents=True,exist_ok=True);META.mkdir(parents=True,exist_ok=True)
    (OUT/'download_finished.json').unlink(missing_ok=True)
    atomic_json(OUT/'sources.json',dict(created_at=now(),scope=dict(bbox_wgs84=BBOX,point_count=len(POINTS),
        period='2004-2025 for MODIS; static soil/terrain and 2018 land cover',
        note='Geographic download extent only; no land-class or quality filtering or spatial aggregation'),sources={
        'corine2018':dict(url='https://land.copernicus.eu/en/products/corine-land-cover/clc2018',service=CLC,
            note='All classes, whole polygons intersecting requested box, not province or district boundaries'),
        'soilgrids':dict(url='https://docs.isric.org/globaldata/soilgrids/',license='CC BY 4.0'),
        'terrain':dict(url='https://registry.opendata.aws/terrain-tiles/',
            attribution='https://github.com/tilezen/joerd/blob/master/docs/attribution.md',
            note='Mapzen mixed-source terrain DEM, do not label exclusively NASA SRTM'),
        'modis':dict(url='https://modis.ornl.gov/data/modis_webservice.html',doi='10.3334/ORNLDAAC/1600',
            note='All bands and original QA/fill values; 1 km in each direction around district center'),
        'era5_hourly':dict(status='not_downloaded',reason='CDS account/license acceptance required; existing daily Open-Meteo remains separate'),
        'sentinel2':dict(status='not_downloaded',reason='Earth Engine/CDSE authenticated bulk access not configured')}))
    funcs={'terrain':terrain,'soilgrids':soil,'corine2018':corine,
           'MOD13Q1':lambda:modis('MOD13Q1'),'MOD16A2GF':lambda:modis('MOD16A2GF')}
    with cf.ThreadPoolExecutor(max_workers=len(funcs)) as pool:
        futures={pool.submit(fn):name for name,fn in funcs.items()}
        for future in cf.as_completed(futures):
            name=futures[future]
            try:log(f'{name} finished; failed files={future.result()}')
            except Exception as exc:
                log(f'{name} stopped: {exc}')
                atomic_json(OUT/f'status_{name}.json',dict(source=name,complete=False,error=str(exc),updated_at=now()))
    atomic_json(OUT/'download_finished.json',dict(at=now(),status='inspect individual status files; failures remain resumable'))

if __name__=='__main__':main()
