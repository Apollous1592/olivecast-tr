"""
Google Earth Engine zeytinlik maskeli uydu indekslerinden (data/raw/earth_engine/olivecast_<L8|S2>_<yil>.csv; betik
scripts/earth_engine/zeytin_uydu.js) birim x yil ozellikleri.

1) GAUL 2015 ilceleri birimlere eslenir: (il, ilce) adi; olmazsa ayni ildeki en yakin birim merkezi
   (data/points/zeytin_tum_noktalar.csv). Bir birime dusen birden fazla GAUL ilcesi zeytinlik piksel sayisiyla agirliklanir.
2) Donemler (hedef yil Y): ilkbahar (Mar), cicek (Nis-May), yaz (Haz-Agu), sonbahar (Eyl-Eki) ve onceki yilin yazi.
   Her donem ve indeks (NDVI, NDMI, PARLAK) icin ortalama ve birimin onceki yillarina gore anomali (`_an`, sizintisiz).
3) Donem tahmin tarihinden (kesim) once tamamlanmadiysa ozellik NaN'dir.

Ham Earth Engine tablolari FAO GAUL ilce kod, ad ve koordinatlarini tasidigi icin repoda tutulmaz. Repoda, ayni
tablolardan uretilen birim x yil x ay ortalamalari vardir (data/processed/uydu_zeytinlik_aylik.csv.gz). Ham klasor
bossa ozellikler bu tablodan okunur; sonuc aynidir.

  from uydu_ozellik import ozellikler; F = ozellikler(kesim=6, sensor="L8")
  python src/uydu_ozellik.py          # kapsam ozeti
  python src/uydu_ozellik.py --yaz    # ham tablolardan turetilmis tabloyu yeniden uret
"""
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KLASOR = ROOT / "data/raw/earth_engine"
TUREV = ROOT / "data/processed/uydu_zeytinlik_aylik.csv.gz"
INDEKS = ["NDVI", "NDMI", "PARLAK", "NDRE"]  # NDRE yalniz S2
# donem adi: (ay indeksleri m (hedef yila gore), tamamlanmasi icin gereken en kucuk kesim)
DONEM = {"ilkbahar": (range(3, 4), 4), "cicek": (range(4, 6), 6), "yaz": (range(6, 9), 9),
         "sonb": (range(9, 11), 11), "oyaz": (range(-6, -3), -2)}
IL_TAKMA = {"icel": "mersin", "kmaras": "kahramanmaras"}


def norm(s):
    s = str(s).lower().replace("ı", "i")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s)


def ham(sensor="L8"):
    fs = sorted(KLASOR.glob(f"olivecast_{sensor}_*.csv"))
    if not fs:
        return None
    d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    d = d[[c for c in d if not c.startswith(("system:", ".geo"))]]
    return d.astype({"yil": int, "ay": int})


def esleme(d):
    """GAUL ilcesi (ADM2_CODE) -> birim_id."""
    e = pd.read_csv(ROOT / "data/processed/ilce_eslesme.csv")
    e["anahtar"] = e.il.map(norm) + "|" + e.ilce.map(norm)
    adlar = dict(zip(e.anahtar, e.birim_id))
    p = pd.read_csv(ROOT / "data/points/zeytin_tum_noktalar.csv")
    p["il_n"] = p.il.map(norm)
    g = d.drop_duplicates("ADM2_CODE")[["ADM2_CODE", "ADM1_NAME", "ADM2_NAME", "lat", "lon"]].copy()
    out = {}
    for r in g.itertuples():
        il = IL_TAKMA.get(norm(r.ADM1_NAME), norm(r.ADM1_NAME))
        b = adlar.get(il + "|" + norm(r.ADM2_NAME))
        if b is None:
            aday = p[p.il_n == il] if (p.il_n == il).any() else p
            dist = (aday.lat - r.lat) ** 2 + ((aday.lon - r.lon) * np.cos(np.radians(r.lat))) ** 2
            b = aday.loc[dist.idxmin(), "birim_id"]
        out[r.ADM2_CODE] = b
    return out


def turetilmis(sensor="L8"):
    """Repodaki birim x yil x ay tablosu (GAUL alanlari yok)."""
    if not TUREV.exists():
        return None
    d = pd.read_csv(TUREV, float_precision="round_trip")
    d = d[d.sensor == sensor].drop(columns="sensor").reset_index(drop=True)
    return d.dropna(axis=1, how="all") if len(d) else None


def aylik_birim(sensor="L8"):
    d = ham(sensor)
    if d is None:
        return turetilmis(sensor)
    d["birim_id"] = d.ADM2_CODE.map(esleme(d))
    cols = [i + "_mean" for i in INDEKS if i + "_mean" in d]
    w = d.zeytin_px.astype(float)
    a = d.assign(**{c: d[c] * w for c in cols}, _w=w.where(d[cols[0]].notna(), 0))
    g = a.groupby(["birim_id", "yil", "ay"])[cols + ["_w"]].sum(min_count=1)
    for c in cols:
        g[c] = g[c] / g["_w"].where(g["_w"] > 0)
    return g[cols].rename(columns=lambda c: c.replace("_mean", "")).reset_index()


def ozellikler(kesim, sensor="L8"):
    A = aylik_birim(sensor)
    if A is None:
        return pd.DataFrame(columns=["birim_id", "yil"])
    ind = [i for i in INDEKS if i in A]
    out = None
    for ad, (ms, gerekli) in DONEM.items():
        parca = []
        for m in ms:
            y_off, ay = (m - 1) // 12, (m - 1) % 12 + 1
            parca.append(A[A.ay == ay].assign(yil=lambda x, o=y_off: x.yil - o))
        s = pd.concat(parca).groupby(["birim_id", "yil"])[ind].mean()
        s.columns = [f"uydu_{ad}_{c.lower()}" for c in s.columns]
        s = s.reset_index().sort_values(["birim_id", "yil"])
        for c in [c for c in s if c.startswith("uydu_")]:
            onceki = s.groupby("birim_id")[c].transform(lambda x: x.shift(1).expanding().mean())
            s[c + "_an"] = s[c] - onceki
        if kesim < gerekli:  # donem tahmin tarihinde tamamlanmamis
            s[[c for c in s if c.startswith("uydu_")]] = np.nan
        out = s if out is None else out.merge(s, on=["birim_id", "yil"], how="outer")
    return out


def ozellik_adlari(F):
    return [c for c in F if c.startswith("uydu_") and F[c].notna().any()]


def turev_yaz():
    parca = [aylik_birim(s).assign(sensor=s) for s in ("L8", "S2") if ham(s) is not None]
    if not parca:
        raise SystemExit(f"Ham Earth Engine tablosu yok: {KLASOR}")
    T = pd.concat(parca, ignore_index=True)
    T = T[["sensor", "birim_id", "yil", "ay"] + [i for i in INDEKS if i in T]]
    T.to_csv(TUREV, index=False, compression={"method": "gzip", "mtime": 0})
    print(f"{TUREV.relative_to(ROOT)}: {len(T)} satir")


if __name__ == "__main__":
    if "--yaz" in sys.argv[1:]:
        turev_yaz()
    for s in ("L8", "S2"):
        A = aylik_birim(s)
        if A is None:
            continue
        F = ozellikler(10, s)
        print(f"{s}: {A.yil.min()}-{A.yil.max()}, {A.birim_id.nunique()} birim, {len(F)} birim-yil, "
              f"{len(ozellik_adlari(F))} ozellik")
