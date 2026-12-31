"""
Dagitim hatasi ablasyonu: tam model, yalniz gecikme modeli ve 5 parametreli log-dogrusal model.

Ulusal toplam her yil gercek degere sabitlendiginde kalan hata (dagitim hatasi), kayitli dogrulama tahminleri
(data/model/dogrulama_tahminleri.csv.gz: arama|secili, +tuik, gecikme|ham) ve burada egitilen M_log icin hesaplanir.
  M_log: log(y + 0,5) ~ log(lag1..3 + 0,5), log(ort3 + 0,5), log(1 + agac); Ridge (alfa 1), 352 birim,
         genisleyen pencere (yil < Y), 2012-2025
Olculer: yil ortalamasi ve havuzlanmis wMAPE, 2024 dahil/haric; ham ve dagitim.
  python src/deneyler/v3_dogrusal.py
Cikti: data/model/v2/dogrusal.csv, data/model/v2/dogrusal_katsayi.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402

warnings.simplefilter("ignore")
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
E = 0.5
OZ = ["lag1", "lag2", "lag3", "ort3", "agac_log"]
MODELLER = ["arama|secili", "arama|secili+tuik", "gecikme|ham", "mlog"]


def X(D):
    return np.c_[np.log(D[OZ[:4]].to_numpy() + E), D.agac_log.to_numpy()]


def dagitim(v, m):
    a = v.uretim_ton / v.y
    return v.groupby("yil", group_keys=False).apply(lambda g: g[m] * (a[g.index] * g.y).sum() / (a[g.index] * g[m]).sum())


def olc(v, c):
    yl = v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[c], g.uretim_ton))
    x = v[v.yil != 2024]
    return dict(yil_ort=yl.mean(), yil_ort_haric2024=yl.drop(2024).mean(),
                havuz=mt.wmape(v.y, v[c], v.uretim_ton), havuz_haric2024=mt.wmape(x.y, x[c], x.uretim_ton))


def main():
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    d = mt.panel(True)
    rows, kats = [], []
    for h in (1, 2):
        F = mt.gecikmeler(d, h, 2025).dropna(subset=OZ)
        pr = []
        for Y in range(2012, 2026):
            tr = F[(F.yil < Y) & F.y.notna()]
            te = F[(F.yil == Y) & F.il17]
            r = Ridge(alpha=1.0).fit(X(tr), np.log(tr.y + E))
            kats.append(dict(ufuk=h, yil=Y, **dict(zip(OZ + ["sabit"], np.r_[r.coef_, r.intercept_].round(4)))))
            pr.append(pd.DataFrame({"birim_id": te.birim_id, "yil": Y, "mlog": np.clip(np.exp(r.predict(X(te))) - E, 0, None)}))
        P = pd.concat(pr)
        for k in (sorted(t.kesim.unique())):
            if mt.ufuk(k) != h:
                continue
            v = t[(t.kesim == k) & (t.y > 0)].merge(P, on=["birim_id", "yil"], how="left").dropna(subset=["arama|secili", "mlog"])
            for m in MODELLER:
                if v[m].isna().all():
                    continue
                w = v.dropna(subset=[m]).copy()
                w["p"] = dagitim(w, m)
                for tur, c in (("ham", m), ("dagitim", "p")):
                    rows.append(dict(kesim=k, model=m, hata=tur, **{a: round(b, 4) for a, b in olc(w, c).items()}))
    R = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    R.to_csv(OUT / "dogrusal.csv", index=False)
    K = pd.DataFrame(kats)
    K.to_csv(OUT / "dogrusal_katsayi.csv", index=False)
    print(R.to_string(index=False))
    print(K.groupby("ufuk")[OZ + ["sabit"]].agg(["mean", "min", "max"]).round(3).T.to_string())


if __name__ == "__main__":
    main()
