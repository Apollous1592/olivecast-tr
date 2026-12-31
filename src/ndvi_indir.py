"""
MODIS NDVI (MOD13Q1, 250 m, 16 gunluk) - her birimin cevresindeki pencere icin.

Kaynak: ORNL DAAC MODIS Web Service (https://modis.ornl.gov/data/modis_webservice.html), anahtar gerekmez.
Atif: Didan, K. (2021). MOD13Q1 MODIS/Terra Vegetation Indices 16-Day L3 Global 250m SIN Grid V061.
      NASA EOSDIS Land Processes DAAC. doi:10.5067/MODIS/MOD13Q1.061
      ORNL DAAC (2018). MODIS and VIIRS Land Products Global Subsetting and Visualization Tool. doi:10.3334/ORNLDAAC/1379

Her nokta icin ilce merkezinin cevresinde (varsayilan 2 km x 2 km yaricap -> 17x17 piksel) tum pikseller indirilir.
Ilce merkezi kentsel oldugu icin iki ozet uretilir:
  ndvi_medyan  : penceredeki gecerli piksellerin medyani
  ndvi_zeytin  : "zeytin benzeri" pikseller - uzun donem ortalamasi 0.2-0.6 arasinda ve mevsimsel salinimi dusuk
                 (her zaman yesil, cok yillik; tek yillik tarla ve kentsel pikselleri disarida birakir)

Calistirma:  python src/ndvi_indir.py [--noktalar data/points/zeytin_il17_noktalar.csv] [--isci 8]
             python src/ndvi_indir.py --guncelle    # yalnizca son ~2 ayi indirip mevcut tabloya ekler
Ciktilar (data/ndvi/):
  modis_ndvi_16gun.csv   birim x kompozit tarihi
  modis_ndvi_aylik.csv   birim x yil x ay
  indirme_durumu.json    tamamlanan / kalan parcalar
  zeytin_piksel_maskesi.json  birim basina "zeytin benzeri" piksel indeksleri (tum seriden bir kez hesaplanir,
                              artimli guncellemede ayni maske kullanilir)
Ham yanitlar src/veri_ndvi/ham/ altinda saklanir; yeniden calistirinca yalnizca eksikler indirilir.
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
RAW = Path(__file__).resolve().parent / "veri_ndvi" / "ham"
URL = "https://modis.ornl.gov/rst/api/v1/{product}/subset"
PRODUCT = "MOD13Q1"
BAND = "250m_16_days_NDVI"
FILL = -3000
SCALE = 1e-4
CHUNK = 10  # servis istek basina en fazla 10 tarih kabul ediyor


def log(msg):
    print(msg, flush=True)


def modis_dates(start, end):
    """MOD13Q1 kompozitleri her yil 1. gunden itibaren 16 gunde bir baslar."""
    out = []
    for y in range(start.year, end.year + 1):
        for doy in range(1, 367, 16):
            d = dt.date(y, 1, 1) + dt.timedelta(days=doy - 1)
            if d.year == y and start <= d <= end:
                out.append((f"A{y}{doy:03d}", d))
    return out


def fetch(session, lat, lon, a, b, km, tries=6):
    prm = dict(latitude=lat, longitude=lon, band=BAND, startDate=a, endDate=b,
               kmAboveBelow=km, kmLeftRight=km)
    for k in range(tries):
        try:
            r = session.get(URL.format(product=PRODUCT), params=prm, timeout=120,
                            headers={"Accept": "application/json"})
            if r.status_code == 200:
                return r.json()
            if r.status_code == 400 and "No data available" in r.text:
                return {"bos": True}
            log(f"   HTTP {r.status_code} {lat},{lon} {a}: {r.text[:120]}")
        except requests.RequestException as e:
            log(f"   baglanti hatasi {e.__class__.__name__} {lat},{lon} {a}")
        time.sleep(5 * (k + 1))
    return None


def chunk_path(birim, a, b):
    return RAW / birim / f"{a}_{b}.json.gz"


def download_chunk(session, pt, c, km, final):
    """final=False olan (henuz tamamlanmamis son donem) parca her calistirmada yeniden indirilir;
    yayinlanmamis son kompozitler icin bitis tarihi geriye cekilir."""
    f = chunk_path(pt.birim_id, c[0][0], c[-1][0])
    if final and f.exists():
        return f
    for end in range(len(c) - 1, -1, -1):
        j = fetch(session, pt.lat, pt.lon, c[0][0], c[end][0], km)
        if j is None:
            return None
        if "subset" in j:
            break
        if final:
            return None
    else:
        return f  # henuz yayinlanmis kompozit yok; hata sayilmaz
    rec = {"nrows": j.get("nrows"), "ncols": j.get("ncols"), "final": final,
           "subset": [{"tarih": s["calendar_date"], "data": s["data"]} for s in j["subset"]]}
    f.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "wt", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return f


def load_pixels(birim):
    rows = {}
    for f in sorted((RAW / birim).glob("*.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for s in json.load(fh)["subset"]:
                rows[s["tarih"]] = s["data"]
    if not rows:
        return None
    n = max(len(v) for v in rows.values())
    dates = sorted(rows)
    arr = np.full((len(dates), n), np.nan)
    for i, d in enumerate(dates):
        v = np.asarray(rows[d], dtype=float)
        v[v <= FILL] = np.nan
        arr[i, :len(v)] = v * SCALE
    return pd.to_datetime(dates), arr


def olive_mask(dates, arr):
    """Uzun donem ortalamasi 0.2-0.6, mevsimsel salinimi (aylik klimatoloji araligi) dusuk yarim."""
    clim = pd.DataFrame(arr, index=dates).groupby(dates.month).mean()
    mean = np.nanmean(arr, axis=0)
    amp = (clim.max() - clim.min()).values
    cand = (mean >= 0.2) & (mean <= 0.6) & np.isfinite(amp)
    if cand.sum() < 5:
        return np.isfinite(mean)
    thr = np.nanmedian(amp[cand])
    return cand & (amp <= thr)


TAM_ESIK = "2003-03-01"  # bu tarihten once kompoziti olan birimin serisi bastan beri var sayilir
MASKE_MIN_KOMPOZIT = 450  # ~20 yil; daha kisa veriden hesaplanan maske tam veri gelince yenilenir


def summarize(P, mask_file, tam_birimler=()):
    masks = json.loads(mask_file.read_text()) if mask_file.exists() else {}
    frames = []
    for pt in P.itertuples():
        got = load_pixels(pt.birim_id)
        if got is None:
            continue
        dates, arr = got
        k = masks.get(pt.birim_id)
        # eski kayitlarda "tam" anahtari yok: yalniz serisi bastan beri olan birimlerin maskesine guvenilir
        k_tam = bool(k) and k.get("tam", pt.birim_id in tam_birimler)
        if k and k["n"] == arr.shape[1] and (k_tam or len(dates) < MASKE_MIN_KOMPOZIT):
            m = np.zeros(arr.shape[1], bool)
            m[k["idx"]] = True
        else:
            m = olive_mask(dates, arr)
            masks[pt.birim_id] = {"n": int(arr.shape[1]), "idx": np.flatnonzero(m).tolist(),
                                  "tam": bool(len(dates) >= MASKE_MIN_KOMPOZIT)}
        with np.errstate(all="ignore"):
            df = pd.DataFrame({
                "birim_id": pt.birim_id, "il": pt.il, "ilce": pt.ilce,
                "tarih": dates.date.astype(str),
                "ndvi_medyan": np.nanmedian(arr, axis=1),
                "ndvi_zeytin": np.nanmean(arr[:, m], axis=1),
                "ndvi_p75": np.nanpercentile(arr, 75, axis=1),
                "gecerli_oran": np.isfinite(arr).mean(axis=1),
                "zeytin_piksel": int(m.sum()),
            })
        frames.append(df)
    mask_file.write_text(json.dumps(masks), encoding="utf-8")
    return pd.concat(frames, ignore_index=True).round(4) if frames else None


def monthly(d):
    t = pd.to_datetime(d.tarih)
    return (d.assign(yil=t.dt.year, ay=t.dt.month)
              .groupby(["birim_id", "il", "ilce", "yil", "ay"])
              .agg(ndvi_medyan=("ndvi_medyan", "mean"), ndvi_zeytin=("ndvi_zeytin", "mean"),
                   ndvi_p75=("ndvi_p75", "mean"), kompozit=("tarih", "count"))
              .reset_index().round(4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noktalar", default=str(ROOT / "data/points/zeytin_il17_noktalar.csv"))
    ap.add_argument("--cikti", default=str(ROOT / "data/ndvi"))
    ap.add_argument("--baslangic", default="2003-01-01")
    ap.add_argument("--km", type=int, default=2, help="pencere yaricapi (km)")
    ap.add_argument("--isci", type=int, default=4, help="es zamanli istek sayisi")
    ap.add_argument("--sure-dk", type=float, default=0, help="bu kadar dakika sonra durup kismi sonucu yaz (0=sinirsiz)")
    ap.add_argument("--guncelle", action="store_true", help="mevcut tablonun son ~2 ayini yenile, eskisini koru")
    a = ap.parse_args()
    P = pd.read_csv(a.noktalar)
    out = Path(a.cikti)
    out.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    old, tam, son_yil = None, set(), None
    if a.guncelle and (out / "modis_ndvi_16gun.csv").exists():
        old = pd.read_csv(out / "modis_ndvi_16gun.csv")
        ilk = old.groupby("birim_id").tarih.min()
        tam = set(ilk[ilk <= TAM_ESIK].index)  # yalniz bunlar icin son aylar yeterli
        last = dt.date.fromisoformat(old.tarih.max())
        son_yil = dt.date(last.year, 1, 1) if last.month > 3 else dt.date(last.year - 1, 1, 1)
    dates = modis_dates(dt.date.fromisoformat(a.baslangic), today - dt.timedelta(days=8))
    chunks = [dates[i:i + CHUNK] for i in range(0, len(dates), CHUNK)]
    # MODIS kompoziti ~3 hafta sonra yayinlanir; son 45 gunu kapsayan parca kesinlesmemis sayilir
    jobs = []
    for pt in P.itertuples():
        for c in chunks:
            if pt.birim_id in tam and c[-1][1] < son_yil:
                continue  # serisi tam birimde eski parcalar tabloda zaten var
            final = c[-1][1] < today - dt.timedelta(days=45)
            if final and chunk_path(pt.birim_id, c[0][0], c[-1][0]).exists():
                continue
            jobs.append((pt, c, final))
    log(f"{len(P)} nokta, {len(chunks)} parca/nokta, indirilecek {len(jobs)} parca")
    t0 = time.time()
    done = failed = 0
    session = requests.Session()
    with ThreadPoolExecutor(max_workers=a.isci) as ex:
        futs = {ex.submit(download_chunk, session, j[0], j[1], a.km, j[2]): j for j in jobs}
        for fut in as_completed(futs):
            ok = fut.result() is not None
            done += ok
            failed += not ok
            if (done + failed) % 50 == 0:
                rate = (done + failed) / max(time.time() - t0, 1)
                log(f"   {done + failed}/{len(jobs)} parca ({failed} hata), ~{(len(jobs) - done - failed) / max(rate, 1e-6) / 60:.0f} dk kaldi")
            if a.sure_dk and time.time() - t0 > a.sure_dk * 60:
                log("sure doldu, kalan isler iptal ediliyor")
                for f in futs:
                    f.cancel()
                break
    d = summarize(P, out / "zeytin_piksel_maskesi.json", tam)
    if d is not None and old is not None:
        d = pd.concat([old, d], ignore_index=True).drop_duplicates(["birim_id", "tarih"], keep="last")
    if d is not None:
        d = d.sort_values(["birim_id", "tarih"])
    remaining = sum(1 for pt in P.itertuples() for c in chunks
                    if c[-1][1] < today - dt.timedelta(days=45) and not (pt.birim_id in tam and c[-1][1] < son_yil)
                    and not chunk_path(pt.birim_id, c[0][0], c[-1][0]).exists())
    eksik_birim = [] if d is None else sorted(set(P.birim_id) - set(d.groupby("birim_id").tarih.min().loc[lambda x: x <= TAM_ESIK].index))
    status = {"tamamlandi": remaining == 0 and not eksik_birim, "kalan_parca": remaining, "hata": failed,
              "serisi_eksik_birim": len(eksik_birim),
              "guncelleme": dt.datetime.now().isoformat(timespec="minutes"),
              "birim": 0 if d is None else int(d.birim_id.nunique()),
              "son_kompozit": None if d is None else d.tarih.max()}
    (out / "indirme_durumu.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    if d is not None:
        d.to_csv(out / "modis_ndvi_16gun.csv", index=False)
        monthly(d).to_csv(out / "modis_ndvi_aylik.csv", index=False)
    log(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
