# 03_bootstrap.R — 區塊自助法（moving block bootstrap）
# 從 2003-07 ~ 2026-10 的月報酬中「整段」抽出連續月份，拼成 120 個月的模擬路徑
# 月報酬與當月利率一起抽，保留兩者的關係
# 輸出：results/bootstrap_summary_R.csv

source("R/00_functions.R")
m <- read.csv("data/processed/monthly.csv")

s    <- m[which(m$month == "2003-07"):which(m$month == "2026-10"), ]
ret  <- s$tr_first[-1] / s$tr_first[-nrow(s)]   # 月報酬（毛報酬，例如 1.02）
rate <- s$rmonthly_savings[-nrow(s)]            # 當月活儲月利率
cat("可抽樣的月數：", length(ret), "\n")         # 應為 279

B_REPS <- 10000          # ← 先用 200 次測試；確認沒問題後改成 10000 再跑一次
BLOCKS <- c(6, 12, 24) # 區塊長度（月）
set.seed(2026)         # 固定亂數種子，結果可重現

bootstrap_once <- function(L, n = N_MONTHS) {
  N  <- length(ret)
  k  <- ceiling(n / L)                               # 需要幾個區塊
  st <- sample.int(N - L + 1, k, replace = TRUE)     # 每個區塊的起點
  idx <- as.vector(sapply(st, function(a) a:(a + L - 1)))[1:n]
  prices <- c(1, cumprod(ret[idx]))
  final  <- sapply(simulate(prices, rate[idx], n), tail, 1)
  out <- c(final / PRINCIPAL, decompose(final))
  names(out) <- c(paste0("V_", names(final)), "D", "D_exposure", "D_batch")
  out
}

worst5 <- function(v) mean(v[v <= quantile(v, 0.05)])
rows <- list()
for (L in BLOCKS) {
  t0 <- Sys.time()
  sims <- t(replicate(B_REPS, bootstrap_once(L)))
  if (L == 12) write.csv(sims, "results/bootstrap_draws_L12_R.csv", row.names = FALSE)
  p  <- mean(sims[, "D"] > 0)
  rows[[as.character(L)]] <- data.frame(
    block_len   = L,
    reps        = B_REPS,
    win_rate    = p,
    win_rate_se = sqrt(p * (1 - p) / B_REPS),       # 模擬誤差
    D_median    = median(sims[, "D"]),
    D_q05       = unname(quantile(sims[, "D"], 0.05)),
    D_q95       = unname(quantile(sims[, "D"], 0.95)),
    Dbatch_median    = median(sims[, "D_batch"]),
    Dbatch_pos_share = mean(sims[, "D_batch"] > 0),
    worst5_LS  = worst5(sims[, "V_LS"]),
    worst5_DCA = worst5(sims[, "V_DCA"]),
    worst5_E   = worst5(sims[, "V_E"])
  )
  cat(sprintf("區塊長度 %2d 個月：完成 %d 次，耗時 %.1f 秒\n",
              L, B_REPS, as.numeric(difftime(Sys.time(), t0, units = "secs"))))
}

boot <- do.call(rbind, rows)
cat("\n=== 區塊自助法結果（期末資產以本金倍數表示）===\n")
print(round(boot, 4), row.names = FALSE)
write.csv(boot, "results/bootstrap_summary_R.csv", row.names = FALSE)
cat("\n✅ 已輸出 results/bootstrap_summary_R.csv\n")
