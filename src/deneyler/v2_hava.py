"""
Model v2 deneyleri (4): havanin modeldeki agirligini artirmak.

v1'de SHAP onemi buyuk olcude gecikmelerde (lag1, ort3) toplanir; hava degiskenleri ikinci planda kalir.
Uc yol denenir (ayni veri, ayni rolling-origin 2012-2025):
  (a) artik modeli: periyodisiteyi bir capa (ort3 ya da olcek4) tasir, model yalniz hava (+ il) ile
      log(verim / capa) sapmasini ogrenir
  (b) XGBoost ozellik agirligi: colsample_bynode < 1 iken hava ozellikleri w kat daha sik orneklenir
  (c) (a) + capanin gecikme bilgisi icin yalniz faz orani (faz_oran, son_oran) eklenir

  python src/deneyler/v2_hava.py --kesim=-1,6,10
Cikti: data/model/v2/hava_<kesim>.csv, hava_tahmin.csv.gz
"""
import argparse
import json

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt
import ozellik_uret as oz
import v2_deney as v2
from model_arama import kur

E = v2.E


def xgb_agirlikli(tr, te, feats, p, hava, w, kayip, capa=None):
    q = {k: v for k, v in p.items() if k not in ("motor", "kayip")}
    q["colsample_bynode"] = 0.5
    m = XGBRegressor(tree_method="hist", random_state=42, n_jobs=4,
                     objective="reg:absoluteerror" if kayip == "l1" else "reg:squarederror", **q)
    fw = np.array([w if f in hava else 1.0 for f in feats])
    yt = np.log((tr.y + E) / (tr[capa] + E)) if capa else tr.y
    m.fit(tr[feats], yt, feature_weights=fw)
    p_ = m.predict(te[feats])
    return np.exp(p_) * (te[capa].fillna(te.ort3) + E) - E if capa else p_


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="-1,6,10")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    onceki = v2.onceki_cicek(G, 2025)
    tum = []
    for k in [int(x) for x in a.kesim.split(",")]:
        D = v2.faz_ozellikleri(mt.veri(d, G, k, 2025), mt.ufuk(k)).merge(onceki, on=["birim_id", "yil"], how="left")
        D = D[D.yil >= 2006]
        setler = mt.ozellik_setleri(D)
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        temel = setler[c["set"]]
        hava = [f for f in setler.get("gecikme+tum", temel) if f not in mt.TEMEL and f not in mt.SENKRON] + v2.ONCEKI
        hava = list(dict.fromkeys(hava))
        xgb_p = c["parametre"]["xgb"] if c["motor"] == "topluluk" else (c["parametre"] if c["motor"] == "xgb" else None)
        if xgb_p is None:
            xgb_p = {"n_estimators": 300, "learning_rate": 0.03, "max_depth": 4, "min_child_weight": 20,
                     "subsample": 0.8, "colsample_bytree": 0.8}
        val = D[D.yil.isin(v2.YILLAR) & D.il17].copy()
        adaylar = {}
        for capa in ("ort3", "olcek4"):
            for kayip in ("l1", "l2"):
                adaylar[f"artik:{capa}|hava|{kayip}"] = ("kur", ["il_kod"] + hava, capa, kayip)
                adaylar[f"artik:{capa}|hava+faz|{kayip}"] = ("kur", ["il_kod", "faz_oran", "son_oran", "il_faz", "tr_faz"]
                                                             + hava, capa, kayip)
        for w in (3.0, 10.0):
            for kayip in ("l1", "l2"):
                adaylar[f"xgbw{w:g}|v1set+hava|{kayip}"] = ("xgbw", temel + [f for f in hava if f not in temel], None,
                                                           kayip, w)
            adaylar[f"xgbw{w:g}|ort3|l1"] = ("xgbw", temel + [f for f in hava if f not in temel], "ort3", "l1", w)
        sonuc = [dict(kesim=k, model=m, **v2.olc(val, m)) for m in ("naive", "ort3")]
        for ad, spec in adaylar.items():
            pr = []
            for Y in v2.YILLAR:
                tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
                te = D[(D.yil == Y) & D.il17]
                if spec[0] == "kur":
                    _, feats, capa, kayip = spec
                    p = v2.tahmin(D, Y, feats, capa, [{**q, "kayip": kayip} for q in ps])
                else:
                    _, feats, capa, kayip, w = spec
                    p = pd.Series(np.clip(xgb_agirlikli(tr, te, feats, xgb_p, set(hava), w, kayip, capa), 0, None),
                                  index=te.index)
                pr.append(p)
            val[ad] = pd.concat(pr)
            r = dict(kesim=k, model=ad, **v2.olc(val, ad))
            sonuc.append(r)
            print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(v2.OUT / f"hava_{k}.csv", index=False)
        tum.append(val[["birim_id", "il", "yil", "y", "uretim_ton", "naive", "ort3"] + list(adaylar)].assign(kesim=k))
    pd.concat(tum).to_csv(v2.OUT / "hava_tahmin.csv.gz", index=False)


if __name__ == "__main__":
    main()
