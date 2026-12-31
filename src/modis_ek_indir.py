"""
Ek MODIS urunleri (ORNL DAAC MODIS Web Service, anahtarsiz) - ilce merkezi +-2 km pencere.

  lst   MOD11A2 v061, 1 km, 8 gunluk: LST_Day_1km, LST_Night_1km (K*0.02 -> C)
        Wan, Hook, Hulley (2021) doi:10.5067/MODIS/MOD11A2.061
  nem   MOD13Q1 v061, 250 m, 16 gunluk: NIR (b2) ve MIR (b7, 2.1 um) yansima ->
        nem indeksi (NIR - SWIR2)/(NIR + SWIR2). NDMI'nin SWIR2 surumu (NDII7/NBR ile ayni formul);
        NDVI ile ayni zeytin piksel maskesi (data/ndvi/zeytin_piksel_maskesi.json) uygulanir.
        Didan (2021) doi:10.5067/MODIS/MOD13Q1.061
  npp   MOD17A3HGF v061, 500 m, yillik: Npp_500m (kgC/m2/yil)
        Running, Zhao (2021) doi:10.5067/MODIS/MOD17A3HGF.061

Literatur: Jaen (Ispanya) zeytin verim calismalarinda kis LST (gunduz maks, gece min) ve NDMI, NDVI ile birlikte en
guclu uydu gostergeleri arasinda (Ramos ve dig. 2025, PMC11734994; Lund MSc 2024).

Calistirma:  python src/modis_ek_indir.py [--urun npp,nem,lst] [--isci 12] [--sure-dk 0]
             python src/modis_ek_indir.py --guncelle   # yalniz son ~4 ayi indirip mevcut aylik tabloya yazar
Ciktilar (data/modis/): modis_ek_aylik.csv (birim x yil x ay), modis_npp_yillik.csv, indirme_durumu.json
Ham yanitlar src/veri_ndvi/ham_ek/<urun>_<bant>/<birim>/ altinda; yeniden calistirinca atlanir.
QA bitleri uygulanmadi; yalnizca dolgu ve gecerli aralik disi degerler atilir.
"""
import argparse
import datetime as dt
import gzip
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(__file__).resolve().parent / "veri_ndvi" / "ham_ek"
URL = "https://modis.ornl.gov/rst/api/v1/{product}/subset"
CHUNK = 10
# urun -> [(product, band, adim_gun, olcek, gecerli_min, gecerli_max, ofset)]
URUN = {
    "npp": [("MOD17A3HGF", "Npp_500m", 366, 1e-4, -30000, 32700, 0.0)],
    "nem": [("MOD13Q1", "250m_16_days_NIR_reflectance", 16, 1e-4, 0, 10000, 0.0),
            ("MOD13Q1", "250m_16_days_MIR_reflectance", 16, 1e-4, 0, 10000, 0.0)],
    "lst": [("MOD11A2", "LST_Day_1km", 8, 0.02, 7500, 65535, -273.15),
            ("MOD11A2", "LST_Night_1km", 8, 0.02, 7500, 65535, -273.15)],
}


def log(m):
    print(m, flush=True)


def tarihler(adim, bas, bit):
    out = []
    for y in range(bas.year, bit.year + 1):
        doys = [1] if adim > 365 else range(1, 367, adim)
        for doy in doys:
            d = dt.date(y, 1, 1) + dt.timedelta(days=doy - 1)
            if d.year == y and bas <= d <= bit:
                out.append((f"A{y}{doy:03d}", d))
    return out


def fetch(session, product, band, lat, lon, a, b, km, tries=6):
    prm = dict(latitude=lat, longitude=lon, band=band, startDate=a, endDate=b, kmAboveBelow=km, kmLeftRight=km)
    for k in range(tries):
        try:
            r = session.get(URL.format(product=product), params=prm, timeout=120, headers={"Accept": "application/json"})
            if r.status_code == 200:
                return r.json()
            if r.status_code == 400 and "No data available" in r.text:
                return {"bos": True}
            log(f"   HTTP {r.status_code} {product} {band} {lat},{lon} {a}: {r.text[:100]}")
        except (requests.RequestException, ValueError) as e:
            log(f"   hata {e.__class__.__name__} {product} {band} {a}")
        time.sleep(5 * (k + 1))
    return None


def yol(product, band, birim, a, b):
    return RAW / f"{product}_{band}" / birim / f"{a}_{b}.json.gz"


def indir_parca(session, product, band, pt, c, km, final):
    f = yol(product, band, pt.birim_id, c[0][0], c[-1][0])
    if final and f.exists():
        return True
    for end in range(len(c) - 1, -1, -1):
        j = fetch(session, product, band, pt.lat, pt.lon, c[0][0], c[end][0], km)
        if j is None:
            return False
        if "subset" in j:
            break
        if final:
            return False
    else:
        return True
    f.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "wt", encoding="utf-8") as fh:
        json.dump({"nrows": j.get("nrows"), "ncols": j.get("ncols"),
                   "subset": [{"tarih": s["calendar_date"], "data": s["data"]} for s in j["subset"]]}, fh)
    return True


def pikseller(product, band, birim, olcek, vmin, vmax, ofset):
    rows = {}
    for f in sorted((RAW / f"{product}_{band}" / birim).glob("*.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for s in json.load(fh)["subset"]:
                rows[s["tarih"]] = s["data"]
    if not rows:
        return None
    d = sorted(rows)
    n = max(len(v) for v in rows.values())
    arr = np.full((len(d), n), np.nan)
    for i, t in enumerate(d):
        v = np.asarray(rows[t], dtype=float)
        v[(v < vmin) | (v > vmax)] = np.nan
        arr[i, :len(v)] = v * olcek + ofset
    return pd.to_datetime(d), arr


def ozetle(P, urunler):
    aylik, npp = [], []
    maske = json.loads((ROOT / "data/ndvi/zeytin_piksel_maskesi.json").read_text()) \
        if (ROOT / "data/ndvi/zeytin_piksel_maskesi.json").exists() else {}
    for pt in P.itertuples():
        frames = []
        if "lst" in urunler:
            for prod, band, _, s, lo, hi, of in URUN["lst"]:
                g = pikseller(prod, band, pt.birim_id, s, lo, hi, of)
                if g is not None:
                    with np.errstate(all="ignore"):
                        frames.append(pd.DataFrame({"tarih": g[0], ("lst_gunduz_C" if "Day" in band else "lst_gece_C"):
                                                    np.nanmean(g[1], axis=1)}))
        if "nem" in urunler:
            (p1, b1, _, s1, lo1, hi1, _), (p2, b2, _, s2, lo2, hi2, _) = URUN["nem"]
            nir, mir = pikseller(p1, b1, pt.birim_id, s1, lo1, hi1, 0), pikseller(p2, b2, pt.birim_id, s2, lo2, hi2, 0)
            if nir is not None and mir is not None:
                ortak = nir[0].intersection(mir[0])
                N = nir[1][nir[0].isin(ortak)]
                M = mir[1][mir[0].isin(ortak)]
                with np.errstate(all="ignore"):
                    ndmi = (N - M) / (N + M)
                    m = np.zeros(ndmi.shape[1], bool)
                    if pt.birim_id in maske and maske[pt.birim_id]["n"] == ndmi.shape[1]:
                        m[maske[pt.birim_id]["idx"]] = True
                    else:
                        m[:] = True
                    frames.append(pd.DataFrame({"tarih": ortak, "nem_indeksi_zeytin": np.nanmean(ndmi[:, m], axis=1),
                                                "nem_indeksi_medyan": np.nanmedian(ndmi, axis=1)}))
        if "npp" in urunler:
            prod, band, _, s, lo, hi, of = URUN["npp"][0]
            g = pikseller(prod, band, pt.birim_id, s, lo, hi, of)
            if g is not None:
                with np.errstate(all="ignore"):
                    npp.append(pd.DataFrame({"birim_id": pt.birim_id, "yil": g[0].year,
                                             "npp_kgC_m2": np.nanmean(g[1], axis=1),
                                             "gecerli_oran": np.isfinite(g[1]).mean(axis=1)}))
        for f in frames:
            t = pd.to_datetime(f.tarih)
            cols = [c for c in f if c != "tarih"]
            aylik.append(f.assign(birim_id=pt.birim_id, yil=t.dt.year, ay=t.dt.month)
                          .groupby(["birim_id", "yil", "ay"])[cols].mean().reset_index())
    A = None
    if aylik:
        A = pd.concat(aylik, ignore_index=True).groupby(["birim_id", "yil", "ay"]).first().reset_index()
    N = pd.concat(npp, ignore_index=True) if npp else None
    return A, N


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noktalar", default=str(ROOT / "data/points/zeytin_il17_noktalar.csv"))
    ap.add_argument("--cikti", default=str(ROOT / "data/modis"))
    ap.add_argument("--urun", default="npp,nem,lst")
    ap.add_argument("--baslangic", default="2003-01-01")
    ap.add_argument("--km", type=int, default=2)
    ap.add_argument("--isci", type=int, default=12)
    ap.add_argument("--sure-dk", type=float, default=0)
    ap.add_argument("--sadece-ozet", action="store_true")
    ap.add_argument("--guncelle", action="store_true")
    a = ap.parse_args()
    out = Path(a.cikti)
    if a.guncelle and (out / "modis_ek_aylik.csv").exists():
        o = pd.read_csv(out / "modis_ek_aylik.csv")
        son = pd.Timestamp(year=int(o.yil.max()), month=int(o[o.yil == o.yil.max()].ay.max()), day=1)
        a.baslangic = (son - pd.DateOffset(months=4)).date().isoformat()
    urunler = [u.strip() for u in a.urun.split(",")]
    P = pd.read_csv(a.noktalar)
    today = dt.date.today()
    jobs = []
    for u in urunler:
        for prod, band, adim, *_ in URUN[u]:
            ds = tarihler(adim, dt.date.fromisoformat(a.baslangic), today - dt.timedelta(days=8))
            for i in range(0, len(ds), CHUNK):
                c = ds[i:i + CHUNK]
                final = c[-1][1] < today - dt.timedelta(days=45 if adim < 365 else 400)
                for pt in P.itertuples():
                    if final and yol(prod, band, pt.birim_id, c[0][0], c[-1][0]).exists():
                        continue
                    jobs.append((prod, band, pt, c, final))
    log(f"{len(jobs)} parca indirilecek ({', '.join(urunler)})")
    t0, done, fail = time.time(), 0, 0
    if not a.sadece_ozet and jobs:
        s = requests.Session()
        with ThreadPoolExecutor(a.isci) as ex:
            futs = [ex.submit(indir_parca, s, j[0], j[1], j[2], j[3], a.km, j[4]) for j in jobs]
            for f in as_completed(futs):
                ok = f.result()
                done += ok
                fail += not ok
                if (done + fail) % 200 == 0:
                    hiz = (done + fail) / max(time.time() - t0, 1)
                    log(f"   {done + fail}/{len(jobs)} ({fail} hata), {hiz:.1f}/sn, ~{(len(jobs) - done - fail) / hiz / 60:.0f} dk")
                if a.sure_dk and time.time() - t0 > a.sure_dk * 60:
                    log("sure doldu")
                    for x in futs:
                        x.cancel()
                    break
    out.mkdir(parents=True, exist_ok=True)
    A, N = ozetle(P, urunler)
    keys = ["birim_id", "yil", "ay"]
    if A is not None:
        old = out / "modis_ek_aylik.csv"
        if old.exists():  # mevcut tabloyu koru; yeni hesaplanan hucreler ustune yazilir
            o = pd.read_csv(old).set_index(keys)
            A = A.set_index(keys)
            A = A.combine_first(o)  # yeni degerler oncelikli, eksikler eskiden
            A = A.reset_index()
        A.round(4).sort_values(keys).to_csv(old, index=False)
    if N is not None:
        f = out / "modis_npp_yillik.csv"
        if f.exists():
            N = N.set_index(["birim_id", "yil"]).combine_first(pd.read_csv(f).set_index(["birim_id", "yil"])).reset_index()
        N.round(4).sort_values(["birim_id", "yil"]).to_csv(f, index=False)
    durum = {"urunler": urunler, "hata": fail, "indirilen": done, "guncelleme": dt.datetime.now().isoformat(timespec="minutes"),
             "aylik_satir": 0 if A is None else len(A), "sutunlar": [] if A is None else list(A.columns)}
    (out / "indirme_durumu.json").write_text(json.dumps(durum, ensure_ascii=False, indent=2), encoding="utf-8")
    log(json.dumps(durum, ensure_ascii=False))


if __name__ == "__main__":
    main()
