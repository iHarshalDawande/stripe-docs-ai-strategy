#!/usr/bin/env python3
"""
Unit economics and sensitivity model for an AI-powered developer
documentation assistant (Stripe Docs Copilot concept note).

Zero external dependencies (Python 3.9+ stdlib only).
All pricing and deflection assumptions are illustrative estimates.

Usage:
    python scripts/cost_model.py
    python scripts/cost_model.py --format json
    python scripts/cost_model.py --format markdown
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from typing import Dict, List


# ---------------------------------------------------------------------------
# Illustrative Public-Tier Rate Card (USD per 1M tokens)
# ---------------------------------------------------------------------------
TIER1_INPUT_PER_1M = 0.15       # Fast / small model (e.g., GPT-4o-mini / Flash class)
TIER1_OUTPUT_PER_1M = 0.60
TIER2_INPUT_PER_1M = 2.50       # Frontier / reasoning model (e.g., GPT-4o / Sonnet class)
TIER2_OUTPUT_PER_1M = 10.00
EMBEDDING_PER_1M = 0.02
CACHED_INPUT_DISCOUNT = 0.50    # 50% discount on cached system prompt / schema tokens

# Reranker API / self-hosted cross-encoder amortized cost per exact-cache-miss query
RERANKER_COST_PER_QUERY = 0.0005

# ---------------------------------------------------------------------------
# Token Budget (per uncached query)
# ---------------------------------------------------------------------------
SYSTEM_PROMPT_TOKENS = 700      # Guardrails + citation rules + output schema (cached)
CONTEXT_TOKENS = 2_700          # 6 chunks x ~450 tokens (docs + OpenAPI + SDK)
USER_QUERY_TOKENS = 300         # Prompt + lightweight turn history
OUTPUT_TOKENS = 550             # Grounded answer + code snippet + citations
EMBEDDING_QUERY_TOKENS = 120

# Citation verification pass (Tier 1 entailment check on uncached answers)
VERIFIER_INPUT_TOKENS = 1_200
VERIFIER_OUTPUT_TOKENS = 60

# ---------------------------------------------------------------------------
# Corpus & Incremental Embedding Refresh (monthly)
# ---------------------------------------------------------------------------
CORPUS_CHUNKS = 120_000
AVG_CHUNK_TOKENS = 450
DAILY_DELTA_FRACTION = 0.02     # 2% of corpus updated daily (docs + OpenAPI + SDKs)
DAYS_PER_MONTH = 30
QUARTERLY_FULL_REINDEX_MONTHLY_FACTOR = 1.0 / 3.0

# Fixed / stepped search + vector + cache + observability infra (USD / month)
INFRA_BY_VOLUME: Dict[int, float] = {
    100_000: 1_200.0,
    1_000_000: 3_800.0,
    5_000_000: 11_500.0,
}

# ---------------------------------------------------------------------------
# Support Deflection Assumptions (Illustrative)
# ---------------------------------------------------------------------------
TICKET_COST_USD = 22.00         # Blended L1/L2 technical support ticket cost
TICKET_INTENT_RATE = 0.010      # 1.0% of queries would otherwise open a ticket
DEFLECTION_SUCCESS_RATE = 0.25  # 25% of those tickets deflected with verified answers
# Net deflected tickets = 0.010 * 0.25 = 0.0025 (2.5 tickets per 1,000 queries)


@dataclass(frozen=True)
class Scenario:
    name: str
    exact_cache_rate: float
    semantic_cache_rate: float
    tier2_share_of_llm: float
    enable_verifier: bool = True
    description: str = ""

    @property
    def total_cache_rate(self) -> float:
        return min(1.0, self.exact_cache_rate + self.semantic_cache_rate)

    @property
    def llm_share(self) -> float:
        return max(0.0, 1.0 - self.total_cache_rate)


SCENARIOS: List[Scenario] = [
    Scenario(
        name="Base (Hybrid Router)",
        exact_cache_rate=0.15,
        semantic_cache_rate=0.15,
        tier2_share_of_llm=0.25,
        description="15% exact + 15% semantic cache; 75% Tier-1 / 25% Tier-2 routing",
    ),
    Scenario(
        name="Conservative",
        exact_cache_rate=0.08,
        semantic_cache_rate=0.07,
        tier2_share_of_llm=0.50,
        description="15% total cache; 50% Tier-1 / 50% Tier-2 routing",
    ),
    Scenario(
        name="All-Frontier Baseline",
        exact_cache_rate=0.10,
        semantic_cache_rate=0.05,
        tier2_share_of_llm=1.00,
        description="15% total cache; 100% Tier-2 (no model routing)",
    ),
    Scenario(
        name="Aggressive Optimization",
        exact_cache_rate=0.25,
        semantic_cache_rate=0.20,
        tier2_share_of_llm=0.15,
        description="45% total cache; 85% Tier-1 / 15% Tier-2 routing",
    ),
]


def monthly_corpus_embedding_cost() -> Dict[str, float]:
    corpus_tokens = CORPUS_CHUNKS * AVG_CHUNK_TOKENS
    daily_delta_tokens = corpus_tokens * DAILY_DELTA_FRACTION * DAYS_PER_MONTH
    reindex_tokens = corpus_tokens * QUARTERLY_FULL_REINDEX_MONTHLY_FACTOR
    total_tokens = daily_delta_tokens + reindex_tokens
    return {
        "corpus_tokens_m": round(corpus_tokens / 1e6, 2),
        "monthly_refresh_tokens_m": round(total_tokens / 1e6, 2),
        "monthly_refresh_cost_usd": round((total_tokens / 1e6) * EMBEDDING_PER_1M, 2),
    }


def single_llm_call_cost(input_per_1m: float, output_per_1m: float) -> float:
    cached_in = SYSTEM_PROMPT_TOKENS * input_per_1m * (1.0 - CACHED_INPUT_DISCOUNT)
    uncached_in = (CONTEXT_TOKENS + USER_QUERY_TOKENS) * input_per_1m
    out_cost = OUTPUT_TOKENS * output_per_1m
    return (cached_in + uncached_in + out_cost) / 1e6


def verifier_call_cost() -> float:
    return (
        VERIFIER_INPUT_TOKENS * TIER1_INPUT_PER_1M
        + VERIFIER_OUTPUT_TOKENS * TIER1_OUTPUT_PER_1M
    ) / 1e6


def variable_cost_breakdown(scenario: Scenario) -> Dict[str, float]:
    exact_miss_rate = 1.0 - scenario.exact_cache_rate
    llm_rate = scenario.llm_share
    t1_rate = llm_rate * (1.0 - scenario.tier2_share_of_llm)
    t2_rate = llm_rate * scenario.tier2_share_of_llm

    emb_per_q = exact_miss_rate * (EMBEDDING_QUERY_TOKENS / 1e6) * EMBEDDING_PER_1M
    rerank_per_q = exact_miss_rate * RERANKER_COST_PER_QUERY
    t1_per_q = t1_rate * single_llm_call_cost(TIER1_INPUT_PER_1M, TIER1_OUTPUT_PER_1M)
    t2_per_q = t2_rate * single_llm_call_cost(TIER2_INPUT_PER_1M, TIER2_OUTPUT_PER_1M)
    ver_per_q = llm_rate * verifier_call_cost() if scenario.enable_verifier else 0.0

    total_per_q = emb_per_q + rerank_per_q + t1_per_q + t2_per_q + ver_per_q
    return {
        "embedding_per_1k": round(emb_per_q * 1000, 4),
        "reranker_per_1k": round(rerank_per_q * 1000, 4),
        "tier1_llm_per_1k": round(t1_per_q * 1000, 4),
        "tier2_llm_per_1k": round(t2_per_q * 1000, 4),
        "verifier_per_1k": round(ver_per_q * 1000, 4),
        "variable_total_per_1k": round(total_per_q * 1000, 4),
    }


def evaluate_volume(scenario: Scenario, monthly_queries: int) -> Dict[str, float]:
    breakdown = variable_cost_breakdown(scenario)
    refresh = monthly_corpus_embedding_cost()["monthly_refresh_cost_usd"]
    infra = INFRA_BY_VOLUME[monthly_queries]
    variable_monthly = (breakdown["variable_total_per_1k"] / 1000.0) * monthly_queries
    total_monthly = variable_monthly + infra + refresh
    blended_per_1k = (total_monthly / monthly_queries) * 1000.0

    deflected_tickets = monthly_queries * TICKET_INTENT_RATE * DEFLECTION_SUCCESS_RATE
    gross_savings = deflected_tickets * TICKET_COST_USD
    net_savings = gross_savings - total_monthly
    roi_multiple = gross_savings / total_monthly if total_monthly > 0 else 0.0

    return {
        "monthly_queries": monthly_queries,
        "variable_monthly_usd": round(variable_monthly, 2),
        "infra_monthly_usd": round(infra, 2),
        "refresh_monthly_usd": round(refresh, 2),
        "total_monthly_usd": round(total_monthly, 2),
        "blended_cost_per_1k_usd": round(blended_per_1k, 2),
        "deflected_tickets": round(deflected_tickets, 1),
        "gross_support_savings_usd": round(gross_savings, 2),
        "net_savings_usd": round(net_savings, 2),
        "roi_multiple": round(roi_multiple, 2),
    }


def sensitivity_grid(monthly_queries: int = 1_000_000) -> Dict[str, object]:
    cache_rates = [0.00, 0.15, 0.30, 0.45]
    tier2_shares = [0.00, 0.15, 0.25, 0.50, 1.00]
    refresh = monthly_corpus_embedding_cost()["monthly_refresh_cost_usd"]
    infra = INFRA_BY_VOLUME[monthly_queries]
    fixed_per_1k = ((infra + refresh) / monthly_queries) * 1000.0

    rows = []
    for t2 in tier2_shares:
        row = {"tier2_share_pct": int(t2 * 100), "values_per_1k_usd": {}}
        for c in cache_rates:
            sc = Scenario(
                name="grid",
                exact_cache_rate=c * 0.5,
                semantic_cache_rate=c * 0.5,
                tier2_share_of_llm=t2,
            )
            var_1k = variable_cost_breakdown(sc)["variable_total_per_1k"]
            row["values_per_1k_usd"][f"{int(c * 100)}%"] = round(var_1k + fixed_per_1k, 2)
        rows.append(row)
    return {
        "volume": monthly_queries,
        "fixed_per_1k_usd": round(fixed_per_1k, 2),
        "cache_rates_pct": [int(c * 100) for c in cache_rates],
        "rows": rows,
    }


def build_report() -> Dict[str, object]:
    volumes = sorted(INFRA_BY_VOLUME.keys())
    return {
        "meta": {
            "note": "Illustrative estimates only; not actual Stripe internal metrics or vendor quotes.",
            "tier1_call_cost_usd": round(single_llm_call_cost(TIER1_INPUT_PER_1M, TIER1_OUTPUT_PER_1M), 6),
            "tier2_call_cost_usd": round(single_llm_call_cost(TIER2_INPUT_PER_1M, TIER2_OUTPUT_PER_1M), 6),
            "verifier_call_cost_usd": round(verifier_call_cost(), 6),
            "ticket_cost_usd": TICKET_COST_USD,
            "net_deflection_per_1k_queries": round(TICKET_INTENT_RATE * DEFLECTION_SUCCESS_RATE * 1000, 2),
            "gross_savings_per_1k_queries_usd": round(
                TICKET_INTENT_RATE * DEFLECTION_SUCCESS_RATE * 1000 * TICKET_COST_USD, 2
            ),
        },
        "corpus_refresh": monthly_corpus_embedding_cost(),
        "scenarios": [
            {
                "name": sc.name,
                "description": sc.description,
                "total_cache_pct": int(sc.total_cache_rate * 100),
                "tier2_share_pct": int(sc.tier2_share_of_llm * 100),
                "variable_breakdown_per_1k_usd": variable_cost_breakdown(sc),
                "volumes": [evaluate_volume(sc, v) for v in volumes],
            }
            for sc in SCENARIOS
        ],
        "sensitivity_1m": sensitivity_grid(1_000_000),
    }


def render_markdown(report: Dict[str, object]) -> str:
    lines: List[str] = []
    meta = report["meta"]
    refresh = report["corpus_refresh"]
    lines.append("# Stripe Docs AI Assistant — Unit Economics Output (Illustrative)")
    lines.append("")
    lines.append(f"> {meta['note']}")
    lines.append("")
    lines.append("## Per-Call Unit Costs & Corpus Refresh")
    lines.append(f"- Tier-1 LLM call (3,700 in w/ 700 cached, 550 out): `${meta['tier1_call_cost_usd']:.6f}`")
    lines.append(f"- Tier-2 LLM call (3,700 in w/ 700 cached, 550 out): `${meta['tier2_call_cost_usd']:.6f}`")
    lines.append(f"- Citation verifier call (1,200 in, 60 out, Tier-1): `${meta['verifier_call_cost_usd']:.6f}`")
    lines.append(
        f"- Corpus embedding refresh ({refresh['corpus_tokens_m']}M corpus, "
        f"{refresh['monthly_refresh_tokens_m']}M tokens/mo): `${refresh['monthly_refresh_cost_usd']:.2f}/mo`"
    )
    lines.append(
        f"- Support deflection baseline: `{meta['net_deflection_per_1k_queries']}` tickets / 1K queries "
        f"× `${meta['ticket_cost_usd']:.2f}` = `${meta['gross_savings_per_1k_queries_usd']:.2f}` / 1K queries"
    )
    lines.append("")
    lines.append("## Variable Cost Breakdown (USD per 1,000 Queries)")
    lines.append("| Scenario | Embedding | Reranker | Tier-1 LLM | Tier-2 LLM | Verifier | Variable Total |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for sc in report["scenarios"]:
        b = sc["variable_breakdown_per_1k_usd"]
        lines.append(
            f"| {sc['name']} | ${b['embedding_per_1k']:.3f} | ${b['reranker_per_1k']:.3f} "
            f"| ${b['tier1_llm_per_1k']:.3f} | ${b['tier2_llm_per_1k']:.3f} "
            f"| ${b['verifier_per_1k']:.3f} | **${b['variable_total_per_1k']:.2f}** |"
        )
    lines.append("")
    lines.append("## Monthly Total Cost & Deflection ROI")
    lines.append("| Scenario | Queries/Mo | Variable | Infra + Refresh | Total Cost | Blended / 1K | Tickets Deflected | Gross Savings | Net Savings | ROI |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for sc in report["scenarios"]:
        for v in sc["volumes"]:
            infra_ref = v["infra_monthly_usd"] + v["refresh_monthly_usd"]
            lines.append(
                f"| {sc['name']} | {v['monthly_queries']:,} | ${v['variable_monthly_usd']:,.0f} "
                f"| ${infra_ref:,.0f} | **${v['total_monthly_usd']:,.0f}** | ${v['blended_cost_per_1k_usd']:.2f} "
                f"| {v['deflected_tickets']:,.0f} | ${v['gross_support_savings_usd']:,.0f} "
                f"| ${v['net_savings_usd']:,.0f} | {v['roi_multiple']:.1f}x |"
            )
    lines.append("")
    sens = report["sensitivity_1m"]
    headers = " | ".join(f"{c}% Cache" for c in sens["cache_rates_pct"])
    sep = " | ".join("---:" for _ in sens["cache_rates_pct"])
    lines.append(f"## Sensitivity: Blended Cost per 1K Queries at 1M/mo (incl. ${sens['fixed_per_1k_usd']:.2f}/1K fixed infra)")
    lines.append(f"| Tier-2 Share of LLM | {headers} |")
    lines.append(f"|---|{sep}|")
    for row in sens["rows"]:
        vals = " | ".join(f"${row['values_per_1k_usd'][f'{c}%']:.2f}" for c in sens["cache_rates_pct"])
        lines.append(f"| {row['tier2_share_pct']}% | {vals} |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Stripe Docs AI Assistant Unit Economics Model")
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    args = parser.parse_args()
    report = build_report()
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_markdown(report))


if __name__ == "__main__":
    main()
