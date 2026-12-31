"""
Hedef yil Y icin "tahmin tarihindeki bilgiyle" hava / NDVI / iklim indeksi ozellikleri.

Zaman ekseni: m = (yil - Y) * 12 + ay   ->  Haziran Y-1 = -6, Ekim Y-1 = -2, Ocak Y = 1, Ekim Y = 10
`kesim` tahmin tarihidir: m < kesim olan aylar gozlenmis, m >= kesim olanlar bilinmiyor.
  kesim = -1  -> 1 Kasim Y-1 (hasattan ~1 yil once)      kesim = 6  -> 1 Haziran Y (cicek sonrasi)
  kesim = 3   -> 1 Mart Y                                 kesim = 11 -> 1 Kasim Y (tum sezon gozlenmis)
Bilinmeyen aylar su sirayla doldurulur:
  1) senaryo verilmisse (operasyonel tahmin) ECMWF SEAS5 anomalisiyle kaydirilmis gunluk gecmis ("delta yontemi")
  2) aksi halde birimin o takvim ayi icin onceki yillar ortalamasi (klimatoloji; geriye donuk testte sizinti yok)

Her ozellik icin `_an` surumu = deger - ayni ozelligin yalnizca klimatolojiyle hesaplanmis hali (birim icin anomali).

Delta yontemi (senaryo_aylik):
  sicaklik : gunluk T, Tmax, Tmin + dT     dT = ECMWF aylik anomalisi + (uye ortalamasi - topluluk ortalamasi)
  yagis    : gunluk P * r                  r  = ECMWF ortalama / (ortalama - anomali), uye orani ile carpilir
  radyasyon: + anomali, toprak nemi: + anomali / 0.45 (hacimsel -> doygunluk orani yaklasimi)
  Her gecmis yilin o ayi bu sekilde kaydirilir, aylik ozetler yillar uzerinden ortalanir.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from nasa_power_indir import ra_mj

ROOT = Path(__file__).resolve().parents[1]
HAVA = ["t2m_ort", "tmax_ort", "tmin_ort", "yagis_mm", "et0_hs_mm", "su_acigi_mm", "toprak_nem_kok",
        "toprak_nem_ust", "radyasyon_MJ_ort", "don_gunu", "sicak_gun_30", "sicak_gun_35",
        "gun_t_alti_7", "gun_t_alti_12", "gdd10", "soguk_saat_7"]
NDVI = ["ndvi_zeytin", "ndvi_medyan"]
INDEKS = ["nao", "ea", "ea_wr", "sca", "pol", "nino34"]
# Ek kaynaklar (literaturde su/nem degiskenleri sicakliktan guclu): dosya -> (sutun eslemesi)
EK = {
    "data/terraclimate/terraclimate_aylik.csv": {"def": "tc_def", "aet": "tc_aet", "soil": "tc_soil", "pdsi": "tc_pdsi",
                                                 "vpd": "tc_vpd", "spei_3": "spei_3", "spei_6": "spei_6",
                                                 "spei_12": "spei_12"},
    "data/weather/nasa_power_ek_aylik.csv": {"ozgul_nem_g_kg": "ozgul_nem", "vpd_kPa": "vpd_nasa", "et_mm": "et_nasa",
                                             "toprak_islaklik_profil": "toprak_profil", "uzun_dalga_MJ": "uzun_dalga"},
    "data/modis/modis_ek_aylik.csv": {"lst_gunduz_C": "lst_gunduz", "lst_gece_C": "lst_gece",
                                      "nem_indeksi_zeytin": "nem_indeksi"},
}
EK_VARS = [v for m in EK.values() for v in m.values()] + ["npp"]

DONEM = {
    "oyaz": range(-6, -3),   # Haz-Agu Y-1 (surgun gelisimi -> cicek tomurcugu)
    "osonb": range(-3, -1),  # Eyl-Eki Y-1
    "kis": range(-1, 3),     # Kas Y-1 - Sub Y (soguklama)
    "djf": range(0, 3),      # Ara-Sub
    "mart": range(3, 4),
    "cicek": range(4, 6),    # Nis-May (cicek, meyve tutumu)
    "yaz": range(6, 9),      # Haz-Agu (cekirdek sertlesmesi, sicak stresi)
    "sonb": range(9, 11),    # Eyl-Eki (yag birikimi)
    "hidro": range(-2, 10),  # Eki Y-1 - Eyl Y su yili
    "o_eylul": range(-3, -2), "o_aralik": range(0, 1), "subat": range(2, 3), "mayis": range(5, 6),
    "agustos": range(8, 9), "eylul": range(9, 10),
}
OZELLIK = [
    ("oyaz_sicak35", "oyaz", "sicak_gun_35", "sum"), ("oyaz_suacigi", "oyaz", "su_acigi_mm", "sum"),
    ("oyaz_toprak", "oyaz", "toprak_nem_kok", "mean"), ("osonb_yagis", "osonb", "yagis_mm", "sum"),
    ("kis_yagis", "kis", "yagis_mm", "sum"), ("kis_alti7", "kis", "gun_t_alti_7", "sum"),
    ("kis_alti12", "kis", "gun_t_alti_12", "sum"), ("kis_tmin", "kis", "tmin_ort", "mean"),
    ("kis_don", "kis", "don_gunu", "sum"), ("kis_toprak", "kis", "toprak_nem_kok", "mean"),
    ("mart_t", "mart", "t2m_ort", "mean"), ("mart_don", "mart", "don_gunu", "sum"),
    ("cicek_tmax", "cicek", "tmax_ort", "mean"), ("cicek_sicak30", "cicek", "sicak_gun_30", "sum"),
    ("cicek_yagis", "cicek", "yagis_mm", "sum"), ("cicek_don", "cicek", "don_gunu", "sum"),
    ("cicek_rad", "cicek", "radyasyon_MJ_ort", "mean"), ("cicek_gdd", "cicek", "gdd10", "sum"),
    ("yaz_sicak35", "yaz", "sicak_gun_35", "sum"), ("yaz_tmax", "yaz", "tmax_ort", "mean"),
    ("yaz_suacigi", "yaz", "su_acigi_mm", "sum"), ("yaz_toprak", "yaz", "toprak_nem_kok", "mean"),
    ("sonb_yagis", "sonb", "yagis_mm", "sum"), ("sonb_toprak", "sonb", "toprak_nem_kok", "mean"),
    ("hidro_yagis", "hidro", "yagis_mm", "sum"), ("hidro_suacigi", "hidro", "su_acigi_mm", "sum"),
    ("ndvi_osonb", "osonb", "ndvi_zeytin", "mean"), ("ndvi_kis", "kis", "ndvi_zeytin", "mean"),
    ("ndvi_cicek", "cicek", "ndvi_zeytin", "mean"), ("ndvi_yaz", "yaz", "ndvi_zeytin", "mean"),
    ("ndvi_sonb", "sonb", "ndvi_zeytin", "mean"),
    ("nao_djf", "djf", "nao", "mean"), ("ea_djf", "djf", "ea", "mean"),
    ("eawr_djf", "djf", "ea_wr", "mean"), ("nino_osonb", "osonb", "nino34", "mean"),
]
OZELLIK += [
    # Literatur: Aydin soguklama ihtiyaci (Colakoglu & Tunalioglu 2010); Jaen kuru/sulu tarim (sonbahar, Agustos,
    # Subat Tmin; yillik ve sonbahar yagisi); Bailen (Agustos ve Aralik yagisi)
    ("kis_soguksaat", "kis", "soguk_saat_7", "sum"), ("sonb_tmin", "sonb", "tmin_ort", "mean"),
    ("osonb_tmin", "osonb", "tmin_ort", "mean"), ("agu_tmin", "agustos", "tmin_ort", "mean"),
    ("sub_tmin", "subat", "tmin_ort", "mean"), ("agu_yagis", "agustos", "yagis_mm", "sum"),
    ("oara_yagis", "o_aralik", "yagis_mm", "sum"),
]
OZELLIK += [
    # TerraClimate (4 km) su dengesi ve SPEI
    ("oyaz_def", "oyaz", "tc_def", "sum"), ("yaz_def", "yaz", "tc_def", "sum"), ("kis_soil", "kis", "tc_soil", "mean"),
    ("cicek_soil", "cicek", "tc_soil", "mean"), ("yaz_pdsi", "yaz", "tc_pdsi", "mean"), ("cicek_vpd", "cicek", "tc_vpd", "mean"),
    ("yaz_vpd", "yaz", "tc_vpd", "mean"), ("yaz_aet", "yaz", "tc_aet", "sum"),
    ("spei12_oeyl", "o_eylul", "spei_12", "mean"), ("spei6_sub", "subat", "spei_6", "mean"),
    ("spei3_may", "mayis", "spei_3", "mean"), ("spei3_agu", "agustos", "spei_3", "mean"), ("spei12_eyl", "eylul", "spei_12", "mean"),
    # NASA POWER ek: nem ve ET
    ("kis_ozgulnem", "kis", "ozgul_nem", "mean"), ("cicek_ozgulnem", "cicek", "ozgul_nem", "mean"),
    ("cicek_vpdn", "cicek", "vpd_nasa", "mean"), ("yaz_vpdn", "yaz", "vpd_nasa", "mean"), ("yaz_et", "yaz", "et_nasa", "sum"),
    ("kis_profil", "kis", "toprak_profil", "mean"), ("cicek_uzundalga", "cicek", "uzun_dalga", "mean"),
    # MODIS LST, nem indeksi, onceki yil NPP
    ("kis_lstg", "kis", "lst_gunduz", "mean"), ("kis_lstn", "kis", "lst_gece", "mean"), ("cicek_lstg", "cicek", "lst_gunduz", "mean"),
    ("yaz_lstg", "yaz", "lst_gunduz", "mean"), ("nem_kis", "kis", "nem_indeksi", "mean"), ("nem_cicek", "cicek", "nem_indeksi", "mean"),
    ("nem_yaz", "yaz", "nem_indeksi", "mean"), ("npp_onceki", "o_aralik", "npp", "mean"),
]
ANOMALI_YOK = {"nao_djf", "ea_djf", "eawr_djf", "nino_osonb", "spei12_oeyl", "spei6_sub", "spei3_may", "spei3_agu",
               "spei12_eyl"}  # zaten standart anomali


def m_to_ym(Y, m):
    m = np.asarray(m)
    return Y + (m - 1) // 12, (m - 1) % 12 + 1


def aylik_tablo():
    """Gozlenmis aylik tablo: NASA POWER (+ varsa NDVI, iklim indeksleri). Eksik gunlu aylar dusurulur."""
    a = pd.read_csv(ROOT / "data/weather/nasa_power_aylik.csv")
    dim = pd.to_datetime(dict(year=a.yil, month=a.ay, day=1)).dt.days_in_month
    a = a[a.gun_sayisi >= dim - 1][["birim_id", "yil", "ay"] + HAVA]
    nd = ROOT / "data/ndvi/modis_ndvi_aylik.csv"
    if nd.exists():
        a = a.merge(pd.read_csv(nd)[["birim_id", "yil", "ay"] + NDVI], on=["birim_id", "yil", "ay"], how="outer")
    for rel, cols in EK.items():
        f = ROOT / rel
        if f.exists():
            e = pd.read_csv(f)
            e = e[["birim_id", "yil", "ay"] + [c for c in cols if c in e]].rename(columns=cols)
            a = a.merge(e, on=["birim_id", "yil", "ay"], how="outer")
    npp = ROOT / "data/modis/modis_npp_yillik.csv"
    if npp.exists():  # yillik NPP o yilin Aralik ayina yazilir (MOD17A3HGF ertesi yilin basinda yayimlanir)
        n = pd.read_csv(npp).rename(columns={"npp_kgC_m2": "npp"}).assign(ay=12)
        a = a.merge(n[["birim_id", "yil", "ay", "npp"]], on=["birim_id", "yil", "ay"], how="outer")
    for c in NDVI + INDEKS + EK_VARS:  # indeksler izgara() icinde birimden bagimsiz eklenir
        if c not in a:
            a[c] = np.nan
    return a


def izgara(M, yil_max):
    """birim x yil x ay tam izgara; her degisken icin onceki yillarin ayni ay ortalamasi (`_iklim`)."""
    keys = ["birim_id", "ay"]
    b = M.birim_id.unique()
    G = pd.MultiIndex.from_product([b, range(int(M.yil.min()), yil_max + 1), range(1, 13)],
                                   names=["birim_id", "yil", "ay"]).to_frame(index=False)
    G = G.merge(M, on=["birim_id", "yil", "ay"], how="left").sort_values(["birim_id", "ay", "yil"])
    ix = ROOT / "data/indices/iklim_indeksleri_aylik.csv"
    if ix.exists():  # indeksler birimden bagimsiz: NDVI-only satirlarda da dolsun
        i = pd.read_csv(ix).set_index(["yil", "ay"])[INDEKS]
        G = G.drop(columns=INDEKS).merge(i, left_on=["yil", "ay"], right_index=True, how="left")
    for c in HAVA + NDVI + INDEKS + EK_VARS:
        s = G[c]
        ok = s.notna().astype(float)
        cnt = ok.groupby([G.birim_id, G.ay]).cumsum() - ok
        tot = s.fillna(0).groupby([G.birim_id, G.ay]).cumsum() - s.fillna(0)
        G[c + "_iklim"] = (tot / cnt.replace(0, np.nan))
    return G.reset_index(drop=True)


def ozellikler(G, hedef_yillar, kesim, senaryo=None):
    """Hedef yillar icin ozellik tablosu (birim_id, yil, ozellikler...). senaryo: birim_id, yil, ay + degiskenler."""
    ms = np.arange(-6, 11)
    rows = []
    for Y in hedef_yillar:
        y, a = m_to_ym(Y, ms)
        rows.append(pd.DataFrame({"hedef": Y, "m": ms, "yil": y, "ay": a}))
    R = pd.concat(rows, ignore_index=True)
    R = R.merge(pd.DataFrame({"birim_id": G.birim_id.unique()}), how="cross")
    R = R.merge(G, on=["birim_id", "yil", "ay"], how="left")
    gelecek = R.m >= kesim
    vars_ = HAVA + NDVI + INDEKS + EK_VARS
    # `_iklim` (yil, ay) satirinda yil'dan onceki yillarin ortalamasidir. Bir onceki yilin ayni ayi da kesimden
    # sonraya dusuyorsa (orn. kesim 1 Ekim Y-1 iken Ekim Y), o ay henuz gozlenmemistir: klimatoloji bir yil
    # oncesinin satirindan (yil-1'den onceki yillar) alinir. tests/test_sizinti.py bunu dogrular.
    iklim_cols = [c + "_iklim" for c in vars_]
    onceki = G[["birim_id", "yil", "ay"] + iklim_cols].assign(yil=G.yil + 1)
    R = R.merge(onceki.rename(columns={c: c + "_onceki" for c in iklim_cols}), on=["birim_id", "yil", "ay"], how="left")
    onceki_gelecek = (R.m - 12) >= kesim
    if senaryo is not None:
        sc = senaryo.rename(columns={c: c + "_sen" for c in senaryo.columns if c in vars_})
        R = R.merge(sc, on=["birim_id", "yil", "ay"], how="left")
    for c in vars_:
        R[c + "_iklim"] = np.where(onceki_gelecek, R[c + "_iklim_onceki"], R[c + "_iklim"])
        fill = R[c + "_iklim"]
        if senaryo is not None and c + "_sen" in R:
            fill = R[c + "_sen"].fillna(fill)
        R[c] = np.where(gelecek, fill, R[c])
    out = []
    for kaynak, son in (("", ""), ("_iklim", "_ik")):
        cols = {}
        for ad, donem, col, agg in OZELLIK:
            sub = R[R.m.isin(list(DONEM[donem]))]
            g = sub.groupby(["birim_id", "hedef"])[col + kaynak]
            n = len(DONEM[donem])
            v = g.sum(min_count=n) if agg == "sum" else g.mean()
            v = v.where(g.count() == n)  # donemin tum aylari olmali
            cols[ad + son] = v
        out.append(pd.DataFrame(cols))
    F = pd.concat(out, axis=1)
    for ad, *_ in OZELLIK:
        if ad not in ANOMALI_YOK:
            F[ad + "_an"] = F[ad] - F[ad + "_ik"]
    F = F.drop(columns=[c for c in F if c.endswith("_ik")])
    return F.reset_index().rename(columns={"hedef": "yil"})


def ozellik_adlari(ndvi=True, indeks=True, ek=False):
    ad = []
    for a, _, col, _ in OZELLIK:
        if col in NDVI and not ndvi or col in INDEKS and not indeks or col in EK_VARS and not ek:
            continue
        ad.append(a)
        if a not in ANOMALI_YOK:
            ad.append(a + "_an")
    return ad


# ---------------------------------------------------------------- mevsimsel senaryolar (delta yontemi)

def senaryo_aylik(gunluk, anomali, uye=None):
    """{senaryo_adi: aylik tablo}. 'ort' = ECMWF ortalama anomalisi; '00'..'50' = uyeler."""
    gunluk = gunluk.copy()
    t = pd.to_datetime(gunluk.tarih)
    gunluk["yil"], gunluk["ay"], gunluk["doy"] = t.dt.year, t.dt.month, t.dt.dayofyear
    anomali = anomali.copy()
    anomali[["yil", "ay"]] = anomali["ay"].str.split("-", expand=True).astype(int)
    if uye is not None:
        uye = uye.copy()
        uye[["yil", "ay"]] = uye["ay"].str.split("-", expand=True).astype(int)
        uye["uye"] = uye["uye"].astype(str).str.zfill(2)
        uye["tort"] = (uye.temperature_2m_max + uye.temperature_2m_min) / 2
    gg = {k: v for k, v in gunluk.groupby(["birim_id", "ay"])}
    ug = {k: v for k, v in uye.groupby(["birim_id", "yil", "ay"])} if uye is not None else {}
    sen = {}
    for (b, Yf, mf), an in anomali.groupby(["birim_id", "yil", "ay"]):
        an = an.iloc[0]
        h = gg.get((b, mf))
        h = h[h.yil < Yf] if h is not None else None
        if h is None or h.empty or pd.isna(an.temperature_2m_anomaly):
            continue
        dT = {"ort": an.temperature_2m_anomaly}
        pm, pa = an.precipitation_mean, an.precipitation_anomaly
        r0 = float(np.clip(pm / max(pm - pa, 1.0), 0.25, 4.0)) if pd.notna(pm) and pd.notna(pa) else 1.0
        rr = {"ort": r0}
        rad0 = an.shortwave_radiation_anomaly * 0.0864 if pd.notna(an.shortwave_radiation_anomaly) else 0.0
        dR = {"ort": rad0}
        if uye is not None:
            u = ug.get((b, Yf, mf), uye.iloc[:0]).dropna(subset=["tort"])
            if len(u) > 5:
                for r in u.itertuples():
                    dT[r.uye] = dT["ort"] + r.tort - u.tort.mean()
                    pr = r.precipitation_sum / u.precipitation_sum.mean() if u.precipitation_sum.mean() > 0 else 1.0
                    rr[r.uye] = float(np.clip(r0 * (pr if pd.notna(pr) else 1.0), 0.0, 6.0))
                    dr = r.shortwave_radiation_sum - u.shortwave_radiation_sum.mean()
                    dR[r.uye] = rad0 + (dr if pd.notna(dr) else 0.0)
        dsm = an.soil_moisture_28_to_100cm_anomaly / 0.45 if pd.notna(an.soil_moisture_28_to_100cm_anomaly) else 0.0
        dsm_top = an.soil_moisture_0_to_7cm_anomaly / 0.45 if pd.notna(an.soil_moisture_0_to_7cm_anomaly) else 0.0
        names = list(dT)
        S = len(names)
        piv = {c: h.pivot_table(index="yil", columns="doy", values=c) for c in
               ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "ALLSKY_SFC_SW_DWN", "GWETROOT", "GWETTOP"]}
        doy = piv["T2M"].columns.to_numpy()
        lat = float(h.lat.iloc[0])
        ra = ra_mj(lat, doy)[None, None, :]
        dTv = np.array([dT[n] for n in names])[:, None, None]
        T = piv["T2M"].to_numpy()[None] + dTv
        TX = piv["T2M_MAX"].to_numpy()[None] + dTv
        TN = piv["T2M_MIN"].to_numpy()[None] + dTv
        P = piv["PRECTOTCORR"].to_numpy()[None] * np.array([rr[n] for n in names])[:, None, None]
        RS = piv["ALLSKY_SFC_SW_DWN"].to_numpy()[None] + np.array([dR[n] for n in names])[:, None, None]
        GW = np.clip(piv["GWETROOT"].to_numpy()[None] + dsm, 0, 1) * np.ones((S, 1, 1))
        GT = np.clip(piv["GWETTOP"].to_numpy()[None] + dsm_top, 0, 1) * np.ones((S, 1, 1))
        valid = np.isfinite(T)
        et0 = np.clip(0.0023 * 0.408 * ra * (T + 17.8) * np.sqrt(np.clip(TX - TN, 0, None)), 0, None)

        def msum(x):
            return np.nanmean(np.nansum(np.where(valid, x, np.nan), axis=2), axis=1)

        def mmean(x):
            return np.nanmean(np.nanmean(x, axis=2), axis=1)

        with np.errstate(all="ignore"):
            yag, e0 = msum(P), msum(et0)
            vals = dict(
                t2m_ort=mmean(T), tmax_ort=mmean(TX), tmin_ort=mmean(TN), yagis_mm=yag, et0_hs_mm=e0,
                su_acigi_mm=yag - e0, toprak_nem_kok=mmean(GW), toprak_nem_ust=mmean(GT),
                radyasyon_MJ_ort=mmean(RS), don_gunu=msum((TN < 0) * 1.0), sicak_gun_30=msum((TX >= 30) * 1.0),
                sicak_gun_35=msum((TX >= 35) * 1.0), gun_t_alti_7=msum((T <= 7.2) * 1.0),
                gun_t_alti_12=msum((T <= 12.5) * 1.0), gdd10=msum(np.clip(T - 10, 0, None)))
        for i, n in enumerate(names):
            sen.setdefault(n, []).append({"birim_id": b, "yil": Yf, "ay": mf, **{k: v[i] for k, v in vals.items()}})
    return {k: pd.DataFrame(v) for k, v in sen.items()}
