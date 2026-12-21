# Aquifer-EWS

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25467410.svg)](https://doi.org/10.5281/zenodo.25467410)

**Physics-Informed Downscaling, Causal Policy Attribution, and Bayesian Early Warning of Irreversible Global Aquifer Compaction**

* **Live Interactive Observatory:** https://azontoghost.github.io/aquifer-ews/
* **Archived Software Release (`v1.0.0`):** https://doi.org/10.5281/zenodo.25467410 (Concept DOI: `10.5281/zenodo.25467409`)

## Overview
`Aquifer-EWS` is a reproducible polyglot research pipeline and interactive web observatory integrating:
1. **Layer 1 (Python):** 5-member mass-conserving physics-informed neural network (PINN) ensemble downscaling coarse GRACE mascons and Sentinel-1 InSAR displacement to $5\,\mathrm{km}$ (`EPSG:6933`) hydraulic head and Terzaghi 1D elastic–inelastic poroelastic compaction, anchored to Open-Meteo ERA5 reanalysis climate anomalies.
2. **Layer 2 (Stata 17 MP & Python):** Quasi-experimental causal attribution (`aquifer_policy_did.ado`) using high-dimensional fixed effects, staggered difference-in-differences event studies, two-way clustered standard errors, Conley $250\,\mathrm{km}$ spatial–temporal HAC inference, cohort-specific ATTs, and Rambachan–Roth Honest DiD sensitivity bounds.
3. **Layer 3 (R 4.5.2):** Rolling 36-month critical-slowing-down ($\mathrm{AR}(1)$ and variance) early-warning indicators, hierarchical Bayesian spatio-temporal compaction hazard modeling, 12-fold leave-one-basin-out Spatial Block Cross-Validation, and continuous-time Weibull proportional-hazards survival analysis.
4. **Interactive Web Observatory (`web/`):** React 19 + TypeScript + Vite + Tailwind CSS observatory featuring an Equal Earth (`EPSG:8857`) atlas, `?basin=` shareable scorecards, `Cmd+K` basin search, Okabe-Ito colorblind-safe toggle, and a real-time Policy Counterfactual Sandbox.

## Repository Structure
- `python/`: Open-Meteo ERA5 climate anchor fetcher (`00_fetch_open_empirical_anchors.py`), grid builder (`01_build_aquifer_grid.py`), 5-member mass-conserving PINN ensemble (`02_pinn_downscale_compaction.py`), Honest DiD robustness (`02b_robustness_did_honest.py`), verification tests (`test_aquifer_conservation.py`), and figure generators (`03_generate_figures.py`, `03b_generate_graphical_abstract.py`).
- `stata/`: Custom HDFE + Conley HAC estimation program (`aquifer_policy_did.ado`) and driver script (`01_estimate_compaction_drivers.do`).
- `R/`: Bayesian CSD tipping-hazard, Spatial Block CV, and Weibull survival model (`01_bayesian_ews_tipping.R`) and diagnostic plot script (`02_plot_ews_figs.R`).
- `web/`: Interactive `Aquifer-EWS` web observatory (`npm install && npm run dev`).

## Reproducing the Pipeline
```bash
python reproduce_all.py
```
Run verification tests directly:
```bash
python -m pytest -v python/test_aquifer_conservation.py
```

## Citation
```bibtex
@software{sarkodie2026aquiferews,
  author = {Sarkodie, Samuel Asumadu},
  title = {Aquifer-EWS: Physics-Informed Downscaling, Causal Policy Attribution, and Bayesian Early Warning of Irreversible Aquifer Compaction},
  year = {2026},
  version = {v1.0.0},
  doi = {10.5281/zenodo.25467410},
  url = {https://doi.org/10.5281/zenodo.25467410}
}
```
