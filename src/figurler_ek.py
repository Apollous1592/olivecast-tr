"""Ek yayin figurleri (7-15); src/figurler.py ile ayni MATLAB / IEEE stili, etiketler Ingilizce (EE4197 raporu).

Butun sayilar kayitli ciktilardan okunur, elle yazilmis sonuc yoktur:
  fig7   sistem mimarisi (blok diyagram)
  fig8   hata ayrisimi: ham / ulusal toplam sabit / il toplami sabit (ton WAPE)
  fig9   denenen yontemlerin etkisi, 1 Haziran (h = 1; egitim penceresi duzeltmesinden etkilenmez)
  fig10  il x yil isaretli hata isi haritasi
  fig11  ilce haritasi: 2026 verim tahmini ve 2025'e gore degisim
  fig12  SHAP onemi (1 Haziran) ve 2026 tahmininin katki ayrisimi
  fig13  kis soguklamasi 1982-2026 ve CMIP6 maruziyeti
  fig14  Turkiye uretimi 1961-2025 ve yillik salinim genligi
  fig15  tahmin - gozlem sacilimi, TUIK oncesi / sonrasi

  python src/figurler_ek.py [--yalniz fig9,fig13]
Cikti: docs/figurler/fig<no>_*.pdf ve .png (600 DPI)
"""
from __future__ import annotations

import argparse
import json

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PatchCollection
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon
from scipy.stats import theilslopes

from figurler import (C_BLUE, C_GOLD, C_GRAY, C_NAVY, C_PURPLE, C_RED, C_TEAL, ROOT, _geojson_patches,
                      apply_academic_style, save_fig)

M = ROOT / "data/model"
V2 = M / "v2"
S, ST = "arama|secili", "arama|secili+tuik"


def wape(y, f, w):
    return float((w * (y - f).abs()).sum() / (w * y).sum())


def dogrulama():
    """Kayitli dogrulama tahminleri + gerceklesen meyve veren agac sayisi (ton agirligi)."""
    t = pd.read_csv(M / "dogrulama_tahminleri.csv.gz")
    p = pd.read_csv(ROOT / "data/il17/olive_birim_panel_il17.csv")
    p = p[p.tur == "toplam"][["birim_id", "yil", "agac_veren"]]
    t = t.merge(p, on=["birim_id", "yil"], how="left", validate="many_to_one")
    t = t[t.y.notna() & (t.y > 0)]
    if t.agac_veren.isna().any():
        raise ValueError("agac sayisi eksik dogrulama satiri var")
    return t


# ------------------------------------------------------------------ fig7
def fig7():
    fig, ax = plt.subplots(figsize=(11.4, 4.9))
    ax.set_xlim(0, 114)
    ax.set_ylim(0, 53)
    ax.axis("off")

    def kutu(x, y, w, h, baslik, satirlar, renk):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.8", facecolor="white",
                                    edgecolor=renk, linewidth=1.3, zorder=2))
        ax.add_patch(FancyBboxPatch((x, y + h - 4.2), w, 4.2, boxstyle="round,pad=0,rounding_size=0.8", facecolor=renk,
                                    edgecolor=renk, linewidth=1.3, zorder=3))
        ax.text(x + w / 2, y + h - 2.15, baslik, ha="center", va="center", color="white", fontsize=9.3, fontweight="bold",
                zorder=4)
        ax.text(x + 1.3, y + h - 5.6, "\n".join(satirlar), ha="left", va="top", fontsize=9.2, linespacing=1.5, zorder=4)

    def ok(a, b, renk="#333333", stil="-"):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, color=renk, linewidth=1.2, linestyle=stil,
                                     shrinkA=0, shrinkB=0, zorder=1))

    kutu(1, 17, 25, 33, "Data sources", [
        "TÜİK MEDAS district panel", "TÜİK 1st / 2nd estimates", "NASA POWER daily weather", "ECMWF SEAS5 (51 members)",
        "TerraClimate, SPEI", "MODIS NDVI, LST", "NAO, EA, EA/WR, Niño 3.4"], C_NAVY)
    kutu(31, 17, 24, 33, "Causal features", [
        "Cutoff date $\\kappa$ per target year", "Unseen months: SEAS5", "  or climatology", "Yield lags from $Y-h$",
        "Phenological windows:", "  chilling, flowering,", "  summer, autumn"], C_BLUE)
    kutu(60, 34, 24, 16, "Leakage gate (CI)", ["Automated pytest suite", "Model step runs only if", "all leakage tests pass"], C_RED)
    kutu(60, 11, 24, 19, "Forecast engine", ["HGB + XGBoost, $L_1$ loss", "352 training units", "Scale to TÜİK estimate",
                                             "  (from 1 June onward)"], C_TEAL)
    kutu(89, 34, 24, 16, "Validation", ["Expanding window", "2012–2025, year $\\leq Y-h$", "Residuals $\\rightarrow$ intervals"], C_PURPLE)
    kutu(89, 11, 24, 19, "Outputs", ["123 units, 142 districts", "P5–P95 intervals", "TreeSHAP attribution", "Interactive map"], "#7A5C00")
    ok((26, 33.5), (31, 33.5))
    ok((55, 42), (60, 42))
    ok((72, 34), (72, 30))
    ok((84, 20.5), (89, 20.5))
    ok((84, 25.5), (89, 36))
    ok((101, 34), (101, 30))
    ax.add_patch(FancyBboxPatch((1, 1), 112, 6, boxstyle="round,pad=0,rounding_size=0.8", facecolor="#F3F4F6",
                                edgecolor="#888888", linewidth=0.9))
    ax.text(57, 4, "GitHub Actions, daily: download → bulletin check → leakage tests → forecast → commit   |   full re-validation every Monday",
            ha="center", va="center", fontsize=8.8)
    for x in (13.5, 43, 72, 101):
        ok((x, 7), (x, 17 if x < 50 else 11), "#888888", "--")
    save_fig(fig, "fig7_system_architecture")


# ------------------------------------------------------------------ fig8
def fig8():
    t = dogrulama()
    adlar = ["raw", "national", "province"]

    def yillik(k, m):
        v = t[(t.kesim == k)].dropna(subset=[m]).copy()
        v["raw"] = v[m]
        for ad, grup in (("national", ["yil"]), ("province", ["yil", "il"])):
            g = v.assign(u=v.agac_veren * v.y, f=v.agac_veren * v[m]).groupby(grup)[["u", "f"]].transform("sum")
            v[ad] = v[m] * g.u / g.f
        return pd.DataFrame({a: {Y: wape(g.y, g[a], g.agac_veren) for Y, g in v.groupby("yil")} for a in adlar})

    e6 = yillik(6, S)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.4, 4.2), gridspec_kw={"width_ratios": [1.35, 1]})
    for ad, r, mk, et in (("raw", C_NAVY, "o", "Forecast as issued"), ("national", C_GOLD, "s", "National total known"),
                          ("province", C_TEAL, "D", "Provincial totals known")):
        a1.plot(e6.index, e6[ad], color=r, marker=mk, label=f"{et} (mean {e6[ad].mean():.3f})")
    a1.fill_between(e6.index, e6.province, e6.national, color=C_TEAL, alpha=0.10)
    a1.set_xticks(range(2012, 2026, 2))
    a1.set_ylim(0, None)
    a1.set_xlabel("Harvest year")
    a1.set_ylabel("District Ton WAPE")
    a1.set_title("(a) Error Left After Fixing Higher-Level Totals (1 June)", loc="left", pad=6)
    a1.legend(loc="lower left", ncol=1)
    kes = [(-1, S, "Nov 1\n($Y-1$)"), (6, S, "Jun 1"), (6, ST, "Jun 1\n+ TÜİK 1st"), (11, ST, "Nov 1\n+ TÜİK 2nd")]
    O = pd.DataFrame({et: yillik(k, m).mean() for k, m, et in kes}).T
    x, w = np.arange(len(O)), 0.26
    for i, (ad, r) in enumerate(zip(adlar, (C_NAVY, C_GOLD, C_TEAL))):
        b = a2.bar(x + (i - 1) * w, O[ad], w * 0.94, color=r, edgecolor="#222222", linewidth=0.5)
        a2.bar_label(b, fmt="%.2f", fontsize=7.6, padding=1.5)
    a2.set_xticks(x, O.index)
    a2.set_ylim(0, 0.5)
    a2.grid(axis="x", visible=False)
    a2.set_ylabel("14-year mean Ton WAPE")
    a2.set_title("(b) Same Decomposition by Cutoff", loc="left", pad=6)
    fig.tight_layout(w_pad=2)
    save_fig(fig, "fig8_error_decomposition")
    print(O.round(4).to_string())


# ------------------------------------------------------------------ fig9
def fig9():
    """Eslestirilmis yillik fark (yil ort. verim wMAPE), her deney kendi betigindeki referansa gore, 1 Haziran."""
    def kayitli(dosya, yeni, ref, k=6):
        t = pd.read_csv(V2 / dosya)
        t = t[(t.kesim == k) & t.y.notna()] if "kesim" in t else t[t.y.notna()]
        t = t.dropna(subset=[yeni, ref])
        d = pd.Series({Y: wape(g.y, g[yeni], g.uretim_ton) - wape(g.y, g[ref], g.uretim_ton) for Y, g in t.groupby("yil")})
        return d.mean(), d.std(ddof=1) / np.sqrt(len(d))

    def fark(dosya, yeni, ref, kol="yil_ort", ad="model"):
        r = pd.read_csv(V2 / dosya).drop_duplicates(ad).set_index(ad)[kol]
        return r[yeni] - r[ref], np.nan

    dk = pd.read_csv(V2 / "v3_deney_sonuclari.csv").set_index("deney")
    camp = lambda ad: tuple(dk.loc[ad, ["mevcut_fark", "mevcut_se"]])  # noqa: E731
    vb = pd.read_csv(V2 / "v3_birim_6.csv").set_index("model")
    ts = pd.read_csv(V2 / "tsfm.csv")
    ts = ts[ts.kesim == 6].set_index("model")
    hi = pd.read_csv(V2 / "hiyerarsik_6.csv").set_index("yontem").loc["hiyerarsik - arama|secili"]
    ram = pd.read_csv(V2 / "ramos_tahmin.csv.gz")
    ram = ram[(ram.model == "svr_rbf") & (ram.tasarim == "genisleyen_pencere")]
    t = dogrulama()
    t = t[t.kesim == 6].merge(ram[["birim_id", "yil", "p"]], on=["birim_id", "yil"]).dropna(subset=["ort3", S])
    d = pd.Series({Y: wape(g.y, g.p, g.uretim_ton) - wape(g.y, g[S], g.uretim_ton) for Y, g in t.groupby("yil")})
    nn = pd.read_csv(V2 / "nn_tahmin_6.csv.gz")
    dt_ = pd.read_csv(V2 / "deney_tahmin.csv.gz")
    dt_ = dt_[dt_.kesim == 6][["birim_id", "yil", "v1set|ham|l1"]]
    nn = nn.merge(dt_, on=["birim_id", "yil"]).dropna(subset=["y", "v1set|nn", "v1set|ham|l1"])
    dn = pd.Series({Y: wape(g.y, g["v1set|nn"], g.uretim_ton) - wape(g.y, g["v1set|ham|l1"], g.uretim_ton)
                    for Y, g in nn.groupby("yil")})
    se = lambda x: x.std(ddof=1) / np.sqrt(len(x))  # noqa: E731
    satir = [
        ("Official data", "TÜİK 1st-estimate calibration", *camp("TÜİK 1. tahmin kalibrasyonu, 1 Haziran")),
        ("Ensembles", "+ Chronos-2 with weather (50/50)", *ts.loc["ortalama_chronos2_grup_hava", ["mevcut_fark", "mevcut_se"]]),
        ("Ensembles", "+ Random Forest (50/50)", vb.loc["v1+rf", "fark"], vb.loc["v1+rf", "fark_se"]),
        ("Ensembles", "+ Chronos-2, no weather (50/50)", *ts.loc["ortalama_chronos2_grup", ["mevcut_fark", "mevcut_se"]]),
        ("Features", "Drop calendar year", *camp("H1 yıl özelliği çıkarıldı, 1 Haziran")),
        ("Features", "Neighbour-unit lags", *camp("H4 komşu birim gecikmeleri, 1 Haziran")),
        ("Features", "Long-run unit traits", vb.loc["v1+birim", "fark"], vb.loc["v1+birim", "fark_se"]),
        ("Features", "15-feature core set", *fark("secim_6.csv", "cekirdek_min", "v1")),
        ("Features", "GDD-based flowering window", *fark("fenoloji_6.csv", "v1+fen|l1", "v1|l1")),
        ("Features", "Landsat olive-mask indices", *fark("uydu_6.csv", "v1+uydu", "v1")),
        ("Training", "Tree-count sample weights", *camp("H7 ağaç sayısı ağırlığı, 1 Haziran")),
        ("Training", "Extreme-year sample weights", *fark("secim_6.csv", "uc_agirlik", "v1")),
        ("Training", "Pseudo-Huber loss ($\\delta=2$)", *fark("fenoloji_6.csv", "v1|huber2", "v1|l1")),
        ("Training", "Ratio target (yield / 3-yr mean)", *kayitli("deney_tahmin.csv.gz", "v1set|ort3|l1", "v1set|ham|l1")),
        ("Structure", "Hierarchical provincial Ridge", hi.wMAPE_yil_ort, hi.wMAPE_havuz),
        ("Structure", "LightGBM (untuned)", *camp("LightGBM (ayarsız), 1 Haziran")),
        ("Structure", "SVR after Ramos et al. (2025)", d.mean(), se(d)),
        ("Structure", "Neural network (embeddings + MLP)", dn.mean(), se(dn)),
    ]
    R = pd.DataFrame(satir, columns=["grup", "ad", "fark", "se"])
    R.to_csv(V2 / "figur9_deney_etkileri.csv", index=False)
    renk = {"Official data": C_TEAL, "Ensembles": C_GOLD, "Features": C_BLUE, "Training": C_PURPLE, "Structure": C_RED}
    fig, ax = plt.subplots(figsize=(8.6, 6.0))
    y = np.arange(len(R))[::-1]
    ax.axvspan(-0.062, -0.005, color=C_TEAL, alpha=0.07, zorder=0)
    ax.axvline(0, color="#222222", linewidth=1)
    ax.axvline(-0.005, color=C_TEAL, linewidth=1, linestyle="--")
    for yi, r in zip(y, R.itertuples()):
        if np.isfinite(r.se):
            ax.errorbar(r.fark, yi, xerr=1.96 * r.se, fmt="none", ecolor=renk[r.grup], elinewidth=1.3, capsize=3)
        ax.plot(r.fark, yi, "o", color=renk[r.grup], markersize=6, markeredgecolor="#222222", markeredgewidth=0.5,
                markerfacecolor=renk[r.grup] if np.isfinite(r.se) else "white")
        ax.text(0.158, yi, f"{r.fark:+.4f}", va="center", ha="right", fontsize=8)
    ax.set_yticks(y, R.ad)
    ax.set_xlim(-0.062, 0.161)
    ax.set_xticks(np.arange(-0.05, 0.126, 0.025))
    ax.set_ylim(-0.7, len(R) - 0.3)
    ax.set_xlabel("Change in 14-year mean yield wMAPE vs. the experiment's own reference (negative = better)")
    ax.set_title("Effect of Alternative Data, Features and Models at the 1 June Cutoff", loc="left", pad=6)
    h = [mpl.lines.Line2D([], [], marker="o", linestyle="", color=c, markeredgecolor="#222222", markeredgewidth=0.5, label=g)
         for g, c in renk.items()]
    h += [mpl.lines.Line2D([], [], marker="o", linestyle="", markerfacecolor="white", markeredgecolor="#222222", label="SE not stored"),
          mpl.lines.Line2D([], [], color=C_TEAL, linestyle="--", label="Pre-set gain threshold ($-0.005$)")]
    ax.legend(handles=h, loc="upper right", bbox_to_anchor=(0.90, 1.0), fontsize=7.8)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    save_fig(fig, "fig9_experiment_effects")
    print(R.round(4).to_string(index=False))


# ------------------------------------------------------------------ fig10
def fig10():
    t = dogrulama()

    def tablo(k, m):
        v = t[t.kesim == k].dropna(subset=[m])
        g = v.assign(u=v.agac_veren * v.y, f=v.agac_veren * v[m]).groupby(["il", "yil"])[["u", "f"]].sum()
        return np.log2(g.f / g.u).unstack("yil"), g.u.groupby("il").sum()

    A, w = tablo(6, S)
    B, _ = tablo(11, ST)
    sira = w.sort_values(ascending=False).index
    fig, axs = plt.subplots(1, 2, figsize=(11.4, 5.0), sharey=True)
    for ax, T, b in ((axs[0], A, "(a) 1 June, Model Only"), (axs[1], B, "(b) 1 November, + TÜİK 2nd Estimate")):
        im = ax.imshow(T.loc[sira], cmap="RdBu_r", vmin=-2, vmax=2, aspect="auto")
        ax.set_xticks(range(T.shape[1]), T.columns, rotation=60)
        ax.set_yticks(range(len(sira)), sira)
        ax.grid(False)
        ax.tick_params(top=False, right=False, length=0)
        ax.set_xticks(np.arange(-0.5, T.shape[1]), minor=True)
        ax.set_yticks(np.arange(-0.5, len(sira)), minor=True)
        ax.grid(which="minor", color="white", linewidth=0.8, linestyle="-", alpha=1)
        ax.tick_params(which="minor", length=0)
        ax.set_title(b, loc="left", pad=6)
        ax.set_xlabel("Harvest year")
    axs[0].set_ylabel("Province (by output, largest first)")
    fig.tight_layout(w_pad=1.5)
    c = fig.colorbar(im, ax=axs, fraction=0.022, pad=0.015, ticks=[-2, -1, 0, 1, 2], extend="both")
    c.ax.set_yticklabels(["¼×", "½×", "1×", "2×", "4×"])
    c.set_label("Forecast / actual provincial output")
    save_fig(fig, "fig10_province_year_error")


# ------------------------------------------------------------------ fig11
def fig11():
    d = pd.read_csv(M / "tahmin_ilce_2026.csv").set_index("kod")
    geo = json.loads((ROOT / "data/geo/ilce_sinirlari.geojson").read_text(encoding="utf-8"))["features"]
    zemin = _geojson_patches(ROOT / "data/geo/il_sinirlari.geojson")
    oran = np.log2(d.uretim_tahmin_ton / d.son_uretim_ton.where(d.son_uretim_ton > 0))
    fig, axs = plt.subplots(2, 1, figsize=(8.6, 8.6))
    for ax, deger, cmap, norm, et, b in (
            (axs[0], d.verim_tahmin_kg, "YlGn", mpl.colors.Normalize(0, float(np.nanpercentile(d.verim_tahmin_kg, 97))),
             "Forecast yield 2026 (kg / bearing tree)", "(a) District Yield Forecast, Harvest 2026"),
            (axs[1], oran, "PuOr", mpl.colors.Normalize(-3, 3), "2026 forecast / 2025 output", "(b) Forecast Change from the 2025 Harvest")):
        ax.add_collection(PatchCollection(zemin, facecolor="#F3F4F6", edgecolor="#B8BEC8", linewidth=0.45))
        ps, vs, eksik = [], [], []
        for f in geo:
            v = deger.get(f["properties"]["kod"], np.nan)
            g = f["geometry"]
            for halka in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
                (ps if np.isfinite(v) else eksik).append(Polygon(halka[0], closed=True))
                if np.isfinite(v):
                    vs.append(v)
        pc = PatchCollection(ps, cmap=cmap, norm=norm, edgecolor="#333333", linewidth=0.35)
        pc.set_array(np.array(vs))
        ax.add_collection(pc)
        if eksik:
            ax.add_collection(PatchCollection(eksik, facecolor="white", edgecolor="#333333", linewidth=0.35, hatch="////"))
        cb = fig.colorbar(pc, ax=ax, fraction=0.025, pad=0.015, extend="max" if cmap == "YlGn" else "both")
        cb.set_label(et)
        if cmap == "PuOr":
            cb.set_ticks([-3, -2, -1, 0, 1, 2, 3], labels=["⅛×", "¼×", "½×", "1×", "2×", "4×", "8×"])
        ax.legend(handles=[mpl.patches.Patch(facecolor="#F3F4F6", edgecolor="#B8BEC8", label="Not in the 123-unit panel")],
                  loc="center", bbox_to_anchor=(0.52, 0.6))
        ax.set_xlim(25.6, 38.6)
        ax.set_ylim(35.75, 41.3)
        ax.set_aspect(1.27)
        ax.set_xlabel("Longitude (°E)")
        ax.set_ylabel("Latitude (°N)")
        ax.set_title(b, loc="left", pad=6)
    fig.tight_layout(h_pad=1.5)
    save_fig(fig, "fig11_forecast_maps")
    print("fig11 eslesen ilce", len(set(f["properties"]["kod"] for f in geo) & set(d.index)), "/", len(geo),
          "; 2025 uretimi 0/eksik:", int(oran.isna().sum()))


# ------------------------------------------------------------------ fig12
def fig12():
    o = pd.read_csv(M / "ozellik_onemi.csv")
    o = o[o.kesim == 6].sort_values("ort_abs_shap_kg", ascending=False)
    ad = {"lag1": "Yield $Y-1$", "lag2": "Yield $Y-2$", "lag3": "Yield $Y-3$", "ort3": "3-yr mean yield", "agac_log": "Bearing trees (log)",
          "yil": "Calendar year", "il_kod": "Province", "nao_djf": "NAO (DJF)", "ea_djf": "EA (DJF)", "eawr_djf": "EA/WR (DJF)",
          "nino_osonb": "Niño 3.4 (prev. autumn)"}
    on = {"oyaz": "Prev. summer", "osonb": "Prev. autumn", "kis": "Winter", "mart": "March", "cicek": "Flowering", "yaz": "Summer",
          "sonb": "Autumn", "hidro": "Hydro-year", "agu": "August", "sub": "February", "oara": "Prev. December"}
    son = {"yagis": "rain", "tmin": "Tmin", "tmax": "Tmax", "t": "Tmean", "don": "frost days", "rad": "radiation", "toprak": "soil wetness",
           "suacigi": "water balance", "sicak35": "days ≥35 °C", "sicak30": "days ≥30 °C", "gdd": "GDD", "alti7": "days ≤7.2 °C",
           "alti12": "days ≤12.5 °C", "soguksaat": "chill hours"}

    def etiket(f):
        if f in ad:
            return ad[f]
        an = f.endswith("_an")
        a, b = f.removesuffix("_an").split("_", 1)
        return f"{on[a]} {son[b]}{' (anom.)' if an else ''}"

    gecmis = {"lag1", "lag2", "lag3", "ort3"}
    yapi = {"agac_log", "yil", "il_kod"}
    renk = lambda f: C_NAVY if f in gecmis else C_GOLD if f in yapi else C_TEAL  # noqa: E731
    u = o.head(15)[::-1]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.4, 4.7), gridspec_kw={"width_ratios": [1, 1.25]})
    a1.barh([etiket(f) for f in u.ozellik], u.ort_abs_shap_kg, color=[renk(f) for f in u.ozellik], edgecolor="#222222", linewidth=0.5)
    pay = o.groupby(o.ozellik.map(lambda f: "Past yield" if f in gecmis else "Trees, year, province" if f in yapi else "Weather, climate indices")
                    ).ort_abs_shap_kg.sum()
    pay = pay / pay.sum() * 100
    h = [mpl.patches.Patch(facecolor=c, edgecolor="#222222", linewidth=0.5, label=f"{g} ({pay[g]:.0f}% of total)")
         for g, c in (("Past yield", C_NAVY), ("Trees, year, province", C_GOLD), ("Weather, climate indices", C_TEAL))]
    a1.legend(handles=h, loc="lower right")
    a1.set_xlabel("Mean |SHAP| (kg / tree)")
    a1.set_title("(a) Global Attribution, 1 June Model (Top 15)", loc="left", pad=6)
    a1.grid(axis="y", visible=False)

    A = pd.read_csv(M / "aciklama_2026.csv")
    w = A.agac_veren_son.fillna(0)
    gr = [("Geçmiş verim (var/yok yılı)", "Past\nyield"), ("Ağaç sayısı, trend, il", "Trees,\nyear, prov."),
          ("Önceki yaz–sonbahar", "Prev. sum.\n& autumn"), ("Kış", "Winter"), ("Çiçeklenme", "Flower-\ning"),
          ("Yaz–sonbahar", "Summer &\nautumn"), ("TÜİK kalibrasyonu", "TÜİK\ncalibration")]
    ort = lambda c: float(np.average(A[c], weights=w))  # noqa: E731
    taban, tahmin = ort("taban_kg"), ort("verim_tahmin_kg")
    alt = taban
    a2.bar(0, taban, color=C_GRAY, edgecolor="#222222", linewidth=0.5)
    a2.text(0, taban + 0.4, f"{taban:.1f}", ha="center", fontsize=8)
    for i, (c, _) in enumerate(gr, 1):
        v = ort(c)
        a2.bar(i, v, bottom=alt, color=C_TEAL if v >= 0 else C_RED, edgecolor="#222222", linewidth=0.5)
        a2.plot([i - 1.4, i + 0.4], [alt, alt], color="#777777", linewidth=0.7)
        alt += v
        a2.text(i, max(alt, alt - v) + 0.4, f"{v:+.1f}", ha="center", fontsize=8)
    if abs(alt - tahmin) > 0.05:
        raise ValueError(f"katki toplami tahmini vermiyor: {alt:.3f} / {tahmin:.3f}")
    n = len(gr) + 1
    a2.bar(n, tahmin, color=C_NAVY, edgecolor="#222222", linewidth=0.5)
    a2.text(n, tahmin + 0.4, f"{tahmin:.1f}", ha="center", fontsize=8)
    a2.set_xticks(range(n + 1), ["Base\nvalue"] + [e for _, e in gr] + ["2026\nforecast"], fontsize=6.9)
    a2.set_ylabel("Tree-weighted mean yield (kg / tree)")
    a2.set_ylim(0, tahmin * 1.13)
    a2.set_title("(b) How the 2026 Forecast Is Built", loc="left", pad=6)
    a2.grid(axis="x", visible=False)
    fig.tight_layout(w_pad=1.6)
    save_fig(fig, "fig12_feature_attribution")
    print(pay.round(1).to_dict(), round(taban, 2), round(tahmin, 2))


# ------------------------------------------------------------------ fig13
def fig13():
    k = pd.read_csv(V2 / "soguklama_kis.csv")
    s = k.groupby("yil").soguk_saat
    y, a, b = s.mean(), s.quantile(0.25), s.quantile(0.75)
    sl = theilslopes(y.values, y.index.values)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.4, 4.4), gridspec_kw={"width_ratios": [1.2, 1]})
    a1.fill_between(y.index, a, b, color=C_BLUE, alpha=0.15, label="Interquartile range, 123 units")
    a1.plot(y.index, y, color=C_NAVY, marker="o", markersize=3.6, label="Mean of 123 units")
    a1.plot(y.index, sl[1] + sl[0] * y.index.values, color=C_RED, linestyle="--",
            label=f"Theil–Sen trend: {sl[0] * 10:+.0f} h/decade (95% CI {sl[2] * 10:+.0f}, {sl[3] * 10:+.0f})")
    for e, ad in ((520, "Memecik 520 h"), (410, "Gemlik 410 h")):
        a1.axhline(e, color="#666666", linewidth=0.9, linestyle=":")
        a1.text(1982, e + 14, ad, fontsize=7.8, color="#444444")
    a1.set_ylim(300, None)
    a1.set_xlabel("Winter (Nov $Y-1$ – Feb $Y$)")
    a1.set_ylabel("Chilling hours below 7.2 °C")
    a1.set_title("(a) Observed Winter Chilling, 1982–2026", loc="left", pad=6)
    a1.legend(loc="upper right", fontsize=7.8)
    c = pd.read_csv(V2 / "soguklama_cmip6.csv").set_index("senaryo")["alti_Memecik_uretim_%"]
    don = ["2020-2039", "2040-2059", "2080-2099"]
    for i, (sp, ad, r) in enumerate((("ssp126", "SSP1-2.6", C_TEAL), ("ssp245", "SSP2-4.5", C_GOLD), ("ssp585", "SSP5-8.5", C_RED))):
        x = np.arange(3) + (i - 1) * 0.22
        m = np.array([c[f"{sp} {d} median"] for d in don])
        lo, hi = (np.array([c[f"{sp} {d} {q}"] for d in don]) for q in ("p10", "p90"))
        a2.errorbar(x, m, yerr=[m - lo, hi - m], fmt="o", color=r, ecolor=r, elinewidth=1.5, capsize=4, markersize=6,
                    markeredgecolor="#222222", markeredgewidth=0.5, label=ad)
        for xi, mi in zip(x, m):
            a2.text(xi + 0.035, mi + 1.2, f"{mi:.0f}", fontsize=7.8)
    g = c["gozlenen 2016-2025"]
    a2.axhline(g, color="#444444", linewidth=1, linestyle="--", label=f"Observed 2016–2025 ({g:.0f}%)")
    a2.set_xticks(range(3), [d.replace("-", "–") for d in don])
    a2.set_ylim(0, 78)
    a2.set_ylabel("Output share of units below 520 h (%)")
    a2.set_title("(b) CMIP6 Exposure: Median and P10–P90 of 27 Models", loc="left", pad=6)
    a2.legend(loc="upper left")
    a2.grid(axis="x", visible=False)
    fig.tight_layout(w_pad=2)
    save_fig(fig, "fig13_chilling_cmip6")


# ------------------------------------------------------------------ fig14
def fig14():
    P = pd.read_csv(ROOT / "data/raw/fao/fao_tr_zeytin.csv").set_index("yil").uretim_ton
    t = pd.read_csv(ROOT / "data/raw/tuik_tahmin/zeytin_tahminleri.csv")
    kes = t[(t.kaynak == "TÜİK") & (t.tur == "toplam") & (t.tahmin_turu == "kesin")].set_index("yil").zeytin_ton
    P = kes.combine_first(P).sort_index() / 1e6
    d = np.log(P).diff()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9.6, 5.6), sharex=True, gridspec_kw={"height_ratios": [1.35, 1]})
    a1.bar(P.index, P, color=[C_NAVY if v >= 0 else "#9DB7D5" for v in d.fillna(0)], edgecolor="#222222", linewidth=0.35)
    a1.set_ylabel("Olive output (Mt)")
    a1.set_title("(a) National Output, 1961–2025", loc="left", pad=6)
    a1.legend(handles=[mpl.patches.Patch(facecolor=C_NAVY, label="Up from previous year"),
                       mpl.patches.Patch(facecolor="#9DB7D5", label="Down from previous year")], loc="upper left")
    a1.grid(axis="x", visible=False)
    a2.vlines(d.index, 0, d.abs(), color="#AAAAAA", linewidth=1.4)
    r = d.abs().rolling(5, center=True).mean()
    a2.plot(r.index, r, color=C_RED, linewidth=1.9, label="Centred 5-year mean")
    a2.axvspan(2004, 2021.5, color=C_GOLD, alpha=0.13)
    a2.text(2012.7, 1.22, "2004–2021: damped", ha="center", fontsize=8.3)
    a2.set_ylim(0, 1.42)
    a2.set_xlim(1960, 2026.2)
    a2.set_ylabel("$|\\Delta \\ln$ output$|$")
    a2.set_xlabel("Harvest year")
    a2.set_title("(b) Size of Year-to-Year Swings", loc="left", pad=6)
    a2.legend(loc="upper left")
    fig.tight_layout(h_pad=1)
    save_fig(fig, "fig14_national_alternation")
    print("ortalama |dlnP|:", {f"{a}-{b}": round(float(d.abs().loc[a:b].mean()), 2) for a, b in ((1962, 1989), (1990, 2003), (2004, 2021), (2022, 2025))})


# ------------------------------------------------------------------ fig15
def fig15():
    t = dogrulama()
    fig, axs = plt.subplots(1, 2, figsize=(11.0, 5.0), sharex=True, sharey=True)
    lim = (0.4, 130)
    for ax, k, m, b in ((axs[0], -1, S, "(a) 1 November ($Y-1$), Model Only"), (axs[1], 11, ST, "(b) 1 November, + TÜİK 2nd Estimate")):
        v = t[t.kesim == k].dropna(subset=[m])
        once = v[v.yil < 2022]
        sonra = v[v.yil >= 2022]
        ax.plot(lim, lim, color="#222222", linewidth=1)
        for q in (0.5, 2):
            ax.plot(lim, [q * x for x in lim], color="#888888", linewidth=0.8, linestyle="--")
        ax.scatter(once.y, once[m], s=9, color=C_BLUE, alpha=0.4, linewidths=0, label="2012–2021")
        ax.scatter(sonra.y, sonra[m], s=11, color=C_RED, alpha=0.6, linewidths=0, label="2022–2025")
        ic = ((v[m] / v.y) .between(0.5, 2)).mean() * 100
        yo = np.mean([wape(g.y, g[m], g.agac_veren) for _, g in v.groupby("yil")])
        ax.text(0.97, 0.04, f"n = {len(v):,}\nMean Ton WAPE = {yo:.3f}\nWithin factor 2: {ic:.0f}%", transform=ax.transAxes, ha="right",
                va="bottom", fontsize=8.4, bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#BBBBBB"))
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        ax.set_aspect("equal")
        f = mpl.ticker.FuncFormatter(lambda x, _: f"{x:g}")
        ax.xaxis.set_major_formatter(f)
        ax.yaxis.set_major_formatter(f)
        ax.set_xlabel("Observed yield (kg / tree)")
        ax.set_title(b, loc="left", pad=6)
        ax.legend(loc="upper left", markerscale=2)
    axs[0].set_ylabel("Out-of-sample forecast (kg / tree)")
    fig.tight_layout(w_pad=2)
    save_fig(fig, "fig15_forecast_vs_observed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yalniz", default="", help="virgulle: fig7,...,fig15")
    a = ap.parse_args()
    apply_academic_style()
    mpl.rcParams["axes.axisbelow"] = True
    hepsi = {f.__name__: f for f in (fig7, fig8, fig9, fig10, fig11, fig12, fig13, fig14, fig15)}
    for ad in a.yalniz.split(",") if a.yalniz else hepsi:
        hepsi[ad]()


if __name__ == "__main__":
    main()
