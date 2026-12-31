"""
Teshis: olcum gucu, seviye/dagitim ayrisimi ve uzun ulusal seriden seviye tahmini (AR(2), rejime gore gecis).

Kayitli dogrulama tahminlerinden (data/model/dogrulama_tahminleri.csv.gz) ve FAOSTAT/TUIK ulusal serisinden calisir,
model egitmez.
  1) Yil blok bootstrap: wMAPE'nin mutlak duzey SE'si ve iki yontemin ESLESTIRILMIS fark SE'si
  2) Ulusal toplam gercege sabitlendiginde kalan hata (dagitim hatasi) ve seviye payi
  3) Ulusal seviye log-AR(2) + trend (1963..Y-1, Y-1 icin o tarihte bilinen TUIK tahmini) ile karisim, alfa 0,5 / 1
  4) Rejime gore gecis: son bilinen ulusal degisim |log| >= esik ise seviye AR(2)'den
  python src/deneyler/v2_teshis.py
Cikti: data/model/v2/teshis.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RNG = np.random.default_rng(0)
M = "arama|secili"


def yillik(v, m):
    return v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))


def boot_se(s, n=2000):
    return float(np.std([s[RNG.choice(s.index.values, len(s))].mean() for _ in range(n)]))


def ulusal():
    P = pd.read_csv(ROOT / "data/raw/fao/fao_tr_zeytin.csv").set_index("yil").uretim_ton
    t = pd.read_csv(ROOT / "data/raw/tuik_tahmin/zeytin_tahminleri.csv")
    t = t[(t.kaynak == "TÜİK") & (t.tur == "toplam")]
    s = {k: t[t.tahmin_turu == k].set_index("yil").zeytin_ton for k in ("1_tahmin", "2_tahmin", "kesin")}
    P.update(s["kesin"])
    P.loc[s["kesin"].index.max()] = s["kesin"].iloc[-1]
    return P, s


def main():
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    P, s = ulusal()
    L = np.log(P)

    def son_bilinen(Y, k):  # Y-1 ulusal uretiminin tahmin tarihinde bilinen surumu
        kaynak = s["1_tahmin"] if k == -2 else s["2_tahmin"] if k == -1 else s["kesin"]
        return kaynak.get(Y - 1, P[Y - 1])

    def ar2(Y, son):
        x = L.loc[1963:Y - 2].copy()
        x.loc[Y - 1] = np.log(son)
        yrs, z = np.array(x.index, float), x.values
        A = np.c_[np.ones(len(z) - 2), z[1:-1], z[:-2], yrs[2:]]
        c = np.linalg.lstsq(A, z[2:], rcond=None)[0]
        return float(np.exp(c @ [1, z[-1], z[-2], Y]))

    rows = []
    for k in (-2, -1, 3):
        v = t[t.kesim == k].dropna(subset=["y", M, "ort3"]).copy()
        v = v[v.y > 0]
        v["a"] = v.uretim_ton / v.y
        a = yillik(v, M)
        d = a - yillik(v, "ort3")
        rows.append(dict(kesim=k, analiz="mutlak_duzey_se", deger=round(a.mean(), 4), se=round(boot_se(a), 4)))
        rows.append(dict(kesim=k, analiz="model_eksi_ort3_eslestirilmis", deger=round(d.mean(), 4), se=round(boot_se(d), 4)))
        for m in (M, "ort3", "naive"):
            w = v.dropna(subset=[m]).copy()
            w["p"] = w.groupby("yil", group_keys=False).apply(lambda g: g[m] * (g.a * g.y).sum() / (g.a * g[m]).sum())
            rows.append(dict(kesim=k, analiz=f"dagitim_hatasi_{m}", deger=round(yillik(w, "p").mean(), 4),
                             se=round(yillik(w, m).mean(), 4)))  # se sutunu: ham hata
        for ad, kural in (("ar2_alfa0.5", 0.5), ("ar2_alfa1", 1.0), ("rejim_esik0.4", "rejim")):
            def kal(g):
                Y = g.name
                sn = son_bilinen(Y, k)
                if kural == "rejim" and abs(np.log(sn) - L[Y - 2]) < 0.4:
                    return g[M]
                hedef = ar2(Y, sn) / P[Y - 2]
                ok = g.naive.notna()
                r = (g.a[ok] * g[M][ok]).sum() / (g.a[ok] * g.naive[ok]).sum()
                return g[M] * (hedef / r) ** (1.0 if kural == "rejim" else kural)
            v["p"] = v.groupby("yil", group_keys=False).apply(kal)
            dd = yillik(v, "p") - a
            rows.append(dict(kesim=k, analiz=f"{ad}_fark", deger=round(dd.mean(), 4), se=round(boot_se(dd), 4),
                             haric2024=round(dd.drop(2024).mean(), 4), d2012_21=round(dd.loc[:2021].mean(), 4),
                             d2022_25=round(dd.loc[2022:].mean(), 4)))
    R = pd.DataFrame(rows)
    R.to_csv(ROOT / "data/model/v2/teshis.csv", index=False)
    print(R.to_string(index=False))


if __name__ == "__main__":
    main()
