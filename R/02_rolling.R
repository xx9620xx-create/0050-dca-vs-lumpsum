# 02_rolling.R — 歷史滾動 120 個月視窗（起點 2003-07 ~ 2016-10，共 160 個）
# 輸出：results/rolling_120m_R.csv、results/rolling_summary_R.csv

source("R/00_functions.R")
m <- read.csv("data/processed/monthly.csv")

starts <- m$month[which(m$month == "2003-07"):which(m$month == "2016-10")]
cat("視窗數：", length(starts), "\n")            # 應為 160

run_window <- function(start, buy = "first") {
  w <- get_window(m, start, buy = buy)
  paths <- simulate(w$prices, w$rates)
  final <- sapply(paths, tail, 1)
  out <- c(final / PRINCIPAL, decompose(final), sapply(paths, maxdd))
  names(out) <- c(paste0("V_", names(final)), "D", "D_exposure", "D_batch",
                  paste0("MDD_", names(paths)))
  out
}

res <- data.frame(start = starts, t(sapply(starts, run_window)), row.names = NULL)
write.csv(res, "results/rolling_120m_R.csv", row.names = FALSE)

# ---------- 勝率與 Wilson 區間 ----------
x <- sum(res$D > 0); n <- nrow(res)
ci <- wilson(x, n)
cat(sprintf("\nDCA 勝率 P(D>0) = %d/%d = %.4f，Wilson 95%% CI [%.4f, %.4f]\n",
            x, n, x / n, ci["lower"], ci["upper"]))
cat("（注意：相鄰視窗重疊 119 個月，不是獨立樣本，此區間偏窄，只能當描述性參考）\n")
cat(sprintf("分批淨效果為正 P(D_batch>0) = %.4f\n", mean(res$D_batch > 0)))

# ---------- D 的分布 ----------
qs <- c(0.05, 0.25, 0.50, 0.75, 0.95)
d_sum <- sapply(res[, c("D", "D_exposure", "D_batch")],
                function(v) c(mean = mean(v), quantile(v, qs)))
cat("\n=== D 的平均與分位數（本金倍數）===\n")
print(round(d_sum, 4))

# ---------- 期末資產：最差情境與標準差 ----------
v_sum <- sapply(res[, c("V_LS", "V_DCA", "V_E", "V_BANK")], function(v) {
  q <- unname(quantile(v, 0.05))
  c(median = median(v), q05 = q, worst5_mean = mean(v[v <= q]), sd = sd(v))
})
cat("\n=== 期末資產（本金倍數）：中位數、5% 分位數、最差 5% 平均、標準差 ===\n")
print(round(v_sum, 4))

# ---------- 扣款日敏感度：月中扣款 ----------
res_mid <- data.frame(start = starts, t(sapply(starts, run_window, buy = "mid")), row.names = NULL)
cat(sprintf("\n月中扣款：DCA 勝率 = %.4f，D 中位數 = %.4f\n",
            mean(res_mid$D > 0), median(res_mid$D)))

summary_tbl <- data.frame(
  item  = c("windows", "dca_wins", "win_rate", "wilson_lower", "wilson_upper",
            "D_median", "D_q05", "D_q95", "Dbatch_pos_share",
            "mid_win_rate", "mid_D_median"),
  value = c(n, x, x / n, ci["lower"], ci["upper"],
            median(res$D), quantile(res$D, 0.05), quantile(res$D, 0.95),
            mean(res$D_batch > 0), mean(res_mid$D > 0), median(res_mid$D))
)
write.csv(summary_tbl, "results/rolling_summary_R.csv", row.names = FALSE)
cat("\n✅ 已輸出 results/rolling_120m_R.csv、results/rolling_summary_R.csv\n")
