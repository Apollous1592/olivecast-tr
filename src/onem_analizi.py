"""
Secili modelin (data/model/secili_model.json) ozellik onemi: XGBoost'un yerlesik SHAP katkilari (pred_contribs).
Model 2006..dogrulama sonu (secili_model.json; v1 2022, v2 2025) ile egitilir. Topluluk secildiyse yalnizca XGB uyesi aciklanir.

  python src/onem_analizi.py [--genis]
Cikti: data/model/ozellik_onemi.csv (kesim, ozellik, ortalama |SHAP| kg/agac, sira)
"""
import argparse

import numpy as np
import pandas as pd
import xgboost as xgb

import model_tahmin as mt
import ozellik_uret as oz
from model_arama import kur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--genis", action="store_true")
    ap.add_argument("--kesim", default="-1,6,10")
    a = ap.parse_args()
    mt.GENIS = a.genis
    mt.SECILI = mt.secili_yukle(a.genis)
    d = mt.panel(a.genis)
    G = oz.izgara(oz.aylik_tablo(), 2027)
    rows = []
    for k in [int(x) for x in a.kesim.split(",")]:
        c = mt.SECILI.get(k)
        D = mt.veri(d, G, k, 2025)
        D = D[(D.yil >= 2006) & (D.yil <= max(mt.DOGRULAMA))]
        setler = mt.ozellik_setleri(D)
        ad = c["set"] if c else "gecikme+tum"
        feats = setler[ad]
        p = c["parametre"] if c and c["motor"] == "xgb" else (c["parametre"]["xgb"] if c and c["motor"] == "topluluk" else
                                                               dict(motor="xgb", learning_rate=0.02, max_depth=3, n_estimators=150))
        tr, w = mt.egitim_satirlari(D)
        m = kur(p, feats).fit(tr[feats], tr.y, sample_weight=w)
        X = D[D.il17 & D.y.notna()][feats]
        sh = m.get_booster().predict(xgb.DMatrix(X), pred_contribs=True)[:, :-1]
        imp = pd.Series(np.abs(sh).mean(axis=0), index=feats).sort_values(ascending=False)
        for i, (f, v) in enumerate(imp.items(), 1):
            rows.append(dict(kesim=k, set=ad, ozellik=f, ort_abs_shap_kg=round(float(v), 4), sira=i))
        print(f"kesim {k} ({ad}):", ", ".join(f"{f} {v:.2f}" for f, v in imp.head(12).items()), flush=True)
    pd.DataFrame(rows).to_csv(mt.OUT / "ozellik_onemi.csv", index=False)


if __name__ == "__main__":
    main()
