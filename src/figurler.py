"""Publication-grade (MATLAB / IEEE style) figure generator for OliveCast-TR.

Generates 6 multi-panel vector PDF + 600 DPI PNG figures directly from the
repository's processed panel, out-of-sample validation, TSFM benchmark,
spatial autocorrelation, conformal uncertainty, and chilling scenario files.

Usage:
    python src/figurler.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "figurler"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Okabe-Ito / Paul Tol colorblind-safe academic palette
C_NAVY = "#004488"      # Primary model / observed
C_RED = "#BB5566"       # Baseline / risk / highlight
C_GOLD = "#DDAA33"      # Early forecast / secondary
C_TEAL = "#009988"      # Calibrated / ensemble
C_BLUE = "#3388CC"      # Accent blue
C_PURPLE = "#882255"    # Accent wine
C_GRAY = "#555555"      # Neutral slate
C_LGRAY = "#D8DCE2"     # Background land / subtle fills


def apply_academic_style() -> None:
    """Configure Matplotlib to match MATLAB / IEEE Transactions publication style."""
    mpl.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["STIXGeneral", "DejaVu Serif", "Times New Roman"],
            "mathtext.fontset": "stix",
            "font.size": 9.5,
            "axes.titlesize": 10.0,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.linewidth": 0.8,
            "axes.edgecolor": "#222222",
            "axes.grid": True,
            "grid.color": "#CCCCCC",
            "grid.linestyle": "--",
            "grid.linewidth": 0.5,
            "grid.alpha": 0.65,
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.top": True,
            "ytick.right": True,
            "xtick.major.size": 3.5,
            "ytick.major.size": 3.5,
            "xtick.major.width": 0.75,
            "ytick.major.width": 0.75,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.frameon": True,
            "legend.framealpha": 0.94,
            "legend.edgecolor": "#BBBBBB",
            "legend.facecolor": "white",
            "legend.fontsize": 8.0,
            "lines.linewidth": 1.5,
            "lines.markersize": 4.5,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.06,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def save_fig(fig: plt.Figure, stem: str) -> None:
    pdf_path = OUT_DIR / f"{stem}.pdf"
    png_path = OUT_DIR / f"{stem}.png"
    fig.savefig(pdf_path, format="pdf")
    fig.savefig(png_path, format="png", dpi=600)
    plt.close(fig)
    print(f"Saved {pdf_path.relative_to(ROOT)} and {png_path.relative_to(ROOT)}")


_TR_MAP = str.maketrans("çğıİöşüÇĞÖŞÜ", "cgiIosuCGOSU")


def _norm_il(name: str) -> str:
    return str(name).translate(_TR_MAP).strip().lower()


def _geojson_patches(geojson_path: Path, filter_names: set[str] | None = None, prop_key: str = "il"):
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    norm_filter = {_norm_il(n) for n in filter_names} if filter_names is not None else None
    patches = []
    for feat in data["features"]:
        name = feat["properties"].get(prop_key)
        if norm_filter is not None and _norm_il(name) not in norm_filter:
            continue
        geom = feat["geometry"]
        gtype = geom["type"]
        coords = geom["coordinates"]
        if gtype == "Polygon":
            patches.append(Polygon(coords[0], closed=True))
        elif gtype == "MultiPolygon":
            for poly in coords:
                patches.append(Polygon(poly[0], closed=True))
    return patches


# ---------------------------------------------------------------------------
# Figure 1: Study Area Map & National/17-Province Biennial Harvest Dynamics
# ---------------------------------------------------------------------------
def fig1_study_area_dynamics() -> None:
    hp = pd.read_csv(ROOT / "data/hazir/hedef_panel.csv.gz")
    op = pd.read_csv(ROOT / "data/processed/olive_panel.csv")
    durum = json.loads((ROOT / "data/model/tahmin_durumu.json").read_text(encoding="utf-8"))

    hp_obs = hp[hp["yil"] <= 2025].copy()
    provs_17 = set(hp_obs["il"].unique())

    unit_meta = (
        hp_obs[hp_obs["yil"] >= 2012]
        .groupby(["birim_id", "il", "lat", "lon"], as_index=False)
        .agg(mean_ton=("uretim_ton", "mean"))
    )

    nat_yr = op.groupby("yil")["uretim_ton"].sum() / 1e6
    p17_yr = hp_obs.groupby("yil")["uretim_ton"].sum() / 1e6
    trees_yr = hp_obs.groupby("yil")["agac_veren"].sum() / 1e6
    fc_2026 = next(x for x in durum["ozet"] if x["yil"] == 2026)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.35), gridspec_kw={"width_ratios": [1.18, 1.0]})

    # Panel (a): Study area map
    all_patches = _geojson_patches(ROOT / "data/geo/il_sinirlari.geojson")
    p17_patches = _geojson_patches(ROOT / "data/geo/il_sinirlari.geojson", provs_17, "il")

    ax1.add_collection(PatchCollection(all_patches, facecolor="#F3F4F6", edgecolor="#B8BEC8", linewidth=0.45, zorder=1))
    ax1.add_collection(PatchCollection(p17_patches, facecolor="#D6E4F2", edgecolor="#4A6B8F", linewidth=0.75, zorder=2))

    kt = unit_meta["mean_ton"] / 1e3
    sizes = 14 + 78 * np.sqrt(kt / kt.max())
    sc = ax1.scatter(
        unit_meta["lon"],
        unit_meta["lat"],
        s=sizes,
        c=kt,
        cmap="YlOrBr",
        norm=mpl.colors.LogNorm(vmin=max(0.5, kt.min()), vmax=kt.max()),
        edgecolors="#222222",
        linewidths=0.45,
        alpha=0.92,
        zorder=4,
    )
    cbar = fig.colorbar(sc, ax=ax1, fraction=0.036, pad=0.02, shrink=0.82)
    cbar.set_label("Mean Output, 2012–2025 (kt/yr)", fontsize=8.5)
    cbar.ax.tick_params(labelsize=7.8)

    ax1.set_xlim(25.4, 45.2)
    ax1.set_ylim(35.3, 42.3)
    ax1.set_aspect(1.22)
    ax1.set_xlabel("Longitude (°E)")
    ax1.set_ylabel("Latitude (°N)")
    ax1.set_title("(a) Study Region: 17 Provinces & 123 Harmonized District Units", loc="left", pad=6)
    ax1.grid(True, linestyle=":", alpha=0.5)

    ax1.annotate(
        "Aegean Core\n(Manisa, Aydın, İzmir)",
        xy=(27.8, 38.4), xytext=(30.4, 38.9),
        fontsize=7.5, fontweight="bold", color="#222222",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CCCCCC", alpha=0.88),
        arrowprops=dict(arrowstyle="->", color="#444444", lw=0.75),
    )
    ax1.annotate(
        "East Med. Belt\n(Mersin, Hatay, Gaziantep)",
        xy=(36.2, 36.8), xytext=(36.6, 39.3),
        fontsize=7.5, fontweight="bold", color="#222222",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CCCCCC", alpha=0.88),
        arrowprops=dict(arrowstyle="->", color="#444444", lw=0.75),
    )
    ax1.text(
        0.98, 0.96, "123 units = 94.4% of\nnational olive output\n(2004–2025 mean)",
        transform=ax1.transAxes, va="top", ha="right", fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#BBBBBB", alpha=0.94),
    )

    # Panel (b): National vs 17-province harvest + bearing tree count
    years = p17_yr.index.to_numpy()
    l1, = ax2.plot(years, nat_yr.reindex(years).values, color=C_GRAY, linestyle="--", linewidth=1.15,
                   marker="s", markersize=3.2, label="National total (81 prov., TÜİK)")
    l2, = ax2.plot(years, p17_yr.values, color=C_NAVY, linewidth=1.7, marker="o", markersize=4.2,
                   label="17-province panel (123 units)")

    y26 = fc_2026["uretim_ton"] / 1e6
    y26_lo = fc_2026["uretim_alt_ton"] / 1e6
    y26_hi = fc_2026["uretim_ust_ton"] / 1e6
    ax2.errorbar(
        [2026], [y26], yerr=[[y26 - y26_lo], [y26_hi - y26]],
        fmt="D", color=C_TEAL, ecolor=C_TEAL, elinewidth=1.4, capsize=3.5, markersize=5.5,
        zorder=6, label="2026 forecast (P5–P95)"
    )
    l_uzzk = ax2.scatter([2026.25], [4.03], marker="^", color=C_RED, s=38, zorder=7, label="UZZK 2026/27 (4.03 Mt)")

    ax2.set_xlabel("Harvest Year")
    ax2.set_ylabel("Olive Production (Million Tonnes, Mt)", color=C_NAVY)
    ax2.tick_params(axis="y", labelcolor=C_NAVY)
    ax2.set_xlim(2003.3, 2027.1)
    ax2.set_ylim(0.5, 4.75)
    ax2.set_title("(b) Biennial Output Swings & Bearing-Tree Expansion", loc="left", pad=6)

    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l3, = ax2_r.plot(years, trees_yr.values, color=C_GOLD, linewidth=1.5, linestyle="-.",
                     label="Bearing trees (17 prov., right axis)")
    ax2_r.set_ylabel("Bearing Trees (Millions)", color="#996E00")
    ax2_r.tick_params(axis="y", labelcolor="#996E00", direction="in")
    ax2_r.set_ylim(70, 195)

    ax2.annotate("2023 off\n(1.43 Mt)", xy=(2023, 1.427), xytext=(2019.0, 0.72),
                 fontsize=7.5, color="#333333",
                 arrowprops=dict(arrowstyle="->", color="#555555", lw=0.7))
    ax2.annotate("2024 peak\n(3.55 Mt)", xy=(2024, 3.549), xytext=(2017.8, 3.85),
                 fontsize=7.5, color="#333333",
                 arrowprops=dict(arrowstyle="->", color="#555555", lw=0.7))

    handles = [l1, l2, l3,
               Line2D([0], [0], marker="D", color=C_TEAL, linestyle="-", markersize=5, label="2026 forecast (4.06 Mt, P5–P95)"),
               l_uzzk]
    ax2.legend(handles=handles, loc="upper left", fontsize=7.4, handlelength=2.0)

    fig.tight_layout(w_pad=2.0)
    save_fig(fig, "fig1_study_area_dynamics")


# ---------------------------------------------------------------------------
# Figure 2: Horizon Accuracy (Ton WAPE vs Legacy wMAPE) & 17-Province Backtest
# ---------------------------------------------------------------------------
def fig2_horizon_accuracy_and_backtest() -> None:
    dt = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    durum = json.loads((ROOT / "data/model/tahmin_durumu.json").read_text(encoding="utf-8"))

    kesim_order = [-1, 0, 3, 6, 9, 11, 12]
    kesim_labels = ["Nov 1\n(Y−1)", "Dec 1\n(Y−1)", "Mar 1", "Jun 1", "Sep 1", "Nov 1", "Dec 1"]

    def yearly_metrics(sub: pd.DataFrame, pred_col: str) -> tuple[float, float]:
        leg, ton = [], []
        for _, g in sub.groupby("yil"):
            valid = g[pred_col].notna() & g["y"].notna() & (g["uretim_ton"] > 0)
            g = g[valid]
            if g.empty:
                continue
            y = g["y"].to_numpy()
            yp = g[pred_col].to_numpy()
            u = g["uretim_ton"].to_numpy()
            agac = u / np.where(y > 0, y, np.nan)
            up = agac * yp
            leg.append(np.sum(u * np.abs(y - yp)) / np.sum(u * y))
            ton.append(np.sum(np.abs(u - up)) / np.sum(u))
        return float(np.mean(leg)), float(np.mean(ton))

    rows = []
    for k in kesim_order:
        sub = dt[dt["kesim"] == k]
        o_leg, o_ton = yearly_metrics(sub, "ort3")
        m_leg, m_ton = yearly_metrics(sub, "arama|secili")
        if k >= 6 and "arama|secili+tuik" in sub.columns and sub["arama|secili+tuik"].notna().any():
            c_leg, c_ton = yearly_metrics(sub, "arama|secili+tuik")
        else:
            c_leg, c_ton = np.nan, np.nan
        rows.append(dict(kesim=k, ort3_leg=o_leg, ort3_ton=o_ton, ml_leg=m_leg, ml_ton=m_ton, cal_leg=c_leg, cal_ton=c_ton))
    mdf = pd.DataFrame(rows)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.45), gridspec_kw={"width_ratios": [1.04, 1.14]})

    x = np.arange(len(kesim_order))

    ax1.axvspan(2.5, 4.5, color="#EEF3F9", alpha=0.8, zorder=0)
    ax1.axvspan(4.5, 6.45, color="#E6F4F1", alpha=0.75, zorder=0)
    ax1.text(3.5, 0.483, "TÜİK 1st Est.", ha="center", va="top", fontsize=7.6, color="#3A5A80", style="italic")
    ax1.text(5.5, 0.483, "TÜİK 2nd Est.", ha="center", va="top", fontsize=7.6, color="#006B5E", style="italic")

    ax1.plot(x, mdf["ort3_ton"], color=C_RED, linestyle="-", marker="s", label="ort3 — Ton WAPE")
    ax1.plot(x, mdf["ml_ton"], color=C_NAVY, linestyle="-", marker="o", label="Selected GBDT — Ton WAPE")
    ax1.plot(x, mdf["cal_ton"], color=C_TEAL, linestyle="-", marker="D", linewidth=1.8, label="GBDT + TÜİK — Ton WAPE")

    ax1.plot(x, mdf["ort3_leg"], color=C_RED, linestyle=":", marker="s", markersize=3.5, alpha=0.72, label="ort3 — Yield wMAPE")
    ax1.plot(x, mdf["ml_leg"], color=C_NAVY, linestyle="--", marker="o", markersize=3.5, alpha=0.75, label="GBDT — Yield wMAPE")
    ax1.plot(x, mdf["cal_leg"], color=C_TEAL, linestyle="--", marker="D", markersize=3.8, alpha=0.82, label="GBDT + TÜİK — Yield wMAPE")

    ax1.set_xticks(x)
    ax1.set_xticklabels(kesim_labels, fontsize=8.0)
    ax1.set_ylim(0.245, 0.495)
    ax1.set_ylabel("14-Year Mean Error Ratio (2012–2025)")
    ax1.set_xlabel("Operational Forecast Cutoff Date")
    ax1.set_title("(a) Accuracy Across Cutoffs: Ton WAPE vs. Legacy Yield wMAPE", loc="left", pad=6)
    ax1.legend(loc="lower center", fontsize=6.9, ncol=2, handlelength=2.0, columnspacing=0.9)

    def agg_series(kesim_val: int, col: str) -> pd.DataFrame:
        sub = dt[dt["kesim"] == kesim_val].copy()
        sub["agac"] = sub["uretim_ton"] / sub["y"].replace(0, np.nan)
        sub["pred_ton"] = sub["agac"] * sub[col]
        return sub.groupby("yil", as_index=False).agg(obs_mt=("uretim_ton", lambda s: s.sum() / 1e6),
                                                      pred_mt=("pred_ton", lambda s: s.sum() / 1e6))

    s_early = agg_series(-1, "arama|secili")
    s_nov = agg_series(11, "arama|secili+tuik")

    ax2.plot(s_nov["yil"], s_nov["obs_mt"], color=C_NAVY, marker="o", linewidth=1.8, label="Observed 17-province output")
    ax2.plot(s_early["yil"], s_early["pred_mt"], color=C_GOLD, linestyle="--", marker="^", markersize=4.0,
             linewidth=1.35, label="Early ML forecast (Nov 1, Y−1; med. err. 18.4%)")
    ax2.plot(s_nov["yil"], s_nov["pred_mt"], color=C_TEAL, linestyle="-", marker="D", markersize=4.0,
             linewidth=1.5, label="GBDT + TÜİK 2nd cal. (Nov 1; med. err. 2.4%)")

    ax2.axvspan(2025.45, 2027.85, color="#F5F7FA", zorder=0)
    ax2.axvline(2025.45, color="#888888", linestyle=":", linewidth=0.9)

    fc26 = next(z for z in durum["ozet"] if z["yil"] == 2026)
    fc27 = next(z for z in durum["ozet"] if z["yil"] == 2027)

    ax2.errorbar([2026], [fc26["uretim_ton"] / 1e6],
                 yerr=[[(fc26["uretim_ton"] - fc26["uretim_alt_ton"]) / 1e6],
                       [(fc26["uretim_ust_ton"] - fc26["uretim_ton"]) / 1e6]],
                 fmt="D", color=C_TEAL, ecolor=C_TEAL, capsize=4, elinewidth=1.5, markersize=5.8, zorder=6)
    ax2.errorbar([2027], [fc27["uretim_ton"] / 1e6],
                 yerr=[[(fc27["uretim_ton"] - fc27["uretim_alt_ton"]) / 1e6],
                       [(fc27["uretim_ust_ton"] - fc27["uretim_ton"]) / 1e6]],
                 fmt="^", color=C_GOLD, ecolor=C_GOLD, capsize=4, elinewidth=1.5, markersize=5.8, zorder=6)

    ax2.text(2026.0, 4.44, "2026:\n4.06 Mt", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_TEAL)
    ax2.text(2027.0, 4.74, "2027:\n2.35 Mt", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#996E00")
    ax2.text(2026.55, 1.05, "Operational\nForecasts\n(P5–P95)", ha="center", va="bottom", fontsize=7.3, color="#555555", style="italic")

    ax2.set_xlim(2011.5, 2027.85)
    ax2.set_ylim(0.7, 5.32)
    ax2.set_xlabel("Harvest Year")
    ax2.set_ylabel("17-Province Production (Mt)")
    ax2.set_title("(b) Aggregate Out-of-Sample Backtest & 2026–2027 Outlook", loc="left", pad=6)
    ax2.legend(loc="upper left", fontsize=7.4)

    fig.tight_layout(w_pad=1.8)
    save_fig(fig, "fig2_horizon_accuracy_and_backtest")


# ---------------------------------------------------------------------------
# Figure 3: Zero-Shot Foundation Models vs Selected GBDT (Paired Differences)
# ---------------------------------------------------------------------------
def fig3_tsfm_benchmark() -> None:
    tsfm = pd.read_csv(ROOT / "data/model/v2/tsfm.csv")

    model_order = [
        ("ort3", "ort3 baseline"),
        ("chronos2_tek", "Chronos-2 (univariate)"),
        ("chronos2_grup", "Chronos-2 (group, 294 units)"),
        ("chronos2_grup_hava", "Chronos-2 (group + weather)"),
        ("tirex", "TiRex (xLSTM, univariate)"),
        ("tabpfn_gecikme", "TabPFN v2 (lag features)"),
        ("ortalama_chronos2_tek", "Ens: GBDT + Chronos-2 (univ.)"),
        ("ortalama_chronos2_grup", "Ens: GBDT + Chronos-2 (group)"),
        ("ortalama_chronos2_grup_hava", "Ens: GBDT + Chronos-2 (gr.+wx)"),
        ("ortalama_tirex", "Ens: GBDT + TiRex"),
        ("ortalama_tabpfn_gecikme", "Ens: GBDT + TabPFN v2"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.8), sharey=True)

    for ax, kesim_val, title, ref_ton, ref_leg, box_y, box_va in [
        (ax1, -1, "(a) Early Horizon: Nov 1 (Y−1), h = 2", 0.4180, 0.3703, 0.03, "bottom"),
        (ax2, 6, "(b) In-Season Horizon: Jun 1, h = 1", 0.4130, 0.3568, 0.97, "top"),
    ]:
        sub = tsfm[tsfm["kesim"] == kesim_val].set_index("model")
        y_pos = np.arange(len(model_order))[::-1]

        ax.axvline(0.0, color="#222222", linestyle="-", linewidth=0.95, zorder=2)
        ax.axvspan(-0.045, 0.0, color="#EBF6F4", alpha=0.55, zorder=0)
        ax.axhline(4.5, color="#888888", linestyle="--", linewidth=0.75, zorder=1)

        for idx, (mkey, _label) in enumerate(model_order):
            y = y_pos[idx]
            r = sub.loc[mkey]
            ax.errorbar(
                r["ton_fark"], y + 0.14, xerr=r["ton_se"],
                fmt="o", color=C_NAVY, ecolor=C_NAVY, elinewidth=1.25, capsize=2.8, markersize=4.8, zorder=4
            )
            ax.errorbar(
                r["mevcut_fark"], y - 0.14, xerr=r["mevcut_se"],
                fmt="s", color=C_RED, ecolor=C_RED, elinewidth=1.1, capsize=2.5, markersize=4.1, alpha=0.88, zorder=3
            )

        ax.set_xlabel("Paired Difference vs. Selected GBDT (Mean ± 1 SE; < 0 = Better)")
        ax.set_title(title, loc="left", pad=6)
        ax.set_xlim(-0.042, 0.118 if kesim_val == 6 else 0.068)
        ax.text(
            0.98, box_y, f"Selected GBDT ref:\nTon WAPE = {ref_ton:.3f}\nLegacy wMAPE = {ref_leg:.3f}",
            transform=ax.transAxes, ha="right", va=box_va, fontsize=7.4,
            bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#BBBBBB", alpha=0.94)
        )

    ax1.set_yticks(np.arange(len(model_order))[::-1])
    ax1.set_yticklabels([lbl for _, lbl in model_order], fontsize=8.3)
    ax1.text(-0.039, 10.2, "Standalone", fontsize=7.6, style="italic", color="#444444")
    ax1.text(-0.039, 4.15, "50/50 Ensembles", fontsize=7.6, style="italic", color="#00665A", fontweight="bold")

    legend_handles = [
        Line2D([0], [0], marker="o", color=C_NAVY, linestyle="-", markersize=5, label="Natural Ton WAPE (primary)"),
        Line2D([0], [0], marker="s", color=C_RED, linestyle="-", markersize=4.5, label="Legacy Yield wMAPE"),
    ]
    ax2.legend(handles=legend_handles, loc="lower right", fontsize=7.8)

    fig.tight_layout(w_pad=1.4)
    save_fig(fig, "fig3_tsfm_benchmark")


# ---------------------------------------------------------------------------
# Figure 4: Spatial Autocorrelation (Moran's I), Residual Map & ABI Dependence
# ---------------------------------------------------------------------------
def fig4_spatial_and_error_structure() -> None:
    moran = pd.read_csv(ROOT / "data/model/v2/istatistik_moran.csv")
    abi = pd.read_csv(ROOT / "data/model/v2/istatistik_abi.csv")
    hp = pd.read_csv(ROOT / "data/hazir/hedef_panel.csv.gz")

    coords = hp.groupby("birim_id", as_index=False).agg(lat=("lat", "first"), lon=("lon", "first"))
    abi_geo = abi.merge(coords, on="birim_id", how="left")
    provs_17 = set(hp["il"].unique())

    m_raw = moran[moran["artik"] == "model"].sort_values("yil")
    m_cal = moran[moran["artik"] == "model+tuik"].sort_values("yil")

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(12.2, 3.95), gridspec_kw={"width_ratios": [1.05, 1.15, 0.95]})

    x = m_raw["yil"].to_numpy()
    w = 0.36
    ax1.bar(x - w / 2, m_raw["moran_I"], width=w, color=C_NAVY, alpha=0.9, label="Uncalibrated GBDT")
    ax1.bar(x + w / 2, m_cal["moran_I"], width=w, color=C_TEAL, alpha=0.85, label="GBDT + TÜİK cal.")
    ax1.axhline(m_raw["moran_I"].mean(), color=C_NAVY, linestyle="--", linewidth=1.1,
                label=f"Mean I = {m_raw['moran_I'].mean():.2f}")
    ax1.axhline(m_raw["beklenen"].mean(), color="#333333", linestyle=":", linewidth=1.0, label="E[I] = −0.008 (random)")

    ax1.set_xticks(x[::2])
    ax1.set_ylim(-0.04, 0.65)
    ax1.set_xlabel("Validation Year")
    ax1.set_ylabel("Global Moran's I (k = 5)")
    ax1.set_title("(a) Residual Spatial Autocorrelation", loc="left", pad=6)
    ax1.text(0.03, 0.95, "14 / 14 years significant\n(all p ≤ 0.004)",
             transform=ax1.transAxes, va="top", ha="left", fontsize=7.5, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#BBBBBB", alpha=0.92))
    ax1.legend(loc="upper right", fontsize=7.0)

    all_patches = _geojson_patches(ROOT / "data/geo/il_sinirlari.geojson")
    p17_patches = _geojson_patches(ROOT / "data/geo/il_sinirlari.geojson", provs_17, "il")
    ax2.add_collection(PatchCollection(all_patches, facecolor="#F5F6F8", edgecolor="#C5CBD4", linewidth=0.4, zorder=1))
    ax2.add_collection(PatchCollection(p17_patches, facecolor="#DDE7F2", edgecolor="#5E7B9C", linewidth=0.65, zorder=2))

    sc = ax2.scatter(
        abi_geo["lon"], abi_geo["lat"],
        c=abi_geo["ort_mutlak_log_hata"],
        s=28,
        cmap="viridis_r",
        vmin=0.22, vmax=0.72,
        edgecolors="#222222", linewidths=0.38, zorder=4
    )
    cbar = fig.colorbar(sc, ax=ax2, fraction=0.042, pad=0.02, shrink=0.82)
    cbar.set_label("Mean |log(y / ŷ)|", fontsize=8.2)
    cbar.ax.tick_params(labelsize=7.5)
    ax2.set_xlim(25.6, 38.8)
    ax2.set_ylim(35.4, 41.8)
    ax2.set_aspect(1.22)
    ax2.set_xlabel("Longitude (°E)")
    ax2.set_ylabel("Latitude (°N)")
    ax2.set_title("(b) Unit-Level Forecast Error Map", loc="left", pad=6)
    ax2.grid(True, linestyle=":", alpha=0.5)

    xv = abi_geo["ABI"].to_numpy()
    yv = abi_geo["ort_mutlak_log_hata"].to_numpy()
    r_pearson = float(np.corrcoef(xv, yv)[0, 1])
    slope, intercept = np.polyfit(xv, yv, 1)
    xs = np.linspace(xv.min(), xv.max(), 100)

    ax3.scatter(xv, yv, s=24, color=C_NAVY, alpha=0.72, edgecolors="white", linewidths=0.35, zorder=3)
    ax3.plot(xs, slope * xs + intercept, color=C_RED, linewidth=1.6, linestyle="-", zorder=4,
             label=f"OLS fit (r = {r_pearson:.2f})")
    ax3.set_xlabel("Alternate Bearing Index (ABI)")
    ax3.set_ylabel("Mean |log(y / ŷ)| (2012–2025)")
    ax3.set_title("(c) Biennial Amplitude vs. Error", loc="left", pad=6)
    ax3.text(0.04, 0.94, f"n = {len(abi_geo)} units\nMean ABI = {xv.mean():.2f}\nPearson r = {r_pearson:.2f}",
             transform=ax3.transAxes, va="top", ha="left", fontsize=7.6,
             bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#BBBBBB", alpha=0.92))
    ax3.legend(loc="lower right", fontsize=7.5)

    fig.tight_layout(w_pad=1.5)
    save_fig(fig, "fig4_spatial_and_error_structure")


# ---------------------------------------------------------------------------
# Figure 5: Conformal Uncertainty & Provincial 2026 Forecast Breakdown
# ---------------------------------------------------------------------------
def fig5_uncertainty_and_interpretability() -> None:
    conf = pd.read_csv(ROOT / "data/model/v2/conformal_ozet.csv")
    il_fc = pd.read_csv(ROOT / "data/model/tahmin_il_ozet.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.35), gridspec_kw={"width_ratios": [1.05, 1.05]})

    method_map = {
        "conformal": ("Split Conf.", "o"),
        "gauss": ("Gaussian", "s"),
        "olcekli": ("Scale-Norm.", "D"),
        "olcekli_aci": ("Scale-ACI", "^"),
        "olcekli_fark": ("Diff-Scaled", "v"),
    }
    sub90 = conf[conf["seviye"] == 0.9]
    ax1.axvline(0.90, color="#222222", linestyle="--", linewidth=1.0, label="Nominal 90% target")

    offsets = {
        ("1 Haziran", "conformal"): (0.0025, 0.35),
        ("1 Haziran", "gauss"): (0.0025, 0.35),
        ("1 Haziran", "olcekli"): (-0.023, -1.05),
        ("1 Haziran", "olcekli_aci"): (-0.017, -0.95),
        ("1 Haziran", "olcekli_fark"): (0.003, 0.30),
        ("1 Kasim", "conformal"): (0.0025, 0.35),
        ("1 Kasim", "gauss"): (0.0025, 0.35),
        ("1 Kasim", "olcekli"): (0.0025, 0.35),
        ("1 Kasim", "olcekli_aci"): (-0.016, -0.90),
        ("1 Kasim", "olcekli_fark"): (0.0025, 0.35),
    }

    for kesim_lbl, color in [("1 Haziran", C_RED), ("1 Kasim", C_NAVY)]:
        sk = sub90[sub90["kesim"] == kesim_lbl]
        for _, row in sk.iterrows():
            name, mk = method_map[row["yontem"]]
            ax1.scatter(row["kapsam"], row["winkler_ort"], color=color, marker=mk, s=54,
                        edgecolors="#222222", linewidths=0.5, zorder=4)
            dx, dy = offsets[(kesim_lbl, row["yontem"])]
            ax1.annotate(name, (row["kapsam"], row["winkler_ort"]),
                         xytext=(row["kapsam"] + dx, row["winkler_ort"] + dy),
                         fontsize=7.1, color=color)

    ax1.set_xlim(0.835, 0.955)
    ax1.set_ylim(25.0, 38.0)
    ax1.set_xlabel("Empirical Unit-Level Coverage (11 Rolling Years)")
    ax1.set_ylabel("Mean Winkler Score (kg/tree; Lower = Better)")
    ax1.set_title("(a) 90% Prediction Intervals: Coverage vs. Winkler Score", loc="left", pad=6)

    leg1 = [
        Line2D([0], [0], color="#222222", linestyle="--", lw=1.0, label="Nominal 90% coverage"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=C_NAVY, markeredgecolor="#222222", markersize=6.5, label="Nov 1 (Y−1), h = 2"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=C_RED, markeredgecolor="#222222", markersize=6.5, label="Jun 1, h = 1"),
    ]
    ax1.legend(handles=leg1, loc="lower left", fontsize=7.6)

    hp = pd.read_csv(ROOT / "data/hazir/hedef_panel.csv.gz")
    hp["il_norm"] = hp["il"].map(_norm_il)
    p24 = hp[hp["yil"] == 2024].groupby("il_norm")["uretim_ton"].sum() / 1e3
    p25 = hp[hp["yil"] == 2025].groupby("il_norm")["uretim_ton"].sum() / 1e3

    fc26_il = il_fc[il_fc["yil"] == 2026].sort_values("uretim_tahmin_ton", ascending=False).head(10).copy()
    fc26_il = fc26_il.iloc[::-1]
    y_idx = np.arange(len(fc26_il))

    est_kt = fc26_il["uretim_tahmin_ton"].to_numpy() / 1e3
    lo_kt = fc26_il["uretim_alt_ton"].to_numpy() / 1e3
    hi_kt = fc26_il["uretim_ust_ton"].to_numpy() / 1e3

    ax2.barh(y_idx, est_kt, height=0.58, color="#C8DDF0", edgecolor=C_NAVY, linewidth=0.8, zorder=2, label="2026 point forecast")
    ax2.errorbar(
        est_kt, y_idx,
        xerr=[est_kt - lo_kt, hi_kt - est_kt],
        fmt="none", ecolor=C_NAVY, elinewidth=1.25, capsize=3.0, zorder=4, label="P5–P95 interval"
    )
    ax2.scatter([p24.get(_norm_il(il), np.nan) for il in fc26_il["il"]], y_idx + 0.14,
                marker="D", color=C_RED, s=26, zorder=5, label="2024 observed (on-year)")
    ax2.scatter([p25.get(_norm_il(il), np.nan) for il in fc26_il["il"]], y_idx - 0.14,
                marker="o", color=C_GRAY, s=24, zorder=5, label="2025 observed (off-year)")

    ax2.set_yticks(y_idx)
    ax2.set_yticklabels(fc26_il["il"], fontsize=8.4)
    ax2.set_xlabel("Provincial Olive Production (Thousand Tonnes, kt)")
    ax2.set_xlim(0, 1420)
    ax2.set_title("(b) Top-10 Provinces: 2026 Forecast vs. 2024–2025 Actuals", loc="left", pad=6)
    ax2.legend(loc="lower right", fontsize=7.4)

    fig.tight_layout(w_pad=1.8)
    save_fig(fig, "fig5_uncertainty_and_provincial_forecast")


# ---------------------------------------------------------------------------
# Figure 6: Winter Chilling Warming Scenarios (+0 °C to +3 °C)
# ---------------------------------------------------------------------------
def fig6_chilling_scenarios() -> None:
    share = pd.read_csv(ROOT / "data/model/v2/soguklama_senaryo_uretim_payi.csv")
    share = share.rename(columns={share.columns[0]: "cultivar"}).set_index("cultivar")
    prov = pd.read_csv(ROOT / "data/model/v2/soguklama_senaryo_il.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.45), gridspec_kw={"width_ratios": [1.0, 1.15]})

    deltas = [0, 1, 2, 3]
    cols = ["+0C", "+1C", "+2C", "+3C"]
    cult_specs = [
        ("Adana Topagi", "Adana Topağı (346 h)", C_GRAY, ":", "v"),
        ("Gemlik", "Gemlik (410 h)", C_BLUE, "-.", "s"),
        ("Ayvalik", "Ayvalık (509 h)", C_GOLD, "--", "^"),
        ("Memecik", "Memecik (520 h)", C_NAVY, "-", "o"),
        ("Domat", "Domat (552 h)", C_RED, "-", "D"),
    ]
    for key, label, color, ls, mk in cult_specs:
        vals = share.loc[key, cols].to_numpy(dtype=float)
        lw = 2.1 if key == "Memecik" else 1.4
        ax1.plot(deltas, vals, color=color, linestyle=ls, marker=mk, linewidth=lw, markersize=5.2, label=label)

    mem_vals = share.loc["Memecik", cols].to_numpy(dtype=float)
    label_pos = [
        (0.04, 6.2, "left"),
        (1.00, 16.0, "center"),
        (2.08, 22.8, "left"),
        (2.96, 57.2, "right"),
    ]
    for (lx, ly, ha), v in zip(label_pos, mem_vals):
        ax1.text(lx, ly, f"{v:.1f}%", ha=ha, va="bottom", fontsize=7.8, fontweight="bold", color=C_NAVY)

    ax1.set_xticks(deltas)
    ax1.set_xticklabels(["+0 °C\n(2016–25)", "+1 °C\n(+19 yr)", "+2 °C\n(+38 yr)", "+3 °C\n(+58 yr)"], fontsize=8.2)
    ax1.set_ylim(-2, 66)
    ax1.set_xlabel("Winter Warming Scenario (+0.52 °C / decade; relative to 2016–2025)")
    ax1.set_ylabel("Production Share Below Chilling Threshold (%)")
    ax1.set_title("(a) Production-Weighted Cultivar Exposure", loc="left", pad=6)
    ax1.legend(loc="upper left", fontsize=7.6)

    p_cols = ["Memecik_alti_+0C", "Memecik_alti_+1C", "Memecik_alti_+2C", "Memecik_alti_+3C"]
    prov_sorted = prov.sort_values(["Memecik_alti_+2C", "Memecik_alti_+3C"], ascending=False).reset_index(drop=True)
    mat = prov_sorted[p_cols].to_numpy(dtype=float)

    im = ax2.imshow(mat, aspect="auto", cmap="YlOrRd", vmin=0, vmax=95)
    cbar = fig.colorbar(im, ax=ax2, fraction=0.042, pad=0.025)
    cbar.set_label("Winters Below 520 h (%)", fontsize=8.4)
    cbar.ax.tick_params(labelsize=7.8)

    ax2.set_xticks(range(4))
    ax2.set_xticklabels(["+0 °C", "+1 °C", "+2 °C", "+3 °C"], fontsize=8.4)
    ax2.set_yticks(range(len(prov_sorted)))
    ax2.set_yticklabels(prov_sorted["il"], fontsize=8.0)
    ax2.grid(False)
    ax2.tick_params(top=False, right=False)

    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            txt_color = "white" if v >= 55 else "#222222"
            ax2.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.3, color=txt_color)

    ax2.set_xlabel("Winter Warming Scenario")
    ax2.set_title("(b) Provincial Exposure Below Memecik Threshold (520 h)", loc="left", pad=6)

    fig.tight_layout(w_pad=1.8)
    save_fig(fig, "fig6_chilling_scenarios")


def main() -> None:
    apply_academic_style()
    fig1_study_area_dynamics()
    fig2_horizon_accuracy_and_backtest()
    fig3_tsfm_benchmark()
    fig4_spatial_and_error_structure()
    fig5_uncertainty_and_interpretability()
    fig6_chilling_scenarios()
    print("All 6 publication figures generated successfully.")


if __name__ == "__main__":
    main()
