# 01_backtest_core.R — R 獨立重算核心視窗（2016-10 起 120 個月），並與 Python 結果比對
# 執行：RStudio 專案開在 repo 根目錄，按 Source

source("R/00_functions.R")
m <- read.csv("data/processed/monthly.csv")

# ---------- 驗算（已知答案） ----------
# 驗算 1：報酬與利率都是 0 → 四種策略期末都等於本金
p0 <- simulate(rep(1, 121), rep(0, 120))
stopifnot(all(abs(sapply(p0, tail, 1) - PRINCIPAL) < 1e-6))

# 驗算 2：兩個月手算（本金 200；價格 1 → 1.1 → 1.21；月利率 1%）
p2 <- simulate(c(1, 1.1, 1.21), c(0.01, 0.01), n = 2, principal = 200)
stopifnot(abs(tail(p2$DCA, 1)  - ((100 + 100 / 1.1) * 1.21 + 1.01)) < 1e-9)  # 232.01
stopifnot(abs(tail(p2$LS, 1)   - 242) < 1e-9)
stopifnot(abs(tail(p2$E, 1)    - (150 * 1.21 + 50 * 1.01^2)) < 1e-9)
stopifnot(abs(tail(p2$BANK, 1) - 200 * 1.01^2) < 1e-9)

# 驗算 3：每月固定上漲時 LS 贏 DCA；固定下跌時 DCA 贏 LS
up   <- sapply(simulate(1.01^(0:120), rep(0, 120)), tail, 1)
down <- sapply(simulate(0.99^(0:120), rep(0, 120)), tail, 1)
stopifnot(up["LS"] > up["DCA"], down["DCA"] > down["LS"])
cat("✅ 驗算全部通過\n\n")

# ---------- 核心視窗 ----------
w <- get_window(m, "2016-10")
paths <- simulate(w$prices, w$rates)
final <- sapply(paths, tail, 1)
infl  <- w$cpi_end / w$cpi_start

core <- data.frame(
  strategy    = names(final),
  final_value = final,
  multiple    = final / PRINCIPAL,
  real_final_value_2016TWD = final / infl,
  cagr_total  = (final / PRINCIPAL)^(12 / N_MONTHS) - 1,
  mdd_monthly = sapply(paths, maxdd),
  row.names = NULL
)
cat("=== 核心視窗 2016-10 起 120 個月（活儲、月初扣款）===\n")
print(core, digits = 10)

dec <- decompose(final)
cat("\n=== 差距拆解 ===\n")
print(round(dec, 4))
stopifnot(abs(dec["D"] - (dec["D_exposure"] + dec["D_batch"])) < 1e-12)

# ---------- 與 Python 比對 ----------
py  <- read.csv("results/backtest_core.csv")
cmp <- merge(core[, c("strategy", "final_value")],
             py[, c("strategy", "final_value")],
             by = "strategy", suffixes = c("_R", "_Python"))
cmp$diff <- cmp$final_value_R - cmp$final_value_Python
cat("\n=== R vs Python ===\n")
print(cmp, digits = 12)
if (max(abs(cmp$diff)) < 0.01) {
  cat("✅ R 與 Python 一致（差距 < 0.01 元）\n")
} else {
  cat("❌ 不一致，請截圖檢查\n")
}

write.csv(core, "results/backtest_core_R.csv", row.names = FALSE)
