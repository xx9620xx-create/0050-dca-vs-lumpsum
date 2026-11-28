# 00_functions.R — 共用函式（其他 R 程式開頭都會 source 這個檔）
# 規則依 docs/spec_backtest.md；與 Python 版 src/02_backtest.py 為獨立實作，用來交叉檢核

PRINCIPAL <- 12e6   # 總本金 1,200 萬
N_MONTHS  <- 120    # 投資期間 120 個月

# DCA 平均曝險：持有期間每月「已投入本金 / 總本金」的平均 = (n+1)/(2n)
dca_exposure <- function(n) mean((1:n) / n)

# 四種策略的資產路徑
# prices：長度 n+1，第 t 個月（t = 0..n）月初的含息報酬指數
# rates ：長度 n，第 t 個月的月利率（小數）
# 回傳 list：每種策略長度 n+1 的資產路徑（各月月初、投入後）
simulate <- function(prices, rates, n = N_MONTHS, principal = PRINCIPAL) {
  stopifnot(length(prices) == n + 1, length(rates) == n)
  w <- dca_exposure(n)
  plan <- list(
    LS   = c(principal, rep(0, n - 1)),        # 第 0 個月全部買
    DCA  = rep(principal / n, n),              # 每月買 P/n
    E    = c(w * principal, rep(0, n - 1)),    # 第 0 個月買 w×P
    BANK = rep(0, n)                           # 都不買
  )
  paths <- list()
  for (s in names(plan)) {
    buy   <- plan[[s]]
    units <- 0
    cash  <- principal
    v     <- numeric(n + 1)
    for (t in 0:n) {                           # R 的向量從 1 開始，所以第 t 個月是 [t + 1]
      if (t > 0) cash <- cash * (1 + rates[t]) # 上個月（t-1）的利息
      if (t < n) {
        units <- units + buy[t + 1] / prices[t + 1]
        cash  <- cash - buy[t + 1]
      }
      v[t + 1] <- units * prices[t + 1] + cash
    }
    paths[[s]] <- v
  }
  paths
}

# 差距拆解（以總本金比例表示）：D = D曝險 + D分批
decompose <- function(final, principal = PRINCIPAL) {
  c(D          = unname((final["DCA"] - final["LS"]) / principal),
    D_exposure = unname((final["E"]   - final["LS"]) / principal),
    D_batch    = unname((final["DCA"] - final["E"])  / principal))
}

# 最大回落（以月資料計）
maxdd <- function(v) min(v / cummax(v) - 1)

# 從 monthly.csv 取出一個視窗
# buy = "first"（月初扣款）或 "mid"（15 日後第一個交易日）
# rate = "savings"（活儲，主分析）或 "1y_float"（一年期定存機動）
get_window <- function(m, start, n = N_MONTHS, buy = "first", rate = "savings") {
  i <- which(m$month == start)
  stopifnot(length(i) == 1, i + n <= nrow(m))
  w <- m[i:(i + n), ]
  prices <- w[[paste0("tr_", buy)]]
  prices[n + 1] <- w$tr_first[n + 1]           # 一律在第 n 個月月初結算
  rates <- w[[paste0("rmonthly_", rate)]][1:n]
  stopifnot(!anyNA(prices), !anyNA(rates))
  list(prices = prices, rates = rates,
       cpi_start = w$cpi[1], cpi_end = w$cpi[n + 1])
}

# Wilson 95% 信賴區間（假設樣本獨立；重疊視窗下只能當描述性參考）
wilson <- function(x, n, z = 1.96) {
  p <- x / n
  den <- 1 + z^2 / n
  center <- (p + z^2 / (2 * n)) / den
  half <- z * sqrt(p * (1 - p) / n + z^2 / (4 * n^2)) / den
  c(lower = center - half, upper = center + half)
}
