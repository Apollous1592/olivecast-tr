"""
Model v2 deneyleri: hedef donusumu (olcekli hedef), periyodisite ozellikleri, capa (anchor) secimi.

v1 son testte (2023-2025) rekor verim yillarina (2022: 18,7; 2024: 22,3 kg/agac) uzanamadi: agac modelleri egitimde
gorulen hedef araliginin disina tahmin uretemez. v2 adaylari verimi bir capaya gore oran olarak tahmin eder
(tahmin = capa x exp(model)); capa duzeyi yukseldikce tahmin de yukselir.

Degerlendirme: kayan baslangicli (rolling-origin) 2012-2025, egitim yil < Y. 2023-2025 v1 sonucuna bakildiktan sonra
kullanildigi icin bu yillardaki skorlar iyimserdir (bkz. docs/Yontem.md 8b); secim olcutu once ilan edilir:
2012-2025 yil ortalamasi wMAPE.

  python src/deneyler/v2_deney.py --kesim=-1,6
Cikti: data/model/v2/deney_<kesim>.csv, deney_tahmin.csv.gz
"""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt
import ozellik_uret as oz
from model_arama import kur

ROOT = Path(__file__).resolve().parents[2]
OUT = mt.OUT / "v2"
YILLAR = range(2012, 2026)
E = 0.5


def faz_ozellikleri(D, h):
    """Iki yillik periyodisite: Y-2 ve Y-4 (ayni faz), Y-1 ve Y-3 (karsi faz), olcek ve degisim oranlari."""
    D = D.sort_values(["birim_id", "yil"]).copy()
    g = D.groupby("birim_id").y
    lag = {n: g.shift(n) for n in range(h, h + 6)}
    if h == 1:
        D["y_1"] = lag[1]
    D["y_2"], D["y_4"] = lag[2], lag[4]
    D["y_3"] = lag[3]
    son4 = pd.concat([lag[n] for n in range(h, h + 4)], axis=1)
    D["olcek4"] = son4.mean(axis=1).where(son4.notna().sum(axis=1) >= 3)
    D["faz_ort"] = D[["y_2", "y_4"]].mean(axis=1)
    D["faz_oran"] = np.log((D.faz_ort + E) / (D.olcek4 + E))
    D["son_oran"] = np.log((lag[h] + E) / (D.olcek4 + E))
    D["seviye_trend"] = np.log((son4.iloc[:, :2].mean(axis=1) + E) / (son4.iloc[:, 2:].mean(axis=1) + E))
    # il ve Turkiye faz orani (senkron var/yok yili): log(Y-2 verimi / son 4 bilinen yil ortalamasi)
    for ad, anah in (("il", ["il"]), ("tr", [])):
        v = D.dropna(subset=["uretim_ton", "agac_veren"]).groupby(anah + ["yil"])[["uretim_ton", "agac_veren"]].sum()
        s = (v.uretim_ton * 1000 / v.agac_veren.where(v.agac_veren > 0)).rename("v").reset_index()
        s = s.set_index(anah + ["yil"]).v.unstack("yil") if anah else s.set_index("yil").v.to_frame().T
        s = s.reindex(columns=range(int(D.yil.min()), int(D.yil.max()) + 1))
        sh = {n: s.shift(n, axis=1) for n in range(h, h + 4)}
        f = np.log((s.shift(2, axis=1) + E) / (sum(sh.values()) / 4 + E))
        f = f.stack().rename(f"{ad}_faz").reset_index()
        if not anah:
            f = f.drop(columns=f.columns[0])
        D = D.merge(f, on=anah + ["yil"], how="left")
    return D


ONCEKI_KAYNAK = ["cicek_yagis_an", "cicek_rad_an", "cicek_tmax_an", "cicek_don_an", "cicek_sicak30_an", "nem_cicek_an",
                 "ndvi_cicek_an", "cicek_yagis", "cicek_rad"]
ONCEKI = ["onceki_" + c for c in ONCEKI_KAYNAK]


def onceki_cicek(G, yil_max):
    """Y-1 cicek donemi (Nis-May Y-1) anomalileri; tam gozlenmis haliyle (kesim 11) hesaplanip bir yil kaydirilir.
    Kesim -2 (1 Ekim Y-1) ve sonrasinda Y-1 cicegi gozlenmis oldugundan sizinti yoktur."""
    F = oz.ozellikler(G, range(2004, yil_max + 1), 11)
    F = F[["birim_id", "yil"] + [c for c in ONCEKI_KAYNAK if c in F]].copy()
    F["yil"] += 1
    return F.rename(columns={c: "onceki_" + c for c in ONCEKI_KAYNAK})


FAZ = ["faz_ort", "faz_oran", "son_oran", "seviye_trend", "il_faz", "tr_faz", "y_2", "y_3", "y_4", "olcek4"]

CAPA = {"ham": None, "ort3": "ort3", "olcek4": "olcek4", "faz": "faz_ort"}


def tahmin(D, Y, feats, capa, ps):
    tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
    te = D[(D.yil == Y) & D.il17]
    if capa:
        tr = tr[tr[capa].notna()]
        yt = np.log((tr.y + E) / (tr[capa] + E))
    else:
        yt = tr.y
    p = np.mean([kur(q, feats).fit(tr[feats], yt).predict(te[feats]) for q in ps], axis=0)
    if capa:
        c = te[capa].fillna(te.ort3)
        p = np.exp(p) * (c + E) - E
    return pd.Series(np.clip(p, 0, None), index=te.index)


def olc(v, m):
    v = v.dropna(subset=["y", m])
    yil = v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))
    g = v[v.y > 0].assign(t=lambda x: x.uretim_ton * x[m] / x.y).groupby("yil")[["uretim_ton", "t"]].sum()
    th = (g.t / g.uretim_ton - 1) * 100
    return dict(yil_ort=round(float(yil.mean()), 4), d12_22=round(float(yil.loc[:2022].mean()), 4),
                t23_25=round(float(yil.loc[2023:].mean()), 4), toplam_mutlak_pct=round(float(th.abs().mean()), 1),
                toplam_23_25=" ".join(f"{x:+.0f}" for x in th.loc[2023:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="-1,6")
    ap.add_argument("--kayip", default="l1,l2")
    ap.add_argument("--setler", default="")
    ap.add_argument("--capa", default="ham,ort3,olcek4,faz")
    ap.add_argument("--etiket", default="")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    OUT.mkdir(parents=True, exist_ok=True)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    tum = []
    onceki = onceki_cicek(G, 2025)
    for k in [int(x) for x in a.kesim.split(",")]:
        h = mt.ufuk(k)
        D = faz_ozellikleri(mt.veri(d, G, k, 2025), h).merge(onceki, on=["birim_id", "yil"], how="left")
        D = D[D.yil >= 2006]
        setler = mt.ozellik_setleri(D)
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        temel = setler[c["set"]]
        fsets = {"v1set": temel, "v1set+faz": temel + [f for f in FAZ if f in D and f not in temel]}
        fsets["v1set+onceki"] = temel + ONCEKI
        fsets["v1set+faz+onceki"] = fsets["v1set+faz"] + ONCEKI
        if a.setler:
            fsets = {k2: v for k2, v in fsets.items() if k2 in a.setler.split(",")}
        val = D[D.yil.isin(YILLAR) & D.il17].copy()
        sonuc = []
        for c0 in ("naive", "ort3"):
            sonuc.append(dict(kesim=k, model=c0, **olc(val, c0)))
        for (fs, feats), capa, kayip in itertools.product(fsets.items(), a.capa.split(","), a.kayip.split(",")):
            ad = f"{fs}|{capa}|{kayip}"
            q = [{**p, "kayip": kayip} for p in ps]
            val[ad] = pd.concat([tahmin(D, Y, feats, CAPA[capa], q) for Y in YILLAR])
            r = dict(kesim=k, model=ad, **olc(val, ad))
            sonuc.append(r)
            print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(OUT / f"deney{a.etiket}_{k}.csv", index=False)
        tum.append(val[["birim_id", "il", "yil", "y", "uretim_ton", "naive", "ort3"]
                       + [x for x in val if "|" in x]].assign(kesim=k))
    pd.concat(tum).to_csv(OUT / f"deney{a.etiket}_tahmin.csv.gz", index=False)


if __name__ == "__main__":
    main()
