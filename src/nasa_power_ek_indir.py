"""
NASA POWER ek degiskenleri (anahtarsiz): literaturde zeytin veriminde sicakliktan guclu cikan nem/su degiskenleri.

  QV2M               ozgul nem, g/kg
  T2MDEW             ciy noktasi, C          -> VPD = es(T2M) - ea(T2MDEW), kPa (Tetens)
  ALLSKY_SFC_LW_DWN  asagi uzun dalga radyasyon, MJ/m2/gun
  GWETPROF           tum profil toprak islakligi, 0-1
  EVPTRNS            evapotranspirasyon enerji akisi, MJ/m2/gun -> mm/gun = / 2.45
  T2M                VPD icin

Calistirma:  python src/nasa_power_ek_indir.py [--guncelle]
Ciktilar:    data/weather/nasa_power_ek_gunluk/<yil>.csv.gz, data/weather/nasa_power_ek_aylik.csv
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from nasa_power_indir import fetch, gunluk_oku, gunluk_yaz, to_frame

ROOT = Path(__file__).resolve().parents[1]
PARAMS = ["QV2M", "T2MDEW", "ALLSKY_SFC_LW_DWN", "GWETPROF", "EVPTRNS", "T2M"]


def es(t):
    return 0.6108 * np.exp(17.27 * t / (t + 237.3))


def aylik(d):
    t = pd.to_datetime(d.tarih)
    d = d.assign(yil=t.dt.year, ay=t.dt.month, VPD=(es(d.T2M) - es(d.T2MDEW)).clip(lower=0), ET_MM=d.EVPTRNS / 2.45)
    return d.groupby(["birim_id", "yil", "ay"]).agg(
        gun_sayisi=("tarih", "count"), ozgul_nem_g_kg=("QV2M", "mean"), ciy_noktasi_C=("T2MDEW", "mean"),
        vpd_kPa=("VPD", "mean"), vpd_max_kPa=("VPD", "max"), uzun_dalga_MJ=("ALLSKY_SFC_LW_DWN", "mean"),
        toprak_islaklik_profil=("GWETPROF", "mean"), et_mm=("ET_MM", "sum")).reset_index().round(3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noktalar", default=str(ROOT / "data/points/zeytin_il17_noktalar.csv"))
    ap.add_argument("--cikti", default=str(ROOT / "data/weather"))
    ap.add_argument("--guncelle", action="store_true")
    ap.add_argument("--yeni-birimler", action="store_true", help="yalnizca dosyada olmayan birimlerin tam serisini ekle")
    ap.add_argument("--isci", type=int, default=1, help="es zamanli istek (NASA POWER icin 4'u gecmeyin)")
    a = ap.parse_args()
    out = Path(a.cikti)
    klasor = out / "nasa_power_ek_gunluk"
    old = gunluk_oku(klasor) if (a.guncelle or a.yeni_birimler) else None
    start = "20031001" if old is None else (pd.to_datetime(old.tarih.max()) - pd.Timedelta(days=45)).strftime("%Y%m%d")
    end = (dt.date.today() - dt.timedelta(days=3)).strftime("%Y%m%d")
    P = pd.read_csv(a.noktalar)
    if a.yeni_birimler and old is not None:
        P = P[~P.birim_id.isin(old.birim_id)]
        start, end = "20031001", old.tarih.max().replace("-", "")
        if P.empty:
            print("yeni birim yok; indirme atlandi")
            return
    def bir(pt):
        df = to_frame(fetch(pt.lat, pt.lon, start, end, params=PARAMS)).dropna(subset=["T2M"])
        df.insert(0, "birim_id", pt.birim_id)
        return df
    frames = []
    with ThreadPoolExecutor(a.isci) as ex:
        for n, (pt, df) in enumerate(zip(P.itertuples(), ex.map(bir, P.itertuples())), 1):
            frames.append(df)
            print(f"[{n}/{len(P)}] {pt.il} {pt.ilce}: {len(df)} gun", flush=True)
    d = pd.concat(frames, ignore_index=True)
    if old is not None and a.yeni_birimler:
        d = pd.concat([old, d], ignore_index=True)
    elif old is not None:
        # bu calistirmada guncellenmeyen birimlerin tum satirlari korunur
        d = pd.concat([old[(old.tarih < d.tarih.min()) | ~old.birim_id.isin(d.birim_id)], d], ignore_index=True)
    d = d.drop_duplicates(["birim_id", "tarih"], keep="last").sort_values(["birim_id", "tarih"])
    gunluk_yaz(d, klasor)
    m = aylik(d)
    m.to_csv(out / "nasa_power_ek_aylik.csv", index=False)
    print(f"gunluk {len(d)} satir {d.tarih.min()}..{d.tarih.max()}, aylik {len(m)} satir")


if __name__ == "__main__":
    main()
