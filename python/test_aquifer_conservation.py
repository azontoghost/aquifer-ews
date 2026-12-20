"""
test_aquifer_conservation.py
Automated verification of:
  1. Exact mascon mass conservation (< 1e-9 mm)
  2. Poroelastic compaction & H1 sub-grid ISLF >= 0.35 in clay-rich alluvial aquifers
  3. Strict Parquet hand-off schemas (01, 02, 03, 04) & finite values
  4. H2 positive subsidy x drought amplification & H3 Bayesian EWS bounds/lead-times
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PQ = ROOT / "data" / "parquet"


def test_mascon_mass_conservation():
    f = pd.read_parquet(PQ / "01_mascon_subgrid_forcing.parquet")
    p = pd.read_parquet(PQ / "02_downscaled_aquifer_panel.parquet")

    merged = p[["cell_id", "mascon_id", "year", "month", "gw_storage_mm"]].merge(
        f[["cell_id", "mascon_id", "year", "month", "area_frac", "sm_anom_mm", "swe_anom_mm", "grace_tws_mm"]],
        on=["cell_id", "mascon_id", "year", "month"],
        how="inner",
    )
    assert len(merged) == len(p)

    merged["weighted_tws_reconstructed"] = merged["area_frac"] * (
        merged["sm_anom_mm"] + merged["swe_anom_mm"] + merged["gw_storage_mm"]
    )
    grp = merged.groupby(["mascon_id", "year", "month"], as_index=False).agg(
        recon=("weighted_tws_reconstructed", "sum"),
        grace=("grace_tws_mm", "first"),
    )
    max_err = float(np.max(np.abs(grp["recon"] - grp["grace"])))
    assert max_err < 1e-9, f"Mascon mass conservation residual too large: {max_err}"


def test_strict_parquet_schemas():
    expected_02 = [
        "cell_id", "mascon_id", "aquifer_id", "region_iso", "year", "month",
        "gw_storage_mm", "head_anomaly_m", "subsidence_mm", "subsidence_vel_mm_yr",
        "inel_compaction_flag", "irrev_storage_loss_frac", "clay_thickness_m",
        "drought_spei", "elec_subsidy_dummy", "crop_price_shock",
    ]
    df02 = pd.read_parquet(PQ / "02_downscaled_aquifer_panel.parquet")
    assert list(df02.columns) == expected_02
    assert df02.isna().sum().sum() == 0
    assert len(df02) == 69120

    expected_03 = [
        "aquifer_id", "region_iso", "beta_subsidy", "se_subsidy",
        "beta_crop", "se_crop", "beta_interact", "se_interact", "n_obs",
    ]
    df03 = pd.read_parquet(PQ / "03_policy_compaction_iv.parquet")
    assert list(df03.columns) == expected_03
    assert df03.isna().sum().sum() == 0
    assert len(df03) == 12

    expected_04 = [
        "cell_id", "aquifer_id", "region_iso", "ar1_trend", "var_trend",
        "ews_lead_time_mo", "inel_hazard_prob", "hazard_q05", "hazard_q95",
    ]
    df04 = pd.read_parquet(PQ / "04_ews_tipping_forecasts.parquet")
    assert list(df04.columns) == expected_04
    assert df04.isna().sum().sum() == 0
    assert len(df04) == 240


def test_h1_poroelastic_islf():
    df02 = pd.read_parquet(PQ / "02_downscaled_aquifer_panel.parquet")
    assert ((df02["irrev_storage_loss_frac"] >= 0.0) & (df02["irrev_storage_loss_frac"] <= 1.0)).all()
    assert set(df02["inel_compaction_flag"].unique()).issubset({0, 1})

    late = df02[df02["year"] >= 2020]
    clay_rich_islf = float(late.loc[late["clay_thickness_m"] >= 35.0, "irrev_storage_loss_frac"].mean())
    sandstone_islf = float(late.loc[late["aquifer_id"] == "DZ_NWS", "irrev_storage_loss_frac"].mean())
    assert clay_rich_islf >= 0.35, f"Expected H1 clay-rich ISLF >= 0.35, got {clay_rich_islf:.3f}"
    assert sandstone_islf < 0.10, f"Expected sandstone control ISLF < 0.10, got {sandstone_islf:.3f}"


def test_h2_and_h3_outputs():
    df_sum = pd.read_csv(ROOT / "outputs" / "stata_causal_summary.csv")
    inel_int = df_sum[(df_sum["outcome"] == "inel_compaction_flag") & (df_sum["term"] == "sub_x_drought")]["beta"].iloc[0]
    vel_int = df_sum[(df_sum["outcome"] == "subsidence_vel_mm_yr") & (df_sum["term"] == "sub_x_drought")]["beta"].iloc[0]
    assert inel_int > 0.0, f"Expected positive global subsidy x drought on threshold crossing, got {inel_int}"
    assert vel_int > 0.0, f"Expected positive global subsidy x drought on subsidence velocity, got {vel_int}"

    df03 = pd.read_parquet(PQ / "03_policy_compaction_iv.parquet")
    treated = df03[df03["beta_subsidy"] != 0.0]
    assert len(treated) == 6
    assert (treated["beta_subsidy"] > 0.0).all(), "Expected positive subsidy effect across all treated aquifers"

    df04 = pd.read_parquet(PQ / "04_ews_tipping_forecasts.parquet")
    assert (df04["hazard_q05"] <= df04["inel_hazard_prob"]).all()
    assert (df04["inel_hazard_prob"] <= df04["hazard_q95"]).all()
    assert ((df04["hazard_q05"] >= 0.0) & (df04["hazard_q95"] <= 1.0)).all()
    assert (df04["ews_lead_time_mo"] >= 6.0).all()


def test_ensemble_honest_did_spatial_cv_and_sync():
    import json

    df_unc = pd.read_parquet(ROOT / "outputs" / "pinn_ensemble_uncertainty.parquet")
    assert len(df_unc) == 69120
    assert (df_unc["head_std_m"] >= 0.0).all()
    assert (df_unc["islf_q05"] <= df_unc["islf_q95"]).all()

    with open(ROOT / "outputs" / "robustness_did_honest.json", encoding="utf-8") as f:
        hd = json.load(f)
    assert hd["breakdown_mbar"] > 0.0

    df_cv = pd.read_csv(ROOT / "outputs" / "r_spatial_cv_summary.csv")
    assert len(df_cv) == 12

    with open(ROOT / "outputs" / "r_bayesian_ews_summary.json", encoding="utf-8") as f:
        rs = json.load(f)
    assert 0.5 < rs["spatial_cv_auc"] <= 1.0
    assert 0.5 < rs["weibull_c_index"] <= 1.0

    assert (ROOT / "paper" / "metrics_macros.tex").exists()
    assert (ROOT / "web" / "public" / "data" / "aquifer_ews_bundle.json").exists()
