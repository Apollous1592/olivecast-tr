"""
Ramos ve dig. (2025, PLOS ONE, Jaen) yontemine benzer model, OliveCast-TR verisinde; tek degisken: dogrulama tasarimi.

Ramos ve dig.: Subat'ta (hasattan ~8 ay once) belediye uretimi; onceki yil uretimi, onceki ve mevcut kis yagisi, kis
sicakligi ve Landsat bitki ortusu indeksleri; Oracle Data Mining varsayilan SVM (Gauss cekirdek) en iyi; dogrulama
her yil disarida birakilarak (diger butun yillar, sonraki yillar dahil, egitimde); aykiri 19 belediye degerlendirme
hatasina gore cikarilmis.

Burada (1 Mart, kesim 3; kis gozlenmis):
  ozellikler: y(Y-1) [Ramos varsayimi: onceki yil uretimi biliniyor; TUIK ilce verisiyle 1 Mart'ta bilinmez,
              bu yuzden bizim modelden daha fazla bilgi], kis yagisi (Kas-Sub) Y ve Y-1, kis Tmin, kis NDVI (MODIS)
  hedef: verim (kg/agac), il17 birimlerinde degerlendirme, egitim 352 birim
  modeller: SVR (RBF, varsayilan), RandomForestRegressor (varsayilan); olcekleme yalniz egitim katmaninda
  dogrulama A: yili disarida birak (2006-2025, Y haric; gelecek yillar egitimde)
  dogrulama B: genisleyen pencere (yil < Y)
  ek: A'da degerlendirme hatasina gore en kotu 19 birimin cikarilmasi (Ramos'un aykiri ayiklamasi)
Karsilastirma: kayitli secili model (1 Mart ve 1 Haziran; 1 Haziran ayni y(Y-1) bilgisine sahip), ort3, naive t-1.
  python src/deneyler/v3_ramos.py
Cikti: data/model/v2/ramos.csv, ramos_tahmin.csv.gz
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
YILLAR = range(2012, 2026)
KESIM = 3
OZ = ["y_t1", "kis_yagis", "kis_yagis_onceki", "kis_tmin", "ndvi_kis"]
RNG = np.random.default_rng(0)


def olc(y, f, w, yil):
    e = y - f
    ym = pd.DataFrame({"y": y.to_numpy(), "f": f.to_numpy(), "w": w.to_numpy(), "yil": yil.to_numpy()})
    ym = ym.groupby("yil").apply(lambda g: mt.wmape(g.y, g.f, g.w))
    return dict(RMSE=round(float(np.sqrt((e ** 2).mean())), 3), MAE=round(float(e.abs().mean()), 3),
                R2=round(float(1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum()), 3),
                wMAPE_havuz=round(mt.wmape(y, f, w), 4), wMAPE_yil_ort=round(float(ym.mean()), 4)), ym


def modeller():
    return {"svr_rbf": lambda: make_pipeline(StandardScaler(), SVR(kernel="rbf")),
            "rf": lambda: make_pipeline(StandardScaler(), RandomForestRegressor(random_state=42, n_jobs=4))}


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    mt.GENIS = True
    mt.SECILI = mt.secili_yukle(True)
    d = mt.panel(True)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    D = mt.veri(d, G, KESIM, 2025)
    D = D[D.yil >= 2005].copy()
    lag = d[["birim_id", "yil", "y"]].assign(yil=d.yil + 1).rename(columns={"y": "y_t1"})
    D = D.merge(lag, on=["birim_id", "yil"], how="left", validate="one_to_one")
    onceki = D[["birim_id", "yil", "kis_yagis"]].assign(yil=D.yil + 1).rename(columns={"kis_yagis": "kis_yagis_onceki"})
    D = D.merge(onceki, on=["birim_id", "yil"], how="left", validate="one_to_one")
    D = D[D.yil >= 2006]
    n0 = int((D.y.notna()).sum())
    T = D.dropna(subset=OZ + ["y"])
    print(f"ozellikleri tam satir: {len(T)} / {n0} (eksik ozellikli satirlar disarida; NDVI 2003 sonrasi)")
    ev = D[D.il17 & D.yil.isin(YILLAR) & D.y.notna()]
    eksik = ev[ev[OZ].isna().any(axis=1)]
    if len(eksik) > 5:
        raise ValueError(f"degerlendirme satirlarinda {len(eksik)} eksik ozellik: {ev[OZ].isna().sum().to_dict()}")
    if len(eksik):
        print("UYARI: eksik ozellik nedeniyle degerlendirmeden cikan satirlar (butun yontemlerden):")
        print(eksik[["birim_id", "il", "yil"] + OZ].to_string(index=False))
    rows, P = [], []
    for ad, yap in modeller().items():
        for tasarim in ("yili_disarida_birak", "genisleyen_pencere"):
            pr = []
            for Y in YILLAR:
                tr = T[T.yil != Y] if tasarim == "yili_disarida_birak" else T[T.yil < Y]
                te = T[(T.yil == Y) & T.il17]
                m = yap().fit(tr[OZ], tr.y)
                pr.append(pd.DataFrame({"birim_id": te.birim_id, "yil": Y, "p": np.clip(m.predict(te[OZ]), 0, None)}))
            P.append(pd.concat(pr).assign(model=ad, tasarim=tasarim))
    P = pd.concat(P)
    P.to_csv(OUT / "ramos_tahmin.csv.gz", index=False)

    kayit = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    k6 = kayit[kayit.kesim == 6][["birim_id", "yil", "arama|secili", "ort3"]].rename(
        columns={"arama|secili": "secili_1haziran", "ort3": "ort3_h1"})
    k3 = kayit[kayit.kesim == 3][["birim_id", "yil", "arama|secili"]].rename(columns={"arama|secili": "secili_1mart"})
    E = T[T.il17 & T.yil.isin(YILLAR)][["birim_id", "il", "yil", "y", "uretim_ton", "y_t1"]]
    E = E.merge(k6, on=["birim_id", "yil"], how="inner").merge(k3, on=["birim_id", "yil"], how="inner")
    for (ad, tasarim), g in P.groupby(["model", "tasarim"]):
        E = E.merge(g[["birim_id", "yil", "p"]].rename(columns={"p": f"{ad}|{tasarim}"}), on=["birim_id", "yil"], how="left")
    bos = E[E.isna().any(axis=1)]
    if len(bos) > 5:
        raise ValueError(f"karsilastirma tablosunda eksik: {E.isna().sum()[lambda s: s > 0].to_dict()}")
    if len(bos):
        print("UYARI: karsilastirmadan cikan satirlar (kayitli dogrulamada eksik deger):")
        print(bos.to_string(index=False))
        E = E.dropna()
    print(f"ortak degerlendirme satiri: {len(E)}")
    yontemler = ["y_t1", "ort3_h1", "secili_1mart", "secili_1haziran"] + [c for c in E if "|" in c]
    yillik = {}
    for m in yontemler:
        r, ym = olc(E.y, E[m], E.uretim_ton, E.yil)
        yillik[m] = ym
        rows.append(dict(yontem=m, kume="tum birimler", **r))
    # Ramos'un aykiri ayiklamasi: degerlendirme hatasina gore en kotu 19 birim
    for m in [c for c in E if c.endswith("|yili_disarida_birak")]:
        mae_b = (E[m] - E.y).abs().groupby(E.birim_id).mean()
        cikar = mae_b.nlargest(19).index
        F = E[~E.birim_id.isin(cikar)]
        r, _ = olc(F.y, F[m], F.uretim_ton, F.yil)
        rows.append(dict(yontem=m, kume="en kotu 19 birim cikarildi", **r))
        r, _ = olc(F.y, F["secili_1haziran"], F.uretim_ton, F.yil)
        rows.append(dict(yontem="secili_1haziran", kume=f"ayni 19 birim cikarildi ({m.split('|')[0]})", **r))
    for ad in modeller():
        dd = yillik[f"{ad}|genisleyen_pencere"] - yillik[f"{ad}|yili_disarida_birak"]
        se = np.std([dd.to_numpy()[RNG.integers(0, len(dd), len(dd))].mean() for _ in range(2000)])
        print(f"{ad}: genisleyen - yili disarida birak = {dd.mean():+.4f} +- {se:.4f} (yil ort. wMAPE)")
        dd = yillik[f"{ad}|genisleyen_pencere"] - yillik["secili_1haziran"]
        se = np.std([dd.to_numpy()[RNG.integers(0, len(dd), len(dd))].mean() for _ in range(2000)])
        print(f"{ad} genisleyen - secili 1 Haziran = {dd.mean():+.4f} +- {se:.4f}, iyilesen yil {(dd < 0).sum()}/{len(dd)}")
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "ramos.csv", index=False)
    print(R.to_string(index=False))
    print(pd.DataFrame(yillik).round(3).to_string())


if __name__ == "__main__":
    main()
