"""
Buyuk olcekli iklim indeksleri (aylik). Dogu Akdeniz kis yagisi ve sicakligi ile iliskili oldugu bilinen
oruntuler; il/ilceden bagimsizdir, tum birimlere ayni yil-ay degeri olarak eklenir.

Kaynaklar (anahtar gerekmez):
  NOAA CPC kuzey yarimkure telekonneksiyon indeksleri (1950-)
    https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh
    NAO, EA (Dogu Atlantik), EA/WR (Dogu Atlantik/Bati Rusya), SCA (Iskandinav), POL
  NOAA PSL Nino 3.4 SST anomalisi (ENSO)
    https://psl.noaa.gov/data/correlation/nina34.anom.data

Calistirma:  python src/iklim_indeks_indir.py
Cikti:       data/indices/iklim_indeksleri_aylik.csv  (yil, ay, nao, ea, ea_wr, sca, pol, nino34)
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
TELE = "https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh"
NINO = "https://psl.noaa.gov/data/correlation/nina34.anom.data"
NUM = re.compile(r"-?\d+\.\d+")


def get(url):
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    return r.text


def tele():
    rows = []
    for line in get(TELE).splitlines():
        parts = line.split()
        if len(parts) < 3 or not (parts[0].isdigit() and len(parts[0]) == 4 and parts[1].isdigit()):
            continue
        # sutunlar bosluksuz birlesebiliyor ("-0.71-99.90"); sayilari duzenli ifadeyle ayir
        v = [float(x) for x in NUM.findall(line.split(None, 2)[2])]
        if len(v) < 11:
            continue
        rows.append([int(parts[0]), int(parts[1]), v[0], v[1], v[5], v[6], v[8]])
    d = pd.DataFrame(rows, columns=["yil", "ay", "nao", "ea", "ea_wr", "sca", "pol"])
    return d.replace(-99.9, np.nan)


def nino34():
    rows = []
    for line in get(NINO).splitlines():
        p = line.split()
        if len(p) == 13 and p[0].isdigit():
            for m, x in enumerate(p[1:], 1):
                rows.append([int(p[0]), m, float(x)])
    d = pd.DataFrame(rows, columns=["yil", "ay", "nino34"])
    return d[d.nino34 > -90]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default=str(ROOT / "data/indices"))
    a = ap.parse_args()
    out = Path(a.cikti)
    out.mkdir(parents=True, exist_ok=True)
    d = tele().merge(nino34(), on=["yil", "ay"], how="outer").sort_values(["yil", "ay"])
    d = d[d.yil >= 1990]
    d.to_csv(out / "iklim_indeksleri_aylik.csv", index=False)
    last = d.dropna(subset=["nao"]).iloc[-1]
    print(f"{len(d)} ay, {d.yil.min()}-{d.yil.max()}, son NAO: {int(last.yil)}-{int(last.ay):02d}")


if __name__ == "__main__":
    main()
