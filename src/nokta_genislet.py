"""
352 birimin tamami icin koordinat (egitim satirlarini artirmak icin). Mevcut 123 nokta oldugu gibi korunur;
yalnizca yeni birimler GeoNames'ten eslenir.

Kaynak: GeoNames TR dokumu (https://download.geonames.org/export/dump/TR.zip, CC BY 4.0).
Eslesme sirasi (ayni il icinde, Turkce karakterler sadelestirilerek):
  ilce adi "Merkez" ya da il adi -> PPLA (il merkezi)
  PPLA2 (ilce merkezi) -> ADM2 -> en kalabalik PPL
Birlesik birimler (grup_mu=1) icin uye ilcelerin koordinat ortalamasi.

Calistirma:  python src/nokta_genislet.py [--geonames /yol/TR.txt]
Cikti:       data/points/zeytin_tum_noktalar.csv  (zeytin_il17_noktalar.csv ile ayni temel sutunlar + kapsam)
"""
import argparse
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
TR = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
COLS = ["geonameid", "name", "asciiname", "alternatenames", "lat", "lon", "fclass", "fcode", "cc", "cc2",
        "admin1", "admin2", "admin3", "admin4", "pop", "elev", "dem", "tz", "mod"]


def norm(s):
    return re.sub(r"[^a-z]", "", str(s).translate(TR).lower())


def geonames(path):
    if path and Path(path).exists():
        g = pd.read_csv(path, sep="\t", names=COLS, dtype=str, keep_default_na=False, quoting=3)
        a1 = None
    else:
        z = zipfile.ZipFile(io.BytesIO(requests.get("https://download.geonames.org/export/dump/TR.zip", timeout=300).content))
        g = pd.read_csv(z.open("TR.txt"), sep="\t", names=COLS, dtype=str, keep_default_na=False, quoting=3)
    a1 = pd.read_csv(io.StringIO(requests.get("https://download.geonames.org/export/dump/admin1CodesASCII.txt",
                                              timeout=120).text), sep="\t", names=["kod", "ad", "ascii", "id"], dtype=str)
    a1 = a1[a1.kod.str.startswith("TR.")]
    il_kod = {norm(r.ascii): r.kod[3:] for r in a1.itertuples()}
    g = g[g.fcode.isin(["PPLA", "PPLC", "PPLA2", "ADM2", "PPL", "PPLA3"])].copy()
    g["lat"], g["lon"], g["pop"] = g.lat.astype(float), g.lon.astype(float), pd.to_numeric(g["pop"], errors="coerce").fillna(0)
    g["adlar"] = [{norm(n), norm(a)} | {norm(x) for x in alt.split(",") if x} for n, a, alt in
                  zip(g.name, g.asciiname, g.alternatenames)]
    return g, il_kod


def esle(il, ilce, g, il_kod):
    k = il_kod.get(norm(il))
    if k is None:
        # admin1 adlarinda kucuk farklar (Afyonkarahisar/Afyon, Kahramanmaras/K.Maras vb.)
        k = next((v for n, v in il_kod.items() if n.startswith(norm(il)[:5])), None)
    s = g[g.admin1 == k]
    if norm(ilce) in ("merkez", norm(il)):
        c = s[s.fcode.isin(["PPLA", "PPLC"])]
        if len(c):
            return c.iloc[0].lat, c.iloc[0].lon, "GeoNames il merkezi (PPLA)"
    for codes, etiket in ((["PPLA2", "PPLA", "PPLC"], "GeoNames ilce merkezi (PPLA2)"), (["ADM2"], "GeoNames ADM2"),
                          (["PPLA3", "PPL"], "GeoNames yerlesim (PPL)")):
        c = s[s.fcode.isin(codes) & s.adlar.apply(lambda a: norm(ilce) in a)]
        if len(c):
            c = c.sort_values("pop", ascending=False)
            return c.iloc[0].lat, c.iloc[0].lon, etiket
    return np.nan, np.nan, "eslesmedi"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--geonames")
    a = ap.parse_args()
    g, il_kod = geonames(a.geonames)
    e = pd.read_csv(ROOT / "data/processed/ilce_eslesme.csv")
    rows = [dict(kod=r.kod, il=r.il, ilce=r.ilce, birim_id=r.birim_id, birim_adi=r.birim_adi,
                 **dict(zip(["lat", "lon", "kaynak"], esle(r.il, r.ilce, g, il_kod)))) for r in e.itertuples()]
    E = pd.DataFrame(rows)
    p17 = pd.read_csv(ROOT / "data/points/zeytin_il17_noktalar.csv")
    # yontem kontrolu: mevcut 123 noktaya uzaklik (grup birimleri ortalama ile)
    B = E.groupby("birim_id").agg(lat=("lat", "mean"), lon=("lon", "mean"), il=("il", "first"),
                                  ilce=("ilce", lambda s: "; ".join(s)), birim_adi=("birim_adi", "first"),
                                  kaynak=("kaynak", lambda s: s.iloc[0] if s.nunique() == 1 else "uye ortalamasi"),
                                  eslesmeyen=("lat", lambda s: int(s.isna().sum()))).reset_index()
    k = B.merge(p17[["birim_id", "lat", "lon"]], on="birim_id", suffixes=("", "_17"))
    km = 111 * np.hypot(k.lat - k.lat_17, (k.lon - k.lon_17) * np.cos(np.deg2rad(k.lat)))
    print(f"123 noktada yontem farki: medyan {km.median():.1f} km, %90 {km.quantile(.9):.1f} km, maks {km.max():.1f} km")
    print(k.assign(km=km).sort_values("km").tail(5)[["birim_id", "km", "kaynak"]].to_string(index=False))
    yeni = B[~B.birim_id.isin(p17.birim_id)].copy()
    print(f"yeni birim: {len(yeni)}, eslesmeyen: {int(yeni.lat.isna().sum())}")
    print(yeni[yeni.lat.isna()][["birim_id", "il", "ilce"]].to_string(index=False))
    eski = p17[["ilce", "il", "lat", "lon", "birim_id", "birim_adi", "koordinat_kaynagi"]].assign(kapsam="il17")
    yeni = yeni.dropna(subset=["lat"]).assign(koordinat_kaynagi=lambda x: x.kaynak, kapsam="genis",
                                              ilce=lambda x: x.ilce.str.split("; ").str[0].str.translate(TR))
    out = pd.concat([eski, yeni[eski.columns]], ignore_index=True).round({"lat": 4, "lon": 4})
    out.to_csv(ROOT / "data/points/zeytin_tum_noktalar.csv", index=False)
    print(f"yazildi: {len(out)} birim")


if __name__ == "__main__":
    main()
