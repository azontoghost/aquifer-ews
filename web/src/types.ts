export type WorkspaceTab =
  | 'atlas'
  | 'sandbox'
  | 'econometrics'
  | 'ews'
  | 'story';

export type PaletteMode = 'editorial' | 'okabe-ito';

export interface AquiferRecord {
  aquifer_id: string;
  aquifer_name: string;
  region_iso: string;
  hydro_class: string;
  lat: number;
  lon: number;
  clay_thickness_m: number;
  h_star_m: number;
  sy: number;
  subsidy_start_ym: number;
  mean_islf: number;
  mean_sub_vel: number;
  mean_head_m: number;
  inel_share: number;
  mean_spei: number;
  mean_head_std_m: number;
  islf_q05: number;
  islf_q95: number;
  mean_hazard: number;
  hazard_q05: number;
  hazard_q95: number;
  mean_lead_mo: number;
  mean_ar1_trend: number;
  mean_var_trend: number;
  beta_subsidy: number;
  se_subsidy: number;
  beta_crop: number;
  se_crop: number;
  beta_interact: number;
  se_interact: number;
  n_obs: number;
}

export interface SeriesPoint {
  ym: string;
  t: number;
  pinn_head_m: number;
  coarse_head_m: number;
  subsidence_mm: number;
  islf: number;
  ar1: number | null;
}

export interface StataSummaryRow {
  outcome: string;
  term: string;
  beta: number;
  se_twoway: number;
  se_conley: number;
  t_conley: number;
  n_obs: number;
}

export interface EventStudyRow {
  rel_year: number;
  beta: number;
  se_conley: number;
  ci_low: number;
  ci_high: number;
  pretrend_p: number;
}

export interface CohortAttRow {
  cohort_year: number;
  aquifer_id: string;
  n_treated_cells: number;
  att_inel_flag: number;
  se_inel_flag: number;
  att_sub_vel_mm_yr: number;
}

export interface HonestDidRow {
  mbar: number;
  att_post_avg: number;
  bias_bound: number;
  ci_low: number;
  ci_high: number;
  robust_positive: boolean;
}

export interface BayesianParamRow {
  parameter: string;
  mean: number;
  q05: number;
  q50: number;
  q95: number;
  rhat: number;
}

export interface SpatialCvRow {
  aquifer_id: string;
  n_cells: number;
  n_collapsing: number;
  mean_pred_prob: number;
  observed_rate: number;
  fold_auc: number;
}

export interface PipelineMetrics {
  n_rows: number;
  n_cells: number;
  n_mascons: number;
  max_mascon_mass_error_mm: number;
  piezo_pinn_rmse_m: number;
  piezo_coarse_rmse_m: number;
  piezo_pinn_r2: number;
  piezo_coarse_r2: number;
  clay_rich_mean_islf_2020_2025: number;
  sandstone_mean_islf_2020_2025: number;
  masked_inel_events: number;
  total_inel_events: number;
  masked_share: number;
  ensemble_members: number;
  mean_head_std_m: number;
  n_collapsing_cells: number;
  mean_ews_lead_time_mo: number;
  median_ews_lead_time_mo: number;
  iqr_lead_q25: number;
  iqr_lead_q75: number;
  auc_bayesian_ews: number;
  auc_ar1_trend: number;
  auc_var_trend: number;
  spatial_cv_auc: number;
  weibull_c_index: number;
  max_rhat: number;
  weighted_cohort_att_inel: number;
  weighted_cohort_att_vel_mm_yr: number;
  breakdown_mbar: number;
}

export interface AquiferBundle {
  generated_at: string;
  metrics: PipelineMetrics;
  aquifers: AquiferRecord[];
  series: Record<string, SeriesPoint[]>;
  stata_summary: StataSummaryRow[];
  event_study: EventStudyRow[];
  cohort_att: CohortAttRow[];
  honest_did: HonestDidRow[];
  bayesian_params: BayesianParamRow[];
  spatial_cv: SpatialCvRow[];
}
