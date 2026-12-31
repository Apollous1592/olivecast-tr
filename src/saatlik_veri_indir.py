"""ERA5-Land hourly data through the public noncommercial Open-Meteo API.
2004-2025, 123 district-center points; preserve all hours and missing values.
Quota pauses are explicit and resumable. No forecast data or model training.
"""
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import time
import pandas as pd
import requests
from ek_veri_indir import ROOT, OUT, RAW, META, atomic_json, now, log

URL='https://archive-api.open-meteo.com/v1/archive'
VARIABLES=['temperature_2m','dew_point_2m','soil_moisture_0_to_7cm','soil_moisture_7_to_28cm',
           'soil_moisture_28_to_100cm','soil_moisture_100_to_255cm']

def main():
    points=pd.read_csv(ROOT/'data/points/zeytin_il17_noktalar.csv').to_dict('records')
    jobs=[(p,year) for year in range(2004,2026) for p in points]
    done=0
    sources=json.loads((OUT/'sources.json').read_text())
    sources['sources']['era5_hourly']=dict(url='https://open-meteo.com/en/docs/historical-weather-api',
        provider='Open-Meteo, ERA5-Land model',timezone='UTC',variables=VARIABLES,
        note='Observed/reanalysed history, no forecasts; requested district-center points; API grid coordinates stored separately',
        license='Open-Meteo data attribution CC BY 4.0; public endpoint noncommercial use')
    atomic_json(OUT/'sources.json',sources)
    def progress(extra=None):
        j=dict(source='era5_hourly',completed=done,total=len(jobs),complete=done==len(jobs),updated_at=now())
        if extra:j.update(extra)
        atomic_json(OUT/'status_era5_hourly.json',j)
    progress()
    for point,year in jobs:
        rel=f'era5_hourly/{point["birim_id"]}_{year}.json.gz'
        path=RAW/rel;manifest=META/(rel.replace('/','__')+'.json')
        if path.exists() and manifest.exists():done+=1;continue
        params=dict(latitude=point['lat'],longitude=point['lon'],start_date=f'{year}-01-01',end_date=f'{year}-12-31',
                    hourly=','.join(VARIABLES),models='era5_land',timezone='UTC')
        success=False
        for attempt in range(5):
            try:
                r=requests.get(URL,params=params,timeout=(20,180))
                if r.status_code==429:
                    reason=r.json().get('reason',r.text)[:300]
                    progress(dict(paused_reason=reason))
                    log(f'ERA5 hourly quota pause: {reason}')
                    # Keep the authorized download alive; resume when the provider quota resets.
                    if 'daily' in reason.lower():
                        tomorrow=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=1)).replace(hour=0,minute=5,second=0,microsecond=0)
                        delay=max(300,(tomorrow-dt.datetime.now(dt.timezone.utc)).total_seconds())
                    elif 'hour' in reason.lower():delay=3700
                    else:delay=80
                    deadline=time.monotonic()+delay
                    while time.monotonic()<deadline:time.sleep(min(45,max(1,deadline-time.monotonic())))
                    continue
                r.raise_for_status();j=r.json()
                expected=(dt.date(year+1,1,1)-dt.date(year,1,1)).days*24
                times=j['hourly']['time']
                if len(times)!=expected or len(set(times))!=expected:
                    raise ValueError('Incomplete or duplicate hourly time axis')
                if times[0]!=f'{year}-01-01T00:00' or times[-1]!=f'{year}-12-31T23:00':
                    raise ValueError('Unexpected hourly date bounds')
                if any(len(j['hourly'][v])!=expected for v in VARIABLES):raise ValueError('Column length mismatch')
                content=gzip.compress(r.content,compresslevel=6,mtime=0)
                path.parent.mkdir(parents=True,exist_ok=True)
                temp=path.with_name(path.name+'.part');temp.write_bytes(content);temp.replace(path)
                atomic_json(manifest,dict(source='era5_hourly',file=str(path.relative_to(ROOT)).replace('\\','/'),
                    url=r.url,birim_id=point['birim_id'],year=year,point_lat=point['lat'],point_lon=point['lon'],
                    returned_lat=j['latitude'],returned_lon=j['longitude'],timezone='UTC',units=j['hourly_units'],
                    hours=expected,downloaded_at=now(),bytes=len(content),sha256=hashlib.sha256(content).hexdigest()))
                done+=1;success=True;progress();log(f'ERA5 hourly: {done}/{len(jobs)}');break
            except Exception as exc:
                log(f'ERA5 hourly retry {point["birim_id"]}/{year}: {exc}');time.sleep(15*(attempt+1))
        if not success:
            progress(dict(error=f'Could not download {point["birim_id"]}/{year}; rerun is safe'))
            return
        # Keep request volume below the provider's per-minute fair-use limit.
        time.sleep(4)
    progress();atomic_json(OUT/'hourly_finished.json',dict(at=now(),complete=True))

if __name__=='__main__':main()
