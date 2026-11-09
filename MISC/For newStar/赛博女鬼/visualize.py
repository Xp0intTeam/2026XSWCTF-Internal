#!/usr/bin/env python3
"""
Silent Bus - organizer visualization for the two arrays inside trace.npz.

Generates three PNGs under viz/:

  viz_01_overview.png        `voltage` full-capture envelope + `trigger`
                             frame-cadence panel
  viz_02_frame_anatomy.png   `voltage` at three zoom levels (5 frames / 1
                             frame / bit level) with `trigger` starts marked
  viz_03_pulse_widths.png    low-pulse width histogram (the pulse-width
                             encoding) + a 1-vs-0 pulse close-up

ORGANIZER ONLY - do not ship to players: these figures reveal the frame
structure and the pulse-width encoding (i.e. they shortcut Hint 1-2).

Usage:  python visualize.py        (needs matplotlib)
"""

import os
import sys
import time
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import solve as sol  # reuse the player-side raw analysis (low-run extraction)

ATT = BASE / "attachments"
OUT = BASE / "viz"

# ---- design tokens (light mode, validated reference palette) ----
SURFACE = "#fcfcfb"
PRIMARY = "#0b0b0b"     # titles
SECONDARY = "#52514e"   # labels / annotations
MUTED = "#898781"       # axis text, reference lines
GRID = "#e1e0d9"        # hairline grid
AXIS = "#c3c2b7"        # axis rules
BLUE = "#2a78d6"        # series 1 - everything derived from `voltage`
ORANGE = "#eb6834"      # series 2 - everything derived from `trigger`

V_TH = 1.65

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "Microsoft YaHei UI",
                        "DejaVu Sans"],
    "axes.unicode_minus": False,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 0.8,
    "axes.grid": False,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "axes.labelcolor": SECONDARY,
    "axes.labelsize": 9.5,
    "axes.titlecolor": PRIMARY,
    "axes.titlesize": 10.5,
    "axes.titlepad": 10,
    "legend.frameon": False,
    "legend.fontsize": 8.5,
})


def style_ax(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
    ax.tick_params(length=3)


def threshold_line(ax):
    """Dashed reference line (a threshold, not a gridline) + inline label."""
    ax.axhline(V_TH, color=MUTED, lw=1.1, ls=(0, (5, 4)))
    ax.text(ax.get_xlim()[1], V_TH - 0.08, "阈值 1.65 V",
            color=MUTED, fontsize=8, ha="right", va="top")


def bracket(ax, x0, x1, y, text, below=False, fontsize=8.5):
    """Horizontal |—| extent bracket with a centered label."""
    ax.annotate("", xy=(x0, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="|-|", color=SECONDARY, lw=1.0,
                                shrinkA=0, shrinkB=0))
    if below:
        ax.text((x0 + x1) / 2, y - 0.16, text, ha="center", va="top",
                color=SECONDARY, fontsize=fontsize)
    else:
        ax.text((x0 + x1) / 2, y + 0.12, text, ha="center", va="bottom",
                color=SECONDARY, fontsize=fontsize)


def save_fig(fig, path):
    """Save a figure, tolerating Windows image viewers holding the file."""
    for _ in range(3):
        try:
            fig.savefig(path, dpi=150)
            return path
        except OSError:
            time.sleep(0.6)
    tmp = path.with_name(path.stem + "_tmp" + path.suffix)
    fig.savefig(tmp, dpi=150)
    print(f"[!] {path.name} is locked (open in a viewer?); wrote {tmp.name} "
          f"instead - close the viewer and re-run to refresh {path.name}")
    return tmp


def frame_bit_runs(voltage, trigger, k):
    """Low-run table of the whole trace plus frame k's run-index range."""
    starts, ends = sol.low_runs(voltage)
    widths = ends - starts
    lo = int(np.searchsorted(starts, int(trigger[k]), side="right")) - 1
    hi = (int(np.searchsorted(starts, int(trigger[k + 1])))
          if k + 1 < trigger.size else starts.size)
    return lo, hi, starts, ends, widths


# ------------------------------------------------------------------ figure 1
def fig_overview(voltage, trigger):
    n = voltage.size
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.5, 6.6),
                                   constrained_layout=True)

    # --- panel 1: voltage, full capture (min/max envelope + bucket mean) ---
    bucket = int(np.ceil(n / 1600))
    m = bucket * (n // bucket)
    v2 = voltage[:m].reshape(-1, bucket)
    mins, maxs, means = v2.min(1), v2.max(1), v2.mean(1)
    x = (np.arange(v2.shape[0]) + 0.5) * bucket / 1e6  # seconds
    ax1.fill_between(x, mins, maxs, color=BLUE, alpha=0.16, linewidth=0)
    ax1.plot(x, means, color=BLUE, lw=1.6)
    ax1.set_ylim(-0.7, 4.0)
    threshold_line(ax1)
    ax1.set_title("voltage — 全程功耗迹（min/max 包络 + 桶均值）", loc="left")
    ax1.set_ylabel("电压 (V)")
    ax1.set_xlabel("时间 (s)")
    ax1.text(0.005, 0.965, f"{n:,} 采样 · 1 MS/s · {n / 1e6:.2f} s · "
                           f"{trigger.size} 帧",
             transform=ax1.transAxes, ha="left", va="top",
             color=SECONDARY, fontsize=9)
    style_ax(ax1)

    # --- panel 2: trigger -> frame cadence ---
    dt = np.diff(trigger) / 1e3  # ms
    ax2.plot(np.arange(1, dt.size + 1), dt, color=ORANGE, lw=1.1)
    mean = float(dt.mean())
    ax2.axhline(mean, color=MUTED, lw=1.0, ls=(0, (5, 4)))
    ax2.text(0.995, 0.05, f"均值 {mean:.3f} ms", transform=ax2.transAxes,
             ha="right", va="bottom", color=MUTED, fontsize=8.5)
    pad = 0.08
    ax2.set_ylim(dt.min() - pad, dt.max() + pad)
    ax2.set_xlim(0, dt.size + 1)
    ax2.set_title("trigger — 帧间隔 Δtrigger（帧节奏）", loc="left")
    ax2.set_ylabel("帧间隔 (ms)")
    ax2.set_xlabel("帧序号")
    style_ax(ax2)

    f = save_fig(fig, OUT / "viz_01_overview.png")
    plt.close(fig)
    return f


# ------------------------------------------------------------------ figure 2
def fig_anatomy(voltage, trigger):
    k = trigger.size // 2
    lo, hi, starts, ends, widths = frame_bit_runs(voltage, trigger, k)

    fig, axes = plt.subplots(3, 1, figsize=(9.5, 9.6), constrained_layout=True,
                             gridspec_kw={"height_ratios": [1.0, 1.15, 1.15]})
    ax1, ax2, ax3 = axes

    # --- panel 1: five consecutive frames ---
    i0, i1 = k - 2, k + 3
    a = int(trigger[i0])
    b = int(trigger[i1])
    x = (np.arange(a, b) - a) / 1e3  # ms
    ax1.plot(x, voltage[a:b], color=BLUE, lw=0.9)
    for j in range(i0, i1):
        xj = (int(trigger[j]) - a) / 1e3
        ax1.axvline(xj, color=ORANGE, lw=1.2)
        ax1.plot([xj], [3.74], marker="v", color=ORANGE, ms=6, clip_on=False)
    ax1.set_ylim(-0.7, 3.95)
    threshold_line(ax1)
    ax1.set_title(f"中观：连续 {i1 - i0} 帧（帧 {i0}–{i1 - 1}，均值 "
                  f"{np.diff(trigger)[i0:i1].mean() / 1e3:.2f} ms/帧）",
                  loc="left")
    ax1.set_ylabel("电压 (V)")
    ax1.set_xlabel("时间 (ms)")
    handles = [Line2D([0], [0], color=BLUE, lw=2, label="voltage（供电电压）"),
               Line2D([0], [0], color=ORANGE, lw=2, label="trigger（帧起点）")]
    ax1.legend(handles=handles, loc="upper right")
    style_ax(ax1)

    # --- panel 2: one full frame ---
    a = int(trigger[k])
    b = int(trigger[k + 1])
    x = np.arange(a, b) - a  # us
    ax2.plot(x, voltage[a:b], color=BLUE, lw=1.1)
    ax2.axvspan(0, 100, color=BLUE, alpha=0.08, linewidth=0)
    ax2.axvline(0, color=ORANGE, lw=1.2)
    ax2.text(14, 3.72, f"trigger[{k}]", color=SECONDARY, fontsize=8.5,
             va="center")
    ax2.text(50, 2.35, "SYNC\n100 µs", ha="center", va="center",
             color=SECONDARY, fontsize=8.5)
    xb0 = int(starts[lo + 1]) - a        # first bit pulse start
    xb1 = int(ends[hi - 1]) - a          # last bit pulse end
    bracket(ax2, xb0, xb1, 3.8,
            "96 bit = addr 16 + data × 9 = 72 + checksum 8")
    bits16 = [1 if widths[i] < 15 else 0 for i in range(lo + 1, lo + 17)]
    addr_val = int("".join(map(str, bits16)), 2)
    bracket(ax2, xb0, int(ends[lo + 16]) - a, -0.62,
            f"addr 16 bit（大端）→ 写回像素起点 {addr_val}", below=True)
    bracket(ax2, xb1, b - a, -0.62,
            "帧尾高电平（20 µs bit 间隔 + 200 µs 帧间隔）", below=True,
            fontsize=8)
    ax2.set_ylim(-1.45, 4.25)
    threshold_line(ax2)
    ax2.set_title(f"单帧解剖：帧 {k}（传输序）", loc="left")
    ax2.set_ylabel("电压 (V)")
    ax2.set_xlabel("时间 (µs)")
    style_ax(ax2)

    # --- panel 3: bit level ---
    idxs = list(range(lo + 1, min(lo + 20, hi)))   # 19 pulses: 16 addr + 3
    x0 = int(starts[idxs[0]]) - a - 12
    x1 = int(ends[idxs[-1]]) - a + 15
    seg = voltage[a + x0: a + x1 + 1]
    xr = np.arange(seg.size) + x0
    ax3.plot(xr, seg, color=BLUE, lw=1.5)
    bits = []
    for ri in idxs:
        cx = (int(starts[ri]) + int(ends[ri])) / 2 - a
        bit = 1 if widths[ri] < 15 else 0
        bits.append(bit)
        ax3.text(cx, 3.5, str(bit), ha="center", va="bottom",
                 color=SECONDARY, fontsize=9)
    addr_val = int("".join(str(b) for b in bits[:16]), 2)
    bracket(ax3, int(starts[idxs[0]]) - a, int(ends[idxs[15]]) - a, -0.62,
            f"addr = {addr_val}（写回像素起点，16 bit 大端）", below=True)
    ax3.set_xlim(x0, x1)
    ax3.set_ylim(-1.45, 4.25)
    threshold_line(ax3)
    ax3.set_title(f"bit 级：帧 {k} 开头的 {len(idxs)} 个 bit"
                  f"（前 16 bit = addr，大端；窄脉冲 = 1，宽脉冲 = 0）",
                  loc="left")
    ax3.set_ylabel("电压 (V)")
    ax3.set_xlabel("时间 (µs)")
    style_ax(ax3)

    f = save_fig(fig, OUT / "viz_02_frame_anatomy.png")
    plt.close(fig)
    return f


# ------------------------------------------------------------------ figure 3
def fig_widths(voltage, trigger):
    starts, ends = sol.low_runs(voltage)
    widths = (ends - starts).astype(int)      # every low run, full capture
    k = trigger.size // 2
    lo, hi, fs, fe, fw = frame_bit_runs(voltage, trigger, k)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.5, 7.0),
                                   constrained_layout=True,
                                   gridspec_kw={"height_ratios": [1.25, 1.0]})

    # --- panel 1: width histogram - the pulse-width encoding at a glance ---
    bins = np.arange(-0.5, 111.5, 1.0)
    counts, edges = np.histogram(widths, bins=bins)
    ax1.bar(edges[:-1] + 0.5, counts, width=1.0, color=BLUE, linewidth=0)
    ax1.set_yscale("log")
    top = int(counts.max())
    n1 = int((widths < 15).sum())
    n0 = int(((widths >= 15) & (widths <= 80)).sum())
    ns = int((widths > 80).sum())
    ax1.set_ylim(200, top * 8)
    for cx, label in ((4, f"bit 1\n≈4 µs · {n1:,} 个"),
                      (28, f"bit 0\n≈28 µs · {n0:,} 个"),
                      (100, f"SYNC\n≈100 µs · {ns:,} 个")):
        ax1.text(cx, top * 1.7, label, ha="center", va="bottom",
                 color=SECONDARY, fontsize=8.5)
    for bx, lab in ((15, "判 1 / 判 0 分界（15 µs）"),
                    (80, "SYNC 分界（80 µs）")):
        ax1.axvline(bx, color=MUTED, lw=1.0, ls=(0, (5, 4)))
        ax1.text(bx, 260, lab, ha="center", va="bottom",
                 color=MUTED, fontsize=8)
    ax1.set_xlim(-1, 112)
    ax1.set_title("voltage — 全部低段脉宽直方图（无时钟线 → 脉宽编码）",
                  loc="left")
    ax1.set_ylabel("计数（对数轴）")
    ax1.set_xlabel("低段宽度 (µs)")
    style_ax(ax1)

    # --- panel 2: one '1' pulse vs one '0' pulse, same frame ---
    runs = [(int(fs[i]), int(fe[i]), int(fw[i])) for i in range(lo + 1, hi)]
    best = None
    for i, r in enumerate(runs):
        if r[2] <= 6:
            for j in range(i + 1, len(runs)):
                if runs[j][2] >= 26:
                    d = runs[j][0] - r[1]
                    if best is None or d < best[0]:
                        best = (d, i, j)
                    break
    _, i1, j1 = best
    (s1, e1, w1) = runs[i1]
    (s2, e2, w2) = runs[j1]
    g0, g1 = e1, runs[i1 + 1][0]          # the 20 us high gap after the '1'
    # runs hold ABSOLUTE sample indices; plot frame-relative time (like the
    # anatomy figure) so the x axis reads ~100-300 us, not ~1.6e6
    a = int(trigger[k])
    lo_idx, hi_idx = s1 - 12, e2 + 12         # absolute slice bounds
    x0, x1 = lo_idx - a, hi_idx - a           # frame-relative x window
    seg = voltage[lo_idx: hi_idx + 1]
    xr = np.arange(seg.size) + x0
    # self-check: every annotated span must really be LOW / HIGH in the
    # data that is actually plotted (guards against coordinate mismatches)
    assert seg.size == x1 - x0 + 1, "plot x range and data slice disagree"
    o = s1 - lo_idx
    assert (seg[o: o + w1] < V_TH).all(), "annotated '1' pulse is not LOW"
    o = s2 - lo_idx
    assert (seg[o: o + w2] < V_TH).all(), "annotated '0' pulse is not LOW"
    o = g0 - lo_idx
    assert (seg[o: o + (g1 - g0)] >= V_TH).all(), "annotated gap is not HIGH"
    ax2.plot(xr, seg, color=BLUE, lw=1.8)
    yd = -0.78
    for (u0, u1, lab) in ((s1 - a, e1 - a, f"{w1} µs → 1"),
                          (g0 - a, g1 - a, "高 20 µs"),
                          (s2 - a, e2 - a, f"{w2} µs → 0")):
        ax2.annotate("", xy=(u1, yd), xytext=(u0, yd),
                     arrowprops=dict(arrowstyle="<->", color=SECONDARY,
                                     lw=1.0, shrinkA=0, shrinkB=0))
        ax2.text((u0 + u1) / 2, yd - 0.18, lab, ha="center", va="top",
                 color=SECONDARY, fontsize=8.5)
    ax2.set_xlim(x0, x1)
    ax2.set_ylim(-1.55, 3.95)
    threshold_line(ax2)
    ax2.set_title(f"微观：帧 {k} 中的一次 “1” 与一次 “0”（同一阈值、同一坐标系）",
                  loc="left")
    ax2.set_ylabel("电压 (V)")
    ax2.set_xlabel("时间 (µs)")
    style_ax(ax2)

    f = save_fig(fig, OUT / "viz_03_pulse_widths.png")
    plt.close(fig)
    return f


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):     # Windows console is GBK
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tr = np.load(ATT / "trace.npz")
    voltage = tr["voltage"].astype(np.float32)
    trigger = tr["trigger"].astype(np.int64)
    OUT.mkdir(exist_ok=True)

    for f in (fig_overview(voltage, trigger),
              fig_anatomy(voltage, trigger),
              fig_widths(voltage, trigger)):
        print(f"[+] {f.relative_to(BASE)}: {f.stat().st_size / 1024:.0f} KB")

    starts, ends = sol.low_runs(voltage)
    w = (ends - starts).astype(int)
    print(f"[+] low runs total: {w.size:,} | bit1(<15µs) {(w < 15).sum():,} | "
          f"bit0(15-80µs) {((w >= 15) & (w <= 80)).sum():,} | "
          f"SYNC(>80µs) {(w > 80).sum():,}")


if __name__ == "__main__":
    main()
