# METRICS

All metrics are computed by ordinary code in `src/client_translator/metrics/`. The LLM never computes or adjusts any of them. This file defines every metric, its formula, unit, and availability rule.

## 1. Notation

- `x(p)` is the value of category `x` in month `p`.
- Windows: **L3M** last 3 months, **P3M** the 3 months before, **F3M** first 3 months (see `SPEC.md` section 3).
- `sum_W(x)` is the sum of `x` over window `W`. `days(W)` is the actual number of calendar days in the months of `W`.
- `avg_daily_W(x) = sum_W(x) / days(W)`. `avg_monthly_W(x) = sum_W(x) / 3`.
- "start" balance = balance at the end of the last month of F3M. "last" balance = balance at the final month-end (end of L3M).
- `WEEKS_PER_MONTH = 52 / 12`.
- Division by zero or a missing input sets `status = not_available` with a plain-language `reason`. Never produce NaN or infinity.

## 2. ID assignment

Every metric has a stable **key** (for example `gross_margin_pct.l3m`) and a display **ID** (`M01`, `M02`, ...).

- IDs are assigned by position in `metrics/catalog.py`, which lists metrics in the order of this file, expanding per-category families in taxonomy order (`payroll, rent, marketing, utilities, other_opex`).
- The catalog always contains every metric, even when not available for a given dataset, so IDs never shift between businesses.
- `tests/golden/metric_ids.json` stores the key to ID map. A test fails if it changes without a deliberate update.
- The LLM sees both ID and key.

## 3. Catalog

Units: `currency`, `pct`, `pp` (percentage points), `days`, `weeks`, `months`, `ratio`, `count`.
`kind`: `observed` (from data), `derived` (formula), `whatif` (assumption-driven, always carries an assumption string).

### A. Revenue and profit

| Key | Formula | Unit | Availability |
|---|---|---|---|
| `revenue.{l3m,p3m,f3m}` | sum_W(revenue) | currency | f3m needs N >= 9 |
| `gross_profit.{l3m,p3m,f3m}` | sum_W(revenue - cogs) | currency | same |
| `net_profit.{l3m,p3m,f3m}` | sum_W(net profit as defined in SPEC) | currency | same |
| `gross_margin_pct.{l3m,p3m,f3m}` | gross_profit / revenue * 100 | pct | revenue > 0 |
| `net_margin_pct.{l3m,p3m,f3m}` | net_profit / revenue * 100 | pct | revenue > 0 |
| `revenue_growth_pct.l3m_vs_p3m` | (revenue_l3m / revenue_p3m - 1) * 100 | pct | revenue_p3m > 0 |
| `revenue_growth_pct.l3m_vs_f3m` | (revenue_l3m / revenue_f3m - 1) * 100 | pct | N >= 9 |
| `gross_margin_change_pp.l3m_vs_p3m` | gm_l3m - gm_p3m | pp | |
| `gross_margin_change_pp.l3m_vs_f3m` | gm_l3m - gm_f3m | pp | N >= 9 |
| `net_margin_change_pp.l3m_vs_p3m` | nm_l3m - nm_p3m | pp | |
| `net_margin_change_pp.l3m_vs_f3m` | nm_l3m - nm_f3m | pp | N >= 9 |
| `revenue_mom_pct.last` | (revenue[-1] / revenue[-2] - 1) * 100 | pct | |
| `revenue_yoy_pct.l3m` | L3M revenue vs same 3 months a year earlier | pct | N >= 24 |
| `revenue_volatility_cv` | stdev(monthly revenue) / mean(monthly revenue) * 100 | pct | |

### B. Operating expense families (for each `c` in payroll, rent, marketing, utilities, other_opex)

| Key | Formula | Unit |
|---|---|---|
| `expense.{c}.l3m` | sum_L3M(c) | currency |
| `expense_share_pct.{c}.{l3m,p3m,f3m}` | sum_W(c) / sum_W(revenue) * 100 | pct |
| `expense_growth_pct.{c}.l3m_vs_p3m` | (sum_L3M(c) / sum_P3M(c) - 1) * 100 | pct |
| `expense_growth_pct.{c}.l3m_vs_f3m` | (sum_L3M(c) / sum_F3M(c) - 1) * 100 | pct |
| `expense_share_change_pp.{c}.l3m_vs_p3m` | share_l3m - share_p3m | pp |
| `expense_share_change_pp.{c}.l3m_vs_f3m` | share_l3m - share_f3m | pp |
| `expense_growth_gap_pp.{c}.l3m_vs_f3m` | expense_growth_pct.{c}.l3m_vs_f3m - revenue_growth_pct.l3m_vs_f3m | pp |

Also: `opex_share_pct.{l3m,p3m,f3m}` = total opex / revenue * 100.

`f3m` variants need N >= 9; growth metrics need a non-zero base.

### C. Liquidity and working capital

| Key | Formula | Unit |
|---|---|---|
| `current_assets.last` | cash + AR + inventory + other_current_assets at last | currency |
| `current_liabilities.last` | AP + short_term_debt + other_current_liabilities at last | currency |
| `current_ratio.{last,start}` | current_assets / current_liabilities | ratio |
| `quick_ratio.{last,start}` | (cash + AR) / current_liabilities | ratio |
| `receivable_days.{last,start}` | AR_end / avg_daily_W(revenue) | days |
| `inventory_days.{last,start}` | inventory_end / avg_daily_W(cogs) | days |
| `payable_days.{last,start}` | AP_end / avg_daily_W(cogs) | days |
| `cash_conversion_days.{last,start}` | receivable_days + inventory_days - payable_days | days |
| `receivable_days_change.l3m_vs_start` | last - start | days |
| `inventory_days_change.l3m_vs_start` | last - start | days |
| `payable_days_change.l3m_vs_start` | last - start | days |

For `last`, `W` = L3M. For `start`, `W` = F3M. `start` metrics need N >= 9. Current liabilities of zero: ratios are `not_available` with reason "no short-term liabilities".

### D. Cash

| Key | Formula | Unit |
|---|---|---|
| `cash.last` | cash at last month-end | currency |
| `cash.start` | cash at end of F3M | currency |
| `cash.p3m_end` | cash at end of P3M | currency |
| `net_cash_change_avg_monthly.l3m` | (cash.last - cash.p3m_end) / 3 | currency |
| `avg_monthly_cash_costs.l3m` | (sum_L3M(cogs + opex + interest + tax)) / 3 | currency |
| `cash_cover_weeks.last` | cash.last / avg_monthly_cash_costs.l3m * WEEKS_PER_MONTH | weeks |
| `cash_cover_months.last` | cash.last / avg_monthly_cash_costs.l3m | months |
| `cash_runway_months.at_trend` | cash.last / -net_cash_change_avg_monthly.l3m, only if the change is negative | months |

`cash_runway_months.at_trend` is `not_available` with reason "cash is not falling" when the change is zero or positive.

### E. Three-month projection

Method (deliberately simple and transparent): cash keeps changing by the same average monthly amount as over the last 3 months.

| Key | Formula | Unit |
|---|---|---|
| `proj_cash.m1`, `.m2`, `.m3` | cash.last + k * net_cash_change_avg_monthly.l3m | currency |
| `proj_cash_cover_weeks.m3` | proj_cash.m3 / avg_monthly_cash_costs.l3m * WEEKS_PER_MONTH (negative means below zero) | weeks |
| `proj_zero_month` | first k in {1,2,3} with proj_cash.k < 0 | count |
| `proj_below_floor_month` | first k in {1,2,3} with proj_cash.k < cash_floor_weeks of costs (config, default 4 weeks) | count |

`proj_zero_month` and `proj_below_floor_month` are `not_available` with reason "not within 3 months" when no crossing occurs.

**Assumption strings** attached to every projection metric (shown in UI and given to the LLM):
- "Simple trend estimate, not a forecast."
- "Assumes cash keeps changing by the same average monthly amount as the last 3 months."
- "Ignores seasonality, one-off payments, new borrowing, and changes in prices."
- If `revenue_volatility_cv` > `volatility_caveat_cv` (config, default 25): "Sales swing a lot from month to month, so this estimate is rougher than usual."

### F. What-if impacts (`kind = whatif`)

All impacts are computed here, never by the LLM. Each has an assumption string.

| Key | Formula | Unit | Assumption text |
|---|---|---|---|
| `whatif.receivables_faster` | `whatif_days` (config, default 10) * avg_daily_L3M(revenue) | currency | "If customers paid {n} days sooner, about this much cash would be freed once." |
| `whatif.inventory_lower` | `whatif_days` * avg_daily_L3M(cogs) | currency | "If stock were {n} days lower, about this much cash would be freed once." |
| `whatif.expense_back_to_start.{c}` | max(0, share_change_pp.{c}.l3m_vs_f3m / 100 * avg_monthly_L3M(revenue)) | currency per month | "If {c} returned to its share of sales at the start of the period." |
| `whatif.margin_back_to_start` | max(0, -gross_margin_change_pp.l3m_vs_f3m / 100 * avg_monthly_L3M(revenue)) | currency per month | "If gross margin returned to its level at the start of the period." |
| `whatif.cash_cushion_gap` | max(0, cushion_weeks * avg_monthly_cash_costs.l3m / WEEKS_PER_MONTH - cash.last) | currency | "Extra cash needed to cover {cushion_weeks} weeks of costs (an alert threshold, not a rule)." |

## 4. Formatting (`metrics/formatting.py`)

One function formats every number shown anywhere. Display strings are produced once, stored on the metric (`display`), and given to the LLM verbatim. The LLM is told to copy display strings exactly.

| Unit | Display | Example |
|---|---|---|
| currency | symbol, thousands separators, whole units; if >= 1,000,000 use two decimals with `M` | `$12,345`, `$1.24M` |
| pct | one decimal | `31.2%` |
| pp | one decimal then " percentage points" | `3.4 percentage points` |
| days | whole number then " days" | `41 days` |
| weeks | one decimal then " weeks" | `5.5 weeks` |
| months | one decimal then " months" | `2.8 months` |
| ratio | two decimals | `0.95` |
| count | integer | `2` |

**Sign handling:** change-type metrics (growth, pp change, day change, net cash change) store the signed value and a `direction` (`up`, `down`, `flat`; flat if the absolute value rounds to zero at display precision). The `display` string is the **absolute** value. The LLM chooses words like "fell" or "rose" from `direction`. The verifier compares absolute values. A direction-word check is a P2 item.

**Verifier matching tolerance** (see `LLM_CONTRACT.md`): a figure in text matches a metric when `|text_value - metric_value| <= half a unit of the last displayed digit`. The abbreviations `k` (thousands) and `M` (millions) are also accepted with the same tolerance applied after expansion.

## 5. Worked example (use as unit tests)

Window Jan to Mar (90 days). Revenue L3M = 90,000; COGS L3M = 63,000; AR at March end = 40,000; inventory = 30,000; AP = 21,000.

- gross_profit = 27,000; `gross_margin_pct.l3m` = 30.0
- avg_daily revenue = 1,000; `receivable_days.last` = 40
- avg_daily cogs = 700; `inventory_days.last` = 42.857..., displays `43 days`; `payable_days.last` = 30
- `cash_conversion_days.last` = 40 + 42.857 - 30 = 52.857..., displays `53 days`
- Cash at last = 18,000; at end of P3M = 24,000: `net_cash_change_avg_monthly.l3m` = -2,000; `cash_runway_months.at_trend` = 9.0; `proj_cash.m3` = 12,000
- Avg monthly cash costs = 21,000 (63,000 COGS + opex, divided by 3): `cash_cover_weeks.last` = 18,000 / 21,000 * 52/12 = 3.7 weeks (use your own opex in the real test; this line shows the formula)

## 6. Tests required

1. One unit test per formula with hand-computed expected values (the worked example above is the first).
2. Availability tests: N = 6, 9, 12, 24 produce the right `not_available` sets.
3. Division-by-zero tests (zero revenue month, zero COGS, zero current liabilities).
4. Determinism test: computing twice gives identical output.
5. Golden tests for the three synthetic businesses.
6. Formatting tests for every unit, including rounding at boundaries (`0.05`, `999.5`, `999999.5`).
