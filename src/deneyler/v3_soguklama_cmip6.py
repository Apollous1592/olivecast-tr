"""
Kis soguklamasi: CMIP6 senaryolari (delta yontemi; model egitmez, maruziyet analizi).

Veri: World Bank Climate Change Knowledge Portal, CMIP6 0,25 derece (bias duzeltilmis, olceklenmis), 27 modellik
topluluk; aylik Tmin ve Tmax anomalileri, referans 1995-2014 (topluluk tarihsel iklimi bu donemdir).
  s3://wbg-cckp/data/cmip6-x0.25/<tasmin|tasmax>/ensemble-all-<ssp>/anomaly-<v>-monthly-mean_..._<p>_<donem>.nc
  Senaryo: SSP1-2.6, SSP2-4.5, SSP5-8.5; donem: 2020-2039, 2040-2059, 2080-2099; topluluk medyani, %10, %90.
Yontem: 1995-2014 kislarinin (1 Kasim Y-1 - Subat Y) gunluk NASA POWER Tmin/Tmax'ina, birimin en yakin 0,25
derece hucresindeki o ayin anomalisi eklenir (Tmin'e tasmin, Tmax'a tasmax); soguklama saati yeniden hesaplanir
(gunluk min/max sinus yaklasimi, nasa_power_indir.soguk_saat). Gozlenen 2016-2025 kislari karsilastirma icindir.
Esikler: Gundesli ve Kuden (2020) Gemlik 410, Ayvalik 509, Memecik 520, Domat 552; Aydin 818 (Colakoglu ve
Tunalioglu, 2010).
Kaynak gosterimi: World Bank Climate Change Knowledge Portal, https://climateknowledgeportal.worldbank.org;
CMIP6 verisi CC BY-SA 4.0.
  python src/deneyler/v3_soguklama_cmip6.py
Cikti: data/raw/cckp_cmip6/anomali_birim.csv (birim noktalarinda anomaliler; .nc dosyalari repoya girmez),
       data/model/v2/soguklama_cmip6.csv, soguklama_cmip6_il.csv
"""
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

from nasa_power_indir import soguk_saat  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
HAM = ROOT / "data/raw/cckp_cmip6"
URL = ("https://wbg-cckp.s3.amazonaws.com/data/cmip6-x0.25/{v}/ensemble-all-{s}/"
       "anomaly-{v}-monthly-mean_cmip6-x0.25_ensemble-all-{s}_climatology_{p}_{d}.nc")
SSP = ("ssp126", "ssp245", "ssp585")
DONEM = ("2020-2039", "2040-2059", "2080-2099")
YUZDE = ("median", "p10", "p90")
AYLAR = (11, 12, 1, 2)
REF = (1995, 2014)
ESIK = {"Gemlik": 410, "Ayvalik": 509, "Memecik": 520, "Domat": 552, "Aydin (818)": 818}


def noktalar():
    n = pd.read_csv(ROOT / "data/points/zeytin_il17_noktalar.csv")
    return n[["birim_id", "il", "lat", "lon", "uretim_ton_2004_2025"]].drop_duplicates("birim_id")


def anomaliler(N):
    """Birim noktalarinda aylik anomaliler; .nc gecici indirilir, yalniz nokta degerleri saklanir."""
    dosya = HAM / "anomali_birim.csv"
    if dosya.exists():
        return pd.read_csv(dosya)
    HAM.mkdir(parents=True, exist_ok=True)
    rows = []
    lat = xr.DataArray(N.lat.to_numpy(), dims="nokta")
    lon = xr.DataArray(N.lon.to_numpy(), dims="nokta")
    for v in ("tasmin", "tasmax"):
        for s in SSP:
            for d in DONEM:
                for p in YUZDE:
                    url = URL.format(v=v, s=s, p=p, d=d)
                    gecici = HAM / "gecici.nc"
                    urllib.request.urlretrieve(url, gecici)
                    with xr.open_dataset(gecici) as ds:
                        a = ds[f"anomaly-{v}-monthly-mean"].sel(lat=lat, lon=lon, method="nearest").load()
                    gecici.unlink()
                    if np.isnan(a.values).any():
                        raise ValueError(f"{url}: birim noktasinda eksik anomali ({int(np.isnan(a.values).sum())})")
                    for i, t in enumerate(a.time.values):
                        ay = pd.Timestamp(t).month
                        if ay in AYLAR:
                            rows.append(pd.DataFrame({"birim_id": N.birim_id.to_numpy(), "degisken": v, "ssp": s,
                                                      "donem": d, "yuzde": p, "ay": ay, "anomali": a.values[i]}))
                    print(f"{v} {s} {d} {p}", flush=True)
    A = pd.concat(rows, ignore_index=True)
    A.to_csv(dosya, index=False)
    return A


def gunluk_kis(birimler, y0, y1):
    fs = sorted((ROOT / "data/weather/nasa_power_1981/nasa_power_gunluk").glob("*.csv.gz")) + \
        sorted((ROOT / "data/weather/nasa_power_gunluk").glob("*.csv.gz"))
    fs = [f for f in fs if y0 - 1 <= int(f.name[:4]) <= y1]
    g = pd.concat([pd.read_csv(f, usecols=["birim_id", "tarih", "T2M_MAX", "T2M_MIN"]) for f in fs], ignore_index=True)
    g = g[g.birim_id.isin(birimler)].drop_duplicates(["birim_id", "tarih"]).reset_index(drop=True)
    t = pd.to_datetime(g.tarih)
    g["ay"] = t.dt.month
    g = g[g.ay.isin(AYLAR)].copy()
    g["yil"] = t[g.index].dt.year + (g.ay >= 11)
    g = g[g.yil.between(y0, y1)]
    n = g.groupby(["birim_id", "yil"]).size()
    kisa = n[n < 118]
    if len(kisa):
        print(f"UYARI {y0}-{y1}: {len(kisa)} birim-kis 118 gunden kisa, disarida")
        g = g.set_index(["birim_id", "yil"]).drop(kisa.index).reset_index()
    if g[["T2M_MAX", "T2M_MIN"]].isna().any().any():
        raise ValueError("gunluk sicaklikta eksik deger")
    return g


def ozet(k, N, ad):
    w = N.set_index("birim_id").uretim_ton_2004_2025
    bo = k.groupby("birim_id").soguk_saat.mean()
    r = dict(senaryo=ad, ort=round(float(k.soguk_saat.mean()), 0))
    for e_ad, e in ESIK.items():
        r[f"alti_{e_ad}_birim_kis_%"] = round(float((k.soguk_saat < e).mean() * 100), 1)
        r[f"alti_{e_ad}_uretim_%"] = round(float(w[bo.index][bo < e].sum() / w[bo.index].sum() * 100), 1)
    return r


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    N = noktalar()
    A = anomaliler(N)
    g = gunluk_kis(set(N.birim_id), *REF)
    print(f"referans kislar {REF[0]}-{REF[1]}: {g.birim_id.nunique()} birim, {g.groupby(['birim_id', 'yil']).ngroups} birim-kis")
    Ap = A.pivot_table(index=["birim_id", "ssp", "donem", "yuzde", "ay"], columns="degisken", values="anomali").reset_index()
    sonuc, il_tab = [], {}

    def hesapla(dmin, dmax):
        ss = soguk_saat(g.T2M_MIN + dmin, g.T2M_MAX + dmax)
        return g.assign(soguk_saat=ss).groupby(["birim_id", "yil"]).soguk_saat.sum().reset_index()

    k0 = hesapla(0.0, 0.0)
    sonuc.append(ozet(k0, N, f"gozlenen {REF[0]}-{REF[1]}"))
    il_tab[f"gozlenen {REF[0]}-{REF[1]}"] = k0.merge(N, on="birim_id").groupby("il").soguk_saat.mean()
    gs = gunluk_kis(set(N.birim_id), 2016, 2025)
    ks = gs.assign(soguk_saat=soguk_saat(gs.T2M_MIN, gs.T2M_MAX)).groupby(["birim_id", "yil"]).soguk_saat.sum().reset_index()
    sonuc.append(ozet(ks, N, "gozlenen 2016-2025"))
    il_tab["gozlenen 2016-2025"] = ks.merge(N, on="birim_id").groupby("il").soguk_saat.mean()
    for s in SSP:
        for d in DONEM:
            for p in YUZDE:
                a = Ap[(Ap.ssp == s) & (Ap.donem == d) & (Ap.yuzde == p)][["birim_id", "ay", "tasmin", "tasmax"]]
                m = g[["birim_id", "ay"]].merge(a, on=["birim_id", "ay"], how="left")
                if m[["tasmin", "tasmax"]].isna().any().any():
                    raise ValueError(f"{s} {d} {p}: eslesmeyen anomali")
                k = hesapla(m.tasmin.to_numpy(), m.tasmax.to_numpy())
                ad = f"{s} {d} {p}"
                r = ozet(k, N, ad)
                r["kis_dTmin_ort"] = round(float(m.tasmin.mean()), 2)
                r["kis_dTmax_ort"] = round(float(m.tasmax.mean()), 2)
                sonuc.append(r)
                if p == "median":
                    il_tab[ad] = k.merge(N, on="birim_id").groupby("il").soguk_saat.mean()
    R = pd.DataFrame(sonuc)
    R.to_csv(OUT / "soguklama_cmip6.csv", index=False)
    I = pd.DataFrame(il_tab).round(0)
    I.to_csv(OUT / "soguklama_cmip6_il.csv")
    kol = ["senaryo", "kis_dTmin_ort", "kis_dTmax_ort", "ort", "alti_Memecik_birim_kis_%", "alti_Domat_birim_kis_%",
           "alti_Memecik_uretim_%", "alti_Aydin (818)_uretim_%"]
    print(R[[c for c in kol if c in R]].to_string(index=False))
    print(I[[c for c in I if "p10" not in c and "p90" not in c]].sort_values(f"gozlenen {REF[0]}-{REF[1]}").to_string())


if __name__ == "__main__":
    main()
