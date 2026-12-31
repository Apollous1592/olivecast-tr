"""
Harita icin ilce sinirlari (bir kez calistirilir): geoBoundaries Turkiye ADM1/ADM2 sinirlarindan
tahmin yapilan 142 ilceyi secer, sadelestirir ve data/geo/ilce_sinirlari.geojson olarak yazar.

Kaynak: geoBoundaries gbOpen TUR ADM1/ADM2 simplified (Runfola ve dig., 2020, doi:10.1371/journal.pone.0231866);
veri OpenStreetMap kaynakli (geoBoundaries kaydinda ADM2 ODbL 1.0, ADM1 CC BY-SA 2.0). Indirilen ham dosyalar
data/geo/adm1.geojson ve adm2.geojson (repoya eklenmez; indirme adresleri README'de).
ADM2'de il bilgisi olmadigindan her ilce, temsil noktasini iceren ile atanir; sonra (il, normallestirilmis ilce adi)
ile eslenir. Gerekli: shapely (yalniz bu betik icin).

  python src/harita_sinirlar.py
"""
import json
import unicodedata
from pathlib import Path

import pandas as pd
from shapely.geometry import mapping, shape
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "data/geo"
ESANLAM = {"merkez": "", "(merkez ilce)": ""}
TAKMA = {"gokceada": "imbros"}  # geoBoundaries'teki farkli adlar


def norm(s):
    s = str(s).lower().replace("ı", "i").replace("i̇", "i")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in ESANLAM.items():
        s = s.replace(a, b)
    return "".join(c for c in s if c.isalnum())


def main():
    a1 = json.loads((GEO / "adm1.geojson").read_text(encoding="utf-8"))["features"]
    a2 = json.loads((GEO / "adm2.geojson").read_text(encoding="utf-8"))["features"]
    iller = [(f["properties"]["shapeName"], shape(f["geometry"])) for f in a1]
    agac = STRtree([g for _, g in iller])
    ilceler = []
    for f in a2:
        g = shape(f["geometry"])
        p = g.representative_point()
        il = next((iller[i][0] for i in agac.query(p) if iller[i][1].contains(p)), None)
        ilceler.append(dict(il=il, ad=f["properties"]["shapeName"], g=g))
    hedef = pd.concat([pd.read_csv(f) for f in ROOT.glob("data/model/tahmin_ilce_20*.csv")])[["il", "ilce", "kod"]]
    hedef = hedef.drop_duplicates("kod")
    out, eksik = [], []
    for r in hedef.itertuples():
        ad = TAKMA.get(norm(r.ilce), norm(r.ilce))
        aday = [x for x in ilceler if x["il"] and norm(x["il"]) == norm(r.il) and norm(x["ad"]) == ad]
        if not aday and norm(r.ilce) in ("", norm(r.il)):  # il merkezi ilceleri ("Kilis (merkez)" vb.)
            aday = [x for x in ilceler if x["il"] and norm(x["il"]) == norm(r.il) and norm(x["ad"]) in ("", norm(r.il))]
        if len(aday) != 1:
            eksik.append(f"{r.il}/{r.ilce} ({len(aday)} aday)")
            continue
        g = aday[0]["g"].simplify(0.004, preserve_topology=True)
        geom = json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 4))
        out.append({"type": "Feature", "properties": {"kod": int(r.kod), "il": r.il, "ilce": r.ilce}, "geometry": geom})
    fc = {"type": "FeatureCollection", "kaynak": "geoBoundaries gbOpen TUR ADM2 (ODbL 1.0)", "features": out}
    (GEO / "ilce_sinirlari.geojson").write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # arka plan: Turkiye il sinirlari (dis altlik haritasina gerek kalmasin)
    zemin = [{"type": "Feature", "properties": {"il": ad},
              "geometry": json.loads(json.dumps(mapping(g.simplify(0.01, preserve_topology=True))),
                                     parse_float=lambda x: round(float(x), 3))} for ad, g in iller]
    (GEO / "il_sinirlari.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": zemin},
                                                         ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(out)}/{len(hedef)} ilce eslendi")
    if eksik:
        print("eslenemeyen:", "; ".join(eksik))


if __name__ == "__main__":
    main()
