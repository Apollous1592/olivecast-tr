"""
Ilce sinir degisikliklerini 'eski sinira toplama' yontemiyle esler ve birim paneli uretir.

Girdi : tuik_zeytin_cikti/olive_panel.csv   (tuik_medas_duzenle.py ciktisi)
Cikti : tuik_zeytin_cikti/ilce_eslesme.csv        her ilce kodu -> birim_id, birim_adi
        tuik_zeytin_cikti/olive_birim_panel.csv   tur(yaglik/sofralik/toplam) x birim x yil
        tuik_zeytin_cikti/kirilma_raporu.txt      esleme sonrasi sureklilik denetimi
        olive_medas.sqlite icine ayni tablolar

Yontem: sinir degisikliginde yeni ilcelerin agac sayisi ve uretimi eski ilce (ve
degisimden etkilenen komsu) ile toplanir; verim = uretim / meyve veren agac yeniden hesaplanir.
Gruplar, kirilma yilinda toplam agac sayisinin surekliligi test edilerek secilmistir
(rapordaki 'oran' sutunu 1'e yakin olmalidir).
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent / "tuik_zeytin_cikti"

# birim_adi: ilce kodlari (TUIK/MEDAS kodu)
GRUPLAR = {
    "Aydin Merkez-Efeler": [1159, 2076],
    "Hatay Antakya-Iskenderun": [1383, 2080, 2081, 2082, 2083, 1413],
    "Mugla Mentese-Fethiye": [1532, 2089, 2090, 1331],
    "Manisa Merkez (Sehzadeler-Yunusemre)": [1513, 2086, 2087],
    "Antalya Merkez (Muratpasa-Kepez-Konyaalti-Aksu-Dosemealti)": [1138, 2035, 2036, 2037, 2038, 2039],
    "Mersin Merkez (Akdeniz-Mezitli-Toroslar-Yenisehir)": [1402, 2064, 2065, 2066, 2067],
    "Adana Seyhan-Yuregir-Saricam-Cukurova": [1104, 1748, 2032, 2033],
    "Denizli Merkez-Pamukkale": [1271, 2079, 1871],
    "Kahramanmaras Merkez": [1515, 2084, 2085],
    "Sanliurfa Merkez": [1702, 2091, 2092, 2093],
    "Mardin Merkez": [1516, 2088],
    "Izmir Konak-Bayrakli-Karabaglar": [1819, 2056, 2057],
    "Tekirdag Merkez": [1673, 2096],
    "Balikesir Merkez": [1168, 2077, 2078],
    "Trabzon Merkez": [1686, 2097],
}
# Kasitli olarak ESLENMEYEN: Bursa Nilufer (2012'de, eski bir birimden dusus olmadan 618 bin agacla
# beliriyor; baska birime eklemek yapay sicrama yaratirdi). Kisa gecmisli birim olarak kalir.


def main():
    w = pd.read_csv(BASE / "olive_panel.csv")
    kod2grup = {k: g for g, ks in GRUPLAR.items() for k in ks}
    w["birim_adi"] = [kod2grup.get(k, f"{i} {n}") for k, i, n in zip(w.kod, w.il, w.ilce)]
    w["birim_id"] = np.where(w.kod.isin(kod2grup), "G_" + w.birim_adi.str.replace(r"\W+", "_", regex=True),
                             "K" + w.kod.astype(str))
    esl = (w.drop_duplicates("kod")[["kod", "il", "ilce", "birim_id", "birim_adi"]]
             .assign(grup_mu=lambda d: d.kod.isin(kod2grup).astype(int)).sort_values(["birim_id", "kod"]))
    esl.to_csv(BASE / "ilce_eslesme.csv", index=False, encoding="utf-8")

    def topla(d):
        s = lambda c: d[c].sum(min_count=1)
        return pd.Series({"agac_veren": s("agac_veren"), "agac_vermeyen": s("agac_vermeyen"),
                          "uretim_ton": s("uretim_ton"), "n_uye": d.kod.nunique()})

    g = (w.groupby(["tur", "birim_id", "birim_adi", "yil"]).apply(topla).reset_index())
    # il bilgisi
    il = w.drop_duplicates("birim_id").set_index("birim_id").il
    # toplam (yaglik + sofralik)
    tot = (g.groupby(["birim_id", "birim_adi", "yil"])
             .agg(agac_veren=("agac_veren", lambda s: s.sum(min_count=1)),
                  agac_vermeyen=("agac_vermeyen", lambda s: s.sum(min_count=1)),
                  uretim_ton=("uretim_ton", lambda s: s.sum(min_count=1)),
                  n_uye=("n_uye", "max")).reset_index().assign(tur="toplam"))
    p = pd.concat([g, tot], ignore_index=True)
    p["il"] = p.birim_id.map(il)
    p["verim_kg_hesap"] = (p.uretim_ton * 1000 / p.agac_veren.where(p.agac_veren > 0)).round(2)
    p = p.sort_values(["tur", "birim_id", "yil"]).reset_index(drop=True)
    p["agac_toplam"] = p.agac_veren.fillna(0) + p.agac_vermeyen.fillna(0)
    prev = p.groupby(["tur", "birim_id"]).agac_toplam.shift()
    p["agac_degisim_oran"] = (p.agac_toplam / prev.where(prev > 0)).round(3)
    p["bayrak_agac_sicrama"] = ((p.agac_degisim_oran > 1.25) | (p.agac_degisim_oran < 0.8)).astype(int)
    p = p[["tur", "il", "birim_id", "birim_adi", "yil", "n_uye", "agac_veren", "agac_vermeyen",
           "agac_toplam", "uretim_ton", "verim_kg_hesap", "agac_degisim_oran", "bayrak_agac_sicrama"]]
    p.to_csv(BASE / "olive_birim_panel.csv", index=False, encoding="utf-8")

    # kirilma denetimi
    t = p[p.tur == "toplam"].set_index(["birim_id", "yil"])
    L = ["ESLEME SONRASI SUREKLILIK DENETIMI (tur=toplam)", "=" * 50,
         "oran = kirilma yilindaki toplam agac / bir onceki yil toplam agac (1'e yakin = iyi)", ""]
    ham = w[w.kod.isin(sum(GRUPLAR.values(), []))].copy()
    ham["agac"] = ham.agac_veren.fillna(0) + ham.agac_vermeyen.fillna(0)
    for ad, ks in GRUPLAR.items():
        ilk = w[w.kod.isin(ks)].groupby("kod").yil.min()
        yeni = [k for k in ks if ilk[k] > 2004]
        if not yeni:
            continue
        ky = int(ilk[yeni].min())
        bid = "G_" + __import__("re").sub(r"\W+", "_", ad)
        try:
            a, b = t.loc[(bid, ky - 1), "agac_toplam"], t.loc[(bid, ky), "agac_toplam"]
            ya, yb = t.loc[(bid, ky - 1), "verim_kg_hesap"], t.loc[(bid, ky), "verim_kg_hesap"]
            L.append(f"{ad:62s} kirilma {ky}: agac {a/1e3:8.0f} -> {b/1e3:8.0f} bin  oran {b/a:5.2f} | verim {ya:5.1f} -> {yb:5.1f} kg")
        except KeyError:
            L.append(f"{ad:62s} kirilma {ky}: veri yok")
    # eslesme sonrasi kalan buyuk sicramalar (en onemli birimler)
    imp = (p[p.tur == "toplam"].groupby("birim_id").uretim_ton.mean().sort_values(ascending=False).head(120).index)
    k = p[(p.tur == "toplam") & p.birim_id.isin(imp) & (p.bayrak_agac_sicrama == 1) & (p.agac_veren > 1000)]
    L += ["", "Kalan agac sicramalari (uretim bakimindan ilk 120 birim, |degisim| > %25):"]
    for _, r in k.sort_values(["birim_adi", "yil"]).iterrows():
        L.append(f"  {r.birim_adi:45s} {int(r.yil)}  oran {r.agac_degisim_oran:5.2f}")
    L += ["", f"toplam birim sayisi: {p.birim_id.nunique()} (ham ilce kodu: {w.kod.nunique()})"]
    (BASE / "kirilma_raporu.txt").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))

    con = sqlite3.connect(BASE / "olive_medas.sqlite")
    esl.to_sql("ilce_eslesme", con, index=False, if_exists="replace")
    p.to_sql("olive_birim_panel", con, index=False, if_exists="replace")
    con.execute("CREATE INDEX IF NOT EXISTS ix_birim ON olive_birim_panel(tur, birim_id, yil)")
    con.commit(); con.close()


if __name__ == "__main__":
    main()
