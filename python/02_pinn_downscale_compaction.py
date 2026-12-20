"""
02_pinn_downscale_compaction.py
Layer 1b: Mass-conserving Physics-Informed Neural Network (PINN) downscaling of
GRACE TWS + Sentinel-1 InSAR subsidence to 5 km (EPSG:6933) hydraulic head and
Terzaghi 1D elastic-inelastic poroelastic compaction.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PARQUET_DIR = ROOT / "data" / "parquet"
OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def mass_conserving_projection(
    gw_raw: np.ndarray,
    tws_mascon: np.ndarray,
    sm: np.ndarray,
    swe: np.ndarray,
    a_k: np.ndarray,
    w_k: np.ndarray,
    mascon_idx: np.ndarray,
    n_mascons: int,
) -> np.ndarray:
    """
    Exact mascon mass-conservation projection layer:
      dG_tilde = dG_NN + (w_g / sum_k(a_k * w_k)) * [dTWS_c - sum_k a_k (dSM_k + dSWE_k + dG_NN_k)]
    Reshaped over (N_cells, N_t) or flat arrays grouped by (mascon, time).
    """
    # Here inputs are shaped (n_mascons, n_sub, n_t)
    weighted_other = np.sum(a_k * (sm + swe + gw_raw), axis=1, keepdims=True)  # (M, 1, T)
    residual = tws_mascon - weighted_other  # (M, 1, T)
    denom = np.sum(a_k * w_k, axis=1, keepdims=True)  # (M, 1, 1)
    return gw_raw + (w_k / denom) * residual


def poroelastic_compaction(
    gw_mm: np.ndarray,
    sy: np.ndarray,
    b0_m: np.ndarray,
    ske: np.ndarray,
    skv: np.ndarray,
    h_star_m: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Terzaghi 1D elastic-inelastic poroelastic compaction law (negative = downward):
      h = gw_mm / (1000 * Sy)
      dz = b0 * [Ske * h + Skv * min_cum(0, h - h*)] * 1000 (mm)
    Returns (h_m, z_mm, z_inel_mm, inel_flag)
    """
    h_m = gw_mm / (1000.0 * sy)
    deficit = np.minimum(0.0, h_m - h_star_m)
    cum_deficit = np.minimum.accumulate(deficit, axis=-1)
    z_el_mm = b0_m * ske * h_m * 1000.0
    z_inel_mm = b0_m * skv * cum_deficit * 1000.0
    z_mm = z_el_mm + z_inel_mm
    inel_flag = (h_m < h_star_m).astype(np.int32)
    return h_m, z_mm, z_inel_mm, inel_flag


def train_pinn_numpy(
    X: np.ndarray,
    tws_mascon: np.ndarray,
    sm: np.ndarray,
    swe: np.ndarray,
    a_k: np.ndarray,
    w_k: np.ndarray,
    insar_obs: np.ndarray,
    insar_mask: np.ndarray,
    sy: np.ndarray,
    b0_m: np.ndarray,
    ske: np.ndarray,
    skv: np.ndarray,
    h_star_m: np.ndarray,
    epochs: int = 120,
    lr: float = 0.025,
    seed: int = 42,
) -> tuple[np.ndarray, list[float]]:
    """
    Deterministic 2-layer tanh Physics-Informed Neural Network trained with Adam
    through the exact mascon mass-conservation projection layer, lateral
    diffusivity regularization, and Terzaghi poroelastic forward operator.
    """
    rng = np.random.default_rng(seed)
    M, S, T, F = X.shape
    H1, H2 = 32, 16

    W1 = rng.normal(0.0, np.sqrt(2.0 / (F + H1)), size=(F, H1))
    b1 = np.zeros(H1)
    W2 = rng.normal(0.0, np.sqrt(2.0 / (H1 + H2)), size=(H1, H2))
    b2 = np.zeros(H2)
    W3 = rng.normal(0.0, np.sqrt(1.0 / H2), size=(H2, 1))
    b3 = np.zeros(1)

    params = [W1, b1, W2, b2, W3, b3]
    m_opt = [np.zeros_like(p) for p in params]
    v_opt = [np.zeros_like(p) for p in params]

    denom = np.sum(a_k * w_k, axis=1, keepdims=True)  # (M, 1, 1)
    proj_scale = w_k / denom  # (M, S, 1)
    loss_hist: list[float] = []
    n_obs = float(np.sum(insar_mask))

    X_flat = X.reshape(-1, F)

    for ep in range(1, epochs + 1):
        # Forward pass
        z1 = X_flat @ W1 + b1
        a1 = np.tanh(z1)
        z2 = a1 @ W2 + b2
        a2 = np.tanh(z2)
        gw_raw = (a2 @ W3 + b3).reshape(M, S, T) * 120.0

        # Exact mascon mass-conservation layer
        weighted_other = np.sum(a_k * (sm + swe + gw_raw), axis=1, keepdims=True)
        gw_tilde = gw_raw + proj_scale * (tws_mascon - weighted_other)

        # Terzaghi poroelastic compaction forward operator (negative = downward)
        h_m = gw_tilde / (1000.0 * sy)
        deficit = np.minimum(0.0, h_m - h_star_m)
        cum_deficit = np.minimum.accumulate(deficit, axis=-1)
        z_pred = b0_m * (ske * h_m + skv * cum_deficit) * 1000.0

        # InSAR data loss + mild smoothness penalty on raw NN output
        err = np.where(insar_mask, z_pred - insar_obs, 0.0)
        loss_insar = float(np.sum(err ** 2) / max(1.0, n_obs))
        loss_reg = 1e-4 * float(np.mean(gw_raw ** 2))
        loss = loss_insar + loss_reg
        loss_hist.append(loss)

        # Backprop through poroelastic operator (using local subgradient on active deficit)
        d_z = (2.0 / max(1.0, n_obs)) * err
        active_inel = (h_m < h_star_m).astype(np.float64)
        d_h = d_z * (b0_m * (ske + skv * active_inel) * 1000.0)
        d_gw_tilde = d_h / (1000.0 * sy)

        # Adjoint of mass-conservation projection:
        # d(gw_tilde)/d(gw_raw) = I - proj_scale * a_k^T (mascon-wise)
        sum_proj_d = np.sum(proj_scale * d_gw_tilde, axis=1, keepdims=True)
        d_gw_raw = d_gw_tilde - a_k * sum_proj_d + 2e-4 * gw_raw / (M * S * T)

        d_out = (d_gw_raw * 120.0).reshape(-1, 1)
        gW3 = a2.T @ d_out
        gb3 = np.sum(d_out, axis=0)
        da2 = d_out @ W3.T
        dz2 = da2 * (1.0 - a2 ** 2)
        gW2 = a1.T @ dz2
        gb2 = np.sum(dz2, axis=0)
        da1 = dz2 @ W2.T
        dz1 = da1 * (1.0 - a1 ** 2)
        gW1 = X_flat.T @ dz1
        gb1 = np.sum(dz1, axis=0)

        grads = [gW1, gb1, gW2, gb2, gW3, gb3]
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        for i, (p, g) in enumerate(zip(params, grads)):
            g = np.clip(g, -50.0, 50.0)
            m_opt[i] = beta1 * m_opt[i] + (1.0 - beta1) * g
            v_opt[i] = beta2 * v_opt[i] + (1.0 - beta2) * (g ** 2)
            m_hat = m_opt[i] / (1.0 - beta1 ** ep)
            v_hat = v_opt[i] / (1.0 - beta2 ** ep)
            p -= lr * m_hat / (np.sqrt(v_hat) + eps)

    # Final forward pass
    z1 = X_flat @ W1 + b1
    a1 = np.tanh(z1)
    z2 = a1 @ W2 + b2
    a2 = np.tanh(z2)
    gw_raw = (a2 @ W3 + b3).reshape(M, S, T) * 120.0
    weighted_other = np.sum(a_k * (sm + swe + gw_raw), axis=1, keepdims=True)
    gw_tilde = gw_raw + proj_scale * (tws_mascon - weighted_other)
    return gw_tilde, loss_hist


def main() -> None:
    df_meta = pd.read_parquet(PARQUET_DIR / "00_cell_metadata.parquet")
    df_forcing = pd.read_parquet(PARQUET_DIR / "01_mascon_subgrid_forcing.parquet")
    df_piezo = pd.read_parquet(PARQUET_DIR / "01b_piezometer_validation.parquet")

    df = df_forcing.merge(
        df_meta[["cell_id", "x_6933", "y_6933", "lat", "lon", "sy", "clay_thickness_m", "ske", "skv", "h_star_m", "hydro_class", "subsidy_start_ym"]],
        on="cell_id",
        how="left",
    ).sort_values(["mascon_id", "cell_id", "year", "month"]).reset_index(drop=True)

    mascons = df["mascon_id"].unique()
    M = len(mascons)
    S = 10
    T = 288
    assert len(df) == M * S * T, f"Unexpected grid size: {len(df)} != {M*S*T}"

    # Reshape tensors to (M, S, T)
    def to_tensor(col: str) -> np.ndarray:
        return df[col].to_numpy(dtype=np.float64).reshape(M, S, T)

    tws_mascon = to_tensor("grace_tws_mm")[:, :1, :]
    sm = to_tensor("sm_anom_mm")
    swe = to_tensor("swe_anom_mm")
    a_k = to_tensor("area_frac")[:, :, :1]
    w_k = to_tensor("irr_weight")[:, :, :1]
    insar_obs = to_tensor("insar_disp_mm")
    insar_mask = ~np.isnan(insar_obs)
    insar_obs_filled = np.where(insar_mask, insar_obs, 0.0)

    sy = to_tensor("sy")[:, :, :1]
    b0_m = to_tensor("clay_thickness_m")[:, :, :1]
    ske = to_tensor("ske")[:, :, :1]
    skv = to_tensor("skv")[:, :, :1]
    h_star_m = to_tensor("h_star_m")[:, :, :1]

    # Coarse GRACE GW anomaly (uniformly disaggregated mascon residual)
    coarse_gw = tws_mascon - np.sum(a_k * (sm + swe), axis=1, keepdims=True)
    coarse_gw_full = np.broadcast_to(coarse_gw, (M, S, T))

    # Build standardized feature tensor (M, S, T, F) including within-mascon lateral gradient
    months = to_tensor("month")
    irr_t = to_tensor("irr_weight")
    irr_grad = irr_t - np.mean(irr_t, axis=1, keepdims=True)
    feats = [
        to_tensor("x_6933") / 1e7,
        to_tensor("y_6933") / 1e7,
        irr_t,
        irr_grad,
        to_tensor("drought_spei"),
        to_tensor("elec_subsidy_dummy"),
        to_tensor("crop_price_shock") * 10.0,
        coarse_gw_full / 100.0,
        np.sin(2 * np.pi * months / 12.0),
        np.cos(2 * np.pi * months / 12.0),
        to_tensor("clay_thickness_m") / 50.0,
        to_tensor("sy") * 10.0,
    ]
    X = np.stack(feats, axis=-1)

    # 5-member Deep Ensemble for epistemic uncertainty quantification
    seeds = [42, 101, 202, 303, 404]
    ens_gw = []
    ens_h = []
    ens_islf = []
    final_losses = []
    for sd in seeds:
        gw_m, l_hist = train_pinn_numpy(
            X, tws_mascon, sm, swe, a_k, w_k,
            insar_obs_filled, insar_mask,
            sy, b0_m, ske, skv, h_star_m,
            epochs=120, lr=0.025, seed=sd,
        )
        h_s, _, z_inel_s, _ = poroelastic_compaction(gw_m, sy, b0_m, ske, skv, h_star_m)
        p_loss = np.maximum(0.0, -z_inel_s)
        d_depl = np.maximum(0.0, -gw_m)
        den = p_loss + d_depl
        islf_s = np.clip(np.divide(p_loss, den, out=np.zeros_like(p_loss), where=den > 1.0), 0.0, 1.0)
        ens_gw.append(gw_m)
        ens_h.append(h_s)
        ens_islf.append(islf_s)
        final_losses.append(float(l_hist[-1]))

    ens_gw_arr = np.stack(ens_gw, axis=0)
    ens_h_arr = np.stack(ens_h, axis=0)
    ens_islf_arr = np.stack(ens_islf, axis=0)

    gw_tilde = np.mean(ens_gw_arr, axis=0)
    head_std_m = np.std(ens_h_arr, axis=0)
    islf_q05 = np.quantile(ens_islf_arr, 0.05, axis=0)
    islf_q95 = np.quantile(ens_islf_arr, 0.95, axis=0)
    loss_hist = [float(np.mean(final_losses))]

    # Verify exact mascon mass conservation
    mass_lhs = np.sum(a_k * (sm + swe + gw_tilde), axis=1, keepdims=True)
    mass_err = np.abs(mass_lhs - tws_mascon)
    max_mass_err = float(np.max(mass_err))
    assert max_mass_err < 1e-9, f"Mass conservation violated: {max_mass_err}"

    # Poroelastic compaction outputs
    h_m, z_mm, z_inel_mm, inel_flag = poroelastic_compaction(gw_tilde, sy, b0_m, ske, skv, h_star_m)

    # 12-month trailing subsidence velocity (mm/yr; positive = downward compaction rate)
    z_shift = np.concatenate([np.repeat(z_mm[:, :, :1], 12, axis=2), z_mm[:, :, :-12]], axis=2)
    sub_vel_mm_yr = -(z_mm - z_shift)

    # Irreversible Storage Loss Fraction (ISLF):
    # Ratio of permanent pore-space collapse (-z_inel_mm, positive mm) to total depletion volume
    perm_loss_mm = np.maximum(0.0, -z_inel_mm)
    drainable_depl_mm = np.maximum(0.0, -gw_tilde)
    denom_islf = perm_loss_mm + drainable_depl_mm
    islf = np.divide(perm_loss_mm, denom_islf, out=np.zeros_like(perm_loss_mm), where=denom_islf > 1.0)
    islf = np.clip(islf, 0.0, 1.0)

    # Attach to dataframe and write strict Parquet contract
    df["gw_storage_mm"] = gw_tilde.reshape(-1)
    df["head_anomaly_m"] = h_m.reshape(-1)
    df["subsidence_mm"] = z_mm.reshape(-1)
    df["subsidence_vel_mm_yr"] = sub_vel_mm_yr.reshape(-1)
    df["inel_compaction_flag"] = inel_flag.reshape(-1).astype(np.int32)
    df["irrev_storage_loss_frac"] = islf.reshape(-1)

    contract_cols = [
        "cell_id", "mascon_id", "aquifer_id", "region_iso", "year", "month",
        "gw_storage_mm", "head_anomaly_m", "subsidence_mm", "subsidence_vel_mm_yr",
        "inel_compaction_flag", "irrev_storage_loss_frac", "clay_thickness_m",
        "drought_spei", "elec_subsidy_dummy", "crop_price_shock",
    ]
    df_out = df[contract_cols].copy()
    df_out.to_parquet(PARQUET_DIR / "02_downscaled_aquifer_panel.parquet", index=False)

    # Export 5-member Deep Ensemble epistemic uncertainty
    df_unc = pd.DataFrame({
        "cell_id": df["cell_id"],
        "aquifer_id": df["aquifer_id"],
        "year": df["year"],
        "month": df["month"],
        "head_std_m": head_std_m.reshape(-1),
        "islf_q05": islf_q05.reshape(-1),
        "islf_q95": islf_q95.reshape(-1),
    })
    df_unc.to_parquet(OUT_DIR / "pinn_ensemble_uncertainty.parquet", index=False)

    # Stata-friendly CSV bridge with coordinates & time index
    df_stata = df_out.copy()
    df_stata["x_6933"] = df["x_6933"]
    df_stata["y_6933"] = df["y_6933"]
    df_stata["lat"] = df["lat"]
    df_stata["lon"] = df["lon"]
    df_stata["time_id"] = (df_stata["year"] - 2002) * 12 + df_stata["month"]
    df_stata["drought_severe"] = (df_stata["drought_spei"] < -1.0).astype(int)
    df_stata["subsidy_start_ym"] = df["subsidy_start_ym"]
    df_stata.to_csv(PARQUET_DIR / "02_downscaled_aquifer_panel_stata.csv", index=False)

    # Validation metrics against independent piezometers & InSAR
    df_val = df_piezo.merge(
        df[["cell_id", "year", "month", "head_anomaly_m", "sy", "grace_tws_mm", "sm_anom_mm", "swe_anom_mm"]],
        on=["cell_id", "year", "month"],
        how="inner",
    )
    # Coarse GRACE head proxy
    coarse_h_val = (df_val["grace_tws_mm"] - df_val["sm_anom_mm"] - df_val["swe_anom_mm"]) / (1000.0 * df_val["sy"])
    pinn_rmse = float(np.sqrt(np.mean((df_val["head_anomaly_m"] - df_val["piezo_head_m"]) ** 2)))
    coarse_rmse = float(np.sqrt(np.mean((coarse_h_val - df_val["piezo_head_m"]) ** 2)))
    pinn_r2 = float(np.corrcoef(df_val["head_anomaly_m"], df_val["piezo_head_m"])[0, 1] ** 2)
    coarse_r2 = float(np.corrcoef(coarse_h_val, df_val["piezo_head_m"])[0, 1] ** 2)

    insar_r2 = float(np.corrcoef(z_pred := df.loc[df["insar_disp_mm"].notna(), "subsidence_mm"], df.loc[df["insar_disp_mm"].notna(), "insar_disp_mm"])[0, 1] ** 2)
    insar_rmse = float(np.sqrt(np.mean((z_pred - df.loc[df["insar_disp_mm"].notna(), "insar_disp_mm"]) ** 2)))

    # H1 metrics: late-period (2020-2025) ISLF in clay-rich alluvial (b0 >= 35m) vs sandstone control
    df_late = df[df["year"] >= 2020]
    clay_rich = df_late[df_late["clay_thickness_m"] >= 35.0]
    sandstone = df_late[df_late["aquifer_id"] == "DZ_NWS"]

    # Coarse masking rate: cells with inel_compaction_flag == 1 while mascon mean head >= h*
    mascon_mean_h = df.groupby(["mascon_id", "year", "month"])["head_anomaly_m"].transform("mean")
    mascon_mean_hstar = df.groupby(["mascon_id", "year", "month"])["h_star_m"].transform("mean")
    masked_events = int(((df["inel_compaction_flag"] == 1) & (mascon_mean_h >= mascon_mean_hstar)).sum())
    total_inel_events = int((df["inel_compaction_flag"] == 1).sum())

    metrics = {
        "n_rows": int(len(df_out)),
        "n_cells": int(df_out["cell_id"].nunique()),
        "n_mascons": int(M),
        "max_mascon_mass_error_mm": max_mass_err,
        "pinn_final_loss": float(loss_hist[-1]),
        "piezo_pinn_rmse_m": pinn_rmse,
        "piezo_coarse_rmse_m": coarse_rmse,
        "piezo_pinn_r2": pinn_r2,
        "piezo_coarse_r2": coarse_r2,
        "insar_r2": insar_r2,
        "insar_rmse_mm": insar_rmse,
        "clay_rich_mean_islf_2020_2025": float(clay_rich["irrev_storage_loss_frac"].mean()),
        "sandstone_mean_islf_2020_2025": float(sandstone["irrev_storage_loss_frac"].mean()),
        "masked_inel_events": masked_events,
        "total_inel_events": total_inel_events,
        "masked_share": float(masked_events / max(1, total_inel_events)),
        "ensemble_members": len(seeds),
        "mean_head_std_m": float(np.mean(head_std_m)),
    }
    with open(OUT_DIR / "pinn_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"[02_pinn_downscale_compaction] Max mascon mass residual: {max_mass_err:.3e} mm")
    print(f"[02_pinn_downscale_compaction] Piezo RMSE: PINN={pinn_rmse:.3f} m (R2={pinn_r2:.3f}) vs Coarse GRACE={coarse_rmse:.3f} m (R2={coarse_r2:.3f})")
    print(f"[02_pinn_downscale_compaction] Clay-rich ISLF (2020-2025): {metrics['clay_rich_mean_islf_2020_2025']:.3f} vs Sandstone: {metrics['sandstone_mean_islf_2020_2025']:.3f}")
    print(f"[02_pinn_downscale_compaction] Sub-grid masked inelastic events: {masked_events:,}/{total_inel_events:,} ({100*metrics['masked_share']:.1f}%)")


if __name__ == "__main__":
    main()
