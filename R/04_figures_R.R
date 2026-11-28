# 04_figures_R.R — 報告用圖（B 負責的兩張 + 一張補充）
# 需先跑 02_rolling.R（產生 results/rolling_120m_R.csv）
# 輸出：results/figures/fig3_rolling_D.png、fig4_bootstrap_D.png、fig5_terminal_box.png
# 圖內文字用英文，避免 Mac 上中文字型顯示成方塊；中文說明寫在報告的圖說

source("R/00_functions.R")
dir.create("results/figures", showWarnings = FALSE, recursive = TRUE)

COL <- c(blue = "#257de0", orange = "#f47230", aqua = "#00b894")  # 色盲友善順序
GRID <- "grey85"

# ---------- 圖 3：160 個滾動視窗的 D、D曝險、D分批 ----------
r <- read.csv("results/rolling_120m_R.csv")
x <- as.Date(paste0(r$start, "-01"))

draw_fig3 <- function() {
  par(mfrow = c(1, 1), mar = c(4.5, 4.5, 3, 1))
  yl <- range(c(r$D, r$D_exposure, r$D_batch, 0))
  plot(x, r$D, type = "n", ylim = yl, las = 1,
       xlab = "Start month of the 120-month window",
       ylab = "Difference (multiple of principal)",
       main = "DCA vs lump sum across 160 rolling windows (0050, 2003-2026)")
  abline(h = pretty(yl), col = GRID, lwd = 0.8)
  abline(h = 0, col = "grey30", lwd = 1.2)
  lines(x, r$D,          col = COL["blue"],   lwd = 2, lty = 1)
  lines(x, r$D_exposure, col = COL["orange"], lwd = 2, lty = 2)
  lines(x, r$D_batch,    col = COL["aqua"],   lwd = 2, lty = 3)
  legend("bottomleft", bty = "n", lwd = 2, lty = 1:3, col = COL,
         legend = c("D = (DCA - LS) / principal",
                    "D_exposure = (E - LS) / principal",
                    "D_batch = (DCA - E) / principal"))
}

# ---------- 圖 4：區塊自助法 D 的分布（區塊 12 個月，10,000 次）----------
s    <- m_all <- read.csv("data/processed/monthly.csv")
s    <- s[which(s$month == "2003-07"):which(s$month == "2026-10"), ]
ret  <- s$tr_first[-1] / s$tr_first[-nrow(s)]
rate <- s$rmonthly_savings[-nrow(s)]

set.seed(2026)
L <- 12; REPS <- 10000
cat("自助法抽樣中（10,000 次，約 1 分鐘）...\n")
boot <- t(replicate(REPS, {
  st  <- sample.int(length(ret) - L + 1, ceiling(N_MONTHS / L), replace = TRUE)
  idx <- as.vector(sapply(st, function(a) a:(a + L - 1)))[1:N_MONTHS]
  fin <- sapply(simulate(c(1, cumprod(ret[idx])), rate[idx]), tail, 1)
  decompose(fin)
}))
write.csv(boot, "results/bootstrap_draws_L12_R.csv", row.names = FALSE)

draw_fig4 <- function() {
  par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  for (k in c("D", "D_batch")) {
    v <- boot[, k]
    lim <- quantile(v, c(0.005, 0.995))           # 去掉極端 1% 讓主體看得清楚
    v <- v[v >= lim[1] & v <= lim[2]]
    hist(v, breaks = 60, col = COL["blue"], border = "white", las = 1, cex.main = 0.9,
         main = if (k == "D") "D (DCA - LS), bootstrap 12-month blocks"
                else "D_batch (DCA - E), bootstrap 12-month blocks",
         xlab = "Multiple of principal", ylab = "Number of simulated paths")
    abline(v = 0, col = "grey20", lwd = 2)
    abline(v = median(boot[, k]), col = COL["orange"], lwd = 2, lty = 2)
    legend("topleft", bty = "n", lwd = 2, lty = c(1, 2),
           col = c("grey20", COL["orange"]), legend = c("zero", "median"),
           cex = 0.85)
    mtext(sprintf("P(>0) = %.3f", mean(boot[, k] > 0)), side = 3, line = 0.2, cex = 0.85)
  }
}

# ---------- 圖 5：160 個視窗的期末資產分布 ----------
draw_fig5 <- function() {
  par(mfrow = c(1, 1), mar = c(4.5, 4.5, 3, 1))
  boxplot(r[, c("V_LS", "V_E", "V_DCA")], names = c("Lump sum", "E(matched)", "DCA"),
          col = COL, border = "grey20", las = 1, outline = TRUE,
          ylab = "Terminal value (multiple of principal)",
          main = "Terminal value across 160 rolling windows")
  abline(h = 1, col = "grey40", lty = 2)
}

# 先畫到 RStudio 右下角 Plots，再存成 PNG
figs <- list(fig3_rolling_D = draw_fig3, fig4_bootstrap_D = draw_fig4,
             fig5_terminal_box = draw_fig5)
for (nm in names(figs)) {
  figs[[nm]]()                                                   # 顯示在 Plots 面板
  png(sprintf("results/figures/%s.png", nm), width = 2000, height = 1100, res = 220)
  figs[[nm]]()
  dev.off()
}
cat("✅ 已輸出 3 張圖到 results/figures/（在 Plots 面板按左右箭頭切換）\n")
