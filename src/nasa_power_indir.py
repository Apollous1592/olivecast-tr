"""
NASA POWER (https://power.larc.nasa.gov) gunluk nokta verisini indirir.
Anahtar gerekmez. Cozunurluk ~0.5 derece (MERRA-2 / CERES). Radyasyon, PAR ve toprak nemi icin kullanilir.

Degiskenler:
  ALLSKY_SFC_SW_DWN   yuzeye gelen kisa dalga radyasyon   MJ/m2/gun
  ALLSKY_SFC_PAR_TOT  fotosentetik aktif radyasyon (PAR)  W/m2
  CLRSKY_SFC_SW_DWN   acik gok radyasyonu                 MJ/m2/gun
  T2M, T2M_MAX, T2M_MIN  2 m sicaklik                     C
  PRECTOTCORR         yagis                              mm/gun
  RH2M                bagil nem                          %
  WS2M                2 m ruzgar                         m/s
  GWETROOT, GWETTOP   kok bolgesi / ust toprak nemliligi  0-1

Calistirma:  python src/nasa_power_indir.py [--noktalar data/points/zeytin_il17_noktalar.csv] [--cikti data/weather]
             python src/nasa_power_indir.py --guncelle   # mevcut dosyaya yalnizca son ~45 gunu ekler/yeniler
Ciktilar:    nasa_power_gunluk/<yil>.csv.gz (canli, yil bazinda; haftalik guncellemede yalniz cari yil degisir),
             nasa_power_aylik.csv
             nasa_power_gunluk.csv.gz: 12 Ekim 2026 anlik kopyasi (123 birim) - data/hazir paketinin girdisi, guncellenmez

Aylik tabloda gunluk veriden turetilen zeytin icin anlamli ozetler de vardir:
  et0_hs_mm        Hargreaves-Samani referans evapotranspirasyonu (FAO-56 Ra ile), aylik toplam
  su_acigi_mm      yagis - et0_hs (negatif = su acigi)
  gdd10            10 C uzeri buyume derece-gunu toplami
  gun_t_alti_7 / gun_t_alti_12   gunluk ortalamasi 7.2 / 12.5 C altinda kalan gun (kis soguklamasi)
  sicak_gun_30 / sicak_gun_35    Tmax >= 30 / 35 C gun sayisi
  soguk_saat_7     7.2 C altinda gecen saat (gunluk min/max sinus yaklasimi; Aydin icin ~818 saat ihtiyac bildirilmis)
Atif: NASA Langley Research Center POWER Project, https://power.larc.nasa.gov
"""
import argparse
import datetime as dt
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMS = ["ALLSKY_SFC_SW_DWN", "ALLSKY_SFC_PAR_TOT", "CLRSKY_SFC_SW_DWN", "T2M", "T2M_MAX", "T2M_MIN",
          "PRECTOTCORR", "RH2M", "WS2M", "GWETROOT", "GWETTOP"]
ROOT = Path(__file__).resolve().parents[1]


def fetch(lat, lon, start, end, tries=6, params=None):
    q = dict(parameters=",".join(params or PARAMS), community="AG", latitude=lat, longitude=lon,
             start=start, end=end, format="JSON", **{"time-standard": "LST"})
    for k in range(tries):
        try:
            r = requests.get(URL, params=q, timeout=180)
            if r.status_code == 200:
                return r.json()
            print(f"   HTTP {r.status_code}: {r.text[:150]}", flush=True)
        except requests.RequestException as e:
            print(f"   baglanti hatasi: {e.__class__.__name__}", flush=True)
        time.sleep(10 * (k + 1))
    sys.exit(f"NASA POWER istegi basarisiz: {lat},{lon}")


def to_frame(j):
    p = j["properties"]["parameter"]
    df = pd.DataFrame(p)
    df.index.name = "tarih"
    df = df.reset_index()
    df["tarih"] = pd.to_datetime(df["tarih"], format="%Y%m%d").dt.date.astype(str)
    num = [c for c in df.columns if c != "tarih"]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce").where(lambda x: x > -990)
    return df


def gunluk_yaz(d, klasor):
    """Yil bazinda, belirleyici gzip (mtime=0): icerik degismeyen yil dosyasi git'te degismez."""
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    d = d.sort_values(["birim_id", "tarih"])
    for y, g in d.groupby(d.tarih.astype(str).str[:4]):
        g.to_csv(klasor / f"{y}.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})


def gunluk_oku(klasor, usecols=None):
    """Yillik dosyalari birlestirir; klasor yoksa ayni adli eski tek dosyaya (klasor.csv.gz) duser."""
    klasor = Path(klasor)
    fs = sorted(klasor.glob("*.csv.gz")) if klasor.is_dir() else []
    if fs:
        return pd.concat([pd.read_csv(f, usecols=usecols) for f in fs], ignore_index=True)
    eski = klasor.with_suffix(".csv.gz")
    return pd.read_csv(eski, usecols=usecols) if eski.exists() else None


def ra_mj(lat, doy):
    """FAO-56 denklem 21: atmosfer disi radyasyon (MJ/m2/gun)."""
    phi = np.deg2rad(lat)
    dr = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
    delta = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    ws = np.arccos(np.clip(-np.tan(phi) * np.tan(delta), -1, 1))
    return 24 * 60 / np.pi * 0.0820 * dr * (ws * np.sin(phi) * np.sin(delta) + np.cos(phi) * np.cos(delta) * np.sin(ws))


def turet(d):
    """Gunluk tabloya ET0 ve esik gostergeleri ekler (senaryo uretiminde de kullanilir)."""
    t = pd.to_datetime(d["tarih"])
    ra = ra_mj(d["lat"].to_numpy(), t.dt.dayofyear.to_numpy())
    rng = (d["T2M_MAX"] - d["T2M_MIN"]).clip(lower=0)
    return d.assign(
        ET0_HS=(0.0023 * 0.408 * ra * (d["T2M"] + 17.8) * np.sqrt(rng)).clip(lower=0),
        GDD10=(d["T2M"] - 10).clip(lower=0),
        DON=(d["T2M_MIN"] < 0).astype(float), SICAK30=(d["T2M_MAX"] >= 30).astype(float),
        SICAK35=(d["T2M_MAX"] >= 35).astype(float),
        ALTI7=(d["T2M"] <= 7.2).astype(float), ALTI12=(d["T2M"] <= 12.5).astype(float),
        SOGUK_SAAT=soguk_saat(d["T2M_MIN"], d["T2M_MAX"]))


def soguk_saat(tmin, tmax, esik=7.2):
    """Gunluk sicaklik sinus egrisi varsayimiyla esigin altinda gecen saat (Linvill 1990 yaklasimi)."""
    tmin, tmax = np.asarray(tmin, float), np.asarray(tmax, float)
    with np.errstate(all="ignore"):
        x = np.clip((2 * esik - tmax - tmin) / np.where(tmax > tmin, tmax - tmin, np.nan), -1, 1)
        h = 24 / np.pi * np.arccos(-x)
    h = np.where(tmax <= esik, 24.0, np.where(tmin >= esik, 0.0, h))
    return np.where(np.isfinite(tmin) & np.isfinite(tmax), h, np.nan)


def aylik(d):
    d = turet(d)
    t = pd.to_datetime(d["tarih"])
    d = d.assign(yil=t.dt.year, ay=t.dt.month)
    keys = ["birim_id", "il", "ilce", "yil", "ay"]
    out = d.groupby(keys).agg(
        gun_sayisi=("tarih", "count"),
        radyasyon_MJ_ort=("ALLSKY_SFC_SW_DWN", "mean"), radyasyon_MJ_top=("ALLSKY_SFC_SW_DWN", "sum"),
        par_W_ort=("ALLSKY_SFC_PAR_TOT", "mean"), acik_gok_rad_ort=("CLRSKY_SFC_SW_DWN", "mean"),
        t2m_ort=("T2M", "mean"), tmax_ort=("T2M_MAX", "mean"), tmin_ort=("T2M_MIN", "mean"),
        yagis_mm=("PRECTOTCORR", "sum"), nem_ort=("RH2M", "mean"), ruzgar_ort=("WS2M", "mean"),
        toprak_nem_kok=("GWETROOT", "mean"), toprak_nem_ust=("GWETTOP", "mean"),
        don_gunu=("DON", "sum"), sicak_gun_35=("SICAK35", "sum"), sicak_gun_30=("SICAK30", "sum"),
        gun_t_alti_7=("ALTI7", "sum"), gun_t_alti_12=("ALTI12", "sum"),
        gdd10=("GDD10", "sum"), et0_hs_mm=("ET0_HS", "sum"), soguk_saat_7=("SOGUK_SAAT", "sum")).reset_index()
    out["bulutluluk_orani"] = 1 - out["radyasyon_MJ_ort"] / out["acik_gok_rad_ort"]
    out["su_acigi_mm"] = out["yagis_mm"] - out["et0_hs_mm"]
    return out.round(3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noktalar", default=str(ROOT / "data/points/zeytin_il17_noktalar.csv"))
    ap.add_argument("--cikti", default=str(ROOT / "data/weather"))
    ap.add_argument("--baslangic", default="20031001")
    ap.add_argument("--bitis", default="", help="YYYYMMDD; bos = bugunden 3 gun once")
    ap.add_argument("--guncelle", action="store_true", help="mevcut gunluk dosyanin sonuna son ~45 gunu ekle")
    ap.add_argument("--sadece-aylik", action="store_true", help="indirmeden, mevcut gunluk dosyadan aylik tabloyu yeniden uret")
    ap.add_argument("--yeni-birimler", action="store_true", help="yalnizca dosyada olmayan birimlerin tam serisini ekle")
    ap.add_argument("--isci", type=int, default=1, help="es zamanli istek (NASA POWER icin 4'u gecmeyin)")
    a = ap.parse_args()
    end = a.bitis or (dt.date.today() - dt.timedelta(days=3)).strftime("%Y%m%d")
    out = Path(a.cikti)
    out.mkdir(parents=True, exist_ok=True)
    klasor = out / "nasa_power_gunluk"
    old = gunluk_oku(klasor) if (a.guncelle or a.sadece_aylik or a.yeni_birimler) else None
    P = pd.read_csv(a.noktalar)
    if a.yeni_birimler and old is not None:
        P = P[~P.birim_id.isin(old.birim_id)]
        if P.empty:
            print("yeni birim yok; indirme atlandi")
    if a.sadece_aylik or (a.yeni_birimler and old is not None and P.empty):
        d = old
    else:
        start = a.baslangic
        if a.yeni_birimler and old is not None:
            end = old.tarih.max().replace("-", "")
        elif old is not None:
            # NASA POWER son haftalari sonradan duzeltebiliyor; son 45 gunu yeniden indir
            start = (pd.to_datetime(old.tarih.max()) - pd.Timedelta(days=45)).strftime("%Y%m%d")
        def bir(pt):
            df = to_frame(fetch(pt.lat, pt.lon, start, end)).dropna(subset=["T2M"])
            for c, v in (("lon", pt.lon), ("lat", pt.lat), ("ilce", pt.ilce), ("il", pt.il), ("birim_id", pt.birim_id)):
                df.insert(0, c, v)
            time.sleep(1)
            return df
        frames = []
        with ThreadPoolExecutor(a.isci) as ex:
            for n, (pt, df) in enumerate(zip(P.itertuples(), ex.map(bir, P.itertuples())), 1):
                frames.append(df)
                print(f"[{n}/{len(P)}] {pt.il} {pt.ilce}: {len(df)} gun, eksik={int(df[PARAMS].isna().sum().sum())}", flush=True)
        d = pd.concat(frames, ignore_index=True)
        if old is not None and a.yeni_birimler:
            d = pd.concat([old, d], ignore_index=True)
        elif old is not None:
            # bu calistirmada guncellenmeyen birimlerin tum satirlari korunur
            d = pd.concat([old[(old.tarih < d.tarih.min()) | ~old.birim_id.isin(d.birim_id)], d], ignore_index=True)
        d = d.drop_duplicates(["birim_id", "tarih"], keep="last").sort_values(["birim_id", "tarih"])
        gunluk_yaz(d, klasor)
    m = aylik(d)
    m.to_csv(out / "nasa_power_aylik.csv", index=False)
    print(f"gunluk: {len(d)} satir, {d.birim_id.nunique()} birim, {d.tarih.min()}..{d.tarih.max()}")
    print(f"aylik: {len(m)} satir")


if __name__ == "__main__":
    main()
