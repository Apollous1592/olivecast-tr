"""
OliveCast-TR: tahmin tarihine gore (kesim) dogrulama ve operasyonel verim tahmini.

1) Dogrulama (genisleyen pencere; yillar secili_model.json "dogrulama" alanindan: v1 2012-2022, v2 2012-2025.
   2023-2025 v1 son testinde acildi, bkz. docs/raporlar/Son Test.md). v2: TUIK kalibrasyonlu karsiliklar (+tuik)
   Her kesim icin: naive, ort3, gecikme-GBM, gecikme+hava(+NDVI)-GBM; hedef ham verim ya da log(verim/ort3).
   Bilinmeyen aylar klimatolojiyle doldurulur (gecmis yillarda mevsimsel tahmin arsivi yok -> temkinli tahmin).
2) Operasyonel tahmin (bugunun tarihine gore iki hedef yil):
   bu yil (hasat suruyor) ve gelecek yil. Gelecek yilin bilinmeyen aylari ECMWF SEAS5 senaryolariyla
   (ortalama + 51 uye) doldurulur; her senaryo icin tahmin -> hava belirsizligi.
   Aralik (alt/ust) = senaryo dagilimi x dogrulama artiklari, P5-P95: 11 dogrulama yilinda bir-yil-disarida
   testte toplam uretim icin ~%80 kapsama verdi (P10-P90 yalniz 7/11 tutuyordu; dar kaliyordu).

Ufuk: TUIK ilce verisinin Y-1 yili icin ilkbaharda yayimlandigi varsayilir; kesim <= 4 ise Y-1 verimi
bilinmiyor sayilir (gecikmeler 2 yildan baslar).

Calistirma:
  python src/model_tahmin.py                 # dogrulama + operasyonel tahmin
  python src/model_tahmin.py --sadece-tahmin # dogrulama tablosu varsa yeniden kullan
  python src/model_tahmin.py --tarih 2026-10-12
Ciktilar (data/model/): dogrulama.csv, dogrulama_tahminleri.csv.gz, tahmin_<yil>.csv, tahmin_il_ozet.csv, tahmin_ozet.md
"""
import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

import model_kaydet
import ozellik_uret as oz
import tuik_kalibrasyon as tk

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/model"
DOGRULAMA = range(2012, 2023)
KESIM_AD = {-2: "1 Ekim (Y-1)", -1: "1 Kasim (Y-1)", 0: "1 Aralik (Y-1)", 3: "1 Mart", 6: "1 Haziran", 9: "1 Eylul",
            10: "1 Ekim", 11: "1 Kasim", 12: "1 Aralik"}
KESIMLER = [-1, 3, 6, 9, 11]
ARALIK = [5, 50, 95]  # P10-P90 dogrulamada 7/11 kapsadi; P5-P95 8-9/11 (~%80 hedef)


def ufuk(kesim):
    return 2 if kesim <= 4 else 1


def egitim_penceresi(D, Y, kesim):
    """Dogrulamada Y yili icin egitim satirlari: yalniz tahmin tarihinde hedefi yayimlanmis yillar (yil <= Y - h).
    Eski kural (yil < Y) h = 2 kesimlerinde (1 Ekim/1 Kasim Y-1, 1 Mart) henuz yayimlanmamis Y-1 hedefini egitime
    katiyordu; duzeltme bu kesimlerde birim wMAPE'yi ~0,014 kotulestirdi (bkz. docs/Yontem.md 8d)."""
    return D[D.yil <= Y - ufuk(kesim)]


def wmape(y, f, w):
    m = y.notna() & f.notna() & w.notna()
    return float((w[m] * (y[m] - f[m]).abs()).sum() / (w[m] * y[m].abs()).sum())


GENIS = False  # True: egitimde 352 birimin tamami (data/processed), degerlendirme yine 123 birim
# Not: karekok(agac) agirligi ve <2000 agacli satir filtresi denendi; 2012-2022 dogrulamasinda esit agirlikli
# tum satirlar daha iyiydi (ornek: 1 Ekim Y-1, secili topluluk 0.363 -> 0.356). Bu yuzden agirlik/filtre yok.


def panel(genis=False):
    p17 = pd.read_csv(ROOT / "data/il17/olive_birim_panel_il17.csv")
    p = pd.read_csv(ROOT / "data/processed/olive_birim_panel.csv") if genis else p17
    d = p[p.tur == "toplam"].sort_values(["birim_id", "yil"]).copy()
    d["y"] = d["verim_kg_hesap"]
    d["il17"] = d.birim_id.isin(p17.birim_id)
    return d[["birim_id", "il", "birim_adi", "yil", "y", "uretim_ton", "agac_veren", "il17"]]


def gecikmeler(d, h, yil_max):
    """h yil oncesinden baslayan gecikmeler; gelecek yillar icin bos satir eklenir."""
    b = d[["birim_id", "il", "birim_adi", "il17"]].drop_duplicates("birim_id")
    full = b.merge(pd.DataFrame({"yil": range(int(d.yil.min()), yil_max + 1)}), how="cross")
    full = full.merge(d.drop(columns=["il", "birim_adi", "il17"]), on=["birim_id", "yil"], how="left")
    g = full.groupby("birim_id")
    for k in range(3):
        full[f"lag{k + 1}"] = g["y"].shift(h + k)
    full["ort3"] = full[["lag1", "lag2", "lag3"]].mean(axis=1).where(full[["lag1", "lag2", "lag3"]].notna().sum(axis=1) >= 2)
    full["naive"] = full["lag1"]
    full["agac_log"] = np.log1p(g["agac_veren"].shift(h))
    full["agac_son"] = g["agac_veren"].shift(h)
    full["il_kod"] = full["il"].astype("category").cat.codes
    # var/yok yili senkronu: ilin ve Turkiye'nin (panel birimlerinin) uretim agirlikli verimi, h yil once
    v = d.dropna(subset=["uretim_ton", "agac_veren"])
    il = v.groupby(["il", "yil"])[["uretim_ton", "agac_veren"]].sum()
    il = (il.uretim_ton * 1000 / il.agac_veren.where(il.agac_veren > 0)).rename("il_verim").reset_index()
    tr = v.groupby("yil")[["uretim_ton", "agac_veren"]].sum()
    tr = (tr.uretim_ton * 1000 / tr.agac_veren).rename("tr_verim").reset_index()
    il["yil"] += h
    tr["yil"] += h
    full = full.merge(il.rename(columns={"il_verim": "il_lag1"}), on=["il", "yil"], how="left")
    full = full.merge(tr.rename(columns={"tr_verim": "tr_lag1"}), on="yil", how="left")
    full["lag1_ort3"] = full.lag1 / full.ort3.where(full.ort3 > 0)
    return full


TEMEL = ["lag1", "lag2", "lag3", "ort3", "agac_log", "yil", "il_kod"]
SENKRON = ["il_lag1", "tr_lag1", "lag1_ort3"]
HEDEFLER = ("ham",)  # "oran" (log verim/ort3) tum kesimlerde daha kotuydu


def model():
    return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.04, max_depth=4, min_samples_leaf=60,
                                         l2_regularization=1.0, categorical_features=[TEMEL.index("il_kod")],
                                         random_state=42)


SECILI = {}  # model_arama.py ciktisi: kesim -> {set, motor, parametre}
# l2: birim wMAPE'de en iyi (yol haritasi karar olcusu). l1: 17 il toplam hatasini ~%19 -> ~%16 indiriyor,
# birim wMAPE'yi ~0.343 -> ~0.354 kotulestiriyor (docs/raporlar/Gece Calismasi Raporu.md).
KAYIP = "l2"
TAM = False


def secili_yukle(genis):
    f = OUT / "secili_model.json"
    if f.exists():
        j = json.loads(f.read_text(encoding="utf-8"))
        if j.get("genis_egitim") == genis:
            global DOGRULAMA
            if j.get("dogrulama"):  # secimin yapildigi yillar dogrulama ve aralik artiklari icin de kullanilir
                DOGRULAMA = range(min(j["dogrulama"]), max(j["dogrulama"]) + 1)
            s = {int(k): v for k, v in j["kesimler"].items()}
            # aramada olmayan kesimler (ornek Aralik: 0 ve 12) ayni ufuktaki en yakin onceki (yoksa sonraki)
            # kesimin secimini kullanir; aksi halde dogrulama arama|secili uretmez ve operasyonel aralik bos kalir
            for k in range(-2, 13):
                if k not in s:
                    ayni = [x for x in s if ufuk(x) == ufuk(k)]
                    onceki = [x for x in ayni if x < k]
                    if ayni:
                        s[k] = s[max(onceki)] if onceki else s[min(ayni)]
            return s
    return {}


class Ortalama:
    def __init__(self, modeller):
        self.modeller = modeller

    def predict(self, X):
        return np.mean([m.predict(X) for m in self.modeller], axis=0)


def egitim_satirlari(tr):
    return tr[tr.y.notna() & tr.ort3.notna()], None


def fit(tr, feats, hedef, kesim=None):
    tr, w = egitim_satirlari(tr)
    if hedef == "secili":
        from model_arama import kur
        c = SECILI[kesim]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        ps = [{**x, "kayip": KAYIP} for x in ps]
        return Ortalama([kur(p, feats).fit(tr[feats], tr.y, sample_weight=w) for p in ps])
    yt = np.log((tr.y + 0.5) / (tr.ort3 + 0.5)) if hedef == "oran" else tr.y
    return model().fit(tr[feats], yt, sample_weight=w)


def predict(m, te, feats, hedef):
    p = m.predict(te[feats])
    return np.exp(p) * (te.ort3.to_numpy() + 0.5) - 0.5 if hedef == "oran" else p


def fit_predict(tr, te, feats, hedef, kesim=None):
    return predict(fit(tr, feats, hedef, kesim), te, feats, hedef)


def set_adi(ad, kesim):
    return SECILI[kesim]["set"] if ad == "arama" else ad


def ozellik_setleri(D):
    ndvi = D["ndvi_cicek"].notna().mean() > 0.5 if "ndvi_cicek" in D else False
    s = {"gecikme": TEMEL, "gecikme+hava": TEMEL + oz.ozellik_adlari(ndvi=False)}
    if all(c in D for c in SENKRON):
        s["gecikme+senkron"] = TEMEL + SENKRON
    if ndvi:
        s["gecikme+hava+ndvi"] = TEMEL + oz.ozellik_adlari(ndvi=True)
    taban = set(oz.ozellik_adlari(ndvi=True))
    ek = [x for x in oz.ozellik_adlari(ndvi=True, ek=True) if x not in taban and x in D]
    if ek and D[ek].notna().mean().mean() > 0.3:
        s["gecikme+tum"] = TEMEL + oz.ozellik_adlari(ndvi=ndvi, ek=True)
        su = [x for x in SU if x in D and D[x].notna().mean() > 0.5]
        s["gecikme+su"] = TEMEL + su
    # kapsami dusuk (henuz inmemis kaynak) sutunlari at; tamamen bos sutun HGB'yi bozar
    return {k: [x for x in v if x in TEMEL or (x in D and D[x].notna().mean() > 0.3)] for k, v in s.items()}


# Literaturde verimle en guclu iliskili cikan su/nem degiskenleri (Lund MSc 2024; Ramos ve dig. 2025)
SU = ["osonb_yagis", "kis_yagis", "hidro_yagis", "kis_yagis_an", "hidro_yagis_an", "spei12_oeyl", "spei6_sub", "spei3_may",
      "spei3_agu", "spei12_eyl", "kis_soil_an", "cicek_soil_an", "yaz_def_an", "oyaz_def_an", "ndvi_kis_an", "ndvi_cicek_an",
      "nem_kis_an", "nem_cicek_an", "kis_lstg_an", "kis_lstn_an", "npp_onceki_an"]


def veri(d, G, kesim, yil_max, senaryo=None, yillar=None):
    L = gecikmeler(d, ufuk(kesim), yil_max)
    F = oz.ozellikler(G, yillar or range(2004, yil_max + 1), kesim, senaryo)
    return L.merge(F, on=["birim_id", "yil"], how="left")


def dogrula(d, G, kesimler):
    sonuc, tahminler = [], []
    for k in kesimler:
        D = veri(d, G, k, 2025)
        D = D[D.yil >= 2006]
        setler = ozellik_setleri(D)
        val = D[D.yil.isin(DOGRULAMA) & D.il17].copy()
        # secili model varken yalniz temel karsilastirma (ayrintili ablasyon: arama_B.csv); --tam ile hepsi
        dongu = setler if (TAM or k not in SECILI) else {"gecikme": setler["gecikme"]}
        for c in ("naive", "ort3"):
            sonuc.append(dict(kesim=k, ufuk=ufuk(k), model=c, wmape=wmape(val.y, val[c], val.uretim_ton)))
        for ad, feats in dongu.items():
            for hedef in HEDEFLER:
                pr = []
                for Y in DOGRULAMA:
                    tr, te = egitim_penceresi(D, Y, k), D[(D.yil == Y) & D.il17]
                    pr.append(pd.Series(fit_predict(tr, te, feats, hedef), index=te.index))
                val[f"{ad}|{hedef}"] = pd.concat(pr).clip(lower=0)
                sonuc.append(dict(kesim=k, ufuk=ufuk(k), model=f"{ad}|{hedef}",
                                  wmape=wmape(val.y, val[f"{ad}|{hedef}"], val.uretim_ton)))
        if k in SECILI and SECILI[k]["set"] in setler:
            feats = setler[SECILI[k]["set"]]
            pr = []
            for Y in DOGRULAMA:
                tr, te = egitim_penceresi(D, Y, k), D[(D.yil == Y) & D.il17]
                pr.append(pd.Series(fit_predict(tr, te, feats, "secili", k), index=te.index))
            val["arama|secili"] = pd.concat(pr).clip(lower=0)
            sonuc.append(dict(kesim=k, ufuk=ufuk(k), model="arama|secili",
                              wmape=wmape(val.y, val["arama|secili"], val.uretim_ton)))
        if ufuk(k) == 1:  # v2: TUIK kalibrasyonlu karsiliklar (kesim tarihinden once yayimlanmis TUIK tahmini)
            for m in [c for c in val if "|" in c]:
                s_yil = {Y: tk.carpan(g[m], g.lag1, g.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0])
                         for Y, g in val.groupby("yil")}
                val[m + "+tuik"] = val[m] * val.yil.map(s_yil)
                sonuc.append(dict(kesim=k, ufuk=ufuk(k), model=m + "+tuik",
                                  wmape=wmape(val.y, val[m + "+tuik"], val.uretim_ton)))
        keep = ["birim_id", "il", "yil", "y", "uretim_ton", "naive", "ort3"] + [c for c in val if "|" in c]
        tahminler.append(val[keep].assign(kesim=k))
        print(pd.DataFrame([s for s in sonuc if s["kesim"] == k]).to_string(index=False), flush=True)
    return pd.DataFrame(sonuc), pd.concat(tahminler, ignore_index=True)


def senaryolar():
    def oku(ad):
        for p in (ROOT / f"data/weather/openmeteo/{ad}.csv.gz", ROOT / f"src/veri_hava/{ad}.csv"):
            if p.exists():
                return pd.read_csv(p)
        return None
    an, uye = oku("hava_mevsimsel_anomali"), oku("hava_mevsimsel_uye_aylik")
    if an is None:
        return {}, None
    from nasa_power_indir import gunluk_oku
    gun = gunluk_oku(ROOT / "data/weather/nasa_power_gunluk")
    return oz.senaryo_aylik(gun, an, uye), str(an.tahmin_ayi.iloc[0])


def senaryo_tahminleri(d, G, D, k, Y, sen, secim):
    """Secilen model bir kez egitilir; iklim + her mevsimsel senaryo icin tahmin."""
    ad, hedef = secim.split("|")
    ad = set_adi(ad, k)
    feats = ozellik_setleri(D)[ad]
    tr = egitim_penceresi(D, Y, k)
    tr = tr[tr.y.notna()]
    mdl = fit(tr, feats, hedef, k)
    out, girdi = {}, {}
    for s in ["iklim"] + (list(sen) if ("hava" in ad or "tum" in ad) else []):
        Ds = veri(d, G, k, Y, senaryo=sen.get(s), yillar=[Y]) if s != "iklim" else D
        te = Ds[(Ds.yil == Y) & Ds.il17]
        out[s] = pd.Series(np.clip(predict(mdl, te, feats, hedef), 0, None), index=te.birim_id.values)
        if s in ("iklim", "ort"):
            girdi[s] = te
    S = pd.DataFrame(out)
    merkez = S["ort"] if "ort" in S else S["iklim"]
    uyeler = S[[c for c in S if c not in ("iklim", "ort")]]
    egitim = dict(mdl=mdl, feats=feats, tr=tr, te=girdi.get("ort", girdi["iklim"]), hedef=hedef,
                  senaryo="ECMWF SEAS5 uye ortalamasi" if "ort" in girdi else "klimatoloji")
    return S, merkez, (uyeler if uyeler.shape[1] >= 5 else S[["iklim"]]), egitim


def toplu_oranlar(v, secim, grup):
    """Dogrulama yillarinda grup (il / toplam) uretiminin gercek / tahmin orani."""
    v = v[(v.y > 0) & v[secim].notna()].assign(tah=lambda x: x.uretim_ton * x[secim] / x.y)
    g = v.groupby(["yil"] + grup)[["uretim_ton", "tah"]].sum()
    return (g.uretim_ton / g.tah).rename("oran").reset_index()


def aralik(toplamlar, oranlar):
    x = (np.asarray(toplamlar)[:, None] * np.asarray(oranlar)[None, :]).ravel()
    return np.percentile(x, ARALIK) if x.size else [np.nan] * 3


def operasyonel(d, G, dog, dogtah, tarih):
    Y0 = tarih.year
    hedefler = [(Y0, tarih.month), (Y0 + 1, tarih.month - 12)]
    sen, sen_ay = senaryolar()
    print(f"mevsimsel senaryo: {len(sen)} ({sen_ay})" if sen else "mevsimsel senaryo yok -> klimatoloji")
    ozet, tablolar, il_tablo = [], [], []
    for Y, k in hedefler:
        dk = dog[dog.kesim == k]
        gbm = dk[dk.model.str.contains(r"\|") & ~dk.model.str.endswith("+tuik")].sort_values("wmape")
        # model_arama'nin ilan edilmis olcutle (2024 haric yil ortalamasi) sectigi model, havuzlanmis wMAPE'deki
        # kucuk farklar yuzunden degistirilmez
        secim = "arama|secili" if (gbm.model == "arama|secili").any() else gbm.iloc[0].model
        secim_set = set_adi(secim.split("|")[0], k)
        secim_hava = any(x in secim_set for x in ("hava", "tum"))
        hava = gbm.model.str.contains("hava|tum") | (gbm.model.eq("arama|secili") & secim_hava)
        hava_secim = gbm[hava].iloc[0].model if hava.any() else None
        D = veri(d, G, k, Y)
        D = D[D.yil >= 2006]
        S, merkez, dag, egitim = senaryo_tahminleri(d, G, D, k, Y, sen, secim)
        if hava_secim == secim:
            merkez_h, dag_h = merkez, dag
        elif hava_secim is not None:
            Sh, merkez_h, dag_h, _ = senaryo_tahminleri(d, G, D, k, Y, sen, hava_secim)
        else:
            merkez_h, dag_h = pd.Series(np.nan, index=merkez.index), None
        te = D[(D.yil == Y) & D.il17].set_index("birim_id")
        # v2: TUIK ulusal tahmini yayimlandiysa (ve Y-1 birim verimleri biliniyorsa) ulusal duzeye kalibrasyon
        r_tuik, tuik_kaynak = tk.oran(Y, tarih) if ufuk(k) == 1 else (np.nan, None)
        s_tuik = tk.carpan(merkez.reindex(te.index), te.lag1, te.agac_son, r_tuik) if tuik_kaynak else 1.0
        S, merkez, dag, merkez_h = (x * s_tuik for x in (S, merkez, dag, merkez_h))
        if dag_h is not None:
            dag_h = dag_h * s_tuik
        if tuik_kaynak:
            print(f"{Y}: {tuik_kaynak} -> ulusal degisim x{r_tuik:.3f}, kalibrasyon carpani {s_tuik:.3f}")
        model_kaydet.kaydet(egitim["mdl"], egitim["feats"], Y, k, egitim["tr"], egitim["te"], dict(
            secim=secim, ozellik_seti=secim_set, hedef=egitim["hedef"], kayip=KAYIP,
            genis_egitim=GENIS, tahmin_tarihi=str(tarih), girdi_senaryosu=egitim["senaryo"],
            dogrulama_wmape=round(float(gbm[gbm.model == secim].wmape.iloc[0]), 4),
            tuik_kalibrasyon_carpani=round(float(s_tuik), 6), tuik_kaynak=tuik_kaynak))
        # aralik artiklari: kalibrasyon uygulandiysa kalibrasyonlu geriye donuk tahminlerden
        sec_art = secim + "+tuik" if tuik_kaynak and secim + "+tuik" in dogtah else secim
        # 2. tahmin kullanildiysa artiklar, 2. tahminin yayimlandigi donemin (1 Kasim) geriye donuk testinden alinir
        k_art = 11 if tuik_kaynak and "2. tahmin" in tuik_kaynak and 11 in set(dogtah.kesim) else k
        v = dogtah[dogtah.kesim == k_art].dropna(subset=["y", sec_art])
        dk_art = dog[dog.kesim == k_art]
        art = np.log((v.y + 0.5) / (v[sec_art] + 0.5)).to_numpy()
        q = {}
        for b in S.index:  # birim: senaryo x dogrulama artigi
            x = ((dag.loc[b].to_numpy()[:, None] + 0.5) * np.exp(art[None, :]) - 0.5).ravel()
            q[b] = np.percentile(np.clip(x, 0, None), ARALIK)
        q = pd.DataFrame(q, index=["alt", "orta", "ust"]).T
        T = pd.DataFrame({
            "il": te.il, "birim_adi": te.birim_adi, "yil": Y, "kesim": KESIM_AD.get(k, k), "model": secim,
            "verim_tahmin_kg": merkez, "verim_alt": q.alt, "verim_medyan": q.orta, "verim_ust": q.ust,
            "hava_modeli": hava_secim or "", "verim_hava_modeli_kg": merkez_h,
            "hava_senaryo_p10": dag_h.quantile(0.1, axis=1) if dag_h is not None else np.nan,
            "hava_senaryo_p90": dag_h.quantile(0.9, axis=1) if dag_h is not None else np.nan,
            "son_bilinen_verim": te.lag1, "ort3": te.ort3, "agac_veren_son": te.agac_son,
            "tuik_kalibrasyon_carpani": round(s_tuik, 4), "tuik_kaynak": tuik_kaynak or ""})
        T["uretim_tahmin_ton"] = T.verim_tahmin_kg * T.agac_veren_son / 1000
        T["uretim_hava_modeli_ton"] = T.verim_hava_modeli_kg * T.agac_veren_son / 1000
        T = T.round(3).reset_index().rename(columns={"index": "birim_id"})
        T.to_csv(OUT / f"tahmin_{Y}.csv", index=False)
        tablolar.append(T)
        # il ve toplam araliklari: o duzeydeki dogrulama oranlari x senaryo toplamlari
        agac = te.agac_son.reindex(dag.index).fillna(0).to_numpy()[:, None]
        sen_uretim = pd.DataFrame(dag.to_numpy() * agac / 1000, index=dag.index).assign(il=te.il.reindex(dag.index))
        ro_il = toplu_oranlar(v, sec_art, ["il"])
        for il, g in sen_uretim.groupby("il"):
            alt, _, ust = aralik(g.drop(columns="il").sum().to_numpy(), ro_il[ro_il.il == il].oran)
            il_tablo.append(dict(yil=Y, il=il, uretim_tahmin_ton=round(float(T[T.il == il].uretim_tahmin_ton.sum())),
                                 uretim_alt_ton=round(alt), uretim_ust_ton=round(ust)))
        alt, _, ust = aralik(sen_uretim.drop(columns="il").sum().to_numpy(), toplu_oranlar(v, sec_art, []).oran)
        sen_etiket = (
            f"hava ozelligi yok ({secim_set})" if not secim_hava
            else (f"gozlem + ECMWF SEAS5 {sen_ay} ({dag.shape[1]} uye) + klimatoloji"
                  if sen and egitim["senaryo"].startswith("ECMWF") else "gozlem + klimatoloji")
        )
        ozet.append(dict(yil=Y, kesim=KESIM_AD.get(k, k), kesim_no=int(k), model=secim,
                         wmape_dogrulama=round(float(gbm[gbm.model == secim].wmape.iloc[0]), 3),
                         ort3_wmape=round(float(dk[dk.model == "ort3"].wmape.iloc[0]), 3),
                         wmape_tuik_kalibre=(round(float(dk_art[dk_art.model == sec_art].wmape.iloc[0]), 3)
                                             if sec_art != secim and (dk_art.model == sec_art).any() else None),
                         uretim_ton=round(float(T.uretim_tahmin_ton.sum())),
                         uretim_alt_ton=round(alt), uretim_ust_ton=round(ust),
                         hava_modeli=hava_secim,
                         hava_modeli_wmape=(round(float(gbm[gbm.model == hava_secim].wmape.iloc[0]), 3) if hava_secim else None),
                         hava_modeli_uretim_ton=(round(float(T.uretim_hava_modeli_ton.sum())) if hava_secim else None),
                         tuik_kalibrasyon=(f"{tuik_kaynak}: ulusal x{r_tuik:.3f}, carpan {s_tuik:.3f}" if tuik_kaynak
                                           else "yok"),
                         senaryo=sen_etiket))
    il = pd.DataFrame(il_tablo).set_index(["yil", "il"])
    il.reset_index().to_csv(OUT / "tahmin_il_ozet.csv", index=False)
    return ozet, il


def md(df):
    df = df.reset_index() if df.index.name or isinstance(df.index, pd.MultiIndex) else df
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        out.append("| " + " | ".join(f"{x:,.0f}" if isinstance(x, float) and abs(x) >= 100 else str(x) for x in r) + " |")
    return "\n".join(out)


def operasyonel_model(dk):
    modeller = set(dk.model)
    for m in ("arama|secili+tuik", "arama|secili"):
        if m in modeller:
            return m
    return dk.sort_values("wmape").iloc[0].model


def toplam_hata(dogtah, dog):
    """Her kesimde operasyonel (yoksa en iyi) modelin 17 il toplam uretim hatasi, dogrulama yili bazinda (gercek / tahmin, %)."""
    rows = []
    for k, dk in dog[dog.model.str.contains(r"\|")].groupby("kesim"):
        m = operasyonel_model(dk)
        v = dogtah[(dogtah.kesim == k)].dropna(subset=["y", m])
        v = v[v.y > 0].assign(tah=lambda x: x.uretim_ton * x[m] / x.y, o3=lambda x: x.uretim_ton * x.ort3 / x.y)
        g = v.groupby("yil")[["uretim_ton", "tah", "o3"]].sum()
        rows.append(dict(kesim=KESIM_AD.get(k, k), model=m.replace("|", " / "),
                         ort_mutlak_hata_pct=round(float((g.tah / g.uretim_ton - 1).abs().mean() * 100), 1),
                         ort3_mutlak_hata_pct=round(float((g.o3 / g.uretim_ton - 1).abs().mean() * 100), 1),
                         en_kotu_yil=int((g.tah / g.uretim_ton - 1).abs().idxmax()),
                         en_kotu_hata_pct=round(float((g.tah / g.uretim_ton - 1).abs().max() * 100), 1)))
    return pd.DataFrame(rows)


def rapor(dog, ozet, il, tarih, dogtah=None):
    dog_fmt = dog.assign(model=dog.model.str.replace("|", " / ", regex=False))
    ozet_fmt = [{**o, "model": o["model"].replace("|", " / "),
                 "hava_modeli": o["hava_modeli"].replace("|", " / ") if o.get("hava_modeli") else None}
                for o in ozet]
    piv = dog_fmt.pivot_table(index="model", columns="kesim", values="wmape").round(3)
    piv.columns = [KESIM_AD.get(c, c) for c in piv.columns]
    lines = [f"# OliveCast-TR tahmin ozeti ({tarih})", "",
             "## Operasyonel tahmin (17 il, 123 birim)", "",
             "| Hedef yil | Tahmin tarihi | Model | Dogrulama wMAPE (ort3) | Uretim tahmini (ton) | Aralik (~%80) | Hava girdisi |",
             "|---|---|---|---|---|---|---|"]
    for o in ozet_fmt:
        lines.append(f"| {o['yil']} | {o['kesim']} | `{o['model']}` | {o['wmape_dogrulama']} ({o['ort3_wmape']}) | "
                     f"{o['uretim_ton']:,} | {o['uretim_alt_ton']:,} - {o['uretim_ust_ton']:,} | {o['senaryo']} |")
    lines += ["", "TUIK kalibrasyonu (v2; birim tahminleri ulusal degisim TUIK'in en guncel resmi tahminine esitlenecek "
              "sekilde olceklenir, src/tuik_kalibrasyon.py):", ""]
    lines += [f"- {o['yil']}: {o.get('tuik_kalibrasyon', 'yok')}" for o in ozet_fmt]
    lines += ["", "Uretim = verim tahmini x son bilinen meyve veren agac sayisi. Aralik: ECMWF uye senaryolari x "
              "ayni duzeydeki (il / toplam) dogrulama yillarinin gercek/tahmin orani, P5-P95 (bir-yil-disarida testte ~%80 kapsama).", "",
              "Hava modeli (mevsimsel tahmine duyarli alternatif):", ""]
    for o in ozet_fmt:
        if o.get("hava_modeli"):
            lines.append(f"- {o['yil']}: `{o['hava_modeli']}` wMAPE {o['hava_modeli_wmape']}, uretim {o['hava_modeli_uretim_ton']:,} ton")
        else:
            lines.append(f"- {o['yil']}: bu kesimde dogrulanmis hava modeli yok (secili set hava ozelligi icermiyor; alternatif icin --tam)")
    lines += ["",
              "## Il bazinda", "", md(il.reset_index()), "",
              f"## Dogrulama ({min(DOGRULAMA)}-{max(DOGRULAMA)}, uretim agirlikli wMAPE, dusuk = iyi)", "",
              "Bilinmeyen aylar klimatolojiyle dolduruldu. Model adi: `ozellik seti / hedef` (oran = log(verim/ort3)).", "",
              md(piv.rename_axis("model").reset_index()), ""]
    if dogtah is not None:
        lines += [f"## 17 il toplam uretiminde hata ({min(DOGRULAMA)}-{max(DOGRULAMA)})", "",
                  "Her kesimde operasyonel (yoksa en iyi) modelin birim tahminleri toplanir; yil bazinda |tahmin/gercek - 1| ortalamasi.", "",
                  md(toplam_hata(dogtah, dog)), ""]
    (OUT / "tahmin_ozet.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tarih", default=dt.date.today().isoformat())
    ap.add_argument("--sadece-tahmin", action="store_true")
    ap.add_argument("--genis", action="store_true", help="egitimde 352 birim (degerlendirme 123 birimde)")
    ap.add_argument("--tam", action="store_true", help="secili model olsa da tum ozellik setlerini dogrula")
    ap.add_argument("--kayip", choices=["l2", "l1"], default="l2",
                    help="secili model kaybi: l2 birim wMAPE icin, l1 toplam rekolte hatasi icin daha iyi")
    a = ap.parse_args()
    tarih = dt.date.fromisoformat(a.tarih)
    OUT.mkdir(parents=True, exist_ok=True)
    global GENIS, SECILI, TAM, KAYIP
    GENIS, TAM, KAYIP = a.genis, a.tam, a.kayip
    SECILI = secili_yukle(a.genis)
    d = panel(a.genis)
    G = oz.izgara(oz.aylik_tablo(), tarih.year + 1)
    kes = sorted(set(KESIMLER) | {tarih.month, tarih.month - 12})
    # kayitli dogrulama ayni ayarla (kayip, genis) uretildiyse yeniden kullanilir; aksi halde tam dogrulama
    ayar = {"kayip": KAYIP, "genis": GENIS, "dogrulama": [min(DOGRULAMA), max(DOGRULAMA)], "tuik_kalibrasyon": True,
            "egitim_penceresi": "yil <= Y - h"}
    ayar_f = OUT / "dogrulama_ayar.json"
    ayni = ayar_f.exists() and json.loads(ayar_f.read_text(encoding="utf-8")) == ayar
    if a.sadece_tahmin and not ayni:
        print(f"kayitli dogrulama farkli ayarla uretilmis ({ayar_f.name}), tam dogrulama yapiliyor")
    if a.sadece_tahmin and ayni and (OUT / "dogrulama.csv").exists():
        dog = pd.read_csv(OUT / "dogrulama.csv")
        dogtah = pd.read_csv(OUT / "dogrulama_tahminleri.csv.gz")
        eksik = [k for k in kes if k not in set(dog.kesim)]
        if eksik:
            d2, t2 = dogrula(d, G, eksik)
            dog, dogtah = pd.concat([dog, d2]), pd.concat([dogtah, t2])
    else:
        dog, dogtah = dogrula(d, G, kes)
    dog.to_csv(OUT / "dogrulama.csv", index=False)
    dogtah.to_csv(OUT / "dogrulama_tahminleri.csv.gz", index=False)
    ayar_f.write_text(json.dumps(ayar), encoding="utf-8")
    ozet, il = operasyonel(d, G, dog, dogtah, tarih)
    rapor(dog, ozet, il, tarih, dogtah)
    (OUT / "tahmin_durumu.json").write_text(json.dumps({"tarih": a.tarih, "ozet": ozet}, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
    import dogrulama_ozeti
    dogrulama_ozeti.M = OUT
    dogrulama_ozeti.main()
    import ilce_tahmin  # birim tahminlerinden ilce bazinda tablo (tahmin_ilce_<yil>.csv)
    ilce_tahmin.M = OUT
    ilce_tahmin.main()
    import aciklama  # birim ve il bazinda SHAP + TUIK kalibrasyonu aciklamasi (aciklama_<yil>.csv, aciklama_ozet.md)
    aciklama.M = OUT
    aciklama.main()
    if OUT == ROOT / "data/model":
        import harita  # etkilesimli ilce haritasi (docs/harita/index.html)
        harita.main()
    print(json.dumps(ozet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
