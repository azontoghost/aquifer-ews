# 02_plot_nature_water_ews_figs.R
# Generate Extended Data Figures 1-2 in R (ggplot2) at 300 DPI on pure white (#ffffff) canvases

suppressPackageStartupMessages({
  library(arrow)
  library(dplyr)
  library(ggplot2)
})

dir.create("outputs/figures", showWarnings = FALSE, recursive = TRUE)
dir.create("paper/figures", showWarnings = FALSE, recursive = TRUE)

df_csd <- read.csv("outputs/csd_timeseries_examples.csv") |>
  group_by(aquifer_id) |>
  filter(cell_id == first(cell_id)) |>
  ungroup()
df_re  <- read.csv("outputs/r_aquifer_random_effects.csv")

aq_names <- c(
  "US_CV" = "Central Valley (USA)",
  "CN_NCP" = "North China Plain (CHN)",
  "IN_IGB" = "Indus-Ganges-Brahmaputra (IND)",
  "IR_TEH" = "Tehran Plateau (IRN)",
  "MX_VOM" = "Valley of Mexico (MEX)",
  "DZ_NWS" = "Northwestern Sahara (DZA)"
)

df_csd$aquifer_label <- ifelse(df_csd$aquifer_id %in% names(aq_names), aq_names[df_csd$aquifer_id], df_csd$aquifer_id)
df_csd$t_yr <- df_csd$year + (df_csd$month - 0.5) / 12.0

theme_editorial <- theme_minimal(base_size = 10.5) +
  theme(
    plot.background = element_rect(fill = "#ffffff", color = NA),
    panel.background = element_rect(fill = "#ffffff", color = NA),
    panel.grid.major.y = element_line(color = "#e2e8f0", linewidth = 0.45),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    axis.line = element_line(color = "#94a3b8", linewidth = 0.5),
    axis.text = element_text(color = "#475569"),
    axis.title = element_text(color = "#0f172a", face = "bold"),
    plot.title = element_text(color = "#0f172a", face = "bold", size = 14),
    plot.subtitle = element_text(color = "#475569", size = 9.8),
    plot.caption = element_text(color = "#64748b", size = 8, hjust = 0),
    strip.background = element_rect(fill = "#f9f8f4", color = "#d6d3cb"),
    strip.text = element_text(color = "#0f172a", face = "bold", size = 9.2),
    legend.background = element_rect(fill = "#ffffff", color = "#d6d3cb")
  )

# Extended Data Figure 1: Multi-basin rolling AR(1) CSD trajectories
p1 <- ggplot(df_csd |> filter(!is.na(ar1_roll)), aes(x = t_yr, y = ar1_roll)) +
  geom_line(color = "#1d4e89", linewidth = 0.85) +
  facet_wrap(~ aquifer_label, ncol = 3, scales = "free_y") +
  labs(
    title = "Extended Data Fig. 1 | Multi-Basin Critical Slowing Down Trajectories",
    subtitle = "Rolling 36-month detrended hydraulic head lag-1 autocorrelation AR(1) across clay-rich hotspots vs sandstone control",
    x = "Year",
    y = "Rolling 36-Month AR(1)",
    caption = "Source: Aquifer-EWS Layer 3 (R 4.5.2) | Gaussian-kernel detrended hydraulic head anomalies (2002-2025)"
  ) +
  theme_editorial

ggsave("outputs/figures/ext_fig1_aquifer_csd_trajectories.png", p1, width = 11.5, height = 6.2, dpi = 300, bg = "#ffffff")
ggsave("paper/figures/ext_fig1_aquifer_csd_trajectories.png", p1, width = 11.5, height = 6.2, dpi = 300, bg = "#ffffff")

# Extended Data Figure 2: Hierarchical Bayesian Aquifer Random Effects
df_re <- df_re |> arrange(mean)
df_re$aquifer_id <- factor(df_re$aquifer_id, levels = df_re$aquifer_id)

p2 <- ggplot(df_re, aes(x = mean, y = aquifer_id)) +
  geom_vline(xintercept = 0, linetype = "dashed", color = "#64748b", linewidth = 0.6) +
  geom_errorbar(aes(xmin = q05, xmax = q95), width = 0.25, orientation = "y", color = "#6b3fa0", linewidth = 0.9) +
  geom_point(size = 3.0, shape = 21, fill = "#ffffff", color = "#6b3fa0", stroke = 1.2) +
  labs(
    title = "Extended Data Fig. 2 | Hierarchical Aquifer Random-Intercept Posteriors",
    subtitle = "Basin-level residual log-odds of inelastic compaction (posterior mean and 90% credible intervals)",
    x = "Random Intercept Log-Odds (90% CrI)",
    y = "Aquifer System",
    caption = "Source: Aquifer-EWS Layer 3 (4 chains x 1,500 posterior draws)"
  ) +
  theme_editorial

ggsave("outputs/figures/ext_fig2_bayesian_posterior_diagnostics.png", p2, width = 8.5, height = 5.5, dpi = 300, bg = "#ffffff")
ggsave("paper/figures/ext_fig2_bayesian_posterior_diagnostics.png", p2, width = 8.5, height = 5.5, dpi = 300, bg = "#ffffff")

cat("[02_plot_nature_water_ews_figs.R] Generated Extended Data Figures 1-2 (300 DPI).\n")

