"""
Model v2 deneyleri (3): TUIK resmi tahminlerinin (Bitkisel Uretim 1. ve 2. Tahmini) modele katilmasi.

TUIK 1. tahmini (2013'ten beri Mayis sonu; 2010-2012 Agustos sonu) ve 2. tahmini (Ekim sonu) ulusal zeytin
uretimini verir (data/raw/tuik_tahmin/zeytin_tahminleri.csv). Bir bilgi yalnizca kesim tarihinden once
yayimlanmissa kullanilir (sizinti yok). Iki yol:
  (a) ozellik: tuik1_oran = log(TUIK 1. tahmin Y / TUIK kesin Y-1), tuik2_oran ayni sekilde
  (b) kalibrasyon: v1 birim tahminleri, modelin ima ettigi ulusal degisim TUIK'in degisimine yaklasacak sekilde
      olceklenir: s = (r_tuik / r_model)^alfa
Karsilastirma olcutu olarak TUIK'in kendisi de raporlanir: her birime TUIK ulusal degisim oranini uygulamak
(tahmin = y_{Y-1} x r_tuik).

  python src/deneyler/v2_tuik.py --kesim=6,10,11
Cikti: data/model/v2/tuik_<kesim>.csv, tuik_tahmin.csv.gz
"""
import argparse
import json

import numpy as np
import pandas as pd

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt
import ozellik_uret as oz
import tuik_kalibrasyon as tk
import v2_deney as v2
from model_arama import kur

ROOT = mt.ROOT


tuik_serisi, kesim_tarihi = tk.tuik_serisi, tk.kesim_tarihi


def tuik_ozellikleri(yillar, k):
    s = tuik_serisi()
    rows = []
    for Y in yillar:
        c = kesim_tarihi(Y, k)
        onceki = s["kesin"].get(Y - 1, np.nan)
        r = {"yil": Y}
        for tur, ad in (("1_tahmin", "tuik1_oran"), ("2_tahmin", "tuik2_oran")):
            ok = Y in s[tur].index and s[tur + "_tarih"][Y] < c
            r[ad] = float(np.log(s[tur][Y] / onceki)) if ok and onceki > 0 else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="6,10,11")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    tum = []
    for k in [int(x) for x in a.kesim.split(",")]:
        h = mt.ufuk(k)
        D = v2.faz_ozellikleri(mt.veri(d, G, k, 2025), h).merge(tuik_ozellikleri(range(2004, 2026), k), on="yil",
                                                                  how="left")
        D = D[D.yil >= 2006]
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        temel = mt.ozellik_setleri(D)[c["set"]]
        tf = [f for f in ("tuik1_oran", "tuik2_oran") if D[f].notna().any()]
        val = D[D.yil.isin(v2.YILLAR) & D.il17].copy()
        # TUIK olcutu: birimin bilinen son verimi x TUIK ulusal degisim orani (Y-1 bilinmiyorsa uygulanamaz)
        r_tuik = np.exp(val[tf[-1]]) if tf else np.nan
        val["tuik_olcut"] = val.lag1 * r_tuik if h == 1 else np.nan
        modeller = {"v1|ham|l1": (temel, None, "l1"), "v1|ham|l2": (temel, None, "l2"),
                    "v1+tuik|ham|l1": (temel + tf, None, "l1"), "v1+tuik|ham|l2": (temel + tf, None, "l2"),
                    "v1+tuik|ort3|l1": (temel + tf, "ort3", "l1")}
        for ad, (feats, capa, kayip) in modeller.items():
            q = [{**p, "kayip": kayip} for p in ps]
            val[ad] = pd.concat([v2.tahmin(D, Y, feats, capa, q) for Y in v2.YILLAR])
        # kalibrasyon: modelin ima ettigi ulusal (panel) degisim -> TUIK degisimi
        if tf and h == 1:
            for taban in ("v1|ham|l1", "v1|ham|l2"):
                for alfa in (0.5, 1.0):
                    s = {Y: tk.carpan(g[taban], g.lag1, g.agac_son, np.exp(g[tf[-1]].iloc[0])) ** alfa
                         for Y, g in val.groupby("yil")}
                    val[f"{taban}+kalib{alfa}"] = val[taban] * val.yil.map(s)
        sonuc = []
        for m in [x for x in val if "|" in x or x in ("naive", "ort3", "tuik_olcut")]:
            if val[m].notna().any():
                r = dict(kesim=k, tuik=",".join(tf), model=m, **v2.olc(val, m))
                v = val.dropna(subset=["y", m])
                yil = v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))
                r["haric2024"] = round(float(yil.drop(2024, errors="ignore").mean()), 4)
                r["d13_25"] = round(float(yil.loc[2013:].mean()), 4)
                sonuc.append(r)
                print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(v2.OUT / f"tuik_{k}.csv", index=False)
        tum.append(val[["birim_id", "il", "yil", "y", "uretim_ton", "naive", "ort3"] +
                       [x for x in val if "|" in x or x == "tuik_olcut"]].assign(kesim=k))
    pd.concat(tum).to_csv(v2.OUT / "tuik_tahmin.csv.gz", index=False)


if __name__ == "__main__":
    main()
