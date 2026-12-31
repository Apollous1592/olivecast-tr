"""
Model v3 deneyi: birim "kisiligi" ozellikleri (dagitim hatasini hedefler).

Teshis (v2_teshis.py): hatanin buyuk kismi (0,315/0,358) birimler arasi dagitimda. Model birimin yalniz son 1-3
yilini goruyor. Burada, tahmin aninda bilinen yillardan (Y-h ve oncesi, genisleyen pencere) sizintisiz hesaplanan
birim ozellikleri eklenir:
  - uzun_seviye: log verimin uzun donem ortalamasi
  - genlik: yillik log degisimin standart sapmasi (var/yok dalgalanmasinin siddeti)
  - faz_duzen: ardisik yillik degisimlerin isaret degistirme orani (1 = duzenli iki yillik ritim)
  - il_goreli: birimin log verimi - ilinin agirlikli log verimi, uzun donem ortalamasi
  - son_goreli: son bilinen yilda birim / il verimi (log)
  - beklenen_faz: genlik x (+1 / -1) son degisimin tersine (duzenli ritimde beklenen yon)
Varyantlar: v1, v1+birim, v1+birim+RF toplulugu, v1+RF toplulugu. Degerlendirme 2012-2025, kesim -1/6/10,
kesim >= 6'da TUIK kalibrasyonlu; v1'e gore eslestirilmis yil blok bootstrap SE'si raporlanir.
  python src/deneyler/v3_birim.py --kesim=-1,6,10
Cikti: data/model/v2/v3_birim_<kesim>.csv
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402
import tuik_kalibrasyon as tk  # noqa: E402
from model_arama import kur  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
YILLAR = range(2012, 2026)
E = 0.5
BIRIM = ["uzun_seviye", "genlik", "faz_duzen", "il_goreli", "son_goreli", "beklenen_faz"]
RNG = np.random.default_rng(0)


def birim_ozellikleri(d, h):
    """Her (birim, Y) icin Y-h ve oncesi yillardan; d: mt.panel ciktisi (y, uretim_ton, agac_veren)."""
    d = d.sort_values(["birim_id", "yil"]).copy()
    d["ly"] = np.log(d.y + E)
    v = d.dropna(subset=["uretim_ton", "agac_veren"])
    il = v.groupby(["il", "yil"])[["uretim_ton", "agac_veren"]].sum()
    il = np.log(il.uretim_ton * 1000 / il.agac_veren.where(il.agac_veren > 0) + E).rename("il_ly").reset_index()
    d = d.merge(il, on=["il", "yil"], how="left")
    d["dly"] = d.groupby("birim_id").ly.diff()
    d["flip"] = (np.sign(d.dly) * np.sign(d.groupby("birim_id").dly.shift(1)) < 0).astype(float)
    d.loc[d.dly.isna() | d.groupby("birim_id").dly.shift(1).isna(), "flip"] = np.nan
    d["gor"] = d.ly - d.il_ly
    g = d.groupby("birim_id")
    exp = lambda s, f: s.groupby(d.birim_id).transform(lambda x: getattr(x.expanding(min_periods=3), f)())  # noqa: E731
    o = pd.DataFrame({"birim_id": d.birim_id, "yil": d.yil + h})  # Y-h satirindaki bilgi Y'ye tasinir
    o["uzun_seviye"] = exp(d.ly, "mean").values
    o["genlik"] = exp(d.dly, "std").values
    o["faz_duzen"] = exp(d.flip, "mean").values
    o["il_goreli"] = exp(d.gor, "mean").values
    o["son_goreli"] = d.gor.values
    # duzenli ritimde beklenen yon: son bilinen degisimin tersi; h=2 ise iki adim sonra ayni yon
    son = d.dly.values
    o["beklenen_faz"] = np.sign(son) * (-1 if h == 1 else 1) * o.genlik * o.faz_duzen
    return o


def yillik(v, m):
    return v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))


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
        D = mt.veri(d, G, k, 2025).merge(birim_ozellikleri(d, h), on=["birim_id", "yil"], how="left")
        D = D[D.yil >= 2006].copy()
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        temel = mt.ozellik_setleri(D)[c["set"]]
        val = D[D.yil.isin(YILLAR) & D.il17].copy()
        tahmin = {}
        for ad, feats, motor in (("v1", temel, "gbm"), ("v1+birim", temel + BIRIM, "gbm"),
                                 ("rf", temel, "rf"), ("rf+birim", temel + BIRIM, "rf")):
            pr = []
            for Y in YILLAR:
                tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
                te = D[(D.yil == Y) & D.il17]
                if motor == "rf":
                    p = RandomForestRegressor(n_estimators=300, min_samples_leaf=20, max_features=0.33, n_jobs=4,
                                              random_state=42).fit(tr[feats], tr.y).predict(te[feats])
                else:
                    p = np.mean([kur({**q, "kayip": "l1"}, feats).fit(tr[feats], tr.y).predict(te[feats]) for q in ps], axis=0)
                pr.append(pd.Series(np.clip(p, 0, None), index=te.index))
            tahmin[ad] = pd.concat(pr)
        tahmin["v1+rf"] = (tahmin["v1"] + tahmin["rf"]) / 2
        tahmin["v1+birim+rf+birim"] = (tahmin["v1+birim"] + tahmin["rf+birim"]) / 2
        for ad, p in tahmin.items():
            val[ad] = p
        adlar = list(tahmin)
        if h == 1:
            for ad in list(adlar):
                s_yil = {Y: tk.carpan(g[ad], g.lag1, g.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0])
                         for Y, g in val.groupby("yil")}
                val[ad + "+tuik"] = val[ad] * val.yil.map(s_yil)
                adlar.append(ad + "+tuik")
        sonuc = []
        for ad in adlar:
            taban = "v1+tuik" if ad.endswith("+tuik") else "v1"
            y_ad, y_t = yillik(val, ad), yillik(val, taban)
            dd = y_ad - y_t
            se = float(np.std([dd[RNG.choice(dd.index.values, len(dd))].mean() for _ in range(2000)]))
            r = dict(kesim=k, model=ad, yil_ort=round(y_ad.mean(), 4), haric2024=round(y_ad.drop(2024).mean(), 4),
                     fark=round(dd.mean(), 4), fark_se=round(se, 4), fark_haric2024=round(dd.drop(2024).mean(), 4),
                     iyilesen_yil=int((dd < 0).sum()), yil=len(dd))
            sonuc.append(r)
            print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(OUT / f"v3_birim_{k}.csv", index=False)


if __name__ == "__main__":
    main()
