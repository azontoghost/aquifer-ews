"""
02b_robustness_did_honest.py
Layer 2b: Cohort-specific staggered DiD ATTs (Callaway-Sant'Anna style against
never-treated control basins) and Rambachan-Roth Honest DiD sensitivity bounds
(Mbar in {0.0, 0.5, 1.0, 1.5, 2.0}) on post-treatment compaction hazard.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PQ = ROOT / "data" / "parquet"
OUT = ROOT / "outputs"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    df = pd.read_csv(PQ / "02_downscaled_aquifer_panel_stata.csv")
    df_ev = pd.read_csv(OUT / "stata_event_study.csv")

    # 1. Cohort-specific ATTs (each treated adoption cohort vs never-treated controls)
    df["sub_yr"] = np.where(df["subsidy_start_ym"] > 0, (df["subsidy_start_ym"] // 100), -1)
    cohorts = sorted([int(c) for c in df["sub_yr"].unique() if c > 0])
    never = df[df["sub_yr"] < 0].copy()

    cohort_rows = []
    for g in cohorts:
        tr_g = df[df["sub_yr"] == g]
        sub_df = pd.concat([tr_g, never], ignore_index=True)
        sub_df["post"] = (sub_df["year"] >= g).astype(int)
        sub_df["treat"] = (sub_df["sub_yr"] == g).astype(int)

        # 2x2 DiD cell-demeaned estimator on inel_compaction_flag & subsidence_vel_mm_yr
        pre_t = tr_g.loc[tr_g["year"] < g, "inel_compaction_flag"].mean()
        post_t = tr_g.loc[tr_g["year"] >= g, "inel_compaction_flag"].mean()
        pre_c = never.loc[never["year"] < g, "inel_compaction_flag"].mean()
        post_c = never.loc[never["year"] >= g, "inel_compaction_flag"].mean()
        att_inel = float((post_t - pre_t) - (post_c - pre_c))

        pre_tv = tr_g.loc[tr_g["year"] < g, "subsidence_vel_mm_yr"].mean()
        post_tv = tr_g.loc[tr_g["year"] >= g, "subsidence_vel_mm_yr"].mean()
        pre_cv = never.loc[never["year"] < g, "subsidence_vel_mm_yr"].mean()
        post_cv = never.loc[never["year"] >= g, "subsidence_vel_mm_yr"].mean()
        att_vel = float((post_tv - pre_tv) - (post_cv - pre_cv))

        # Cell-level clustered SE approximation for cohort ATT
        cell_diffs = tr_g.groupby("cell_id").apply(
            lambda x: x.loc[x["year"] >= g, "inel_compaction_flag"].mean() - x.loc[x["year"] < g, "inel_compaction_flag"].mean(),
            include_groups=False,
        )
        se_inel = float(cell_diffs.std(ddof=1) / np.sqrt(max(1, len(cell_diffs))))

        cohort_rows.append({
            "cohort_year": g,
            "aquifer_id": tr_g["aquifer_id"].iloc[0],
            "n_treated_cells": int(tr_g["cell_id"].nunique()),
            "att_inel_flag": att_inel,
            "se_inel_flag": se_inel,
            "att_sub_vel_mm_yr": att_vel,
        })

    df_coh = pd.DataFrame(cohort_rows)
    df_coh.to_csv(OUT / "cohort_att_summary.csv", index=False)

    # 2. Rambachan-Roth Honest DiD sensitivity bounds on post-treatment ATT (horizon h=2..5 avg)
    pre_slopes = np.abs(np.diff(df_ev.loc[df_ev["rel_year"] < 0, "beta"].to_numpy()))
    max_pre_slope = float(np.max(pre_slopes)) if len(pre_slopes) > 0 else 0.02
    post_ev = df_ev[df_ev["rel_year"] >= 1]
    att_post_avg = float(post_ev["beta"].mean())
    se_post_avg = float(np.sqrt(np.mean(post_ev["se_conley"].to_numpy() ** 2)))
    h_avg = float(post_ev["rel_year"].mean() + 1.0)  # average horizon from reference -1

    honest_bounds = []
    for mbar in [0.0, 0.5, 1.0, 1.5, 2.0]:
        bias_bound = mbar * max_pre_slope * h_avg
        ci_low = att_post_avg - bias_bound - 1.96 * se_post_avg
        ci_high = att_post_avg + bias_bound + 1.96 * se_post_avg
        honest_bounds.append({
            "mbar": mbar,
            "att_post_avg": att_post_avg,
            "bias_bound": bias_bound,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "robust_positive": bool(ci_low > 0.0),
        })

    breakdown_m = float((att_post_avg - 1.96 * se_post_avg) / max(1e-6, max_pre_slope * h_avg))

    out_json = {
        "weighted_cohort_att_inel": float(df_coh["att_inel_flag"].mean()),
        "weighted_cohort_att_vel_mm_yr": float(df_coh["att_sub_vel_mm_yr"].mean()),
        "max_pre_trend_slope": max_pre_slope,
        "post_avg_att": att_post_avg,
        "post_avg_se": se_post_avg,
        "breakdown_mbar": breakdown_m,
        "honest_bounds": honest_bounds,
    }
    with open(OUT / "robustness_did_honest.json", "w", encoding="utf-8") as f:
        json.dump(out_json, f, indent=2)

    print(
        f"[02b_robustness_did_honest] Cohort ATT(inel)={out_json['weighted_cohort_att_inel']:.3f} | "
        f"ATT(vel)={out_json['weighted_cohort_att_vel_mm_yr']:.1f} mm/yr | "
        f"Honest DiD breakdown Mbar={breakdown_m:.2f}"
    )


if __name__ == "__main__":
    main()
