PYTHON := python
STATA := "C:/Program Files/Stata17/StataMP-64.exe"
RSCRIPT := "C:/Program Files/R/R-4.5.2/bin/Rscript.exe"

.PHONY: all empirical grid pinn stata honest_did r_ews test figures clean

all: empirical grid pinn stata honest_did r_ews test figures

empirical:
	$(PYTHON) python/00_fetch_open_empirical_anchors.py --mode empirical

grid:
	$(PYTHON) python/01_build_aquifer_grid.py

pinn: grid
	$(PYTHON) python/02_pinn_downscale_compaction.py

stata: pinn
	$(STATA) /e do stata/01_estimate_compaction_drivers.do

honest_did: stata
	$(PYTHON) python/02b_robustness_did_honest.py

r_ews: honest_did
	$(RSCRIPT) R/01_bayesian_ews_tipping.R

test: r_ews
	$(PYTHON) -m pytest -v python/test_aquifer_conservation.py

figures: r_ews
	$(PYTHON) python/03_generate_figures.py
	$(RSCRIPT) R/02_plot_ews_figs.R

clean:
	rm -f data/parquet/*.parquet data/parquet/*.csv outputs/*.json outputs/*.csv
