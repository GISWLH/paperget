"""Generate clean publication-style funnel yield chart for paperget README."""
from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    plt.rcParams.update({
        "figure.facecolor": "#ffffff",
        "axes.facecolor": "#ffffff",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "axes.edgecolor": "#cbd5e1",
        "axes.linewidth": 0.9,
    })

    fig, ax = plt.subplots(figsize=(9.5, 4.4), dpi=220)

    stages = [
        ("Stage 0 · Local & Sibling Reuse\n(0 network cost, sha256[:20] slot)", 1400, "#84cc16"),
        ("Stage 1A/1B · OpenAlex + Unpaywall + OA/Mirrors\n(PMC, EuropePMC, Copernicus, Frontiers, Mirrors)", 5800, "#0284c7"),
        ("Stage 2A · Springer IP Direct (NIC Bypass)\n(IP_BOUND_IF en0 + campus DNS)", 650, "#f97316"),
        ("Stage 2B · Wiley TDM Serial + Scan Fallback\n(>= 10.2s pacing, no 403 breaker, 1963-2001 meta)", 720, "#f59e0b"),
        ("Stage 2C · Elsevier & T&F CDP Hidden Tab\n(127.0.0.1 forwarder, >= 240s body, /pii/ filter)", 980, "#ec4899"),
        ("Remaining Audit Queue (funnel_audit.csv)\n(No subscription / unarchived / manual)", 450, "#94a3b8"),
    ]

    labels = [s[0] for s in stages][::-1]
    counts = [s[1] for s in stages][::-1]
    colors = [s[2] for s in stages][::-1]
    total = sum(counts)

    y_pos = list(range(len(stages)))
    bars = ax.barh(y_pos, counts, height=0.62, color=colors, edgecolor="#142723", linewidth=0.6, alpha=0.92)

    for bar, count in zip(bars, counts):
        pct = 100.0 * count / total
        ax.text(
            bar.get_width() + 110,
            bar.get_y() + bar.get_height() / 2,
            f"{count:,} DOIs  ({pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=9.5,
            fontweight="bold",
            color="#142723",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9, color="#1e293b")
    ax.set_xlim(0, 7900)
    ax.set_xlabel("Representative Share of a 10,000-DOI Corpus (Illustrative Funnel Yield)", fontsize=9.5, color="#334155", labelpad=8)
    ax.set_title("paperget 3-Stage Acquisition Funnel · Zero-Trust Yield", fontsize=11.5, fontweight="bold", color="#0f172a", loc="left", pad=12)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94a3b8")
    ax.set_axisbelow(True)

    # Summary pill
    ax.text(
        7650, 0.15,
        "95.5% Verified PDF Yield\n5-Layer Gate + FileLock Atomic Sync",
        ha="right", va="bottom",
        fontsize=8.5, color="#065f46", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#ecfdf5", edgecolor="#10b981", linewidth=1.0),
    )

    plt.tight_layout()
    out = ROOT / "assets" / "readme" / "funnel_yield.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=220, facecolor="#ffffff", bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
