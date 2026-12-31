"""
Conformal tahmin araliklari, kronolojik ve sizintisiz (model egitmez; kayitli dogrulama tahminlerinden).

Girdi: data/model/dogrulama_tahminleri.csv.gz (2012-2025, 123 birim; her Y yili icin model yalniz Y'den onceki
yillarla egitilmistir) ve data/processed/olive_birim_panel.csv (birimin gecmis verimleri, olcek icin).
Kesimler: 1 Haziran (kesim 6, TUIK'siz secili model) ve 1 Kasim (kesim 11, secili model + TUIK 2. tahmin).
Ikisi de h = 1: Y-1 verimi tahmin aninda bilinir.

Her test yili t icin kalibrasyon yalniz t'den onceki dogrulama yillarinin artiklarini kullanir (en az MIN_KAL yil);
test yillari 2015-2025. Yontemler (artik r = y - f, kg/agac):
  gauss       : f +- z * sigma, sigma = gecmis artiklarin RMS'i (sifir ortalamali normal)
  conformal   : genisleyen pencere split conformal, f +- q;  q = |r|'nin ceil((n+1)(1-a))/n kuantili
  olcekli     : olcek-normalize (locally weighted) conformal, skor |r| / s_u, aralik f +- q * s_u(t).
                s_u(t) = birimin t-1'e kadarki (yalniz tahmin aninda bilinen) verimlerinin olcekli MAD'i
                (1,4826 * MAD); alt taban o yil birimler arasi s'nin 10. yuzdeligi; 3'ten az bilinen yili olan
                birime o yilin birimler arasi medyan olcegi verilir. Kalibrasyon skorlari da
                her kalibrasyon yili s icin s_u(s) ile, yani o an bilinen veriyle normalize edilir.
  olcekli_fark: (SONRADAN EKLENDI, Akhisar teshisinden sonra) olcekli ile ayni, ama s_u(t) = birimin t-1'e
                kadarki ardisik yil farklarinin medyani, medyan |y_s - y_(s-1)| (alternans genligi); ayni taban
                ve 3'ten az fark varsa medyan kurali. Seviye MAD'i uzun bir duz donemden sonra sert salinima
                giren birimlerde (Akhisar 2010-2017 duz, 2018 sonrasi var/yok) oynakligi kucuk gosterir.
  olcekli_aci : olcekli skorlar uzerinde Adaptive Conformal Inference (Gibbs ve Candes 2021), yillik toplu
                guncelleme a_{t+1} = a_t + GAMMA * (a - kacirma_orani_t), a_t [0,005; 0,5] araliginda kirpilir.
Alt sinirlar 0'a kirpilir; genislik ve Winkler kirpilmis aralikla hesaplanir.
Olcutler: kapsam (genel, yil bazinda en dusuk / en yuksek, 2024), ortalama genislik, Winkler skoru,
  birim gruplari (Manisa Akhisar, Aydin, Manisa, Izmir, diger) ve birim olcegi tercilleri.
  python src/deneyler/v3_conformal.py
Cikti: data/model/v2/conformal_{ozet,yil,grup}.csv, conformal_aralik.csv.gz
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
KESIMLER = {6: ("1 Haziran", "arama|secili"), 11: ("1 Kasim", "arama|secili+tuik")}
H = 1  # iki kesimde de Y-1 verimi bilinir
SEVIYELER = (0.80, 0.90)
MIN_KAL = 3  # en az 3 kalibrasyon yili: test 2015-2025
GAMMA = 0.10  # ACI adimi (onceden secildi, ayarlanmadi)
TABAN_YUZDELIK = 10
AKHISAR = "K1118"
YONTEMLER = ("gauss", "conformal", "olcekli", "olcekli_aci", "olcekli_fark")


def cq(x, seviye):
    """Sonlu orneklem duzeltmeli conformal kuantil; seviye > 1 olursa en buyuk deger."""
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    k = math.ceil((n + 1) * min(seviye, 1.0))
    return x[min(k, n) - 1]


def _tabanli(s, n, birimler):
    """3'ten az gozlemli birime birimler arasi medyan; sonra 10. yuzdelik alt taban."""
    s = s.reindex(birimler).where(n.reindex(birimler).fillna(0) >= 3)
    taban = np.nanpercentile(s, TABAN_YUZDELIK)
    return s, np.maximum(s.fillna(s.median()).to_numpy(), taban)


def olcek_tablosu(panel, birimler, yillar):
    """(birim, t) -> s_u(t), yalniz yil <= t - H verimleriyle: olcekli MAD (olcek) ve medyan |dy| (olcek_fark)."""
    panel = panel.sort_values(["birim_id", "yil"])
    rows = []
    for t in yillar:
        x = panel[panel.yil <= t - H]
        g = x.groupby("birim_id")
        sapma = (x.verim_kg_hesap - g.verim_kg_hesap.transform("median")).abs()
        ham, olcek = _tabanli(1.4826 * sapma.groupby(x.birim_id).median(), g.size(), birimler)
        d = g.verim_kg_hesap.diff().abs().where(g.yil.diff() == 1).dropna()
        _, fark = _tabanli(d.groupby(x.loc[d.index, "birim_id"]).median(), d.groupby(x.loc[d.index, "birim_id"]).size(),
                           birimler)
        rows.append(pd.DataFrame({"birim_id": birimler, "yil": t, "olcek_ham": ham.to_numpy(), "olcek": olcek,
                                  "olcek_fark": fark, "olcek_son_yil": g.yil.max().reindex(birimler).to_numpy()}))
    S = pd.concat(rows, ignore_index=True)
    assert (S.olcek_son_yil.isna() | (S.olcek_son_yil <= S.yil - H)).all(), "olcek gelecekteki verimi kullaniyor"
    for c in ("olcek", "olcek_fark"):
        assert S[c].notna().all() and (S[c] > 0).all() and np.isfinite(S[c]).all(), f"{c} NaN/0"
    return S


def winkler(lo, hi, y, a):
    return (hi - lo) + (2 / a) * (lo - y) * (y < lo) + (2 / a) * (y - hi) * (y > hi)


def aralik_uret(v):
    """v: bir kesimin satirlari (y, f, olcek). Her test yili icin yalniz gecmis yillarla aralik kurar."""
    yillar = sorted(v.yil.unique())
    testler = yillar[MIN_KAL:]
    out = []
    for seviye in SEVIYELER:
        a = 1 - seviye
        a_aci = a
        for t in testler:
            kal = v[v.yil < t]
            te = v[v.yil == t].copy()
            # sizinti kontrolleri
            assert len(kal) and kal.yil.max() < t and kal.yil.nunique() >= MIN_KAL
            assert not set(kal.index) & set(te.index)
            r = kal.y - kal.f
            sk = (r.abs() / kal.olcek).to_numpy()
            skf = (r.abs() / kal.olcek_fark).to_numpy()
            sigma = float(np.sqrt((r ** 2).mean()))
            q = {"gauss": norm.ppf(1 - a / 2) * sigma, "conformal": cq(r.abs(), seviye)}
            yari = {"gauss": np.full(len(te), q["gauss"]), "conformal": np.full(len(te), q["conformal"]),
                    "olcekli": cq(sk, seviye) * te.olcek.to_numpy(),
                    "olcekli_aci": cq(sk, 1 - a_aci) * te.olcek.to_numpy(),
                    "olcekli_fark": cq(skf, seviye) * te.olcek_fark.to_numpy()}
            for m in YONTEMLER:
                lo = np.maximum(te.f.to_numpy() - yari[m], 0.0)
                hi = te.f.to_numpy() + yari[m]
                out.append(te.assign(seviye=seviye, yontem=m, alt=lo, ust=hi,
                                     a_kullanilan=(a_aci if m == "olcekli_aci" else a)))
            # ACI: t yilinin sonucu gorulduktan sonra bir sonraki yil icin guncellenir
            hi_aci = te.f.to_numpy() + yari["olcekli_aci"]
            lo_aci = np.maximum(te.f.to_numpy() - yari["olcekli_aci"], 0.0)
            kacirma = float(((te.y < lo_aci) | (te.y > hi_aci)).mean())
            a_aci = float(np.clip(a_aci + GAMMA * (a - kacirma), 0.005, 0.5))
    A = pd.concat(out, ignore_index=True)
    A["kapsadi"] = (A.y >= A.alt) & (A.y <= A.ust)
    A["genislik"] = A.ust - A.alt
    A["winkler"] = winkler(A.alt, A.ust, A.y, 1 - A.seviye)
    kol = ["y", "f", "alt", "ust", "genislik", "winkler", "olcek", "olcek_fark"]
    assert A[kol].notna().all().all(), "aralikta NaN"
    assert (A.alt >= 0).all() and (A.alt <= A.ust).all()
    return A


def grup(A):
    g = np.select([A.birim_id == AKHISAR, A.il == "Aydın", A.il == "Manisa", A.il == "İzmir"],
                  ["Manisa Akhisar", "Aydın", "Manisa (Akhisar hariç)", "İzmir"], "Diğer")
    return pd.Series(g, index=A.index)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    p = pd.read_csv(ROOT / "data/processed/olive_birim_panel.csv")
    p = p[p.tur == "toplam"][["birim_id", "yil", "verim_kg_hesap"]].dropna().reset_index(drop=True)
    birimler = sorted(t.birim_id.unique())
    S = olcek_tablosu(p, birimler, sorted(t.yil.unique()))
    sonuc = []
    for k, (ad, m) in KESIMLER.items():
        v = t[t.kesim == k][["birim_id", "il", "yil", "y", "uretim_ton", m]].rename(columns={m: "f"})
        assert v.y.notna().all() and v.f.notna().all(), f"{ad}: y/f NaN"
        assert not v.duplicated(["birim_id", "yil"]).any()
        n0 = len(v)
        v = v.merge(S[["birim_id", "yil", "olcek", "olcek_ham", "olcek_fark"]], on=["birim_id", "yil"], how="left", validate="one_to_one")
        assert len(v) == n0 and v.olcek.notna().all()
        A = aralik_uret(v)
        A.insert(0, "kesim", ad)
        sonuc.append(A)
    A = pd.concat(sonuc, ignore_index=True)
    A["grup"] = grup(A)
    # birim olcegi tercilleri (test yilindaki ham olcege gore, kesim ve seviye icinde)
    A["olcek_tercil"] = A.groupby(["kesim", "seviye", "yontem", "yil"]).olcek_ham.transform(
        lambda s: pd.qcut(s.rank(method="first"), 3, labels=["dusuk", "orta", "yuksek"]))

    anahtar = ["kesim", "seviye", "yontem"]
    yil = A.groupby(anahtar + ["yil"]).agg(kapsam=("kapsadi", "mean"), genislik=("genislik", "mean"),
                                           winkler=("winkler", "mean")).reset_index()
    birim_kapsam = A.groupby(anahtar + ["birim_id"]).kapsadi.mean()
    ozet = A.groupby(anahtar).apply(lambda g: pd.Series({
        "n": len(g), "yil_sayisi": g.yil.nunique(),
        "kapsam": g.kapsadi.mean(),
        "kapsam_uretim_agirlikli": np.average(g.kapsadi, weights=g.uretim_ton),
        "genislik_ort": g.genislik.mean(), "winkler_ort": g.winkler.mean()}), include_groups=False).reset_index()
    yk = yil.groupby(anahtar).agg(yil_kapsam_min=("kapsam", "min"), yil_kapsam_max=("kapsam", "max")).reset_index()
    y24 = yil[yil.yil == 2024].set_index(anahtar)[["kapsam", "winkler"]].add_suffix("_2024").reset_index()
    # birim bazinda kapsamin yayilimi ve nominalin 0,2 altinda kalan birimlerin payi
    bk = birim_kapsam.reset_index()
    bk["dusuk"] = bk.kapsadi < bk.seviye - 0.2
    bk = bk.groupby(anahtar).agg(birim_kapsam_std=("kapsadi", "std"),
                                 birim_kapsam_dusuk_pay=("dusuk", "mean")).reset_index()
    ozet = ozet.merge(yk, on=anahtar).merge(y24, on=anahtar).merge(bk, on=anahtar)
    gr = A.groupby(anahtar + ["grup"]).agg(n=("kapsadi", "size"), kapsam=("kapsadi", "mean"),
                                           genislik=("genislik", "mean"), winkler=("winkler", "mean")).reset_index()
    tr = A.groupby(anahtar + ["olcek_tercil"], observed=True).agg(
        n=("kapsadi", "size"), kapsam=("kapsadi", "mean"), genislik=("genislik", "mean"),
        winkler=("winkler", "mean")).reset_index().rename(columns={"olcek_tercil": "grup"})
    tr["grup"] = "olcek " + tr.grup.astype(str)
    gr = pd.concat([gr, tr], ignore_index=True)
    for d in (ozet, yil, gr):
        assert d.drop(columns=[c for c in d if c.endswith("_2024")]).notna().all().all(), "ozette NaN"

    ozet.round(4).to_csv(OUT / "conformal_ozet.csv", index=False)
    yil.round(4).to_csv(OUT / "conformal_yil.csv", index=False)
    gr.round(4).to_csv(OUT / "conformal_grup.csv", index=False)
    A[["kesim", "seviye", "yontem", "birim_id", "il", "yil", "y", "f", "olcek", "olcek_fark", "alt", "ust", "kapsadi",
       "winkler", "a_kullanilan"]].round(4).to_csv(OUT / "conformal_aralik.csv.gz", index=False)

    pd.set_option("display.width", 250)
    print("Test yillari:", sorted(int(y) for y in A.yil.unique()), " sizinti ve NaN kontrolleri gecti")
    print(ozet.round(3).to_string(index=False))
    print()
    print(gr.pivot_table(index=["kesim", "seviye", "grup"], columns="yontem", values=["kapsam", "genislik"]).round(2).to_string())
    print()
    aci = A[A.yontem == "olcekli_aci"].groupby(["kesim", "seviye", "yil"]).a_kullanilan.first().unstack("yil").round(3)
    print("ACI a_t:\n", aci.to_string())


if __name__ == "__main__":
    main()
