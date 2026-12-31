"""
Aralik teshisi: 17 il toplaminda P5-P95 araliginin kacirdigi yillar, ulusal oynaklik kaliciligi ve oynakliga
(rejime) kosullu aralik kalibrasyonu.

Kayitli dogrulama tahminlerinden (data/model/dogrulama_tahminleri.csv.gz) ve FAOSTAT/TUIK ulusal serisinden calisir.
  A) bir-yil-disarida P5-P95 (log gercek/tahmin oranlarinin yuzdelikleri): kapsama ve kacirilan yillar
  B) |dlog P| oz-korelasyonu (1963-2025, alt donemler): oynaklik kalici mi?
  C) bilinen son ulusal degisim buyuklugu ile modelin toplam hatasi arasindaki iliski
  D) sabit, oynakliga olcekli (z = e / sigma_Y; sigma_Y = son iki bilinen |dlog P| ortalamasi) ve ikisinin genisi:
     kapsama, ortalama log genislik, Winkler skoru (alfa = 0,10)
  python src/deneyler/v3_aralik.py
Cikti: data/model/v2/aralik_teshis.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

ROOT = Path(__file__).resolve().parents[2]
KESIMLER = ((-2, "arama|secili"), (-1, "arama|secili"), (3, "arama|secili"), (6, "arama|secili+tuik"),
            (10, "arama|secili+tuik"), (11, "arama|secili+tuik"))


def ulusal():
    P = pd.read_csv(ROOT / "data/raw/fao/fao_tr_zeytin.csv").set_index("yil").uretim_ton
    t = pd.read_csv(ROOT / "data/raw/tuik_tahmin/zeytin_tahminleri.csv")
    t = t[(t.kaynak == "TÜİK") & (t.tur == "toplam")]
    s = {k: t[t.tahmin_turu == k].set_index("yil").zeytin_ton for k in ("1_tahmin", "2_tahmin", "kesin")}
    P.update(s["kesin"])
    P.loc[s["kesin"].index.max()] = s["kesin"].iloc[-1]
    return P, s


def winkler(lo, hi, x, a=0.10):
    return (hi - lo) + (2 / a) * (lo - x) * (x < lo) + (2 / a) * (x - hi) * (x > hi)


def main():
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    P, s = ulusal()
    L = np.log(P)

    def sigma(Y, k):
        son = s["1_tahmin"].get(Y - 1, P[Y - 1]) if k == -2 else s["2_tahmin"].get(Y - 1, P[Y - 1]) if k == -1 else P[Y - 1]
        return (abs(np.log(son) - L[Y - 2]) + abs(L[Y - 2] - L[Y - 3])) / 2

    a = L.diff().dropna().abs()
    print("B) |dlog P| oz-korelasyonu:")
    for bas, son in ((1963, 2025), (1963, 2003), (2004, 2025)):
        x = a.loc[bas:son]
        print(f"   {bas}-{son}: lag1 {spearmanr(x.iloc[1:], x.iloc[:-1])[0]:+.2f}, "
              f"lag2 {spearmanr(x.iloc[2:], x.iloc[:-2])[0]:+.2f} (n={len(x)})")
    rows = []
    for k, m in KESIMLER:
        v = t[t.kesim == k].dropna(subset=["y", m])
        v = v[v.y > 0]
        g = v.assign(tt=v.uretim_ton * v[m] / v.y).groupby("yil")[["uretim_ton", "tt"]].sum()
        e = np.log(g.uretim_ton / g.tt)
        sg = pd.Series({Y: sigma(Y, k) for Y in e.index})
        rho = spearmanr(sg, e.abs())[0]
        for ad in ("sabit", "oynakliga_olcekli", "ikisinin_genisi"):
            kac, gen, wk = [], [], []
            for Y in e.index:
                o = e.drop(Y)
                if ad == "sabit":
                    lo, hi = np.percentile(o, [5, 95])
                else:
                    lo, hi = np.percentile(o / sg.drop(Y), [5, 95]) * sg[Y]
                    if ad == "ikisinin_genisi":
                        l0, h0 = np.percentile(o, [5, 95])
                        lo, hi = min(lo, l0), max(hi, h0)
                gen.append(hi - lo)
                wk.append(winkler(lo, hi, e[Y]))
                if not lo <= e[Y] <= hi:
                    kac.append(Y)
            rows.append(dict(kesim=k, model=m, aralik=ad, kapsama=f"{len(e) - len(kac)}/{len(e)}",
                             ort_log_genislik=round(float(np.mean(gen)), 2), winkler=round(float(np.mean(wk)), 2),
                             kacan=" ".join(map(str, kac)), oynaklik_hata_rho=round(float(rho), 2)))
    R = pd.DataFrame(rows)
    R.to_csv(ROOT / "data/model/v2/aralik_teshis.csv", index=False)
    print(R.to_string(index=False))


if __name__ == "__main__":
    main()
