"""Chart style and the seven charts. One question per chart; the answer is written on it."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

NAVY = "#1F3864"
LIGHT = "#B4C6E7"
MID = "#5B7DB8"
ACCENT = "#C55A11"
BLACK = "#000000"


def set_style():
    names = {f.name for f in font_manager.fontManager.ttflist}
    family = "Poppins" if "Poppins" in names else "DejaVu Sans"
    plt.rcParams.update({
        "font.family": family, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlecolor": BLACK, "axes.labelcolor": BLACK, "xtick.color": BLACK, "ytick.color": BLACK,
        "text.color": BLACK, "axes.edgecolor": BLACK, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": "#E6E6E6", "grid.linewidth": 0.6, "figure.dpi": 110,
        "savefig.dpi": 160, "savefig.bbox": "tight", "figure.facecolor": "white", "axes.axisbelow": True,
    })


def _save(fig, path: Path):
    fig.savefig(path)
    plt.close(fig)


def accretion_histogram(acc: np.ndarray, path: Path, year: str = "FY28"):
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    ax.hist(acc * 100, bins=70, color=NAVY, alpha=0.9, edgecolor="white", linewidth=0.3)
    p5, p50, p95 = np.percentile(acc * 100, [5, 50, 95])
    ax.axvline(0, color=ACCENT, lw=2)
    top = ax.get_ylim()[1] * 1.22
    ax.set_ylim(0, top)
    for v, lab in [(p5, "P5"), (p50, "median"), (p95, "P95")]:
        ax.axvline(v, color=BLACK, lw=1, ls="--")
        ax.text(v, top * 0.985, f"{lab}\n{v:.0f}%", fontsize=9, va="top", ha="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none"))
    ax.text(0, top * 0.985, "  breakeven (0%)", color=ACCENT, va="top", fontsize=9)
    n_dil = int((acc < 0).sum())
    tail = "dilutive in none" if n_dil == 0 else f"dilutive in {n_dil:,}"
    ax.set_title(f"{year} EPS accretion across {len(acc):,} scenarios — {tail}")
    ax.set_xlabel(f"{year} reported EPS accretion (%)")
    ax.set_ylabel("Number of scenarios")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.0f}%"))
    _save(fig, path)


def fan(values: np.ndarray, labels: list[str], path: Path, title: str, ylabel: str, refs=(), pct=False):
    q = np.percentile(values, [5, 25, 50, 75, 95], axis=0)
    x = np.arange(values.shape[1])
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    scale = 100 if pct else 1
    ax.fill_between(x, q[0] * scale, q[4] * scale, color=LIGHT, label="P5–P95")
    ax.fill_between(x, q[1] * scale, q[3] * scale, color=MID, label="P25–P75")
    ax.plot(x, q[2] * scale, color=NAVY, lw=2.4, marker="o", label="Median")
    for i in x:
        ax.annotate(f"{q[2][i] * scale:.{0 if pct else 2}f}{'%' if pct else 'x'}", (i, q[2][i] * scale),
                    textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9, color=NAVY,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
    for val, lab in refs:
        ax.axhline(val, color=ACCENT, lw=1.4, ls="--")
        ax.text(x[-1], val, f" {lab}", color=ACCENT, va="bottom", ha="right", fontsize=9)
    ax.set_xticks(x, labels)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    if pct:
        ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.legend(frameon=False, loc="lower left" if not pct else "upper left", ncol=3, fontsize=9)
    _save(fig, path)


def tornado(df, path: Path, title: str, xlabel: str, base: float, fmt="{:.1%}"):
    """Bars run from the base case to the result with the input at its P10 (light) and P90 (dark)."""
    df = df.sort_values("range")
    fig, ax = plt.subplots(figsize=(8.6, 0.42 * len(df) + 1.6))
    y = np.arange(len(df))
    ax.barh(y, df["at_p10"] - base, left=base, color=MID, height=0.6, label="Input at its P10")
    ax.barh(y, df["at_p90"] - base, left=base, color=NAVY, height=0.6, label="Input at its P90")
    ax.axvline(base, color=BLACK, lw=1)
    for i, (a, b) in enumerate(zip(df["at_p10"], df["at_p90"])):
        for v in (a, b):
            right = v >= base
            ax.text(v, i, (" " if right else "") + fmt.format(v) + ("" if right else " "),
                    va="center", ha="left" if right else "right", fontsize=8.5)
    ax.set_yticks(y, df["label"])
    ax.set_title(title)
    ax.set_xlabel(xlabel + f"   (base case {fmt.format(base)})")
    ax.grid(axis="y", visible=False)
    lo = min(df["at_p10"].min(), df["at_p90"].min(), base)
    hi = max(df["at_p10"].max(), df["at_p90"].max(), base)
    span = hi - lo
    ax.set_xlim(lo - 0.2 * span, hi + 0.2 * span)
    if "%" in fmt:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}"))
    elif "$" in fmt:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:.0f}"))
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    _save(fig, path)


def value_histogram(v: np.ndarray, offer: float, ms_lo: float, ms_hi: float, path: Path):
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    ax.axvspan(ms_lo, ms_hi, color=LIGHT, alpha=0.6, label="Morgan Stanley DCF range")
    ax.hist(v, bins=70, color=NAVY, alpha=0.9, edgecolor="white", linewidth=0.3, label="Our simulated value")
    ax.axvline(offer, color=ACCENT, lw=2.2)
    ax.text(offer, ax.get_ylim()[1] * 0.97, f"  Sun's offer ${offer:.2f}", color=ACCENT, va="top", fontsize=9)
    share = (v >= offer).mean()
    ax.set_title(f"Organon standalone value per share — worth $14 or more in {share:.1%} of scenarios")
    ax.set_xlabel("DCF value per Organon share ($)")
    ax.set_ylabel("Number of scenarios")
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    _save(fig, path)


def delivery_scatter(delivery, acc, syn, breakeven, path: Path):
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("navy", [LIGHT, NAVY])
    sc = ax.scatter(delivery, acc * 100, c=syn, cmap=cmap, s=6, alpha=0.75, vmin=0, vmax=300)
    ax.axhline(0, color=ACCENT, lw=1.6)
    ax.axvline(breakeven, color=ACCENT, lw=1.2, ls="--")
    ax.text(breakeven, ax.get_ylim()[1] * 0.95, f" EPS-neutral at {breakeven:.0%} of plan\n (all else at base)",
            color=ACCENT, va="top", fontsize=9)
    k = int(np.argmin(acc))
    ax.annotate(f"Worst of {len(acc):,} runs: {acc[k]:.0%}\n(Organon at {delivery[k]:.0%} of plan)",
                (delivery[k], acc[k] * 100), xytext=(-150, -8), textcoords="offset points", fontsize=9,
                arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.8), va="center")
    cb = fig.colorbar(sc, ax=ax, pad=0.01)
    cb.set_label("Run-rate synergies ($ mn)")
    ax.set_title("What has to go wrong? FY28 accretion vs Organon EBITDA delivered")
    ax.set_xlabel("Organon adjusted EBITDA as a share of management plan")
    ax.set_ylabel("FY28 reported EPS accretion (%)")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.0f}%"))
    _save(fig, path)


def convergence(acc: np.ndarray, path: Path):
    checkpoints = np.unique(np.geomspace(100, len(acc), 60).astype(int))
    med = [np.median(acc[:k]) for k in checkpoints]
    p5 = [np.percentile(acc[:k], 5) for k in checkpoints]
    fig, ax = plt.subplots(figsize=(8.2, 3.8))
    ax.plot(checkpoints, np.array(med) * 100, color=NAVY, lw=2, label="Median")
    ax.plot(checkpoints, np.array(p5) * 100, color=MID, lw=2, label="5th percentile")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    fm, f5 = med[-1], p5[-1]
    stable = next(k for j, k in enumerate(checkpoints)
                  if all(abs(a - fm) < 0.005 and abs(b - f5) < 0.005 for a, b in zip(med[j:], p5[j:])))
    ax.set_title(f"Are {len(acc):,} runs enough? Median and P5 stay within 0.5pp after {stable:,} runs")
    ax.set_xlabel("Number of scenarios run (log scale)")
    ax.set_ylabel("FY28 accretion (%)")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.0f}%"))
    ax.legend(frameon=False, fontsize=9)
    _save(fig, path)
    return stable
