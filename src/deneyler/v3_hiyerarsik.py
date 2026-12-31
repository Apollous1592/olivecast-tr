"""
C adayi: iki asamali hiyerarsik yapi (tek degisken: il duzeyi seviye).

1. asama, il modeli: hedef log(il verimi); il verimi = il17 birimlerinin toplam uretimi / toplam meyve veren agaci.
   Dogrusal Ridge (egitim araliginin disina cikabilir). Ozellikler (en fazla 6 + sabit):
     - il faz gecikmeleri, log: Y-h, Y-h-1, Y-h-3 (h = 1: t-1, t-2, t-4; h = 2: t-2, t-3, t-5)
     - en yuksek sinyalli 3 il duzeyi hava degiskeni. Aday havuzu: secili ozellik setinin anomali (_an)
       degiskenleri ve iklim indeksleri, il icinde meyve veren agac (Y-h) agirlikli ortalama. Secim her
       dogrulama yili icin yalniz egitim yillarinda: gecikme-only Ridge artigi ile |Spearman| en yuksek 3 aday.
   Olceklendirme ve Ridge alfa'si yalniz egitim katmaninda fit edilir; alfa, egitim yillarinin son 3 yili uzerinde
   ic genisleyen pencereyle {0,1; 1; 10; 100} arasindan secilir.
2. asama, dagitim: kayitli secili model birim tahminleri (dogrulama_tahminleri.csv.gz) her il icinde tek carpanla
   olceklenir; il agirlikli ortalamasi (agirlik: Y-h meyve veren agac, tahmin aninda bilinen) il modeline esitlenir.
Degerlendirme 2012-2025, birim ve il duzeyi; TUIK kalibrasyonlu varyant (h = 1) ek satir olarak verilir.
  python src/deneyler/v3_hiyerarsik.py --kesim=6,-1
Cikti: data/model/v2/hiyerarsik_<kesim>.csv, hiyerarsik_odak_<kesim>.csv, hiyerarsik_secim_<kesim>.csv
"""
import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402
import tuik_kalibrasyon as tk  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
YILLAR = range(2012, 2026)
ALFALAR = (0.1, 1.0, 10.0, 100.0)
N_HAVA = 3
GECIKME = ["il_g1", "il_g2", "il_g4"]
INDEKS = ["nao_djf", "ea_djf", "eawr_djf", "nino_osonb"]
M = "arama|secili"
RNG = np.random.default_rng(0)


def il_serisi(d):
    v = d[d.il17].dropna(subset=["uretim_ton", "agac_veren"])
    g = v.groupby(["il", "yil"])[["uretim_ton", "agac_veren"]].sum()
    if (g.agac_veren <= 0).any():
        raise ValueError("agac sayisi sifir olan il-yil var")
    return np.log(g.uretim_ton * 1000 / g.agac_veren).rename("il_ly").reset_index()


def il_tablo(d, D, h, hava):
    s = il_serisi(d)
    o = s[["il", "yil"]].copy()
    for ad, kay in zip(GECIKME, (h, h + 1, h + 3)):
        x = s.assign(yil=s.yil + kay).rename(columns={"il_ly": ad})
        o = o.merge(x, on=["il", "yil"], how="outer")
    o = o.merge(s, on=["il", "yil"], how="left")
    u = D[D.il17 & D.agac_son.notna() & (D.agac_son > 0)]
    w = u.agac_son
    hv = u[["il", "yil"]].assign(_w=w, **{c: u[c] * w for c in hava})
    hv = hv.groupby(["il", "yil"]).sum(min_count=1)
    for c in hava:
        hv[c] = hv[c] / hv._w
    return o.merge(hv[hava].reset_index(), on=["il", "yil"], how="left")


def fit(tr, feats, alfa):
    if tr[feats + ["il_ly"]].isna().any().any():
        raise ValueError("egitim katmaninda NaN var")
    return make_pipeline(StandardScaler(), Ridge(alpha=alfa)).fit(tr[feats], tr.il_ly)


def alfa_sec(T, feats, Y):
    hata = {}
    for a in ALFALAR:
        e = []
        for Z in range(Y - 3, Y):
            tr, te = T[T.yil < Z], T[T.yil == Z]
            if tr.yil.nunique() < 3 or te.empty:
                continue
            e.append(np.abs(fit(tr, feats, a).predict(te[feats]) - te.il_ly).mean())
        hata[a] = np.mean(e) if e else np.inf
    return min(hata, key=hata.get)


def olc(y, f, w, yil):
    e = y - f
    ym = pd.DataFrame({"y": y.to_numpy(), "f": f.to_numpy(), "w": w.to_numpy(), "yil": yil.to_numpy()})
    ym = ym.groupby("yil").apply(lambda g: mt.wmape(g.y, g.f, g.w))
    return dict(RMSE=round(float(np.sqrt((e ** 2).mean())), 3), MAE=round(float(e.abs().mean()), 3),
                R2=round(float(1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum()), 3),
                wMAPE_havuz=round(mt.wmape(y, f, w), 4), wMAPE_yil_ort=round(float(ym.mean()), 4)), ym


def il_topla(v, m):
    a = v.agac_veren
    g = v.assign(_p=a * v[m], _a=a).groupby(["il", "yil"])
    gercek = g.uretim_ton.sum() * 1000 / g._a.sum()
    return gercek, g._p.sum() / g._a.sum(), g.uretim_ton.sum()


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="6,-1")
    a = ap.parse_args()
    mt.GENIS = True
    mt.SECILI = mt.secili_yukle(True)
    d = mt.panel(True)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    kayit = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    pan = pd.read_csv(ROOT / "data/processed/olive_birim_panel.csv")
    pan = pan[pan.tur == "toplam"][["birim_id", "yil", "agac_veren", "birim_adi"]]
    OUT.mkdir(parents=True, exist_ok=True)
    for k in [int(x) for x in a.kesim.split(",")]:
        h = mt.ufuk(k)
        D = mt.veri(d, G, k, 2025)
        sec = mt.ozellik_setleri(D)[mt.SECILI[k]["set"]]
        hava = [c for c in sec if c.endswith("_an")] + [c for c in INDEKS if c in sec]
        T = il_tablo(d, D, h, hava)
        T = T[T.yil >= 2006]
        il_tahmin, secim = [], []
        for Y in YILLAR:
            tr = T[(T.yil < Y) & T.il_ly.notna()].dropna(subset=GECIKME)
            te = T[T.yil == Y].dropna(subset=GECIKME)
            r = tr.il_ly - fit(tr, GECIKME, 1.0).predict(tr[GECIKME])
            # egitimde sabit (korelasyon tanimsiz) ya da az gozlemli adaylar acikca disarida birakilir
            sabit = [c for c in hava if tr[c].nunique(dropna=True) <= 1]
            puan = {c: abs(spearmanr(tr[c], r, nan_policy="omit")[0]) for c in hava
                    if c not in sabit and tr[c].notna().sum() >= 30}
            if any(np.isnan(x) for x in puan.values()):
                raise ValueError(f"{Y}: tanimsiz korelasyon: {[c for c, x in puan.items() if np.isnan(x)]}")
            secilen = sorted(puan, key=puan.get, reverse=True)[:N_HAVA]
            feats = GECIKME + secilen
            tr = tr.dropna(subset=secilen)
            if te[feats].isna().any().any():
                raise ValueError(f"{Y}: test il-yillarinda NaN ozellik: {te[feats].isna().sum()[lambda s: s > 0].to_dict()}")
            alfa = alfa_sec(tr, feats, Y)
            mdl = fit(tr, feats, alfa)
            il_tahmin.append(pd.DataFrame({"il": te.il, "yil": Y, "il_p": np.exp(mdl.predict(te[feats]))}))
            katsayi = dict(zip(feats, mdl[-1].coef_.round(3)))
            secim.append(dict(yil=Y, alfa=alfa, n_egitim=len(tr), n_aday=len(puan), sabit_aday=" ".join(sabit), **{f"hava{i + 1}": c for i, c in enumerate(secilen)},
                              katsayilar=str(katsayi)))
        S = pd.DataFrame(secim)
        S.to_csv(OUT / f"hiyerarsik_secim_{k}.csv", index=False)
        print(S[["yil", "alfa", "n_aday", "sabit_aday", "hava1", "hava2", "hava3"]].to_string(index=False))
        IP = pd.concat(il_tahmin)

        # 2. asama: dagitim (kayitli birim tahminleri, il icinde tek carpan)
        v = kayit[(kayit.kesim == k) & kayit.y.notna() & kayit.ort3.notna() & kayit[M].notna()]
        v = v.merge(D[["birim_id", "yil", "agac_son", "lag1"]], on=["birim_id", "yil"], how="left", validate="one_to_one")
        v = v.merge(pan, on=["birim_id", "yil"], how="left", validate="one_to_one").merge(IP, on=["il", "yil"], how="left")
        if v[["agac_son", "agac_veren", "il_p"]].isna().any().any():
            raise ValueError(f"birlestirmede eksik: {v[['agac_son', 'agac_veren', 'il_p']].isna().sum().to_dict()}")
        g = v.assign(_p=v.agac_son * v[M]).groupby(["il", "yil"])
        mevcut_il = g._p.sum() / g.agac_son.sum()
        v["c"] = v.set_index(["il", "yil"]).index.map(np.log(IP.set_index(["il", "yil"]).il_p / mevcut_il))
        v["hiyerarsik"] = v[M] * np.exp(v.c)
        adlar = ["ort3", M, "hiyerarsik"]
        if h == 1:
            for m in (M, "hiyerarsik"):
                s = {Y: tk.carpan(gg[m], gg.lag1, gg.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0]) for Y, gg in v.groupby("yil")}
                v[m + "+tuik"] = v[m] * v.yil.map(s)
            adlar += [M + "+tuik", "hiyerarsik+tuik"]
        rows, yillik = [], {}
        for m in adlar:
            r, ym = olc(v.y, v[m], v.uretim_ton, v.yil)
            rows.append(dict(kesim=k, duzey="birim", yontem=m, **r))
            yillik[m] = ym
            gercek, f, w = il_topla(v, m)
            r, _ = olc(gercek, f, w, pd.Series(gercek.index.get_level_values("yil"), index=gercek.index))
            rows.append(dict(kesim=k, duzey="il", yontem=m, **r))
        for m, taban in (("hiyerarsik", M), ("hiyerarsik+tuik", M + "+tuik")):
            if m in yillik:
                dd = yillik[m] - yillik[taban]
                se = np.std([dd.to_numpy()[RNG.integers(0, len(dd), len(dd))].mean() for _ in range(2000)])
                rows.append(dict(kesim=k, duzey="birim", yontem=f"{m} - {taban}", wMAPE_yil_ort=round(float(dd.mean()), 4),
                                 RMSE=np.nan, MAE=np.nan, R2=np.nan, wMAPE_havuz=round(float(se), 4)))
                print(f"{m} - {taban}: {dd.mean():+.4f} +- {se:.4f} (havuz sutunu = SE), iyilesen yil {(dd < 0).sum()}/{len(dd)}")
        R = pd.DataFrame(rows)
        R.to_csv(OUT / f"hiyerarsik_{k}.csv", index=False)
        print(R.to_string(index=False))

        # odakli hata kontrolu
        odak = []
        for m in adlar:
            gercek, f, w = il_topla(v, m)
            x = pd.DataFrame({"g": gercek, "f": f, "w": w}).reset_index()
            for Y in (2024, 2022, 2018):
                u = v[v.yil == Y]
                xi = x[x.yil == Y]
                odak.append(dict(yontem=m, kapsam=f"yil {Y}", birim_wMAPE=round(mt.wmape(u.y, u[m], u.uretim_ton), 4),
                                 il_wMAPE=round(mt.wmape(xi.g, xi.f, xi.w), 4),
                                 net_uretim_hatasi_bin_ton=round(float(((u[m] - u.y) * u.agac_veren).sum() / 1e6), 1)))
            for il in ("Aydın", "Manisa", "İzmir"):
                u = v[v.il == il]
                xi = x[x.il == il]
                odak.append(dict(yontem=m, kapsam=f"il {il}", birim_wMAPE=round(mt.wmape(u.y, u[m], u.uretim_ton), 4),
                                 il_wMAPE=round(mt.wmape(xi.g, xi.f, xi.w), 4),
                                 net_uretim_hatasi_bin_ton=round(float(((u[m] - u.y) * u.agac_veren).sum() / 1e6), 1)))
            u = v[v.birim_adi == "Manisa Akhisar"]
            odak.append(dict(yontem=m, kapsam="birim Manisa Akhisar", birim_wMAPE=round(mt.wmape(u.y, u[m], u.uretim_ton), 4),
                             il_wMAPE=np.nan, net_uretim_hatasi_bin_ton=round(float(((u[m] - u.y) * u.agac_veren).sum() / 1e6), 1)))
        O = pd.DataFrame(odak)
        O.to_csv(OUT / f"hiyerarsik_odak_{k}.csv", index=False)
        print(O.pivot(index="kapsam", columns="yontem", values="birim_wMAPE").to_string())
        print(O.pivot(index="kapsam", columns="yontem", values="il_wMAPE").to_string())


if __name__ == "__main__":
    main()
