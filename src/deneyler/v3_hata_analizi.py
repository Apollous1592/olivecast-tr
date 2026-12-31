"""
Hata analizi (teshis raporu; model egitmez).

Kayitli dogrulama tahminlerinden (data/model/dogrulama_tahminleri.csv.gz, 2012-2025) ve TUIK birim panelinden
(data/processed/olive_birim_panel.csv) calisir:
  1) Baseline tablosu, birim duzeyi: naive t-1, naive t-2, ort3, yalniz gecikme, secili model, + TUIK;
     RMSE, MAE, R2 (kg/agac, tum birim-yillar), havuzlanmis ve yil ortalamasi wMAPE.
  2) Ayni tablo il duzeyinde: birim tahminleri meyve veren agac sayisiyla agirlikli ortalanarak il verimine toplanir.
  3) En hatali 20 birim-yil (uretim tonu cinsinden mutlak hata, 1 Haziran, secili model) ve TUIK kayit kontrolu:
     onceki yila gore meyve veren agac sayisi ve uretimdeki degisim; |degisim| > %20 bayragi.
     Kayit (agac) sicramasi olan birim-yillarin toplam hatadaki payi, tum birim-yillardaki taban orana gore.
  4) B adayi icin ekstrapolasyon testi: kayitli oransal hedef (log verim / ort3) deneyinin tahminleri
     (data/model/v2/deney_tahmin.csv.gz) ile ham hedef, egitim araliginin disina cikan yillarda.
  python src/deneyler/v3_hata_analizi.py
Cikti: data/model/v2/hata_analizi_*.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
KESIMLER = (-1, 6, 11)
ESIK = 0.20
YONTEMLER = ["naive_t1", "naive_t2", "ort3", "gecikme|ham", "arama|secili", "arama|secili+tuik"]


def panel():
    p = pd.read_csv(ROOT / "data/processed/olive_birim_panel.csv")
    p = p[p.tur == "toplam"].sort_values(["birim_id", "yil"]).copy()
    hesap = p.uretim_ton * 1000 / p.agac_veren
    fark = (p.verim_kg_hesap - hesap).abs().max()
    if fark > 0.01:
        raise ValueError(f"verim_kg_hesap uretim/agac ile tutarsiz (en buyuk fark {fark:.4f} kg/agac)")
    g = p.groupby("birim_id")
    p["y_t1"] = g.verim_kg_hesap.shift(1)
    p["y_t2"] = g.verim_kg_hesap.shift(2)
    p["agac_onceki"] = g.agac_veren.shift(1)
    p["uretim_onceki"] = g.uretim_ton.shift(1)
    # yalniz ardisik yil varsa degisim hesaplanir
    ardisik = g.yil.diff() == 1
    p["agac_degisim"] = (p.agac_veren / p.agac_onceki - 1).where(ardisik)
    p["uretim_degisim"] = (p.uretim_ton / p.uretim_onceki - 1).where(ardisik)
    return p[["birim_id", "birim_adi", "yil", "agac_veren", "y_t1", "y_t2", "agac_degisim", "uretim_degisim",
              "bayrak_agac_sicrama"]]


def olcutler(y, f, w, yil):
    m = y.notna() & f.notna()
    y, f, w, yil = y[m], f[m], w[m], yil[m]
    e = y - f
    yil_ort = pd.DataFrame({"y": y.to_numpy(), "f": f.to_numpy(), "w": w.to_numpy(), "yil": yil.to_numpy()}).groupby("yil").apply(
        lambda g: mt.wmape(g.y, g.f, g.w)).mean()
    return dict(n=int(m.sum()), RMSE=round(float(np.sqrt((e ** 2).mean())), 3), MAE=round(float(e.abs().mean()), 3),
                R2=round(float(1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum()), 3),
                wMAPE_havuz=round(mt.wmape(y, f, w), 4), wMAPE_yil_ort=round(float(yil_ort), 4))


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    OUT.mkdir(parents=True, exist_ok=True)
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    P = panel()
    n0 = len(t)
    t = t.merge(P, on=["birim_id", "yil"], how="left", validate="many_to_one")
    if len(t) != n0:
        raise ValueError("panel birlestirmesi satir sayisini degistirdi")
    eksik = t.agac_veren.isna() & t.y.notna()
    if eksik.any():
        raise ValueError(f"{eksik.sum()} dogrulama satirinin panelde agac sayisi yok")
    # naive: tahmin aninda bilinen en son yil (h=2 kesimlerinde t-1 bilinmez)
    t["naive_t1"] = np.where(t.kesim.map(mt.ufuk) == 1, t.y_t1, np.nan)
    t["naive_t2"] = t.y_t2
    sizinti = (t.kesim.map(mt.ufuk) == 2) & t.naive.notna() & t.y_t2.notna() & ((t.naive - t.y_t2).abs() > 1e-6)
    if sizinti.any():
        raise ValueError("h=2 kesiminde kayitli naive, Y-2 verimine esit degil")

    # 1-2) baseline tablolari, birim ve il duzeyi
    rows = []
    for k in KESIMLER:
        v = t[(t.kesim == k) & t.y.notna() & t.ort3.notna() & t["arama|secili"].notna()].copy()
        for m in YONTEMLER:
            if m not in v or v[m].isna().all():
                continue
            rows.append(dict(kesim=k, duzey="birim", yontem=m, **olcutler(v.y, v[m], v.uretim_ton, v.yil)))
        a = v.agac_veren
        il = v.assign(**{f"_{m}": a * v[m] for m in YONTEMLER if m in v}, _a=a)
        il = il.groupby(["il", "yil"])
        gercek = il.uretim_ton.sum() * 1000 / il._a.sum()
        uretim = il.uretim_ton.sum()
        for m in YONTEMLER:
            if m not in v or v[m].isna().all():
                continue
            # il tahmini yalniz tum birimlerinde tahmin olan il-yillar icin (eksik birim il toplamini bozmasin)
            tam = v.groupby(["il", "yil"])[m].apply(lambda s: s.notna().all())
            f = (il[f"_{m}"].sum() / il._a.sum()).where(tam)
            yil = pd.Series(gercek.index.get_level_values("yil"), index=gercek.index)
            rows.append(dict(kesim=k, duzey="il", yontem=m, **olcutler(gercek, f, uretim, yil)))
    B = pd.DataFrame(rows)
    B.to_csv(OUT / "hata_analizi_baseline.csv", index=False)
    print(B.to_string(index=False))

    # 3) en hatali 20 birim-yil ve kayit kontrolu (1 Haziran, secili model, TUIK oncesi)
    v = t[(t.kesim == 6) & t.y.notna() & t["arama|secili"].notna()].copy()
    v["hata_kg"] = v["arama|secili"] - v.y
    v["hata_ton"] = v.hata_kg * v.agac_veren / 1000
    v["hata_ton_tuik"] = (v["arama|secili+tuik"] - v.y) * v.agac_veren / 1000
    v["agac_sicrama"] = v.agac_degisim.abs() > ESIK
    v["uretim_sicrama"] = v.uretim_degisim.abs() > ESIK
    v["tur"] = np.select([v.agac_sicrama, v.uretim_sicrama], ["kayit (agac)", "tarimsal (verim)"], "normal")
    en = v.reindex(v.hata_ton.abs().sort_values(ascending=False).index).head(20)
    kol = ["birim_adi", "il", "yil", "y", "y_t1", "arama|secili", "hata_ton", "hata_ton_tuik", "agac_degisim",
           "uretim_degisim", "bayrak_agac_sicrama", "tur"]
    en[kol].round(3).to_csv(OUT / "hata_analizi_en_hatali.csv", index=False)
    print(en[kol].round(2).to_string(index=False))
    toplam = v.hata_ton.abs().sum()
    ozet = []
    for ad, s in (("tum", v), ("en_hatali_20", en)):
        for tur in ("kayit (agac)", "tarimsal (verim)", "normal"):
            x = s[s.tur == tur]
            ozet.append(dict(kume=ad, tur=tur, birim_yil_payi=round(len(x) / len(s), 3),
                             mutlak_hata_payi=round(x.hata_ton.abs().sum() / s.hata_ton.abs().sum(), 3)))
    ozet.append(dict(kume="en_hatali_20", tur="toplam hata icindeki pay", birim_yil_payi=round(20 / len(v), 3),
                     mutlak_hata_payi=round(en.hata_ton.abs().sum() / toplam, 3)))
    O = pd.DataFrame(ozet)
    O.to_csv(OUT / "hata_analizi_kayit.csv", index=False)
    print(O.to_string(index=False))
    yil = v.groupby("yil").hata_ton.agg(net="sum", mutlak=lambda s: s.abs().sum()).div(1000).round(1)
    il = v.groupby("il").hata_ton.agg(net="sum", mutlak=lambda s: s.abs().sum()).div(1000).round(1)
    print("yil (bin ton):", yil.sort_values("mutlak", ascending=False).head(5).to_dict("index"))
    print("il (bin ton):", il.sort_values("mutlak", ascending=False).head(5).to_dict("index"))

    # 4) B adayi: oransal hedefin ekstrapolasyon davranisi (kayitli v2 deneyi, 1 Haziran)
    D = pd.read_csv(ROOT / "data/model/v2/deney_tahmin.csv.gz")
    D = D[(D.kesim == 6) & D.y.notna()].copy()
    ust = {Y: D[D.yil < Y].y.quantile(0.99) for Y in sorted(D.yil.unique())}
    D["aralik_disi"] = D.y > D.yil.map(ust)
    eks = []
    for m in ("v1set|ham|l1", "v1set|ort3|l1", "ort3"):
        for ad, s in (("aralik_ici", D[~D.aralik_disi]), ("aralik_disi", D[D.aralik_disi])):
            e = s[m] - s.y
            eks.append(dict(yontem=m, kume=ad, n=len(s), ort_hata_kg=round(float(e.mean()), 2),
                            MAE=round(float(e.abs().mean()), 2), wMAPE=round(mt.wmape(s.y, s[m], s.uretim_ton), 4)))
    E = pd.DataFrame(eks)
    E.to_csv(OUT / "hata_analizi_ekstrapolasyon.csv", index=False)
    print(E.to_string(index=False))


if __name__ == "__main__":
    main()
