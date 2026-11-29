"""
04_figures.py — 報告用圖 1、圖 2（核心視窗 2016-10 ~ 2026-10）
執行：python src/04_figures.py（需先跑 02_backtest.py）
輸出：results/figures/fig1_paths_core.png、fig2_decomposition_core.png
圖內文字用英文，避免電腦沒有中文字型時變成方塊；中文說明寫在報告圖說
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # 不開視窗，直接存檔
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = RES / "figures"
OUT.mkdir(parents=True, exist_ok=True)

PRINCIPAL = 12_000_000
# 和 B 的 R 圖同一套色盲友善配色：LS 藍、E 橘、DCA 綠、BANK 灰
COL = {"LS": "#257de0", "E": "#f47230", "DCA": "#00b894", "BANK": "#8a8a8a"}
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})


def fig1_paths():
    """圖 1：四種策略的總資產路徑（本金倍數）"""
    p = pd.read_csv(RES / "paths_core.csv", index_col="month") / PRINCIPAL
    x = pd.to_datetime(p.index)

    fig, ax = plt.subplots(figsize=(9, 5))
    styles = {"LS": "-", "E": "--", "DCA": "-", "BANK": ":"}
    nudge = {"LS": 0, "E": 8, "DCA": -8, "BANK": 0}    # E 和 DCA 期末很接近，標籤上下錯開
    for s in ["LS", "E", "DCA", "BANK"]:
        ax.plot(x, p[s], color=COL[s], lw=2, ls=styles[s], label=s)
        ax.annotate(f"{s} {p[s].iloc[-1]:.2f}x", xy=(x[-1], p[s].iloc[-1]),   # 線尾直接標名稱和期末倍數
                    xytext=(6, nudge[s]), textcoords="offset points", va="center", fontsize=10)
    ax.axhline(1, color="grey", lw=0.8)
    ax.grid(axis="y", color="0.9")
    ax.set_xlim(x[0], x[-1] + pd.Timedelta(days=330))   # 右邊留空間放標籤
    ax.set_ylabel("Total wealth (multiple of principal)")
    ax.set_title("Wealth paths, 0050, Oct 2016 - Oct 2026 (principal = 12M TWD)")
    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "fig1_paths_core.png", dpi=200)
    plt.close(fig)


def fig2_decomposition():
    """圖 2：從 LS 到 DCA 的差距拆解（瀑布圖）"""
    d = pd.read_csv(RES / "decomposition_core.csv", index_col=0).iloc[0]
    ls = pd.read_csv(RES / "paths_core.csv", index_col="month")["LS"].iloc[-1] / PRINCIPAL
    e = ls + d["D_exposure"]
    dca = e + d["D_batch"]

    labels = ["LS", "Exposure effect\n(D_exposure)", "E", "Batching effect\n(D_batch)", "DCA"]
    bottoms = [0, e, 0, dca, 0]                       # 每根長條的起點
    heights = [ls, -d["D_exposure"], e, -d["D_batch"], dca]
    colors = [COL["LS"], "#c9c9c9", COL["E"], "#c9c9c9", COL["DCA"]]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(labels, heights, bottom=bottoms, color=colors, width=0.6)
    texts = [f"{ls:.2f}x", f"{d['D_exposure']:+.2f}", f"{e:.2f}x", f"{d['D_batch']:+.2f}", f"{dca:.2f}x"]
    for i, t in enumerate(texts):
        ax.text(i, bottoms[i] + heights[i] + 0.12, t, ha="center", fontsize=11)
    ax.grid(axis="y", color="0.9")
    ax.set_axisbelow(True)                            # 格線放在長條後面
    ax.set_ylabel("Terminal wealth (multiple of principal)")
    share = d["D_exposure"] / d["D"]
    ax.set_title(f"From lump sum to DCA: {share:.0%} of the gap comes from lower exposure")
    fig.tight_layout()
    fig.savefig(OUT / "fig2_decomposition_core.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    fig1_paths()
    fig2_decomposition()
    print("✅ 已輸出 results/figures/fig1_paths_core.png、fig2_decomposition_core.png")
