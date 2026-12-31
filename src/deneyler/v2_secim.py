"""
Model v2 deneyleri (6): ozellik secimi, duzenlilestirme, uc yil agirligi, genc agac payi, bagil nem, Random Forest.

  - cekirdek_min: gecikmeler + kis soguklamasi + ciceklenme sicakligi (diger tum hava degiskenleri cikarilir)
  - cekirdek_genis: cekirdek_min + yaz kuraklik/sicak + kis/ciceklenme/sonbahar yagisi
  - siki: secili parametrelerle daha sığ agaclar ve daha buyuk yapraklar
  - uc_agirlik: egitimde |log(verim / ort3)| buyuk yillara daha yuksek agirlik (1 + |sapma|)
  - genc: meyve vermeyen agac payi ve meyve veren agac sayisindaki 2 yillik buyume (Y-h'de bilinen)
  - rh: NASA POWER bagil nem (kis, ciceklenme, yaz, onceki ciceklenme); donem kesimden once bitmediyse NaN
  - rf: Random Forest (scikit-learn), secili ozellik setiyle

Degerlendirme: rolling-origin 2012-2025; kesim >= 5'te TUIK kalibrasyonlu sonuc da raporlanir. Kabul esigi:
2024 haric yil ortalamasi wMAPE'de >= 0,005 iyilesme, birden fazla kesimde tutarli.
  python src/deneyler/v2_secim.py --kesim=-1,6,10
Cikti: data/model/v2/secim_<kesim>.csv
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
CEKIRDEK = ["kis_soguksaat", "kis_alti7", "cicek_tmax", "cicek_sicak30"]
GENIS_EK = ["yaz_suacigi", "yaz_sicak35", "kis_yagis", "cicek_yagis", "sonb_yagis"]
GENC = ["genc_pay", "agac_buyume"]
RH = ["kis_rh", "cicek_rh", "yaz_rh", "onceki_cicek_rh", "kis_rh_an", "cicek_rh_an", "yaz_rh_an", "onceki_cicek_rh_an"]
# donem: (ay indeksleri m, bilinmesi icin gereken en kucuk kesim)
RH_DONEM = {"kis_rh": (range(-1, 3), 3), "cicek_rh": (range(4, 6), 6), "yaz_rh": (range(6, 9), 9),
            "onceki_cicek_rh": (range(-8, -6), -2)}


def genc_ozellikleri(h):
    p = pd.read_csv(ROOT / "data/processed/olive_birim_panel.csv")
    p = p[p.tur == "toplam"].sort_values(["birim_id", "yil"])
    g = p.groupby("birim_id")
    pay = (p.agac_vermeyen / p.agac_toplam.where(p.agac_toplam > 0))
    p["genc_pay"] = pay.groupby(p.birim_id).shift(h)
    p["agac_buyume"] = np.log((g.agac_veren.shift(h) + 1) / (g.agac_veren.shift(h + 2) + 1))
    return p[["birim_id", "yil"] + GENC]


def rh_ozellikleri(kesim):
    from nasa_power_indir import gunluk_oku
    g = gunluk_oku(ROOT / "data/weather/nasa_power_gunluk", usecols=["birim_id", "tarih", "RH2M"])
    t = pd.to_datetime(g.tarih)
    a = g.assign(yil=t.dt.year, ay=t.dt.month).groupby(["birim_id", "yil", "ay"]).RH2M.mean().reset_index()
    out = None
    for ad, (ms, gerekli) in RH_DONEM.items():
        parca = []
        for m in ms:
            y_off, ay = (m - 1) // 12, (m - 1) % 12 + 1
            parca.append(a[a.ay == ay].assign(hedef=lambda x, o=y_off: x.yil - o))
        s = pd.concat(parca).groupby(["birim_id", "hedef"]).RH2M.agg(["mean", "count"])
        s = s[s["count"] == len(ms)]["mean"].rename(ad).reset_index().rename(columns={"hedef": "yil"})
        s = s.sort_values(["birim_id", "yil"])
        onceki = s.groupby("birim_id")[ad].transform(lambda x: x.shift(1).expanding().mean())
        s[ad + "_an"] = s[ad] - onceki
        if kesim < gerekli:  # donem tahmin tarihinde henuz bitmemis
            s[[ad, ad + "_an"]] = np.nan
        out = s if out is None else out.merge(s, on=["birim_id", "yil"], how="outer")
    return out


def olc(v, m):
    v = v.dropna(subset=["y", m])
    yil = v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))
    s = v[v.y > 0].assign(t=lambda x: x.uretim_ton * x[m] / x.y).groupby("yil")[["uretim_ton", "t"]].sum()
    th = (s.t / s.uretim_ton - 1) * 100
    return dict(yil_ort=round(float(yil.mean()), 4), haric2024=round(float(yil.drop(2024, errors="ignore").mean()), 4),
                t23_25=round(float(yil.loc[2023:].mean()), 4), toplam_mutlak_pct=round(float(th.abs().mean()), 1),
                toplam_23_25=" ".join(f"{x:+.0f}" for x in th.loc[2023:]))


def siki(p):
    q = dict(p)
    if "max_depth" in q:
        q["max_depth"] = max(2, int(q["max_depth"]) - 1)
        q["min_child_weight"] = float(q.get("min_child_weight", 1)) * 3
    if "max_leaf_nodes" in q:
        q["max_leaf_nodes"] = max(7, int(q["max_leaf_nodes"]) // 2)
        q["min_samples_leaf"] = int(q.get("min_samples_leaf", 20)) * 3
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="-1,6,10")
    ap.add_argument("--yalniz", default="", help="virgulle model adlari (orn. v1,rf); bos = hepsi")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    OUT.mkdir(parents=True, exist_ok=True)
    for k in [int(x) for x in a.kesim.split(",")]:
        h = mt.ufuk(k)
        D = mt.veri(d, G, k, 2025).merge(genc_ozellikleri(h), on=["birim_id", "yil"], how="left") \
            .merge(rh_ozellikleri(k), on=["birim_id", "yil"], how="left")
        D = D[D.yil >= 2006].copy()
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        temel = mt.ozellik_setleri(D)[c["set"]]
        an = lambda fs: [x for f in fs for x in (f, f + "_an") if x in D]  # noqa: E731
        rh = [f for f in RH if D[f].notna().any()]
        adaylar = {"v1": (temel, ps, None), "cekirdek_min": (mt.TEMEL + an(CEKIRDEK), ps, None),
                   "cekirdek_genis": (mt.TEMEL + an(CEKIRDEK + GENIS_EK), ps, None),
                   "siki": (temel, [siki(p) for p in ps], None), "uc_agirlik": (temel, ps, "uc"),
                   "genc": (temel + GENC, ps, None), "rh": (temel + rh, ps, None),
                   "genc+rh": (temel + GENC + rh, ps, None), "rf": (temel, "rf", None)}
        if a.yalniz:
            adaylar = {k2: v for k2, v in adaylar.items() if k2 in a.yalniz.split(",")}
        val = D[D.yil.isin(YILLAR) & D.il17].copy()
        sonuc = [dict(kesim=k, model=m, **olc(val, m)) for m in ("naive", "ort3")]
        for ad, (feats, par, agirlik) in adaylar.items():
            pr = []
            for Y in YILLAR:
                tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
                te = D[(D.yil == Y) & D.il17]
                w = (1 + np.abs(np.log((tr.y + E) / (tr.ort3 + E)))).to_numpy() if agirlik == "uc" else None
                if par == "rf":
                    m = RandomForestRegressor(n_estimators=300, min_samples_leaf=20, max_features=0.33, n_jobs=4,
                                              random_state=42).fit(tr[feats], tr.y)
                    p = m.predict(te[feats])
                else:
                    p = np.mean([kur({**q, "kayip": "l1"}, feats).fit(tr[feats], tr.y, sample_weight=w)
                                 .predict(te[feats]) for q in par], axis=0)
                pr.append(pd.Series(np.clip(p, 0, None), index=te.index))
            val[ad] = pd.concat(pr)
            ad_list = [ad]
            if h == 1:
                s_yil = {Y: tk.carpan(g[ad], g.lag1, g.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0])
                         for Y, g in val.groupby("yil")}
                val[ad + "+tuik"] = val[ad] * val.yil.map(s_yil)
                ad_list.append(ad + "+tuik")
            for m in ad_list:
                r = dict(kesim=k, model=m, n_ozellik=len(feats), **olc(val, m))
                sonuc.append(r)
                print(r, flush=True)
        if "v1" in val and "rf" in val:  # topluluk: XGBoost/HGB secili model + Random Forest ortalamasi
            val["v1_rf"] = (val["v1"] + val["rf"]) / 2
            ad_list = ["v1_rf"]
            if h == 1:
                s_yil = {Y: tk.carpan(g["v1_rf"], g.lag1, g.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0])
                         for Y, g in val.groupby("yil")}
                val["v1_rf+tuik"] = val["v1_rf"] * val.yil.map(s_yil)
                ad_list.append("v1_rf+tuik")
            for m in ad_list:
                r = dict(kesim=k, model=m, n_ozellik=len(temel), **olc(val, m))
                sonuc.append(r)
                print(r, flush=True)
        ek = f"_{a.yalniz.replace(',', '_')}" if a.yalniz else ""
        pd.DataFrame(sonuc).to_csv(OUT / f"secim{ek}_{k}.csv", index=False)


if __name__ == "__main__":
    main()
