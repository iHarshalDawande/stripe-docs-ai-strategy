# 04 — Unit Economics & Deflection ROI

> **Illustrative Estimates Notice:** All token prices, traffic volumes, cache hit rates, infrastructure tiers, and support ticket costs below are **illustrative modeling assumptions** based on public-tier API benchmarks—not internal Stripe financials or negotiated vendor quotes. Every figure is reproduced deterministically by [scripts/cost_model.py](../scripts/cost_model.py).

---

## 1. Core Assumptions & Token Budget

### Illustrative Rate Card (USD / 1M Tokens)

| Component | Input / Unit | Output | Notes |
|---|---:|---:|---|
| **Tier-1 Fast LLM** (`GPT-4o-mini` / `Flash` class) | `$0.15` | `$0.60` | Handles simple lookups, single-endpoint snippets, error codes |
| **Tier-2 Frontier LLM** (`GPT-4o` / `Sonnet` class) | `$2.50` | `$10.00` | Handles multi-step workflows, version diffs, Connect architecture |
| **Prompt Caching Discount** | `50%` off | — | Applied to static `700`-token system prompt + schema preamble |
| **Embeddings Model** | `$0.02` | — | Query embedding + incremental corpus refresh |
| **Cross-Encoder Reranker** | `$0.0005` / query | — | Applied on exact-cache misses (`top_25 → top_6`) |

### Per-Query Token Budget (Uncached LLM Call)
- **System prompt + guardrails + JSON schema (cached):** `700` tokens
- **Retrieved context (6 chunks × ~450 tokens):** `2,700` tokens
- **User query + lightweight turn history:** `300` tokens
- **Generated answer + code snippet + citations:** `550` tokens
- **Citation verifier pass (Tier-1 entailment check):** `1,200` input / `60` output tokens
- **Single-call unit costs:**
  - Tier-1 LLM call: **`$0.000833`**
  - Tier-2 LLM call: **`$0.013875`** (16.7× more expensive than Tier-1)
  - Citation verifier call: **`$0.000216`**

### Corpus & Embedding Refresh Cost
- **Indexed corpus:** `120,000` chunks × `450` tokens = **`54.0M` tokens**
- **Monthly refresh:** `2%` daily incremental delta (`32.4M` tokens) + quarterly full re-index amortized (`18.0M` tokens) = **`50.4M` tokens/month**
- **Monthly embedding refresh cost:** **`$1.01 / month`** (proving that LLM inference and reranking—not embedding generation—dominate RAG TCO).

### Stepped Fixed Infrastructure (Search + Vector + Redis Cache + Observability)
- `100,000` queries/mo: **`$1,200 / mo`** (HA baseline cluster)
- `1,000,000` queries/mo: **`$3,800 / mo`** (scaled replicas)
- `5,000,000` queries/mo: **`$11,500 / mo`** (multi-region HA)

---

## 2. Variable Cost Breakdown (USD per 1,000 Queries)

| Scenario | Routing & Cache Config | Embedding | Reranker | Tier-1 LLM | Tier-2 LLM | Verifier | **Variable Total** |
|---|---|---:|---:|---:|---:|---:|---:|
| **Base (Hybrid Router)** | 15% exact + 15% semantic cache; 75/25 T1/T2 | `$0.002` | `$0.425` | `$0.437` | `$2.428` | `$0.151` | **`$3.44`** |
| **Conservative** | 8% exact + 7% semantic cache; 50/50 T1/T2 | `$0.002` | `$0.460` | `$0.354` | `$5.897` | `$0.184` | **`$6.90`** |
| **All-Frontier Baseline** | 10% exact + 5% semantic cache; 0/100 T1/T2 | `$0.002` | `$0.450` | `$0.000` | `$11.794` | `$0.184` | **`$12.43`** |
| **Aggressive Optimization** | 25% exact + 20% semantic cache; 85/15 T1/T2 | `$0.002` | `$0.375` | `$0.389` | `$1.145` | `$0.119` | **`$2.03`** |

**Key Insight:** Combining a `30%` total cache hit rate with a `75/25` Tier-1/Tier-2 router cuts variable inference cost by **72.3%** versus an All-Frontier baseline (`$3.44` vs. `$12.43` per 1K queries) while keeping the verifier enabled on 100% of uncached answers.

---

## 3. Monthly Total Cost & Deflection ROI (100K / 1M / 5M Queries)

**Support Deflection Assumptions (Conservative, Illustrative):**
- Blended L1/L2 technical support ticket cost: **`$22.00` / ticket**
- Ticket-intent rate (queries that would otherwise escalate): **`1.0%`**
- Verified deflection rate: **`25%`** of ticket-intent queries
- Net tickets deflected: **`2.5` tickets per 1,000 queries** (`$55.00` gross savings / 1K queries)

| Scenario | Queries/Mo | Variable | Infra + Refresh | **Total Cost** | Blended / 1K | Tickets Deflected | Gross Savings | Net Savings | **ROI** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Base (Hybrid Router)** | 100,000 | `$344` | `$1,201` | **`$1,545`** | `$15.45` | 250 | `$5,500` | `$3,955` | **3.6x** |
| **Base (Hybrid Router)** | 1,000,000 | `$3,443` | `$3,801` | **`$7,244`** | `$7.24` | 2,500 | `$55,000` | `$47,756` | **7.6x** |
| **Base (Hybrid Router)** | 5,000,000 | `$17,217` | `$11,501` | **`$28,718`** | `$5.74` | 12,500 | `$275,000` | `$246,282` | **9.6x** |
| Conservative | 100,000 | `$690` | `$1,201` | **`$1,891`** | `$18.91` | 250 | `$5,500` | `$3,609` | 2.9x |
| Conservative | 1,000,000 | `$6,896` | `$3,801` | **`$10,698`** | `$10.70` | 2,500 | `$55,000` | `$44,302` | 5.1x |
| Conservative | 5,000,000 | `$34,482` | `$11,501` | **`$45,984`** | `$9.20` | 12,500 | `$275,000` | `$229,016` | 6.0x |
| All-Frontier Baseline | 100,000 | `$1,243` | `$1,201` | **`$2,444`** | `$24.44` | 250 | `$5,500` | `$3,056` | 2.2x |
| All-Frontier Baseline | 1,000,000 | `$12,430` | `$3,801` | **`$16,231`** | `$16.23` | 2,500 | `$55,000` | `$38,769` | 3.4x |
| All-Frontier Baseline | 5,000,000 | `$62,148` | `$11,501` | **`$73,649`** | `$14.73` | 12,500 | `$275,000` | `$201,351` | 3.7x |
| Aggressive Optimization | 100,000 | `$203` | `$1,201` | **`$1,404`** | `$14.04` | 250 | `$5,500` | `$4,096` | 3.9x |
| Aggressive Optimization | 1,000,000 | `$2,030` | `$3,801` | **`$5,831`** | `$5.83` | 2,500 | `$55,000` | `$49,169` | 9.4x |
| Aggressive Optimization | 5,000,000 | `$10,148` | `$11,501` | **`$21,649`** | `$4.33` | 12,500 | `$275,000` | `$253,351` | 12.7x |

*Note: Figures above exclude one-time build and ongoing engineering headcount. Even factoring in 2–3 FTEs amortized annually, 5M queries/mo pays back strictly on support deflection—before counting higher checkout/integration conversion from faster first-API-call times.*

---

## 4. Sensitivity Analysis: Blended Cost per 1K Queries at 1M/mo

Includes **`$3.80 / 1K`** fixed infrastructure + corpus refresh amortized at `1,000,000` queries/month:

| Tier-2 Share of LLM | 0% Cache | 15% Cache | 30% Cache | 45% Cache |
|---|---:|---:|---:|---:|
| **0% (Tier-1 only)** | `$5.35` | `$5.16` | `$4.96` | `$4.77` |
| **15%** | `$7.31` | `$6.82` | `$6.33` | `$5.84` |
| **25% (Base)** | `$8.61` | `$7.93` | **`$7.24`** | `$6.56` |
| **50%** | `$11.87` | `$10.70` | `$9.53` | `$8.35` |
| **100% (All-Frontier)** | `$18.39` | `$16.24` | `$14.09` | `$11.94` |

### Strategic Levers Ranked by Cost Impact
1. **Model routing (Tier-2 share):** Moving from 100% → 25% Tier-2 saves **`$6.85 / 1K`** at 30% cache (`$82,200/yr` at 1M/mo).
2. **Exact + semantic caching:** Moving from 0% → 30% cache saves **`$1.37 / 1K`** at 25% Tier-2 (`$16,440/yr` at 1M/mo)—and delivers near-zero TTFT latency on top FAQ queries.
3. **Embedding refresh optimization:** Negligible (`$1.01/mo`); prioritize **freshness and version accuracy** over shaving embedding tokens.

---

## 5. Reproducibility

Run the standalone Python model to inspect Markdown or JSON output:

```bash
python scripts/cost_model.py --format markdown
python scripts/cost_model.py --format json
```
