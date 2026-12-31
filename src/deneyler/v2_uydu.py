"""
Model v2 deneyleri (7): Google Earth Engine zeytinlik maskeli Landsat 8/9 indeksleri (src/uydu_ozellik.py).

Varyantlar: v1 (secili model), v1 + tum uydu ozellikleri, v1 + yalniz anomaliler, v1 + yalniz onceki yaz
(meyve yuku sinyali). Landsat serisi 2015'te basladigi icin (2013-2014 indirilemedi) ozellikler 2015 oncesinde NaN;
etki ayrica 2016-2025 yillarinda raporlanir. Kabul esigi: 2024 haric yil ortalamasi wMAPE'de >= 0,005 iyilesme,
birden fazla kesimde tutarli.
  python src/deneyler/v2_uydu.py --kesim=-1,6,10
Cikti: data/model/v2/uydu_<kesim>.csv
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402
import tuik_kalibrasyon as tk  # noqa: E402
import uydu_ozellik as uo  # noqa: E402
from model_arama import kur  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
YILLAR = range(2012, 2026)


def olc(v, m, bas=2012):
    v = v[v.yil >= bas].dropna(subset=["y", m])
    yil = v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))
    s = v[v.y > 0].assign(t=lambda x: x.uretim_ton * x[m] / x.y).groupby("yil")[["uretim_ton", "t"]].sum()
    th = (s.t / s.uretim_ton - 1) * 100
    return dict(yil_ort=round(float(yil.mean()), 4), haric2024=round(float(yil.drop(2024, errors="ignore").mean()), 4),
                toplam_mutlak_pct=round(float(th.abs().mean()), 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="-1,6,10")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    OUT.mkdir(parents=True, exist_ok=True)
    for k in [int(x) for x in a.kesim.split(",")]:
        h = mt.ufuk(k)
        U = uo.ozellikler(k, "L8")
        D = mt.veri(d, G, k, 2025).merge(U, on=["birim_id", "yil"], how="left")
        D = D[D.yil >= 2006].copy()
        uy = uo.ozellik_adlari(D)
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        temel = mt.ozellik_setleri(D)[c["set"]]
        adaylar = {"v1": temel, "v1+uydu": temel + uy, "v1+uydu_an": temel + [f for f in uy if f.endswith("_an")],
                   "v1+onceki_yaz": temel + [f for f in uy if "_oyaz_" in f]}
        val = D[D.yil.isin(YILLAR) & D.il17].copy()
        sonuc = []
        for ad, feats in adaylar.items():
            pr = []
            for Y in YILLAR:
                tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
                te = D[(D.yil == Y) & D.il17]
                p = np.mean([kur({**q, "kayip": "l1"}, feats).fit(tr[feats], tr.y).predict(te[feats]) for q in ps], axis=0)
                pr.append(pd.Series(np.clip(p, 0, None), index=te.index))
            val[ad] = pd.concat(pr)
            ad_list = [ad]
            if h == 1:
                s_yil = {Y: tk.carpan(g[ad], g.lag1, g.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0])
                         for Y, g in val.groupby("yil")}
                val[ad + "+tuik"] = val[ad] * val.yil.map(s_yil)
                ad_list.append(ad + "+tuik")
            for m in ad_list:
                r = dict(kesim=k, model=m, n_uydu=len(feats) - len(temel), **olc(val, m),
                         **{f"{x}_2016": y for x, y in olc(val, m, 2016).items()})
                sonuc.append(r)
                print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(OUT / f"uydu_{k}.csv", index=False)
        print(f"kesim {k}: uydu ozellik kapsami (dogrulama 2016+) "
              f"%{val[val.yil >= 2016][uy].notna().any(axis=1).mean() * 100:.0f}", flush=True)


if __name__ == "__main__":
    main()
