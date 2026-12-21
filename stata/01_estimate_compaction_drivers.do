* 01_estimate_compaction_drivers.do
* Layer 2: Causal Policy & Market Drivers of Inelastic Aquifer Compaction
* Runs HDFE (cell + region x month), Two-Way Clustered SEs, Conley 250km HAC,
* Staggered DiD Event Study, and exports 03_policy_compaction_iv.parquet.

clear all
set more off
set matsize 4000

adopath + "stata"

import delimited "data/parquet/02_downscaled_aquifer_panel_stata.csv", clear

* Create interaction & numeric IDs
gen double sub_x_drought = elec_subsidy_dummy * drought_severe
encode cell_id, gen(cell_num)
encode aquifer_id, gen(aq_num)
encode region_iso, gen(reg_num)
gen byte global_fe = 1

sort cell_num time_id

* -------------------------------------------------------------------------
* 1. Pooled Global Specification: Inelastic Compaction Threshold I(h < h*)
* -------------------------------------------------------------------------
aquifer_policy_did inel_compaction_flag elec_subsidy_dummy crop_price_shock drought_severe sub_x_drought, ///
    unit(cell_num) time(time_id) region(global_fe) aquifer(aq_num) year(year) ///
    lat(lat) lon(lon) distcutoff(250) lagcutoff(6)

matrix b_inel = e(b)
matrix V_tw_inel = e(V_twoway)
matrix V_con_inel = e(V_conley)
local N_inel = e(N)

* -------------------------------------------------------------------------
* 2. Pooled Global Specification: Subsidence Velocity (mm/yr)
* -------------------------------------------------------------------------
aquifer_policy_did subsidence_vel_mm_yr elec_subsidy_dummy crop_price_shock drought_severe sub_x_drought, ///
    unit(cell_num) time(time_id) region(global_fe) aquifer(aq_num) year(year) ///
    lat(lat) lon(lon) distcutoff(250) lagcutoff(6)

matrix b_vel = e(b)
matrix V_tw_vel = e(V_twoway)
matrix V_con_vel = e(V_conley)
local N_vel = e(N)

* Write pooled summary CSV
tempname fh
file open `fh' using "outputs/stata_causal_summary.csv", write replace
file write `fh' "outcome,term,beta,se_twoway,se_conley,t_conley,n_obs" _n

local terms "elec_subsidy_dummy crop_price_shock drought_severe sub_x_drought"
local idx = 1
foreach t of local terms {
    local b1 = b_inel[1, `idx']
    local se_tw1 = sqrt(V_tw_inel[`idx', `idx'])
    local se_c1 = sqrt(V_con_inel[`idx', `idx'])
    local t1 = `b1' / `se_c1'
    file write `fh' "inel_compaction_flag,`t'," %12.6f (`b1') "," %12.6f (`se_tw1') "," %12.6f (`se_c1') "," %10.4f (`t1') ",`N_inel'" _n

    local b2 = b_vel[1, `idx']
    local se_tw2 = sqrt(V_tw_vel[`idx', `idx'])
    local se_c2 = sqrt(V_con_vel[`idx', `idx'])
    local t2 = `b2' / `se_c2'
    file write `fh' "subsidence_vel_mm_yr,`t'," %12.6f (`b2') "," %12.6f (`se_tw2') "," %12.6f (`se_c2') "," %10.4f (`t2') ",`N_vel'" _n
    local ++idx
}
file close `fh'

* -------------------------------------------------------------------------
* 3. Staggered DiD Event Study (Relative Year -4 to +5 around Subsidy)
* -------------------------------------------------------------------------
preserve
gen int sub_start_yr = floor(subsidy_start_ym / 100) if subsidy_start_ym > 0
gen int rel_yr = year - sub_start_yr if subsidy_start_ym > 0
replace rel_yr = -1 if subsidy_start_ym <= 0
replace rel_yr = -4 if rel_yr < -4 & subsidy_start_ym > 0
replace rel_yr = 5 if rel_yr > 5 & subsidy_start_ym > 0

* Create event-time dummies (omit -1) and basin-specific linear pre-trend controls
local ev_vars
forvalues k = -4/5 {
    if `k' != -1 {
        local kname = cond(`k' < 0, "m" + string(abs(`k')), "p" + string(`k'))
        gen byte ev_`kname' = (rel_yr == `k' & subsidy_start_ym > 0)
        local ev_vars `ev_vars' ev_`kname'
    }
}

local aq_trends
forvalues a = 1/12 {
    gen double aq_tr_`a' = (aq_num == `a') * (time_id / 120.0)
    local aq_trends `aq_trends' aq_tr_`a'
}

aquifer_policy_did inel_compaction_flag `ev_vars' crop_price_shock drought_severe `aq_trends', ///
    unit(cell_num) time(time_id) region(global_fe) aquifer(aq_num) year(year) ///
    lat(lat) lon(lon) distcutoff(250) lagcutoff(6)

matrix b_ev = e(b)
matrix V_ev = e(V_conley)

* Joint pre-trends test (ev_m4 = ev_m3 = ev_m2 = 0)
test ev_m4 ev_m3 ev_m2
local pre_p = r(p)

tempname fev
file open `fev' using "outputs/stata_event_study.csv", write replace
file write `fev' "rel_year,beta,se_conley,ci_low,ci_high,pretrend_p" _n
local j = 1
forvalues k = -4/5 {
    if `k' == -1 {
        file write `fev' "-1,0.000000,0.000000,0.000000,0.000000," %8.5f (`pre_p') _n
    }
    else {
        local bk = b_ev[1, `j']
        local sek = sqrt(V_ev[`j', `j'])
        local cil = `bk' - 1.96 * `sek'
        local cih = `bk' + 1.96 * `sek'
        file write `fev' "`k'," %12.6f (`bk') "," %12.6f (`sek') "," %12.6f (`cil') "," %12.6f (`cih') "," %8.5f (`pre_p') _n
        local ++j
    }
}
file close `fev'
restore

* -------------------------------------------------------------------------
* 4. Aquifer-Level Heterogeneous Policy Elasticities -> 03_policy_compaction_iv
* -------------------------------------------------------------------------
tempname fiv
file open `fiv' using "data/parquet/03_policy_compaction_iv.csv", write replace
file write `fiv' "aquifer_id,region_iso,beta_subsidy,se_subsidy,beta_crop,se_crop,beta_interact,se_interact,n_obs" _n

levelsof aquifer_id, local(aq_list)
foreach aq of local aq_list {
    preserve
    keep if aquifer_id == "`aq'"
    local reg = region_iso[1]
    local n_aq = _N
    quietly summarize elec_subsidy_dummy
    local sub_sd = r(sd)

    if `sub_sd' > 0.01 {
        * Treated aquifer: estimate subsidy, crop, drought, interaction with cell + seasonal month FE
        quietly areg inel_compaction_flag elec_subsidy_dummy crop_price_shock drought_severe sub_x_drought i.month, absorb(cell_num) vce(cluster cell_num)
        local bs = _b[elec_subsidy_dummy]
        local ses = _se[elec_subsidy_dummy]
        local bc = _b[crop_price_shock]
        local sec = _se[crop_price_shock]
        local bi = _b[sub_x_drought]
        local sei = _se[sub_x_drought]
    }
    else {
        * Control aquifer without subsidy variation: estimate crop shock elasticity
        quietly areg inel_compaction_flag crop_price_shock drought_severe i.month, absorb(cell_num) vce(cluster cell_num)
        local bs = 0.0
        local ses = 0.0
        local bc = _b[crop_price_shock]
        local sec = _se[crop_price_shock]
        local bi = 0.0
        local sei = 0.0
    }
    file write `fiv' "`aq',`reg'," %12.6f (`bs') "," %12.6f (`ses') "," %12.6f (`bc') "," %12.6f (`sec') "," %12.6f (`bi') "," %12.6f (`sei') ",`n_aq'" _n
    restore
}
file close `fiv'

* Convert CSV to strict Parquet contract via Python
shell python -c "import pandas as pd; df=pd.read_csv('data/parquet/03_policy_compaction_iv.csv'); df.to_parquet('data/parquet/03_policy_compaction_iv.parquet', index=False)"

display "=== [Stata] 01_estimate_compaction_drivers.do completed successfully ==="
