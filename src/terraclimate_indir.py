"""
TerraClimate (~4 km, aylik) + SPEI. Anahtar gerekmez.

Kaynak: Abatzoglou, J.T., Dobrowski, S.Z., Parks, S.A., Hegewisch, K.C. (2018). TerraClimate, a high-resolution
global dataset of monthly climate and climatic water balance from 1958-2015. Scientific Data 5, 170191.
doi:10.1038/sdata.2017.191  (CC0). THREDDS: https://thredds.northwestknowledge.net/thredds/catalog/TERRACLIMATE_ALL/data/
Veri yilda bir guncellenir (cari yil yok); operasyonel tahminde son yil bos kalir.

Degiskenler (aylik): ppt yagis mm, pet ve aet potansiyel/gercek ET mm, def iklimsel su acigi mm (pet-aet),
soil kok bolgesi toprak suyu mm, pdsi Palmer kuraklik indeksi, vpd buhar basinci acigi kPa, vap kPa,
srad W/m2, tmax / tmin C.

SPEI (Vicente-Serrano ve dig. 2010, J. Climate 23, 1696-1718): D = ppt - pet'in k aylik toplami, her takvim ayi
icin 1981-2010 referansinda olasilik agirlikli momentlerle log-lojistik dagilim -> standart normal, +-3 ile sinirli.
k = 1, 3, 6, 12.

Calistirma:  python src/terraclimate_indir.py [--isci 6]
Cikti:       data/terraclimate/terraclimate_aylik.csv  (birim_id, yil, ay, degiskenler, spei_1/3/6/12)
Ham kesitler src/veri_terraclimate/ altinda (gitignore) saklanir; yeniden calistirinca atlanir.
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import xarray as xr
from scipy import stats
from scipy.special import gamma

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(__file__).resolve().parent / "veri_terraclimate"
URL = "https://thredds.northwestknowledge.net/thredds/ncss/TERRACLIMATE_ALL/data/TerraClimate_{v}_{y}.nc"
VARS = ["ppt", "pet", "aet", "def", "soil", "PDSI", "vpd", "vap", "srad", "tmax", "tmin"]  # PDSI dosyada buyuk harf
SPEI_VARS = ["ppt", "pet"]  # referans donem icin 1981'den itibaren
BBOX = dict(north=42.4, south=35.6, west=25.4, east=45.0)  # Turkiye zeytin ilceleri (352 birim)
REF = (1981, 2010)


def log(m):
    print(m, flush=True)


def indir(v, y, tries=5):
    f = RAW / f"{v}_{y}.nc"
    if f.exists() and f.stat().st_size > 1000:
        return f
    f.parent.mkdir(parents=True, exist_ok=True)
    for k in range(tries):
        try:
            r = requests.get(URL.format(v=v, y=y), params=dict(var=v, temporal="all", accept="netcdf", **BBOX), timeout=180)
            if r.status_code == 200 and r.content[:3] in (b"CDF", b"\x89HD"):
                tmp = f.with_suffix(".tmp")
                tmp.write_bytes(r.content)
                tmp.replace(f)
                return f
            if r.status_code == 404:
                return None
            log(f"   {v} {y}: HTTP {r.status_code}, NetCDF degil: {r.text[:100]!r}")
        except requests.RequestException as e:
            log(f"   {v} {y}: {e.__class__.__name__}")
        time.sleep(5 * (k + 1))
    return None


def cikar(f, v, P):
    with xr.open_dataset(f) as d:
        a = d[v].sel(lat=xr.DataArray(P.lat.values, dims="b"), lon=xr.DataArray(P.lon.values, dims="b"), method="nearest")
        uzak = np.hypot(a.lat.values - P.lat.values, a.lon.values - P.lon.values).max()
        if uzak > 0.05:  # nokta kesit kutusunun disinda -> kenar hucresi sessizce secilmesin
            raise ValueError(f"{f.name}: nokta kesit disinda (en yakin hucre {uzak:.2f} derece uzakta)")
        t = pd.to_datetime(d["time"].values)
        vals = a.values  # (time, b)
    out = pd.DataFrame(vals, columns=P.birim_id.values)
    out["yil"], out["ay"] = t.year, t.month
    return out.melt(id_vars=["yil", "ay"], var_name="birim_id", value_name=v)


def loglojistik_pwm(x):
    """Vicente-Serrano ve dig. (2010) olasilik agirlikli momentlerle 3 parametreli log-lojistik (alfa, beta, gama)."""
    x = np.sort(np.asarray(x, float))
    n = len(x)
    F = (np.arange(1, n + 1) - 0.35) / n
    w0, w1, w2 = (np.mean((1 - F) ** s * x) for s in (0, 1, 2))
    beta = (2 * w1 - w0) / (6 * w1 - w0 - 6 * w2)
    g = gamma(1 + 1 / beta) * gamma(1 - 1 / beta)
    alfa = (w0 - 2 * w1) * beta / g
    return alfa, beta, w0 - alfa * g


def spei(df, k):
    """birim x ay serisi icin k aylik SPEI (takvim ayi bazinda, 1981-2010 referansi, PWM log-lojistik)."""
    df = df.sort_values(["birim_id", "yil", "ay"]).copy()
    df["D"] = df.ppt - df.pet
    df["Dk"] = df.groupby("birim_id")["D"].transform(lambda s: s.rolling(k, min_periods=k).sum())
    out = pd.Series(np.nan, index=df.index)
    for (b, m), g in df.groupby(["birim_id", "ay"]):
        ref = g[(g.yil >= REF[0]) & (g.yil <= REF[1])].Dk.dropna()
        if len(ref) < 20:
            continue
        x = g.Dk.to_numpy()
        a, bt, gm = loglojistik_pwm(ref)
        with np.errstate(all="ignore"):
            p = 1 / (1 + (a / (x - gm)) ** bt)
            p = np.where(x <= gm, 1e-6, p)  # dagilimin alt siniri altinda
        if not (np.isfinite(a) and np.isfinite(bt) and bt > 1):
            p = stats.norm.cdf((x - ref.mean()) / ref.std())
        out.loc[g.index] = stats.norm.ppf(np.clip(p, 1e-6, 1 - 1e-6))
    # kurak aylarda D dagilimi cok dar -> asiri z degerleri; yaygin uygulama +-3 ile sinirlamak
    return out.clip(-3, 3).where(df.Dk.notna())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noktalar", default=str(ROOT / "data/points/zeytin_il17_noktalar.csv"))
    ap.add_argument("--cikti", default=str(ROOT / "data/terraclimate"))
    ap.add_argument("--baslangic", type=int, default=2003)
    ap.add_argument("--bitis", type=int, default=pd.Timestamp.today().year - 1)
    ap.add_argument("--isci", type=int, default=6)
    a = ap.parse_args()
    P = pd.read_csv(a.noktalar)
    jobs = [(v, y) for v in VARS for y in range(a.baslangic, a.bitis + 1)]
    jobs += [(v, y) for v in SPEI_VARS for y in range(REF[0], a.baslangic)]
    log(f"{len(jobs)} dosya (degisken x yil)")
    with ThreadPoolExecutor(a.isci) as ex:
        files = list(ex.map(lambda j: (j, indir(*j)), jobs))
    eksik = [j for j, f in files if f is None]
    parts = {}
    for (v, y), f in files:
        if f is not None:
            parts.setdefault(v, []).append(cikar(f, v, P))
    keys = ["birim_id", "yil", "ay"]
    D = None
    for v, lst in parts.items():
        x = pd.concat(lst, ignore_index=True).rename(columns={"PDSI": "pdsi"})
        D = x if D is None else D.merge(x, on=keys, how="outer")
    for k in (1, 3, 6, 12):
        D[f"spei_{k}"] = spei(D, k)
    D = D[D.yil >= a.baslangic].sort_values(keys)
    out = Path(a.cikti)
    out.mkdir(parents=True, exist_ok=True)
    D.round(3).to_csv(out / "terraclimate_aylik.csv", index=False)
    durum = {"satir": len(D), "birim": int(D.birim_id.nunique()), "yil": [int(D.yil.min()), int(D.yil.max())],
             "eksik_dosya": eksik, "guncelleme": pd.Timestamp.now().isoformat(timespec="minutes")}
    (out / "indirme_durumu.json").write_text(json.dumps(durum, ensure_ascii=False, indent=2), encoding="utf-8")
    log(json.dumps(durum, ensure_ascii=False))


if __name__ == "__main__":
    main()
