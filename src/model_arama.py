"""
Sinirli model aramasi (yol haritasi madde 5). v1: 2012-2022 genisleyen pencere (2023-2025 kilitliydi).
v2 (2026-10-13): --son-yil 2025 --haric 2024; 2023-2025 v1 son testinde acildigi icin bagimsiz degildir.

Asamalar
  A) Hiperparametre: HGB (yol haritasi izgarasi) ve XGBoost icin rastgele 30'ar aday; ozellik seti "gecikme+hava",
     iki temsilci kesim (1 Kasim Y-1 ve 1 Haziran). Karar olcusu: ortalama yil bazli wMAPE (iki kesim ortalamasi).
  B) Her motorun en iyi 3 adayi x tum ozellik setleri x tum kesimler.
  C) Topluluk: her kesimde en iyi HGB + en iyi XGB tahminlerinin ortalamasi.
Secilen yapilandirma data/model/secili_model.json'a yazilir; model_tahmin.py varsa onu kullanir.

  python src/model_arama.py [--genis] [--aday 30] [--isci 4] [--son-yil 2025 --haric 2024]
Ciktilar: data/model/arama_A.csv, arama_B.csv, secili_model.json
Not: 60 aday x 11 yil uzerinde secim yapmak dogrulama yillarina uyum riski tasir; secim agirlikli olarak
kesimler arasi ortalama sira ile yapilir ve 2023-2025 son testi bu kararlardan sonra bir kez acilmalidir.
"""
import argparse
import itertools
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingRegressor
from xgboost import XGBRegressor

import model_tahmin as mt
import ozellik_uret as oz

OUT = mt.OUT
KESIM_A = [-1, 6]


def hgb_adaylar(n, rng):
    izgara = list(itertools.product([0.03, 0.06, 0.1], [7, 15, 31], [20, 40, 80], [0, 1, 10], [100, 250, 500]))
    sec = rng.choice(len(izgara), size=min(n, len(izgara)), replace=False)
    return [dict(motor="hgb", learning_rate=a, max_leaf_nodes=b, min_samples_leaf=c, l2_regularization=d, max_iter=e)
            for a, b, c, d, e in (izgara[i] for i in sec)]


def xgb_adaylar(n, rng):
    out = []
    for _ in range(n):
        out.append(dict(motor="xgb", learning_rate=float(rng.choice([0.02, 0.04, 0.08])),
                        max_depth=int(rng.choice([2, 3, 4, 6])), min_child_weight=float(rng.choice([5, 20, 50])),
                        subsample=float(rng.choice([0.6, 0.8, 1.0])), colsample_bytree=float(rng.choice([0.4, 0.7, 1.0])),
                        reg_lambda=float(rng.choice([0, 1, 10])), n_estimators=int(rng.choice([150, 300, 600]))))
    return out


def kur(p, feats):
    """p: aday parametreleri; istege bagli 'kayip' = 'l2' (varsayilan, kare hata) ya da 'l1' (mutlak hata)."""
    l1 = p.get("kayip") == "l1"
    p = {k: v for k, v in p.items() if k not in ("motor", "kayip")}
    if "max_iter" in p:
        cat = [feats.index("il_kod")] if "il_kod" in feats else None
        return HistGradientBoostingRegressor(categorical_features=cat, random_state=42,
                                             loss="absolute_error" if l1 else "squared_error", **p)
    return XGBRegressor(tree_method="hist", random_state=42, n_jobs=1,
                        objective="reg:absoluteerror" if l1 else "reg:squarederror", **p)


def egit_tahmin(D, Y, feats, p, kesim):
    # paralel isci surecleri modul globallerini gormez; egitim satirlari acikca buradan secilir
    tr, w = mt.egitim_satirlari(mt.egitim_penceresi(D, Y, kesim))
    te = D[(D.yil == Y) & D.il17]
    m = kur(p, feats).fit(tr[feats], tr.y, sample_weight=w)
    return pd.Series(np.clip(m.predict(te[feats]), 0, None), index=te.index)


HARIC = set()  # secim olcutunden (yil ortalamasi) cikarilan yillar; havuzlanmis wMAPE tum yillari icerir


def olc(val, pred):
    yil = [mt.wmape(g.y, pred.loc[g.index], g.uretim_ton) for Y, g in val.groupby("yil") if Y not in HARIC]
    return mt.wmape(val.y, pred.reindex(val.index), val.uretim_ton), float(np.mean(yil))


def degerlendir(D, feats, p, isci, kesim):
    preds = Parallel(n_jobs=isci)(delayed(egit_tahmin)(D, Y, feats, p, kesim) for Y in mt.DOGRULAMA)
    pred = pd.concat(preds)
    val = D[D.yil.isin(mt.DOGRULAMA) & D.il17 & D.y.notna()]
    return pred, *olc(val, pred)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--genis", action="store_true")
    ap.add_argument("--aday", type=int, default=30)
    ap.add_argument("--isci", type=int, default=4)
    ap.add_argument("--son-yil", type=int, default=2022, help="dogrulama 2012..son-yil (v2: 2025)")
    ap.add_argument("--haric", default="", help="secim olcutunden cikarilacak yillar, ornek 2024")
    a = ap.parse_args()
    mt.GENIS = a.genis
    mt.DOGRULAMA = range(2012, a.son_yil + 1)
    HARIC.update(int(x) for x in a.haric.split(",") if x)
    rng = np.random.default_rng(2026)
    d = mt.panel(a.genis)
    G = oz.izgara(oz.aylik_tablo(), 2027)
    veriler = {}

    def D_(k):
        if k not in veriler:
            D = mt.veri(d, G, k, 2025)
            veriler[k] = D[D.yil >= 2006]
        return veriler[k]

    # A) hiperparametre
    adaylar = hgb_adaylar(a.aday, rng) + xgb_adaylar(a.aday, rng)
    satir = []
    t0 = time.time()
    for i, p in enumerate(adaylar):
        for k in KESIM_A:
            D = D_(k)
            feats = mt.ozellik_setleri(D)["gecikme+hava"]
            _, wm, wy = degerlendir(D, feats, p, a.isci, k)
            satir.append(dict(aday=i, kesim=k, wmape=wm, yil_ort_wmape=wy, **p))
        print(f"A {i + 1}/{len(adaylar)} {p['motor']} {time.time() - t0:.0f}s", flush=True)
    A = pd.DataFrame(satir)
    A.to_csv(OUT / "arama_A.csv", index=False)
    ozet = A.groupby(["aday", "motor"]).yil_ort_wmape.mean().reset_index().sort_values("yil_ort_wmape")
    en_iyi = {m: ozet[ozet.motor == m].aday.head(3).tolist() for m in ("hgb", "xgb")}
    print(ozet.head(10).to_string(index=False))

    # B) en iyi adaylar x ozellik setleri x kesimler
    kesimler = sorted(set(mt.KESIMLER) | {-2, 10})
    B, tahmin = [], {}
    for k in kesimler:
        D = D_(k)
        val = D[D.yil.isin(mt.DOGRULAMA) & D.il17 & D.y.notna()]
        for c in ("naive", "ort3"):
            B.append(dict(kesim=k, set=c, motor="-", aday=-1, **dict(zip(["wmape", "yil_ort_wmape"], olc(val, val[c])))))
        for s, feats in mt.ozellik_setleri(D).items():
            for motor, ids in en_iyi.items():
                for i in ids:
                    p = adaylar[i]
                    pred, wm, wy = degerlendir(D, feats, p, a.isci, k)
                    tahmin[(k, s, motor, i)] = pred
                    B.append(dict(kesim=k, set=s, motor=motor, aday=i, wmape=wm, yil_ort_wmape=wy))
            # C) topluluk: bu sette en iyi hgb + en iyi xgb
            hb = min(en_iyi["hgb"], key=lambda i: next(r["yil_ort_wmape"] for r in B if r["kesim"] == k and r["set"] == s and r["aday"] == i))
            xb = min(en_iyi["xgb"], key=lambda i: next(r["yil_ort_wmape"] for r in B if r["kesim"] == k and r["set"] == s and r["aday"] == i))
            ens = (tahmin[(k, s, "hgb", hb)] + tahmin[(k, s, "xgb", xb)]) / 2
            B.append(dict(kesim=k, set=s, motor="topluluk", aday=-1, hgb=hb, xgb=xb,
                          **dict(zip(["wmape", "yil_ort_wmape"], olc(val, ens)))))
        print(f"B kesim {k} tamam", flush=True)
    B = pd.DataFrame(B)
    B.to_csv(OUT / "arama_B.csv", index=False)
    secim = {}
    for k, g in B[B.motor != "-"].groupby("kesim"):
        r = g.sort_values("yil_ort_wmape").iloc[0]
        secim[int(k)] = dict(set=r.set, motor=r.motor, yil_ort_wmape=round(float(r.yil_ort_wmape), 4),
                             wmape=round(float(r.wmape), 4),
                             parametre=(adaylar[int(r.aday)] if r.motor != "topluluk" else
                                        {"hgb": adaylar[int(r.hgb)], "xgb": adaylar[int(r.xgb)]}),
                             ort3_yil_ort=round(float(B[(B.kesim == k) & (B.set == "ort3")].yil_ort_wmape.iloc[0]), 4))
    json.dump({"genis_egitim": a.genis, "dogrulama": list(mt.DOGRULAMA), "secim_olcutu_haric": sorted(HARIC),
               "kesimler": secim},
              open(OUT / "secili_model.json", "w"), ensure_ascii=False, indent=2, default=float)
    print(json.dumps(secim, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
