"""Charts for the pitch deck from the validation JSON. python -m validation.charts (from backend/)."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "validation"
BG, FG, AMBER, GREY = "#0B0F14", "#E8ECF1", "#FFB020", "#5B6675"


def style(ax):
    ax.set_facecolor(BG)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GREY)
    ax.tick_params(colors=FG, labelsize=13)


def main():
    acc = json.loads((OUT / "accuracy.json").read_text())
    lat = json.loads((OUT / "latency.json").read_text())
    plt.rcParams["font.family"] = "Segoe UI"

    fig, ax = plt.subplots(figsize=(9, 4.6), facecolor=BG)
    style(ax)
    ax.hist(acc["lead_times_s"], bins=40, color=AMBER, edgecolor=BG)
    med = acc["true_conflicts"]["lead_time_s"]["p50"]
    ax.axvline(1.5, color=FG, ls="--", lw=1.5)
    ax.text(1.55, ax.get_ylim()[1] * 0.92, "1.5 s rider reaction", color=FG, fontsize=13)
    ax.axvline(med, color=FG, lw=1.5)
    ax.text(med + 0.05, ax.get_ylim()[1] * 0.8, f"median {med:.1f} s", color=FG, fontsize=13)
    ax.set_xlabel("Warning lead time before the motorcycle reaches the conflict point (s)", color=FG, fontsize=13)
    ax.set_ylabel("Simulated conflicts", color=FG, fontsize=13)
    fig.tight_layout()
    fig.savefig(OUT / "lead_time.png", dpi=200, facecolor=BG)

    hops = lat["helmet_hud_budget_modelled"]["mean_by_hop_ms"]
    names = {"sense": "Camera frame\n+ detection", "decide": "Decision\n+ store", "cellular": "5G to phone", "phone": "Phone relay",
             "ble": "Bluetooth LE", "hud": "Helmet light,\ntone, display"}
    fig, ax = plt.subplots(figsize=(9, 3.2), facecolor=BG)
    style(ax)
    left = 0
    for i, (k, v) in enumerate(hops.items()):
        ax.barh([0], [v], left=left, color=AMBER if i % 2 == 0 else "#C98200", edgecolor=BG, height=0.5)
        ax.text(left + v / 2, 0.42, names[k], ha="center", va="bottom", color=FG, fontsize=11)
        ax.text(left + v / 2, 0, f"{v:.0f}", ha="center", va="center", color=BG, fontsize=13, fontweight="bold")
        left += v
    ax.set_ylim(-0.5, 1.1)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Milliseconds from camera frame to helmet (mean per hop; radio hops are modelled)", color=FG, fontsize=13)
    fig.tight_layout()
    fig.savefig(OUT / "latency_budget.png", dpi=200, facecolor=BG)


if __name__ == "__main__":
    main()
