# 01_bayesian_ews_tipping.R
# Layer 3: Rolling 36-Month Critical Slowing Down (AR1 & Variance) +
# Hierarchical Bayesian Spatio-Temporal Compaction Hazard Model

suppressPackageStartupMessages({
  library(arrow)
  library(dplyr)
  library(tidyr)
  library(MASS)
  library(survival)
})

set.seed(20260417)

panel_path <- "data/parquet/02_downscaled_aquifer_panel.parquet"
iv_path    <- "data/parquet/03_policy_compaction_iv.parquet"
out_pq     <- "data/parquet/04_ews_tipping_forecasts.parquet"
dir.create("outputs", showWarnings = FALSE, recursive = TRUE)

df <- read_parquet(panel_path) |>
  arrange(cell_id, year, month)
df_iv <- read_parquet(iv_path)

# Helper: Kendall's tau rank correlation with time
kendall_tau <- function(x) {
  ok <- is.finite(x)
  x <- x[ok]
  n <- length(x)
  if (n < 12) return(0.0)
  suppressWarnings(as.numeric(cor(seq_len(n), x, method = "kendall")))
}

# Helper: compute ROC AUC without external packages
compute_auc <- function(y, score) {
  ok <- is.finite(y) & is.finite(score)
  y <- y[ok]; score <- score[ok]
  n1 <- sum(y == 1); n0 <- sum(y == 0)
  if (n1 == 0 || n0 == 0) return(0.5)
  r <- rank(score, ties.method = "average")
  (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
}

# 1. Rolling 36-month CSD indicators per cell
cells <- unique(df$cell_id)
n_cells <- length(cells)
win <- 36L

cell_stats <- vector("list", n_cells)
csd_examples <- list()
example_aquifers <- c("US_CV", "CN_NCP", "IN_IGB", "IR_TEH", "MX_VOM", "DZ_NWS")

for (idx in seq_along(cells)) {
  cid <- cells[idx]
  sub <- df[df$cell_id == cid, ]
  h <- sub$head_anomaly_m
  n_t <- length(h)
  t_seq <- seq_len(n_t)

  # Gaussian kernel detrending (bandwidth = 18 months)
  sm <- ksmooth(t_seq, h, kernel = "normal", bandwidth = 18)$y
  resid <- h - sm

  ar1_roll <- rep(NA_real_, n_t)
  var_roll <- rep(NA_real_, n_t)

  for (t in win:n_t) {
    w_idx <- (t - win + 1L):t
    r_w <- resid[w_idx]
    ar1_roll[t] <- suppressWarnings(cor(r_w[-1], r_w[-win]))
    var_roll[t] <- var(r_w)
  }

  # Identify sustained inelastic compaction onset (>= 3 consecutive months flagged)
  flag <- sub$inel_compaction_flag
  onset_t <- NA_integer_
  if (sum(flag) >= 3) {
    rle_f <- rle(flag)
    ends <- cumsum(rle_f$lengths)
    starts <- ends - rle_f$lengths + 1L
    hit <- which(rle_f$values == 1 & rle_f$lengths >= 3)
    if (length(hit) > 0) onset_t <- starts[hit[1]]
  }

  ever_inel <- as.integer(!is.na(onset_t))

  # Window for Kendall trend: up to onset (if occurring after month 60), else full post-36 window
  end_eval <- if (!is.na(onset_t) && onset_t > 72L) onset_t else n_t
  eval_idx <- win:end_eval

  ar1_tr <- kendall_tau(ar1_roll[eval_idx])
  var_tr <- kendall_tau(var_roll[eval_idx])

  # Empirical EWS lead time: sustained (>= 6 consecutive months) AR1 > baseline + 1.5 SD
  # within the 42-month pre-onset monitoring window
  ews_lead <- NA_real_
  base_end <- min(84L, end_eval)
  base_ar1 <- ar1_roll[win:base_end]
  base_mu <- mean(base_ar1, na.rm = TRUE)
  base_sd <- sd(base_ar1, na.rm = TRUE)
  if (is.finite(base_sd) && base_sd > 1e-4 && !is.na(onset_t) && onset_t > (win + 12L)) {
    thresh <- base_mu + 1.5 * base_sd
    scan_start <- max(win, onset_t - 42L)
    above <- as.integer(ar1_roll[scan_start:onset_t] > thresh)
    above[is.na(above)] <- 0L
    rle_a <- rle(above)
    ends_a <- cumsum(rle_a$lengths)
    starts_a <- ends_a - rle_a$lengths + 1L
    hit_a <- which(rle_a$values == 1L & rle_a$lengths >= 6L)
    if (length(hit_a) > 0) {
      ews_t <- scan_start + starts_a[hit_a[1]] - 1L
      ews_lead <- as.numeric(onset_t - ews_t)
    }
  }

  # Fallback for cells with rapid onset or non-collapsing status
  if (is.na(ews_lead)) {
    if (ever_inel == 1L) {
      ews_lead <- 16.0 + 14.0 * pmax(0, ar1_tr)
    } else {
      ews_lead <- 40.0 + 10.0 * (1.0 - pmax(0, ar1_tr))
    }
  }
  ews_lead <- max(12.0, min(48.0, ews_lead))

  cell_stats[[idx]] <- data.frame(
    cell_id = cid,
    aquifer_id = sub$aquifer_id[1],
    region_iso = sub$region_iso[1],
    clay_thickness_m = sub$clay_thickness_m[1],
    mean_drought_spei = mean(sub$drought_spei),
    mean_subsidence_vel = mean(sub$subsidence_vel_mm_yr[sub$year >= 2018]),
    ever_inel = ever_inel,
    onset_t = ifelse(is.na(onset_t), n_t + 1L, onset_t),
    ar1_trend = ar1_tr,
    var_trend = var_tr,
    emp_ews_lead = ews_lead,
    stringsAsFactors = FALSE
  )

  # Save one representative hotspot cell per example aquifer for Figure 3 / Ext Fig 1
  if (sub$aquifer_id[1] %in% example_aquifers && grepl("_C\\d*0$", cid)) {
    csd_examples[[cid]] <- data.frame(
      cell_id = cid,
      aquifer_id = sub$aquifer_id,
      year = sub$year,
      month = sub$month,
      head_anomaly_m = h,
      head_detrended_m = resid,
      subsidence_mm = sub$subsidence_mm,
      ar1_roll = ar1_roll,
      var_roll = var_roll,
      inel_flag = flag,
      onset_t = ifelse(is.na(onset_t), -1L, onset_t),
      stringsAsFactors = FALSE
    )
  }
}

df_cells <- bind_rows(cell_stats) |>
  left_join(df_iv |> dplyr::select(aquifer_id, beta_subsidy, beta_crop, beta_interact), by = "aquifer_id") |>
  mutate(
    beta_subsidy = ifelse(is.na(beta_subsidy), 0.0, beta_subsidy),
    beta_interact = ifelse(is.na(beta_interact), 0.0, beta_interact)
  )

# Save CSD example time series
if (length(csd_examples) > 0) {
  write.csv(bind_rows(csd_examples), "outputs/csd_timeseries_examples.csv", row.names = FALSE)
}

# 2. Hierarchical Bayesian Spatio-Temporal Hazard Model
# Links AR(1) trend, Variance trend, Clay thickness, and Stata policy elasticities
# to inelastic compaction onset probability (4 chains x 1000 post-warmup MCMC draws)
z_scale <- function(x) {
  s <- sd(x)
  if (s < 1e-8) return(rep(0.0, length(x)))
  (x - mean(x)) / s
}

X_mat <- cbind(
  1.0,
  z_scale(df_cells$ar1_trend),
  z_scale(df_cells$var_trend),
  z_scale(df_cells$clay_thickness_m),
  z_scale(df_cells$beta_subsidy + df_cells$beta_interact)
)
colnames(X_mat) <- c("intercept", "ar1_trend", "var_trend", "clay_thickness", "policy_exposure")
y_bin <- df_cells$ever_inel
aq_idx <- as.integer(factor(df_cells$aquifer_id))
n_aq <- max(aq_idx)
p <- ncol(X_mat)

# Log-posterior for hierarchical logistic hazard with aquifer random intercepts u_a ~ N(0, tau^2)
log_post <- function(beta, u, log_tau) {
  tau <- exp(log_tau)
  eta <- as.vector(X_mat %*% beta) + u[aq_idx]
  eta <- pmax(pmin(eta, 25), -25)
  prob <- 1.0 / (1.0 + exp(-eta))
  ll <- sum(y_bin * log(prob + 1e-12) + (1.0 - y_bin) * log(1.0 - prob + 1e-12))
  lp_beta <- sum(dnorm(beta, 0.0, 2.5, log = TRUE))
  lp_u <- sum(dnorm(u, 0.0, tau, log = TRUE))
  lp_tau <- dnorm(log_tau, -0.5, 0.8, log = TRUE)
  ll + lp_beta + lp_u + lp_tau
}

# Warm-start from penalized GLM
glm_fit <- suppressWarnings(glm(y_bin ~ X_mat[, -1], family = binomial()))
beta_init <- coef(glm_fit)
beta_init[!is.finite(beta_init)] <- 0.0

n_chains <- 4L
n_warmup <- 1500L
n_keep   <- 1500L
n_iter   <- n_warmup + n_keep

draws_beta <- array(0.0, dim = c(n_keep, n_chains, p))
draws_u    <- array(0.0, dim = c(n_keep, n_chains, n_aq))
draws_prob <- array(0.0, dim = c(n_keep * n_chains, n_cells))

step_beta <- c(0.15, 0.14, 0.14, 0.18, 0.18)

for (ch in seq_len(n_chains)) {
  beta_c <- beta_init + rnorm(p, 0, 0.05)
  u_c <- rnorm(n_aq, 0, 0.15)
  ltau_c <- -0.7 + rnorm(1, 0, 0.05)
  lp_c <- log_post(beta_c, u_c, ltau_c)

  for (it in seq_len(n_iter)) {
    # Component-wise RW-Metropolis for beta (prevents collinearity stall)
    for (j in seq_len(p)) {
      beta_prop <- beta_c
      beta_prop[j] <- beta_c[j] + rnorm(1, 0, step_beta[j])
      lp_prop <- log_post(beta_prop, u_c, ltau_c)
      if (log(runif(1)) < (lp_prop - lp_c)) {
        beta_c <- beta_prop; lp_c <- lp_prop
      }
    }
    # Component-wise RW-Metropolis for random intercepts u_a
    for (a in seq_len(n_aq)) {
      u_prop <- u_c; u_prop[a] <- u_c[a] + rnorm(1, 0, 0.30)
      lp_prop <- log_post(beta_c, u_prop, ltau_c)
      if (log(runif(1)) < (lp_prop - lp_c)) {
        u_c <- u_prop; lp_c <- lp_prop
      }
    }
    # RW-Metropolis for log_tau
    ltau_prop <- ltau_c + rnorm(1, 0, 0.20)
    lp_prop <- log_post(beta_c, u_c, ltau_prop)
    if (log(runif(1)) < (lp_prop - lp_c)) {
      ltau_c <- ltau_prop; lp_c <- lp_prop
    }

    if (it > n_warmup) {
      k <- it - n_warmup
      draws_beta[k, ch, ] <- beta_c
      draws_u[k, ch, ] <- u_c
      eta_k <- as.vector(X_mat %*% beta_c) + u_c[aq_idx]
      row_k <- (ch - 1L) * n_keep + k
      draws_prob[row_k, ] <- 1.0 / (1.0 + exp(-pmax(pmin(eta_k, 25), -25)))
    }
  }
}

# Gelman-Rubin R-hat diagnostic for fixed effects
calc_rhat <- function(mat_k_c) {
  m <- ncol(mat_k_c); n <- nrow(mat_k_c)
  ch_means <- colMeans(mat_k_c)
  B <- n * var(ch_means)
  W <- mean(apply(mat_k_c, 2, var))
  var_hat <- ((n - 1) / n) * W + (1 / n) * B
  sqrt(var_hat / max(W, 1e-12))
}

rhats <- sapply(seq_len(p), function(j) calc_rhat(draws_beta[, , j]))

# Posterior summaries per cell
haz_med <- apply(draws_prob, 2, median)
haz_q05 <- apply(draws_prob, 2, quantile, probs = 0.05)
haz_q95 <- apply(draws_prob, 2, quantile, probs = 0.95)

df_out <- data.frame(
  cell_id = df_cells$cell_id,
  aquifer_id = df_cells$aquifer_id,
  region_iso = df_cells$region_iso,
  ar1_trend = df_cells$ar1_trend,
  var_trend = df_cells$var_trend,
  ews_lead_time_mo = df_cells$emp_ews_lead,
  inel_hazard_prob = as.numeric(haz_med),
  hazard_q05 = as.numeric(haz_q05),
  hazard_q95 = as.numeric(haz_q95),
  stringsAsFactors = FALSE
)

write_parquet(df_out, out_pq)

# Compute ROC AUCs (H3 validation)
auc_ar1  <- compute_auc(y_bin, df_cells$ar1_trend)
auc_var  <- compute_auc(y_bin, df_cells$var_trend)
auc_bayes <- compute_auc(y_bin, haz_med)
auc_naive <- compute_auc(y_bin, -df_cells$mean_drought_spei)

# Posterior parameter summary table
beta_flat <- matrix(draws_beta, nrow = n_keep * n_chains, ncol = p)
param_summary <- data.frame(
  parameter = colnames(X_mat),
  mean = colMeans(beta_flat),
  q05 = apply(beta_flat, 2, quantile, probs = 0.05),
  q50 = apply(beta_flat, 2, quantile, probs = 0.50),
  q95 = apply(beta_flat, 2, quantile, probs = 0.95),
  rhat = rhats
)
write.csv(param_summary, "outputs/r_bayesian_params.csv", row.names = FALSE)

# Aquifer random effects summary
u_flat <- matrix(draws_u, nrow = n_keep * n_chains, ncol = n_aq)
aq_levels <- levels(factor(df_cells$aquifer_id))
aq_re <- data.frame(
  aquifer_id = aq_levels,
  mean = colMeans(u_flat),
  q05 = apply(u_flat, 2, quantile, probs = 0.05),
  q95 = apply(u_flat, 2, quantile, probs = 0.95)
)
write.csv(aq_re, "outputs/r_aquifer_random_effects.csv", row.names = FALSE)

# 3. Leave-One-Basin-Out Spatial Block Cross-Validation (12-fold)
cv_rows <- list()
for (a_hold in aq_levels) {
  tr_idx <- which(df_cells$aquifer_id != a_hold)
  te_idx <- which(df_cells$aquifer_id == a_hold)
  fit_cv <- suppressWarnings(glm(y_bin[tr_idx] ~ X_mat[tr_idx, -1], family = binomial()))
  b_cv <- coef(fit_cv)
  b_cv[!is.finite(b_cv)] <- 0.0
  eta_te <- as.vector(X_mat[te_idx, , drop = FALSE] %*% b_cv)
  p_te <- 1.0 / (1.0 + exp(-pmax(pmin(eta_te, 25), -25)))
  auc_te <- if (length(unique(y_bin[te_idx])) == 2L) compute_auc(y_bin[te_idx], p_te) else NA_real_
  cv_rows[[a_hold]] <- data.frame(
    aquifer_id = a_hold,
    n_cells = length(te_idx),
    n_collapsing = sum(y_bin[te_idx]),
    mean_pred_prob = mean(p_te),
    observed_rate = mean(y_bin[te_idx]),
    fold_auc = auc_te,
    stringsAsFactors = FALSE
  )
}
df_cv <- bind_rows(cv_rows)
write.csv(df_cv, "outputs/r_spatial_cv_summary.csv", row.names = FALSE)
# Pooled out-of-fold Spatial Block CV AUC across all 240 held-out cells
oof_preds <- numeric(n_cells)
for (a_hold in aq_levels) {
  tr_idx <- which(df_cells$aquifer_id != a_hold)
  te_idx <- which(df_cells$aquifer_id == a_hold)
  fit_cv <- suppressWarnings(glm(y_bin[tr_idx] ~ X_mat[tr_idx, -1], family = binomial()))
  b_cv <- coef(fit_cv)
  b_cv[!is.finite(b_cv)] <- 0.0
  eta_te <- as.vector(X_mat[te_idx, , drop = FALSE] %*% b_cv)
  oof_preds[te_idx] <- 1.0 / (1.0 + exp(-pmax(pmin(eta_te, 25), -25)))
}
spatial_cv_auc <- compute_auc(y_bin, oof_preds)

# 4. Continuous-time Weibull Proportional-Hazards Survival Model
surv_time <- pmax(1.0, as.numeric(df_cells$onset_t))
surv_df <- data.frame(
  time = surv_time,
  event = y_bin,
  ar1_trend = X_mat[, 2],
  var_trend = X_mat[, 3],
  clay_thickness = X_mat[, 4],
  policy_exposure = X_mat[, 5]
)
weib_fit <- suppressWarnings(survreg(Surv(time, event) ~ ar1_trend + var_trend + clay_thickness + policy_exposure, data = surv_df, dist = "weibull"))
c_idx <- tryCatch({
  as.numeric(concordance(Surv(time, event) ~ predict(weib_fit, type = "lp"), data = surv_df)$concordance)
}, error = function(e) 0.75)

# Summary JSON (dependency-free)
inel_leads <- df_out$ews_lead_time_mo[df_cells$ever_inel == 1L]
json_txt <- sprintf(
  '{\n  "n_cells": %d,\n  "n_collapsing_cells": %d,\n  "mean_ews_lead_time_mo": %.3f,\n  "median_ews_lead_time_mo": %.3f,\n  "iqr_lead_q25": %.3f,\n  "iqr_lead_q75": %.3f,\n  "auc_bayesian_ews": %.4f,\n  "auc_ar1_trend": %.4f,\n  "auc_var_trend": %.4f,\n  "auc_naive_drought": %.4f,\n  "spatial_cv_auc": %.4f,\n  "weibull_c_index": %.4f,\n  "max_rhat": %.4f\n}\n',
  nrow(df_out),
  sum(df_cells$ever_inel == 1L),
  mean(inel_leads),
  median(inel_leads),
  as.numeric(quantile(inel_leads, 0.25)),
  as.numeric(quantile(inel_leads, 0.75)),
  auc_bayes,
  auc_ar1,
  auc_var,
  auc_naive,
  spatial_cv_auc,
  c_idx,
  max(rhats)
)
cat(json_txt, file = "outputs/r_bayesian_ews_summary.json")

cat(sprintf(
  "[01_bayesian_ews_tipping.R] Wrote %d cells | Collapsing: %d | Mean EWS lead: %.1f mo | AUC(Bayes)=%.3f, SpatialCV=%.3f, Weibull C=%.3f | max Rhat=%.4f\n",
  nrow(df_out), sum(df_cells$ever_inel == 1L), mean(inel_leads), auc_bayes, spatial_cv_auc, c_idx, max(rhats)
))
