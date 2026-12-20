"""
reproduce_all.py
End-to-end polyglot orchestrator for Aquifer-EWS:
Open-Meteo ERA5 anchors -> Python (grid + 5-member mass-conserving PINN ensemble) ->
Stata 17 MP (HDFE/DiD/Conley HAC) -> Cohort & Honest DiD Robustness ->
R 4.5.2 (Bayesian CSD tipping hazard + Spatial Block CV + Weibull survival) ->
Pytest -> Figures -> Web Bundle.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATA_EXE = r"C:\Program Files\Stata17\StataMP-64.exe"
RSCRIPT_EXE = r"C:\Program Files\R\R-4.5.2\bin\Rscript.exe"


def run_step(cmd: list[str], desc: str) -> None:
    print(f"\n=== [Aquifer-EWS] {desc} ===")
    res = subprocess.run(cmd, cwd=ROOT, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Step failed ({res.returncode}): {' '.join(cmd)}")


def main() -> None:
    py = sys.executable
    run_step([py, "python/00_fetch_open_empirical_anchors.py", "--mode", "empirical"], "Layer 0: Fetch Open-Meteo ERA5 Climate Anchors")
    run_step([py, "python/01_build_aquifer_grid.py"], "Layer 1a: Build Mascon-to-5km Forcing Grid")
    run_step([py, "python/02_pinn_downscale_compaction.py"], "Layer 1b: 5-Member Mass-Conserving PINN Ensemble")
    run_step([STATA_EXE, "/e", "do", "stata/01_estimate_compaction_drivers.do"], "Layer 2a: Stata Causal Policy Attribution (HDFE + Conley HAC + Event Study)")
    run_step([py, "-c", "import pandas as pd; df=pd.read_csv('data/parquet/03_policy_compaction_iv.csv'); df.to_parquet('data/parquet/03_policy_compaction_iv.parquet', index=False)"], "Layer 2b: Export Policy Parquet Contract")
    run_step([py, "python/02b_robustness_did_honest.py"], "Layer 2c: Cohort ATTs & Rambachan-Roth Honest DiD")
    run_step([RSCRIPT_EXE, "R/01_bayesian_ews_tipping.R"], "Layer 3: R Bayesian CSD, Spatial Block CV & Weibull Survival")
    run_step([py, "-m", "pytest", "-v", "python/test_aquifer_conservation.py"], "Verification: Mass Conservation & Parquet Contracts")
    run_step([py, "python/03_generate_figures.py"], "Visualization: Main Figures 1-4 (Python)")
    run_step([RSCRIPT_EXE, "R/02_plot_ews_figs.R"], "Visualization: Extended Data Figures 1-2 (R)")
    print("\n[Aquifer-EWS] Full polyglot pipeline completed successfully.")


if __name__ == "__main__":
    main()
