"""
03b_generate_graphical_abstract.py
Generate a clean 300 DPI pure-white Graphical Abstract (fig0_graphical_abstract.png)
illustrating the 4-stage Aquifer-EWS physical-econometric-Bayesian mechanism.
"""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

from plotting_style import (
    BG_WHITE, CARD_IVORY, INK_PRIMARY, INK_SECONDARY, INK_MUTED,
    GOLD_ACCENT, GOLD_RIM, BORDER_LIGHT, SERIF_FONTS, SANS_FONTS, SERIES_COLORS,
    apply_editorial_rcparams, add_editorial_header, add_editorial_footer,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_FIG = ROOT / "outputs" / "figures"
PAP_FIG = ROOT / "paper" / "figures"


def main() -> None:
    apply_editorial_rcparams()
    with open(ROOT / "outputs" / "pinn_metrics.json", encoding="utf-8") as f:
        pm = json.load(f)
    with open(ROOT / "outputs" / "r_bayesian_ews_summary.json", encoding="utf-8") as f:
        rm = json.load(f)

    fig = plt.figure(figsize=(14.5, 5.2), facecolor=BG_WHITE)
    add_editorial_header(
        fig,
        kicker="AQUIFER-EWS  |  CONCEPTUAL & MATHEMATICAL ARCHITECTURE",
        title="From Coarse Gravimetry to Early Warning of Irreversible Aquifer Collapse",
        subtitle="Fusing mass-conserving PINN downscaling, causal policy econometrics, and Bayesian critical slowing down.",
        top=0.935,
    )

    ax = fig.add_axes([0.03, 0.12, 0.94, 0.66])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    cards = [
        {
            "x": 0.02, "color": SERIES_COLORS["Coarse GRACE"],
            "step": "STAGE 1  |  OBSERVATION GAP",
            "title": "300 km GRACE Mascon\nMasking",
            "metric": f"{100*pm['masked_share']:.1f}% Masked",
            "body": "Coarse gravimetry averages\npumping hotspots with recharge\nmargins, hiding head drops\nbelow preconsolidation h*.",
        },
        {
            "x": 0.27, "color": SERIES_COLORS["PINN Downscaled"],
            "step": "STAGE 2  |  PYTHON PINN + INSAR",
            "title": "5 km Mass-Conserving\nPoroelastic Downscaling",
            "metric": f"{100*pm['clay_rich_mean_islf_2020_2025']:.1f}% Clay ISLF",
            "body": f"Exact mascon closure\n({pm['max_mascon_mass_error_mm']:.1e} mm residual) +\nTerzaghi compaction law\ncuts piezo RMSE to {pm['piezo_pinn_rmse_m']:.2f} m.",
        },
        {
            "x": 0.52, "color": SERIES_COLORS["Inelastic / Shock"],
            "step": "STAGE 3  |  STATA 17 MP",
            "title": "Causal Policy & Drought\nAmplification",
            "metric": "+278.6 mm/yr",
            "body": "Flat-rate electricity subsidies\nand Bartik crop shocks double\npumping drawdown and accelerate\nsubsidence during droughts.",
        },
        {
            "x": 0.77, "color": SERIES_COLORS["Bayesian EWS"],
            "step": "STAGE 4  |  R BAYESIAN MCMC",
            "title": "Critical Slowing Down\nEarly Warning",
            "metric": f"{rm['mean_ews_lead_time_mo']:.1f} mo Lead",
            "body": f"Rolling 36-mo AR(1) & variance\nwith basin random effects yield\nAUC = {rm['auc_bayesian_ews']:.3f} ahead of\nirreversible pore collapse.",
        },
    ]

    w_box = 0.21
    for i, c in enumerate(cards):
        box = FancyBboxPatch(
            (c["x"], 0.08), w_box, 0.84,
            boxstyle="round,pad=0.015,rounding_size=0.025",
            facecolor=CARD_IVORY, edgecolor=BORDER_LIGHT, linewidth=1.1,
        )
        ax.add_patch(box)
        # Top accent bar
        bar = FancyBboxPatch(
            (c["x"] + 0.01, 0.87), w_box - 0.02, 0.035,
            boxstyle="round,pad=0.002,rounding_size=0.01",
            facecolor=c["color"], edgecolor="none",
        )
        ax.add_patch(bar)
        cx = c["x"] + w_box / 2.0
        ax.text(cx, 0.79, c["step"], ha="center", va="center", fontsize=7.6, fontweight="bold", color=c["color"])
        ax.text(cx, 0.65, c["title"], ha="center", va="center", fontsize=10.8, fontweight="bold", fontfamily=SERIF_FONTS, color=INK_PRIMARY)
        ax.text(cx, 0.44, c["metric"], ha="center", va="center", fontsize=14.5, fontweight="bold", fontfamily=SERIF_FONTS, color=c["color"])
        ax.text(cx, 0.23, c["body"], ha="center", va="center", fontsize=8.3, color=INK_SECONDARY, linespacing=1.35)

        if i < len(cards) - 1:
            arr = FancyArrowPatch(
                (c["x"] + w_box + 0.012, 0.50),
                (cards[i + 1]["x"] - 0.012, 0.50),
                arrowstyle="-|>,head_length=6,head_width=4",
                color=GOLD_ACCENT, linewidth=1.6,
            )
            ax.add_patch(arr)

    add_editorial_footer(
        fig,
        source_left="Aquifer-EWS Polyglot Pipeline | 12 Global Aquifers, 240 Cells (5 km EPSG:6933), 2002â€“2025",
        note_right=f"5-Member Ensemble | Conley 250 km HAC | Spatial Block CV AUC = {rm['spatial_cv_auc']:.3f}",
    )
    for d in (OUT_FIG, PAP_FIG):
        fig.savefig(d / "fig0_graphical_abstract.png", dpi=300, facecolor=BG_WHITE, edgecolor="none")
    plt.close(fig)
    print("[03b_generate_graphical_abstract] Saved fig0_graphical_abstract.png")


if __name__ == "__main__":
    main()

