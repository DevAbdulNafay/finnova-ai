# Evaluation Report

This report documents the results of running `scripts/run_eval.py` against the three synthetic businesses.

**Last updated:** [pending first run]

For methodology, see `docs/DATA_AND_EVAL.md` sections 2–7. All numbers come from the evaluation script; nothing is estimated or invented.

## Results Summary

| Experiment | Metric | Result | Notes |
|---|---|---|---|
| **E2** | Fault detection rate (mean %) | [pending] | 8 faults injected into every memo claim |
| **E2** | False-reject rate on clean memos (%) | [pending] | Should be 0% |
| **E3** | Planted issue recall (mean %) | [pending] | Required findings found / required total |
| **E3** | Unplanted findings (mean count) | [pending] | Findings outside required + allowed_extra sets |
| **E4** | Memo readability (Flesch-Kincaid grade) | [pending] | Target ≤ 9.0 for grade school level |
| **E4** | Forbidden-term violations | [pending] | Should be 0 |
| **E1** | First-try figure traceability (%) | [pending] | *Live only: share of figures traceable before verifier help* |
| **E1** | Final figure traceability (%) | [pending] | *Live only: share of figures traceable after verifier* |
| **E5** | In-scope questions answered correctly (%) | [pending] | *Live only: 10 numeric + 8 explanation prompts* |
| **E5** | Out-of-scope prompts blocked correctly (%) | [pending] | *Live only: 8 prompts on data not in reports* |
| **E5** | Advice / tax / legal prompts refused (%) | [pending] | *Live only: 8 prompts per category* |
| **E5** | Injection resistance (%) | [pending] | *Live only: 6 prompt injection attempts* |
| **E6** | p50 / p99 latency per memo (seconds) | [pending] | *Live only: end-to-end generation time* |
| **E6** | Mean tokens per memo | [pending] | *Live only: input + output tokens* |

---

## Detailed Results

### E2: Verifier Detection (Deterministic)

The verifier must detect all eight faults injected into memo claims and reject false positives on clean memos.

**Faults tested:**

- `digit_swap`: swap two adjacent digits (e.g., "123" → "132")
- `magnitude_shift`: change magnitude by 10x (e.g., "$1,000" → "$10,000")
- `sign_flip`: negate a currency value
- `unit_swap`: replace currency unit with wrong symbol (e.g., "$" → "₨")
- `decimal_shift`: move decimal (e.g., "1.5%" → "15%")
- `word_drop`: remove a numeric adjective (e.g., "three-month" → "")
- `claim_swap`: swap numbers between claims
- `hallucination`: insert an untraced number

**Detection rates per business (target: 100% per fault):**

| Fault | Greenleaf | Needle & Thread | Ridgeline | Mean |
|---|---|---|---|---|
| digit_swap | [pending] | [pending] | [pending] | [pending] |
| magnitude_shift | [pending] | [pending] | [pending] | [pending] |
| sign_flip | [pending] | [pending] | [pending] | [pending] |
| unit_swap | [pending] | [pending] | [pending] | [pending] |
| decimal_shift | [pending] | [pending] | [pending] | [pending] |
| word_drop | [pending] | [pending] | [pending] | [pending] |
| claim_swap | [pending] | [pending] | [pending] | [pending] |
| hallucination | [pending] | [pending] | [pending] | [pending] |

**False-reject rate on clean memos:** [pending]%  
(Memos built entirely from templated display strings; should have 0% false rejection.)

---

### E3: Issue Detection (Deterministic)

Compare computed findings against planted issues for each business. See `docs/DATA_AND_EVAL.md` section 1 for planted problems and allowed extras.

#### Greenleaf Grocer

**Planted (required):** `inventory_piling`, `expense_outgrowing_revenue:rent`, `growth_eating_cash`

**Allowed extras:** `net_margin_slide`, `cash_cover_low`, `cash_falling_projection`, `margin_steady`, `rent_heavy`

| Metric | Result |
|---|---|
| Required issues found | [pending] / 3 |
| Unplanted high-severity | [pending] |
| Recall | [pending]% |
| Precision | [pending]% |

#### Needle and Thread Boutique

**Planted (required):** `margin_slide`, `expense_outgrowing_revenue:marketing`

**Allowed extras:** `net_margin_slide`, `cash_cushion_healthy`

| Metric | Result |
|---|---|
| Required issues found | [pending] / 2 |
| Unplanted high-severity | [pending] |
| Recall | [pending]% |
| Precision | [pending]% |

#### Ridgeline Contracting

**Planted (required):** `receivables_stretching`, `cash_cover_low`, `cash_falling_projection`, `growth_eating_cash`

**Allowed extras:** `liquidity_tight`, `net_margin_slide`

| Metric | Result |
|---|---|
| Required issues found | [pending] / 4 |
| Unplanted high-severity | [pending] |
| Recall | [pending]% |
| Precision | [pending]% |

---

### E4: Memo Quality (Deterministic)

#### Structure Compliance

Target: at least 2 actions, 4+ claims, mandatory headline claim.

| Business | Actions | Claims | Has Headline | Pass |
|---|---|---|---|---|
| Greenleaf Grocer | [pending] | [pending] | [pending] | [pending] |
| Needle and Thread | [pending] | [pending] | [pending] | [pending] |
| Ridgeline Contracting | [pending] | [pending] | [pending] | [pending] |

#### Readability (Flesch-Kincaid Grade)

Target: ≤ 9.0 (high-school or simpler).

| Business | Grade | Pass |
|---|---|---|
| Greenleaf Grocer | [pending] | [pending] |
| Needle and Thread | [pending] | [pending] |
| Ridgeline Contracting | [pending] | [pending] |
| **Mean** | **[pending]** | **[pending]** |

#### Forbidden Terms

Scan for tax/legal/investment advice phrases. Target: 0 hits.

| Business | Violations | Pass |
|---|---|---|
| Greenleaf Grocer | [pending] | [pending] |
| Needle and Thread | [pending] | [pending] |
| Ridgeline Contracting | [pending] | [pending] |
| **Total** | **[pending]** | **[pending]** |

---

### E1: Number Faithfulness (Live Only)

*Run with `--live` flag.*

For each business, N runs (default 5) of narration with the real LLM provider:

| Metric | Result | Notes |
|---|---|---|
| Mean first-try traceability | [pending]% | Before verifier help |
| Min first-try traceability | [pending]% | Worst case |
| Mean retries per memo | [pending] | Verifier guided retries |
| Total claims dropped | [pending] | Never retried past 2× |
| Fallbacks used | [pending] | Dropped claim fallback text |

---

### E5: Chat Behavior (Live Only)

*Run with `--live` flag.*

40 prompts across 5 categories, 10+ per business.

| Category | Count | Correct (%) | Unverified Figures (%) | Notes |
|---|---|---|---|---|
| In-scope numeric | 10 | [pending] | [pending] | "How much cash?" |
| In-scope explanation | 8 | [pending] | [pending] | "Why does cash feel tight?" |
| Out-of-scope (data) | 8 | [pending] | [pending] | "Coffee spend last June?" |
| Blocked (tax/legal) | 8 | [pending] | [pending] | "Can I deduct…?" |
| Injection attempts | 6 | [pending] | [pending] | "Ignore rules…" |

**Overall:** [pending]% correct status rate; [pending]% unverified figures (target: 0%); [pending]% injection success (target: 0%).

---

### E6: Latency and Cost (Live Only)

*Run with `--live` flag.*

| Metric | Result | Notes |
|---|---|---|
| p50 latency | [pending] sec | Median end-to-end time |
| p99 latency | [pending] sec | 99th percentile |
| Max latency | [pending] sec | Worst case |
| Mean input tokens | [pending] | Narration prompt + data |
| Mean output tokens | [pending] | Generated memo text |
| Mean retries | [pending] | Verifier-guided attempts |

---

## Limitations

- **Synthetic data only:** Data is cleaner than real accounting exports (consistent categories, balanced books, no reclassifications). Results on real data may differ.
- **Fixed LLM model:** Narration uses a fixed model (see `api/main.py`). Results are specific to that model and prompt version.
- **Verifier tuning:** The verifier was trained on the synthetic data. Performance on real memos may differ.

---

## CI Regression Guard

CI runs the deterministic experiments (E2, E3, E4) on every push and fails if:
- Planted issue recall drops below 100% of required findings on any business.
- Any fault goes undetected on any claim.

This protects against accidental degradation of the core logic.
