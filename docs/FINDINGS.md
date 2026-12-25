# FINDINGS

Findings are produced by hand-written rules in `src/client_translator/findings/rules.py`. The LLM does not detect issues, rank them, or pick actions. It only phrases what the code selected.

Thresholds are **alert thresholds** chosen for this tool. They are not industry benchmarks, and no UI text or document may call them benchmarks or averages.

## 1. Finding shape

```
id            F01, F02, ... assigned after final sorting (not stable across businesses)
rule_key      stable, for example "margin_slide"
severity      high | medium | low | info
polarity      bad | good | neutral
group         profit | expense | working_capital | cash | revenue | liquidity
subject       optional category, for example "rent"
evidence      list of metric IDs (always includes the figures that triggered the rule)
impact_metric_id  optional what-if metric ID computed in code
action_key    optional key from config/actions.yaml
assumptions   list of strings, copied from the metrics used
```

A rule is skipped (no finding, no error) when any metric it needs is `not_available`.

## 2. Rules

Thresholds below are the `generic` defaults. The `retail` segment overrides some (section 4).

### Bad-news rules

| Rule key | Group | Trigger | Severity | Evidence metrics | Impact | Action |
|---|---|---|---|---|---|---|
| `margin_slide` | profit | `gross_margin_change_pp.l3m_vs_f3m` <= -2.0 and `gross_margin_change_pp.l3m_vs_p3m` < 0 | medium; high if <= -4.0 | gm f3m, gm l3m, the change | `whatif.margin_back_to_start` | `review_pricing_and_supplier_costs` |
| `net_margin_slide` | profit | `net_margin_change_pp.l3m_vs_f3m` <= -2.0, and `margin_slide` did not fire | medium; high if <= -4.0 | nm f3m, nm l3m, the change | none | `review_cost_line` |
| `expense_outgrowing_revenue` (per category `c`) | expense | `expense_share_pct.{c}.l3m` >= `min_share` and `expense_share_change_pp.{c}.l3m_vs_f3m` >= 1.5 and `expense_growth_gap_pp.{c}.l3m_vs_f3m` >= 10 | medium; high if share change >= 3.0 | share f3m, share l3m, growth pct, revenue growth pct | `whatif.expense_back_to_start.{c}` | by category (section 3) |
| `rent_heavy` | expense | `expense_share_pct.rent.l3m` >= `rent_alert_share`; skipped if `expense_outgrowing_revenue` fired for rent | medium; high if >= `rent_alert_share` + 4 | rent share l3m | none | `review_rent` |
| `receivables_stretching` | working_capital | `receivable_days_change.l3m_vs_start` >= `ar_rise_days` and `receivable_days.last` >= `ar_min_days` | medium; high if change >= 15 or last >= `ar_high_days` | AR days start, AR days last | `whatif.receivables_faster` | `chase_receivables` |
| `inventory_piling` | working_capital | `inventory_days_change.l3m_vs_start` >= `inv_rise_days` and `inventory_days.last` >= `inv_min_days` | medium; high if change >= 20 or last >= `inv_high_days` | inventory days start, last | `whatif.inventory_lower` | `reduce_stock` |
| `growth_eating_cash` | working_capital | `revenue_growth_pct.l3m_vs_f3m` >= 5 and `net_cash_change_avg_monthly.l3m` < 0 | high if `cash_cover_weeks.last` < `cushion_weeks`, else medium | revenue growth, net cash change, plus AR/inventory day changes when positive | the larger of receivables/inventory what-ifs | the action of the larger driver |
| `revenue_decline` | revenue | `revenue_growth_pct.l3m_vs_p3m` <= -5 | medium; high if <= -10 | revenue p3m, revenue l3m, growth | none | `review_sales_drivers` |
| `cash_cover_low` | cash | `cash_cover_weeks.last` < `cushion_weeks` | medium; high if < `cash_floor_weeks` | cash cover weeks, cash.last | `whatif.cash_cushion_gap` | `build_cash_cushion` |
| `cash_falling_projection` | cash | `net_cash_change_avg_monthly.l3m` < 0 and (`proj_zero_month` or `proj_below_floor_month` available) | high if `proj_zero_month` available; else medium | cash.last, net cash change, proj_cash.m3, crossing month | `whatif.cash_cushion_gap` | `build_cash_cushion` |
| `liquidity_tight` | liquidity | `current_ratio.last` < 1.2 | medium; high if < 1.0 | current ratio last (and start if available) | none | `build_cash_cushion` |

`growth_eating_cash` is the "why does cash feel tight when sales are up" explanation. When it fires, evidence must include the working-capital metrics that explain it, so the memo can say where the cash went.

### Good-news rules (polarity good, severity info)

| Rule key | Trigger | Evidence |
|---|---|---|
| `margin_steady` | abs(`gross_margin_change_pp.l3m_vs_f3m`) < 1.0 | gm f3m, gm l3m |
| `cash_cushion_healthy` | `cash_cover_weeks.last` >= 12 and `net_cash_change_avg_monthly.l3m` >= 0 | cash cover weeks, net cash change |
| `sales_growing_healthily` | `revenue_growth_pct.l3m_vs_f3m` >= 5 and `gross_margin_change_pp.l3m_vs_f3m` >= -1.0 | revenue growth, gm change |

### Baseline finding

`cash_outlook_baseline` (severity info, group cash) always exists. Evidence: `cash.last`, `net_cash_change_avg_monthly.l3m`, `proj_cash.m3`, `cash_cover_weeks.last`, plus the projection assumptions. It guarantees the memo's cash section is never empty.

## 3. Action library (`config/actions.yaml`)

Each action has a key, a canonical meaning the LLM must stay within, the impact metric it pairs with (if any), and forbidden phrasing. The LLM phrases the action in plain language using only the evidence figures of its finding.

| Key | Canonical meaning | Paired impact |
|---|---|---|
| `chase_receivables` | Follow up on late customer payments and shorten payment terms | `whatif.receivables_faster` |
| `reduce_stock` | Slow reordering and clear slow-moving stock | `whatif.inventory_lower` |
| `review_rent` | Review how the premises cost compares to sales; talk to the landlord or review space use | `whatif.expense_back_to_start.rent` |
| `review_payroll_hours` | Review staffing hours against sales | `whatif.expense_back_to_start.payroll` |
| `review_marketing_return` | Check what sales the marketing spend is producing | `whatif.expense_back_to_start.marketing` |
| `review_cost_line` | Review the named cost line that is growing faster than sales | `whatif.expense_back_to_start.{c}` |
| `review_pricing_and_supplier_costs` | Check prices, discounts, and supplier costs behind the margin drop | `whatif.margin_back_to_start` |
| `build_cash_cushion` | Set a target cash cushion and plan to reach it | `whatif.cash_cushion_gap` |
| `review_sales_drivers` | Look at which products, customers, or days drove the sales drop | none |
| `monthly_cash_check` | Generic: look at cash and unpaid invoices weekly | none |
| `book_review_call` | Generic: discuss the numbers with the accountant | none |

**Forbidden in any action or claim:** advice to borrow, take on debt, invest, buy or sell assets, change tax treatment, delay tax or legal obligations, dismiss named staff, or anything legal. Actions say "review", "check", "follow up", "set a target". They never promise a result.

## 4. Thresholds (`config/thresholds.yaml`)

```yaml
generic:
  min_share: 3.0               # ignore cost lines under 3% of sales for expense_outgrowing_revenue
  rent_alert_share: 12.0
  ar_rise_days: 7
  ar_min_days: 30
  ar_high_days: 60
  inv_rise_days: 10
  inv_min_days: 30
  inv_high_days: 90
  cushion_weeks: 8             # also used by whatif.cash_cushion_gap
  cash_floor_weeks: 4          # "below floor" and high-severity cash cover
  whatif_days: 10
  volatility_caveat_cv: 25
retail:                        # overrides only; everything else inherits generic
  rent_alert_share: 10.0
  ar_min_days: 10              # retail is mostly cash sales; small AR still matters
  inv_min_days: 30
  inv_high_days: 60
```

The `segment` value in `BusinessContext` selects the override block. Unknown segments use `generic`.

## 5. Selecting what goes in the memo (`findings/plan.py`)

1. Run all rules, drop findings whose metrics are unavailable.
2. **Dedupe:** at most one finding per (group, subject). If two fire, keep the higher severity.
3. **Sort** by severity (high, medium, low, info), then rule priority, then impact value descending. Rule priority order: `cash_falling_projection`, `cash_cover_low`, `growth_eating_cash`, `liquidity_tight`, `margin_slide`, `expense_outgrowing_revenue`, `receivables_stretching`, `inventory_piling`, `revenue_decline`, `net_margin_slide`, `rent_heavy`.
4. Assign IDs `F01`, `F02`, ... in sorted order.
5. **Leak findings:** top 3 bad findings with group in profit, expense, working_capital, revenue.
6. **Cash finding:** the highest-ranked bad finding in group cash or liquidity; if none, `cash_outlook_baseline`.
7. **Actions:** walk the sorted bad findings (leak and cash), take those with an `action_key`, keep the first two with distinct action keys. If fewer than two, fill from the generic actions `monthly_cash_check` then `book_review_call`.
8. **Strength:** the first good-news finding that fired, if any.
9. If there are no bad findings at all, the headline states that no major issues were detected, the leak list is empty, and the actions are the two generic ones.

## 6. Tests required

1. For every rule: below threshold, exactly at threshold, above threshold, and severity boundaries.
2. Unavailable-metric skipping (N = 6 and N = 12 cases).
3. Dedupe, ordering, and tie-break tests with hand-built metric sets.
4. Plan selection tests: no issues, one issue, many issues, two issues sharing an action key.
5. Ground-truth test: for each synthetic business in `DATA_AND_EVAL.md`, every planted issue appears among the findings and at most one unplanted high-severity finding appears.
6. Golden file of findings (rule key, severity, evidence keys) per business.
