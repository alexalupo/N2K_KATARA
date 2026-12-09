"""Draw results/stress_attack.png from results/stress_attack.csv (so the figure can be redrawn without rerunning)."""
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SETUPS = {"A": "last column sensitive", "B": "column 1 sensitive", "C": "last two columns sensitive"}
KS = (1, 5, 20)
COLLUSION_SHOWN = ["plain KATARA", "mask + skip pattern", "mask + skip both", "minimal + skip both"]


def make_figure(csv_path="results/stress_attack.csv", out_path="results/stress_attack.png"):
    rows = list(csv.DictReader(open(csv_path)))
    labels = list(dict.fromkeys(r["config"] for r in rows))
    get = lambda setup, label: next(r for r in rows if r["setup"] == setup and r["config"] == label)
    fig, axes = plt.subplots(2, 3, figsize=(17, 9))
    for j, (setup, desc) in enumerate(SETUPS.items()):
        ax = axes[0][j]
        w, xs = 0.38, range(len(labels))
        for off, (key, color, lab) in zip((-w / 2, w / 2), (
                ("over_blind_L0", "tab:orange", "weak adversary (what earlier results used)"),
                ("over_blind_K1priv", "tab:red", "inference-aware adversary (private KB)"))):
            ax.bar([x + off for x in xs], [float(get(setup, l)[key + "_mean"]) for l in labels], w,
                   yerr=[float(get(setup, l)[key + "_ci"]) for l in labels], color=color, label=lab, capsize=2)
        ax.set_xticks(list(xs)); ax.set_xticklabels([str(i + 1) for i in xs]); ax.set_ylim(0, 0.75)
        ax.set_title(f"Setup {setup}: {desc}", fontsize=11); ax.grid(alpha=0.25, axis="y")
        if j == 0:
            ax.set_ylabel("platform leakage over blind guess"); ax.legend(fontsize=8, loc="upper right")
        ax = axes[1][j]
        for label in COLLUSION_SHOWN:
            r = get(setup, label)
            ax.errorbar(KS, [float(r[f"gain_priv_k{k}_mean"]) for k in KS], yerr=[float(r[f"gain_priv_k{k}_ci"]) for k in KS],
                        marker="o", capsize=2, label=label)
        ax.set_xscale("log"); ax.set_xticks(KS); ax.set_xticklabels([str(k) for k in KS]); ax.set_ylim(-0.02, 0.68)
        ax.set_xlabel("colluding workers"); ax.grid(alpha=0.25)
        if j == 0:
            ax.set_ylabel("inference-aware leakage (private KB)"); ax.legend(fontsize=8, loc="upper left")
    fig.suptitle("Top: weak vs inference-aware adversary at platform level. Bottom: effect of collusion. Whiskers = 95% CI over 20 seeds", fontsize=12, x=0.01, ha="left")
    key = "\n".join("  ".join(f"{i}: {labels[i - 1]}" for i in range(a, min(a + 4, len(labels) + 1))) for a in (1, 5, 9))
    fig.text(0.5, -0.01, key, ha="center", va="top", fontsize=8, family="monospace")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    make_figure()
