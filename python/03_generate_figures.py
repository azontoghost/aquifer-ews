"""
03_generate_nature_water_figures.py
Generate Main Figures 1-4 for Aquifer-EWS at 300 DPI on pure white (#ffffff)
canvases using Equal Earth (EPSG:8857) vector world geometry for Figure 4.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

from plotting_style import (
    BG_WHITE, CARD_IVORY, INK_PRIMARY, INK_SECONDARY, INK_MUTED,
    GOLD_ACCENT, GOLD_RIM, GRID_LIGHT, BORDER_LIGHT, OCEAN_LIGHT,
    SERIF_FONTS, SANS_FONTS, SERIES_COLORS,
    apply_editorial_rcparams, build_risk_cmap,
    add_editorial_header, add_editorial_footer,
    style_editorial_axes, style_editorial_legend,
)

ROOT = Path(__file__).resolve().parents[1]
PQ = ROOT / "data" / "parquet"
OUT_FIG = ROOT / "outputs" / "figures"
OUT_FIG.mkdir(parents=True, exist_ok=True)
PAP_FIG.mkdir(parents=True, exist_ok=True)


def save_fig(fig: plt.Figure, name: str) -> None:
    for d in (OUT_FIG, PAP_FIG):
        fig.savefig(d / name, dpi=300, facecolor=BG_WHITE, edgecolor="none")
    plt.close(fig)


def roc_curve_np(y: np.ndarray, score: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    order = np.argsort(-score)
    y_s = y[order]
    n1 = np.sum(y_s == 1)
    n0 = np.sum(y_s == 0)
    tps = np.cumsum(y_s == 1) / max(1, n1)
    fps = np.cumsum(y_s == 0) / max(1, n0)
    fpr = np.concatenate([[0.0], fps, [1.0]])
    tpr = np.concatenate([[0.0], tps, [1.0]])
    auc = float(np.trapezoid(tpr, fpr))
    return fpr, tpr, auc


def build_figure1(df02: pd.DataFrame, df_meta: pd.DataFrame, df_force: pd.DataFrame, df_piezo: pd.DataFrame, metrics: dict) -> None:
    fig = plt.figure(figsize=(14.5, 6.2), facecolor=BG_WHITE)
    add_editorial_header(
        fig,
        kicker="AQUIFER-EWS  |  LAYER 1: MASS-CONSERVING DOWNSCALING & POROELASTIC COMPACTION",
        title="Sub-Grid Cone-of-Depression Masking and Irreversible Aquifer Storage Loss",
        subtitle=(
            "Mass-conserving PINN downscaling resolves localized preconsolidation crossings masked by 300 km GRACE mascons "
            "and captures >=35% irreversible compaction in clay-rich alluvial basins."
        ),
    )

    # Panel A: Central Valley hotspot cell vs coarse GRACE mascon
    ax1 = fig.add_axes([0.055, 0.16, 0.23, 0.62])
    style_editorial_axes(ax1, grid_axis="y")
    hot_cell = df02[df02["aquifer_id"] == "US_CV"]["cell_id"].iloc[0]
    sub = df02[df02["cell_id"] == hot_cell].merge(
        df_force[["cell_id", "year", "month", "grace_tws_mm", "sm_anom_mm", "swe_anom_mm"]],
        on=["cell_id", "year", "month"],
    ).merge(df_meta[["cell_id", "sy", "h_star_m"]], on="cell_id")
    t_yr = sub["year"] + (sub["month"] - 0.5) / 12.0
    coarse_h = (sub["grace_tws_mm"] - sub["sm_anom_mm"] - sub["swe_anom_mm"]) / (1000.0 * sub["sy"])
    h_star = float(sub["h_star_m"].iloc[0])

    ax1.plot(t_yr, coarse_h, color=SERIES_COLORS["Coarse GRACE"], lw=1.7, ls="--", label="Coarse GRACE Mascon Head")
    ax1.plot(t_yr, sub["head_anomaly_m"], color=SERIES_COLORS["PINN Downscaled"], lw=2.0, label="5 km PINN Hydraulic Head")
    ax1.axhline(h_star, color=SERIES_COLORS["Inelastic / Shock"], lw=1.3, ls=":")
    ax1.text(
        2003.0, h_star + 0.45, f"Preconsolidation h* = {h_star:.1f} m",
        color=SERIES_COLORS["Inelastic / Shock"], fontsize=8.2, fontweight="bold",
        bbox=dict(facecolor=BG_WHITE, edgecolor="none", pad=0.12),
    )
    ax1.fill_between(
        t_yr, sub["head_anomaly_m"], h_star,
        where=sub["head_anomaly_m"] < h_star,
        color=SERIES_COLORS["Inelastic / Shock"], alpha=0.14,
    )
    ax1.set_title("A. Sub-Grid Threshold Masking (Central Valley)", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax1.set_xlabel("Year", fontsize=9.5)
    ax1.set_ylabel("Hydraulic Head Anomaly (m)", fontsize=9.5)
    style_editorial_legend(ax1, loc="upper right", fontsize=8.0)

    # Panel B: ISLF across 12 global aquifers (2020-2025)
    ax2 = fig.add_axes([0.425, 0.16, 0.235, 0.62])
    style_editorial_axes(ax2, grid_axis="x")
    late = df02[df02["year"] >= 2020]
    aq_islf = late.groupby("aquifer_id", as_index=False).agg(
        islf=("irrev_storage_loss_frac", "mean"),
        clay=("clay_thickness_m", "mean"),
    ).sort_values("islf", ascending=True)
    name_map = dict(zip(df_meta["aquifer_id"], df_meta["aquifer_name"]))
    labels = [name_map.get(a, a).replace(" / ", "\n").replace("Indus-Ganges-Brahmaputra", "Indus-Ganges-\nBrahmaputra") for a in aq_islf["aquifer_id"]]
    colors = [
        SERIES_COLORS["Inelastic / Shock"] if v >= 0.35 else
        (SERIES_COLORS["PINN Downscaled"] if c >= 35.0 else INK_MUTED)
        for v, c in zip(aq_islf["islf"], aq_islf["clay"])
    ]
    y_pos = np.arange(len(aq_islf))
    ax2.barh(y_pos, 100.0 * aq_islf["islf"], color=colors, height=0.68, edgecolor="none")
    ax2.axvline(35.0, color=GOLD_ACCENT, lw=1.3, ls="--")
    ax2.text(
        37.0, 0.6, "H1: 35% threshold", color=GOLD_ACCENT, fontsize=8.2, fontweight="bold",
        bbox=dict(facecolor=BG_WHITE, edgecolor="none", pad=0.10),
    )
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, fontsize=7.6)
    ax2.set_xlim(0, 95)
    ax2.set_title("B. Irreversible Storage Loss (2020â€“2025)", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax2.set_xlabel("Irreversible Storage Loss Fraction (%)", fontsize=9.5)

    # Panel C: Piezometer Validation
    ax3 = fig.add_axes([0.735, 0.16, 0.22, 0.62])
    style_editorial_axes(ax3, grid_axis="both")
    val = df_piezo.merge(
        df02[["cell_id", "year", "month", "head_anomaly_m"]],
        on=["cell_id", "year", "month"],
    ).merge(
        df_force[["cell_id", "year", "month", "grace_tws_mm", "sm_anom_mm", "swe_anom_mm"]],
        on=["cell_id", "year", "month"],
    ).merge(df_meta[["cell_id", "sy"]], on="cell_id")
    coarse_val = (val["grace_tws_mm"] - val["sm_anom_mm"] - val["swe_anom_mm"]) / (1000.0 * val["sy"])
    rng = np.random.default_rng(7)
    idx_sub = rng.choice(len(val), size=min(450, len(val)), replace=False)

    ax3.scatter(
        val["piezo_head_m"].iloc[idx_sub], coarse_val.iloc[idx_sub],
        s=14, alpha=0.35, color=SERIES_COLORS["Coarse GRACE"], edgecolors="none",
        label=f"Coarse GRACE (RÂ²={metrics['piezo_coarse_r2']:.2f})",
    )
    ax3.scatter(
        val["piezo_head_m"].iloc[idx_sub], val["head_anomaly_m"].iloc[idx_sub],
        s=16, alpha=0.55, color=SERIES_COLORS["PINN Downscaled"], edgecolors="none",
        label=f"5 km PINN (RÂ²={metrics['piezo_pinn_r2']:.2f})",
    )
    lims = [-20, 6]
    ax3.plot(lims, lims, color=INK_PRIMARY, lw=1.1, ls=":")
    ax3.set_xlim(lims)
    ax3.set_ylim(lims)
    ax3.set_title("C. Independent Piezometer Validation", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax3.set_xlabel("Observed Piezometer Head (m)", fontsize=9.5)
    ax3.set_ylabel("Estimated Head Anomaly (m)", fontsize=9.5)
    style_editorial_legend(ax3, loc="upper left", fontsize=7.8)

    add_editorial_footer(
        fig,
        source_left=f"Source: Aquifer-EWS Layer 1 (240 cells, 24 mascons) | Max mascon mass error = {metrics['max_mascon_mass_error_mm']:.2e} mm",
        note_right=f"Clay-rich ISLF = {100*metrics['clay_rich_mean_islf_2020_2025']:.1f}% | Sub-grid masked events = {100*metrics['masked_share']:.1f}%",
    )
    save_fig(fig, "fig1_downscaling_compaction_masking.png")


def build_figure2(df_ev: pd.DataFrame, df_sum: pd.DataFrame, df_iv: pd.DataFrame, df_meta: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(14.5, 6.2), facecolor=BG_WHITE)
    add_editorial_header(
        fig,
        kicker="AQUIFER-EWS  |  LAYER 2: QUASI-EXPERIMENTAL POLICY & MARKET ATTRIBUTION (STATA 17 MP)",
        title="Electricity Subsidies and Crop Shocks Accelerate Irreversible Compaction",
        subtitle=(
            "Staggered difference-in-differences and Conley spatial-temporal HAC (250 km, 6-mo lag) confirm "
            "policy-induced threshold crossings and drought amplification."
        ),
    )

    # Panel A: Event study
    ax1 = fig.add_axes([0.055, 0.16, 0.235, 0.62])
    style_editorial_axes(ax1, grid_axis="y")
    ax1.axhline(0.0, color=INK_MUTED, lw=1.0, ls="--")
    ax1.axvline(-0.5, color=GOLD_ACCENT, lw=1.2, ls=":")
    ax1.fill_between(df_ev["rel_year"], df_ev["ci_low"], df_ev["ci_high"], color=SERIES_COLORS["PINN Downscaled"], alpha=0.15)
    ax1.plot(
        df_ev["rel_year"], df_ev["beta"],
        color=SERIES_COLORS["PINN Downscaled"], lw=2.0, marker="o", markersize=5.5,
        markerfacecolor=BG_WHITE, markeredgewidth=1.6,
    )
    ax1.text(
        -0.3, 0.34, "Subsidy Adoption", color=GOLD_ACCENT, fontsize=8.2, fontweight="bold",
        bbox=dict(facecolor=BG_WHITE, edgecolor="none", pad=0.10),
    )
    ax1.set_title("A. Staggered DiD Event Study", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax1.set_xlabel("Years Relative to Subsidy Adoption", fontsize=9.5)
    ax1.set_ylabel("Pr(Head < Preconsolidation h*)", fontsize=9.5)

    # Panel B: Marginal Subsidence Velocity & Compaction Hazard (Subsidy x Drought)
    ax2 = fig.add_axes([0.36, 0.16, 0.21, 0.62])
    style_editorial_axes(ax2, grid_axis="y")
    vel_sub = float(df_sum[(df_sum["outcome"] == "subsidence_vel_mm_yr") & (df_sum["term"] == "elec_subsidy_dummy")]["beta"].iloc[0])
    vel_int = float(df_sum[(df_sum["outcome"] == "subsidence_vel_mm_yr") & (df_sum["term"] == "sub_x_drought")]["beta"].iloc[0])
    se_sub = float(df_sum[(df_sum["outcome"] == "subsidence_vel_mm_yr") & (df_sum["term"] == "elec_subsidy_dummy")]["se_conley"].iloc[0])
    se_int = float(df_sum[(df_sum["outcome"] == "subsidence_vel_mm_yr") & (df_sum["term"] == "sub_x_drought")]["se_conley"].iloc[0])

    cats = ["No Subsidy\n(Normal)", "Flat-Rate\nSubsidy", "Subsidy +\nSevere Drought"]
    vals = [0.0, vel_sub, vel_sub + vel_int]
    errs = [0.0, 1.96 * se_sub, 1.96 * np.sqrt(se_sub**2 + se_int**2)]
    bar_cols = [INK_MUTED, SERIES_COLORS["Coarse GRACE"], SERIES_COLORS["Inelastic / Shock"]]
    x_pos = np.arange(len(cats))
    ax2.bar(x_pos, vals, yerr=errs, capsize=4, color=bar_cols, width=0.54, error_kw=dict(ecolor=INK_PRIMARY, lw=1.1))
    for xi, v, er in zip(x_pos, vals, errs):
        if v > 0:
            ax2.text(xi, v + er + 10.0, f"+{v:.1f}", ha="center", fontsize=8.5, fontweight="bold", color=INK_PRIMARY)
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(cats, fontsize=8.2)
    ax2.set_ylim(0, 355)
    ax2.set_title("B. Drought Amplification (H2)", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax2.set_ylabel("Subsidence Velocity Effect (mm/yr)", fontsize=9.5)

    # Panel C: Forest plot of aquifer-level subsidy elasticities (treated aquifers) + crop shock
    ax3 = fig.add_axes([0.735, 0.16, 0.22, 0.62])
    style_editorial_axes(ax3, grid_axis="x")
    tr = df_iv[df_iv["beta_subsidy"] > 0].sort_values("beta_subsidy", ascending=True)
    name_map = dict(zip(df_meta["aquifer_id"], df_meta["aquifer_name"]))
    y_f = np.arange(len(tr))
    ax3.axvline(0.0, color=INK_MUTED, lw=1.0, ls="--")
    ax3.errorbar(
        tr["beta_subsidy"], y_f, xerr=1.96 * tr["se_subsidy"],
        fmt="o", color=SERIES_COLORS["PINN Downscaled"], ecolor=SERIES_COLORS["PINN Downscaled"],
        elinewidth=1.4, capsize=3, markersize=6, markerfacecolor=BG_WHITE, markeredgewidth=1.6,
        label="Subsidy Effect (95% CI)",
    )
    ax3.set_yticks(y_f)
    ax3.set_yticklabels([name_map.get(a, a).replace(" / ", "\n").replace("Indus-Ganges-Brahmaputra", "Indus-Ganges-\nBrahmaputra") for a in tr["aquifer_id"]], fontsize=7.8)
    ax3.set_title("C. Basin Subsidy Elasticities", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax3.set_xlabel("Effect on Pr(Inelastic Compaction)", fontsize=9.5)
    style_editorial_legend(ax3, loc="lower right", fontsize=8.0)

    add_editorial_footer(
        fig,
        source_left="Source: Stata 17 MP HDFE (cell + year-month FE, N = 69,120) | Conley 250 km HAC & two-way clustered SEs",
        note_right=f"Pooled subsidy x drought: +{vel_int:.1f} mm/yr (t = {vel_int/se_int:.2f})",
    )
    save_fig(fig, "fig2_causal_policy_attribution.png")


def build_figure3(df_csd: pd.DataFrame, df04: pd.DataFrame, df_params: pd.DataFrame, r_sum: dict) -> None:
    fig = plt.figure(figsize=(14.5, 6.2), facecolor=BG_WHITE)
    add_editorial_header(
        fig,
        kicker="AQUIFER-EWS  |  LAYER 3: CRITICAL SLOWING DOWN & HIERARCHICAL BAYESIAN HAZARD (R 4.5.2)",
        title="Critical Slowing Down Signals Irreversible Compaction 12â€“36 Months Early",
        subtitle=(
            "Rolling 36-month AR(1) and variance rise prior to preconsolidation collapse, enabling Bayesian early-warning "
            "discrimination ahead of rapid land subsidence."
        ),
    )

    # Panel A: Example CSD trajectory (North China Plain, single cell)
    ax1 = fig.add_axes([0.055, 0.16, 0.27, 0.62])
    style_editorial_axes(ax1, grid_axis="y")
    ex_aq = "CN_NCP" if "CN_NCP" in df_csd["aquifer_id"].values else df_csd["aquifer_id"].iloc[0]
    ex_all = df_csd[df_csd["aquifer_id"] == ex_aq]
    first_cell = ex_all["cell_id"].iloc[0]
    ex = ex_all[ex_all["cell_id"] == first_cell].copy()
    t_yr = ex["year"] + (ex["month"] - 0.5) / 12.0
    onset_t = int(ex["onset_t"].iloc[0])

    l1, = ax1.plot(t_yr, ex["ar1_roll"], color=SERIES_COLORS["PINN Downscaled"], lw=2.0, label="Rolling 36-mo AR(1)")
    ax1_r = ax1.twinx()
    ax1_r.spines["top"].set_visible(False)
    ax1_r.spines["left"].set_visible(False)
    ax1_r.spines["right"].set_color("#94a3b8")
    l2, = ax1_r.plot(t_yr, -ex["subsidence_mm"], color=SERIES_COLORS["Inelastic / Shock"], lw=1.7, ls="--", label="Cumulative Subsidence (mm)")
    ax1_r.set_ylabel("Cumulative Subsidence (mm)", color=SERIES_COLORS["Inelastic / Shock"], fontsize=9.0)
    ax1_r.tick_params(axis="y", colors=SERIES_COLORS["Inelastic / Shock"], labelsize=8.5)

    if onset_t > 0 and onset_t < len(t_yr):
        t_on = float(t_yr.iloc[onset_t])
        ax1.axvline(t_on, color=INK_PRIMARY, lw=1.2, ls=":")
        ax1.axvspan(t_on - 2.0, t_on, color=GOLD_RIM, alpha=0.18)
        ax1.text(
            t_on - 1.9, 0.88 * np.nanmax(ex["ar1_roll"]), "EWS Lead\nWindow",
            color=GOLD_ACCENT, fontsize=8.0, fontweight="bold",
            bbox=dict(facecolor=BG_WHITE, edgecolor="none", pad=0.10),
        )

    ax1.set_title("A. Pre-Tipping AR(1) Rise (North China Plain)", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax1.set_xlabel("Year", fontsize=9.5)
    ax1.set_ylabel("Detrended Head AR(1)", fontsize=9.5, color=SERIES_COLORS["PINN Downscaled"])
    leg1 = ax1.legend(
        [l1, l2], ["Rolling 36-mo AR(1)", "Cumulative Subsidence (mm)"],
        loc="upper right", frameon=True, facecolor=BG_WHITE, edgecolor=BORDER_LIGHT, framealpha=0.95, fontsize=7.6,
    )
    leg1.get_frame().set_linewidth(0.85)

    # Panel B: ROC Curves comparing Bayesian EWS vs AR(1) vs Variance
    ax2 = fig.add_axes([0.415, 0.16, 0.24, 0.62])
    style_editorial_axes(ax2, grid_axis="both")
    # Merge collapsing flag from onset_t in df04 / r_sum
    # Reconstruct binary target from hazard > median or read 02_downscaled_aquifer_panel
    df02_flag = pd.read_parquet(PQ / "02_downscaled_aquifer_panel.parquet")[["cell_id", "inel_compaction_flag"]].groupby("cell_id", as_index=False)["inel_compaction_flag"].max()
    m_roc = df04.merge(df02_flag, on="cell_id")
    y_bin = m_roc["inel_compaction_flag"].to_numpy()

    for col, lbl, c, ls in [
        ("inel_hazard_prob", f"Bayesian EWS (AUC={r_sum['auc_bayesian_ews']:.3f})", SERIES_COLORS["Bayesian EWS"], "-"),
        ("ar1_trend", f"AR(1) Trend (AUC={r_sum['auc_ar1_trend']:.3f})", SERIES_COLORS["PINN Downscaled"], "--"),
        ("var_trend", f"Variance Trend (AUC={r_sum['auc_var_trend']:.3f})", SERIES_COLORS["Coarse GRACE"], "-."),
    ]:
        fpr, tpr, _ = roc_curve_np(y_bin, m_roc[col].to_numpy())
        ax2.plot(fpr, tpr, color=c, lw=2.0, ls=ls, label=lbl)
    ax2.plot([0, 1], [0, 1], color=INK_MUTED, lw=1.0, ls=":")
    ax2.set_title("B. Early-Warning ROC Discrimination", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax2.set_xlabel("False Positive Rate", fontsize=9.5)
    ax2.set_ylabel("True Positive Rate", fontsize=9.5)
    style_editorial_legend(ax2, loc="lower right", fontsize=7.8)

    # Panel C: Hierarchical Bayesian Fixed Effects Posterior (90% CI)
    ax3 = fig.add_axes([0.725, 0.16, 0.23, 0.62])
    style_editorial_axes(ax3, grid_axis="x")
    p_sub = df_params[df_params["parameter"] != "intercept"].copy()
    p_labels = {
        "ar1_trend": "AR(1) Trend",
        "var_trend": "Variance Trend",
        "clay_thickness": "Clay Thickness bâ‚€",
        "policy_exposure": "Policy Exposure",
    }
    p_sub["label"] = p_sub["parameter"].map(p_labels)
    y_p = np.arange(len(p_sub))
    ax3.axvline(0.0, color=INK_MUTED, lw=1.0, ls="--")
    ax3.hlines(y_p, p_sub["q05"], p_sub["q95"], color=SERIES_COLORS["Bayesian EWS"], lw=2.2)
    ax3.scatter(p_sub["q50"], y_p, color=BG_WHITE, edgecolor=SERIES_COLORS["Bayesian EWS"], s=55, linewidths=1.8, zorder=4)
    ax3.set_yticks(y_p)
    ax3.set_yticklabels(p_sub["label"], fontsize=8.8)
    ax3.set_title("C. Bayesian Hazard Predictors", loc="left", fontfamily=SERIF_FONTS, fontsize=11, fontweight="bold", pad=8)
    ax3.set_xlabel("Standardized Log-Odds (90% CrI)", fontsize=9.5)

    add_editorial_footer(
        fig,
        source_left=f"Source: R 4.5.2 Hierarchical Bayesian MCMC (4 chains, max Rhat = {r_sum['max_rhat']:.3f})",
        note_right=f"Mean EWS lead time = {r_sum['mean_ews_lead_time_mo']:.1f} mo (IQR {r_sum['iqr_lead_q25']:.0f}â€“{r_sum['iqr_lead_q75']:.0f} mo)",
    )
    save_fig(fig, "fig3_bayesian_csd_early_warning.png")


def build_figure4(df02: pd.DataFrame, df04: pd.DataFrame, df_meta: pd.DataFrame, r_sum: dict, metrics: dict) -> None:
    world_path = ROOT / "data" / "raw" / "ne_110m_countries.geojson"
    world = gpd.read_file(world_path)
    if "ADMIN" in world.columns:
        world = world[world["ADMIN"] != "Antarctica"].copy()
    elif "name" in world.columns:
        world = world[world["name"] != "Antarctica"].copy()
    world = world.to_crs("EPSG:8857")
    world["geometry"] = world["geometry"].make_valid()

    # Aggregate aquifer summary for map markers
    late = df02[df02["year"] >= 2020].groupby("aquifer_id", as_index=False).agg(
        islf=("irrev_storage_loss_frac", "mean"),
        sub_vel=("subsidence_vel_mm_yr", "mean"),
    )
    aq_ews = df04.groupby("aquifer_id", as_index=False).agg(
        hazard=("inel_hazard_prob", "mean"),
        lead_mo=("ews_lead_time_mo", "mean"),
    )
    aq_pts = df_meta.groupby("aquifer_id", as_index=False).agg(
        aquifer_name=("aquifer_name", "first"),
        lat=("lat", "mean"),
        lon=("lon", "mean"),
    ).merge(late, on="aquifer_id").merge(aq_ews, on="aquifer_id")

    gdf_pts = gpd.GeoDataFrame(
        aq_pts,
        geometry=gpd.points_from_xy(aq_pts["lon"], aq_pts["lat"]),
        crs="EPSG:4326",
    ).to_crs("EPSG:8857")
    aq_pts["x"] = gdf_pts.geometry.x
    aq_pts["y"] = gdf_pts.geometry.y

    # Curved Equal Earth oval rim (lat in [-58, 88.5])
    lats_e = np.linspace(-58.0, 88.5, 160)
    lons_left = np.full_like(lats_e, -180.0)
    lons_right = np.full_like(lats_e, 180.0)
    ring_lon = np.concatenate([lons_left, np.linspace(-180, 180, 160), lons_right[::-1], np.linspace(180, -180, 160)])
    ring_lat = np.concatenate([lats_e, np.full(160, 88.5), lats_e[::-1], np.full(160, -58.0)])
    rim_poly = gpd.GeoSeries([Polygon(zip(ring_lon, ring_lat))], crs="EPSG:4326").to_crs("EPSG:8857").iloc[0]

    fig = plt.figure(figsize=(14.5, 8.2), facecolor=BG_WHITE)
    add_editorial_header(
        fig,
        kicker="AQUIFER-EWS  |  GLOBAL SYNTHESIS: IRREVERSIBLE COMPACTION HAZARD & EARLY-WARNING LEAD TIME",
        title="Global Atlas of Irreversible Aquifer Compaction Risk and Early-Warning Windows",
        subtitle=(
            "Equal Earth (EPSG:8857) synthesis of 12 benchmark aquifers fusing mass-conserving PINN storage loss (ISLF) "
            "with hierarchical Bayesian compaction hazard."
        ),
        top=0.955,
    )

    ax = fig.add_axes([0.04, 0.19, 0.92, 0.65])
    ax.set_facecolor(BG_WHITE)
    ax.axis("off")

    # Ocean fill + gold oval rim
    gpd.GeoSeries([rim_poly], crs="EPSG:8857").plot(ax=ax, facecolor=OCEAN_LIGHT, edgecolor=GOLD_RIM, linewidth=1.35, zorder=1)
    world.plot(ax=ax, facecolor="#f4f1ea", edgecolor="#cbd5e1", linewidth=0.55, zorder=2)

    cmap = build_risk_cmap()
    norm = Normalize(vmin=0.0, vmax=1.0)
    sizes = 95.0 + 480.0 * aq_pts["islf"]
    ax.scatter(
        aq_pts["x"], aq_pts["y"],
        s=sizes, c=aq_pts["hazard"], cmap=cmap, norm=norm,
        edgecolors=INK_PRIMARY, linewidths=1.1, alpha=0.92, zorder=4,
    )

    # Top 4 hotspot callouts placed in open ocean with curved gold leader lines
    callout_offsets = {
        "US_CV": (-3.6e6, -0.8e6),
        "MX_VOM": (-3.5e6, -2.1e6),
        "IN_IGB": (0.2e6, -2.6e6),
        "CN_NCP": (3.2e6, 0.4e6),
    }
    for _, row in aq_pts[aq_pts["aquifer_id"].isin(callout_offsets.keys())].iterrows():
        dx, dy = callout_offsets[row["aquifer_id"]]
        tx, ty = row["x"] + dx, row["y"] + dy
        lbl = f"{row['aquifer_name']}\nHazard {100*row['hazard']:.0f}% | ISLF {100*row['islf']:.0f}%"
        ax.annotate(
            lbl,
            xy=(row["x"], row["y"]), xytext=(tx, ty),
            fontsize=8.1, fontweight="bold", color=INK_PRIMARY,
            ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.32", facecolor=CARD_IVORY, edgecolor=GOLD_RIM, linewidth=0.95),
            arrowprops=dict(arrowstyle="-", color=GOLD_ACCENT, lw=1.15, connectionstyle="arc3,rad=0.18"),
            zorder=5,
        )

    # 3-Module Bottom Dock
    # Module 1: Slim horizontal colorbar
    cax = fig.add_axes([0.07, 0.105, 0.25, 0.022])
    sm_cb = ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm_cb, cax=cax, orientation="horizontal")
    cb.outline.set_edgecolor(BORDER_LIGHT)
    cb.outline.set_linewidth(0.8)
    cb.ax.tick_params(labelsize=8.2, colors=INK_SECONDARY)
    cb.set_label("Bayesian Inelastic Compaction Hazard Probability", fontsize=8.8, color=INK_PRIMARY, labelpad=4)

    # Module 2: Proportional bubble size legend
    bax = fig.add_axes([0.37, 0.068, 0.22, 0.09])
    bax.set_facecolor(BG_WHITE)
    bax.axis("off")
    bax.text(0.5, 0.88, "Irreversible Storage Loss (ISLF)", ha="center", fontsize=8.8, fontweight="bold", color=INK_PRIMARY)
    for xp, val_islf in zip([0.20, 0.50, 0.82], [0.10, 0.35, 0.60]):
        bax.scatter([xp], [0.42], s=95 + 480 * val_islf, color="#d99252", edgecolors=INK_PRIMARY, lw=0.9)
        bax.text(xp, 0.06, f"{int(100*val_islf)}%", ha="center", fontsize=8.2, color=INK_SECONDARY)
    bax.set_xlim(0, 1); bax.set_ylim(0, 1)

    # Module 3: Alabaster 3-metric KPI card
    kax = fig.add_axes([0.63, 0.065, 0.31, 0.095])
    kax.set_facecolor(CARD_IVORY)
    for sp in kax.spines.values():
        sp.set_edgecolor(BORDER_LIGHT)
        sp.set_linewidth(0.9)
    kax.set_xticks([]); kax.set_yticks([])
    kpis = [
        (0.17, f"{100*metrics['clay_rich_mean_islf_2020_2025']:.1f}%", "Clay-Rich ISLF"),
        (0.50, f"{r_sum['mean_ews_lead_time_mo']:.1f} mo", "Mean EWS Lead"),
        (0.83, f"{r_sum['auc_bayesian_ews']:.3f}", "Bayesian ROC AUC"),
    ]
    for xp, val_s, cap_s in kpis:
        kax.text(xp, 0.60, val_s, ha="center", va="center", fontsize=12.5, fontweight="bold", fontfamily=SERIF_FONTS, color=INK_PRIMARY)
        kax.text(xp, 0.24, cap_s, ha="center", va="center", fontsize=8.0, color=INK_SECONDARY)

    add_editorial_footer(
        fig,
        source_left="Source: Aquifer-EWS Global Synthesis (Natural Earth 110m, Equal Earth EPSG:8857) | 240 sub-grid cells across 12 aquifers",
        note_right="2002â€“2025 GRACE + Sentinel-1 InSAR + Stata HDFE + R Bayesian MCMC",
    )
    save_fig(fig, "fig4_global_ews_leadtime_map.png")


def main() -> None:
    apply_editorial_rcparams()
    df02 = pd.read_parquet(PQ / "02_downscaled_aquifer_panel.parquet")
    df04 = pd.read_parquet(PQ / "04_ews_tipping_forecasts.parquet")
    df_meta = pd.read_parquet(PQ / "00_cell_metadata.parquet")
    df_force = pd.read_parquet(PQ / "01_mascon_subgrid_forcing.parquet")
    df_piezo = pd.read_parquet(PQ / "01b_piezometer_validation.parquet")
    df_iv = pd.read_parquet(PQ / "03_policy_compaction_iv.parquet")

    df_ev = pd.read_csv(ROOT / "outputs" / "stata_event_study.csv")
    df_sum = pd.read_csv(ROOT / "outputs" / "stata_causal_summary.csv")
    df_csd = pd.read_csv(ROOT / "outputs" / "csd_timeseries_examples.csv")
    df_params = pd.read_csv(ROOT / "outputs" / "r_bayesian_params.csv")

    with open(ROOT / "outputs" / "pinn_metrics.json", encoding="utf-8") as f:
        metrics = json.load(f)
    with open(ROOT / "outputs" / "r_bayesian_ews_summary.json", encoding="utf-8") as f:
        r_sum = json.load(f)

    build_figure1(df02, df_meta, df_force, df_piezo, metrics)
    build_figure2(df_ev, df_sum, df_iv, df_meta)
    build_figure3(df_csd, df04, df_params, r_sum)
    build_figure4(df02, df04, df_meta, r_sum, metrics)
    print("[03_generate_nature_water_figures] Generated Main Figures 1-4 (300 DPI) in outputs/figures.")


if __name__ == "__main__":
    main()

