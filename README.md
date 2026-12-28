<div align="center">

# Stripe Docs Copilot

**Product strategy and hybrid RAG architecture for a citation-backed, version-aware developer documentation assistant.**

[![CI](https://github.com/iHarshalDawande/stripe-docs-ai-strategy/actions/workflows/ci.yml/badge.svg)](https://github.com/iHarshalDawande/stripe-docs-ai-strategy/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-0f766e?style=flat-square)
![Last Commit](https://img.shields.io/github/last-commit/iHarshalDawande/stripe-docs-ai-strategy?style=flat-square&color=1d4ed8)
![Hybrid RAG](https://img.shields.io/badge/Architecture-Hybrid%20RAG-0F766E?style=flat-square)
![Python Cost Model](https://img.shields.io/badge/Cost%20Model-Python%203-374151?style=flat-square)

[Scorecard](#executive-scorecard) · [RAG Architecture](#end-to-end-hybrid-rag--guardrail-architecture) · [Cost Model](#reproduce-the-cost-model) · [Interactive Deck](deck/index.html)

</div>

<br/>

<details>
<summary><strong>Framing, trade-offs & methodology</strong></summary>

<br/>

- **Independent concept note:** Not affiliated with Stripe, Inc. All traffic, latency, cost, and deflection figures are clearly labeled illustrative estimates reproduced by [`scripts/cost_model.py`](scripts/cost_model.py).
- **Key trade-off:** Generic docs chatbots optimize for fluency and fail on pinned API versions. This architecture pairs a **Hybrid build (`4.63 / 5.00`)** with OpenAPI AST verification, semantic caching, and model routing — cutting variable cost by **72.3%** vs. all-frontier LLMs while targeting `≥ 95%` citation precision.
- **What's next:** An offline golden-set evaluation harness before staged A/B rollout.

</details>

## Executive Summary

Stripe’s documentation is a core competitive moat, yet integrating payments across **pinned API versions**, **7+ official SDK languages**, and **multi-step webhooks and state machines** still creates measurable friction for developers. A generic chatbot strapped onto docs fails fast: it hallucinates deprecated parameters, mixes SDK versions, leaks ungrounded code snippets, and erodes trust where a single wrong parameter breaks live checkout or compliance.

**Proposal:** Build a **Grounded Docs Copilot**—a hybrid RAG (Retrieval-Augmented Generation) integration assistant engineered specifically for version-sensitive API documentation. Instead of optimizing for chatty fluency, it optimizes for **citation fidelity, version accuracy, fast fail-closed abstention, and copy-pasteable SDK correctness**.

### Executive Scorecard

| Dimension | Recommended Target / Result | Baseline / Alternative | Source |
|---|---|---|---|
| **Build vs. Buy Score** | **4.63 / 5.00** (Hybrid: build moat, buy infra) | 4.08 Full Build · 3.13 Full Buy · 2.50 LLM Only | [03 — Build vs. Buy](docs/03-build-vs-buy.md) |
| **Variable Cost / 1K Queries** | **$3.44 / 1K** (Base Hybrid Router, 30% cache) | $12.43 / 1K All-Frontier (**-72.3% reduction**) | [04 — Unit Economics](docs/04-unit-economics.md) |
| **Blended Cost at 1M / mo** | **$7,244 / mo** ($7.24 / 1K blended) | $16,231 / mo All-Frontier ($16.23 / 1K) | [scripts/cost_model.py](scripts/cost_model.py) |
| **Support Deflection ROI (1M / mo)** | **7.6x ROI** ($55,000 gross savings, 2,500 tickets) | 3.4x ROI All-Frontier (illustrative) | [04 — Unit Economics](docs/04-unit-economics.md) |
| **Citation Precision Gate** | **≥ 95%** (release blocker) | ≤ 0.5% hallucinated-parameter ceiling | [01 — Problem & Metrics](docs/01-problem-and-metrics.md) |
| **Latency & Safety Gates** | **TTFT ≤ 1.2s · p95 ≤ 4.0s · 0 secret leaks** | Auto-fallback to classic search on error > 2% | [02 — RAG Architecture](docs/02-rag-architecture.md) |

---

## End-to-End Hybrid RAG & Guardrail Architecture

```mermaid
flowchart LR
    %% Left-to-right online serving flow highlighting hard security and verification gates
    Q["Developer Query + api_version + lang"] --> G["PII, Secret & Injection Gate"]
    G --> C{"Exact & Semantic Cache"}
    C -- "Hit (~30%)" --> R["Cited Answer + Pinned Version Badge"]
    C -- "Miss (~70%)" --> RET["Hybrid Retrieval: BM25 + Vector"]
    RET --> RK["Cross-Encoder Reranker (Top 25 to 6)"]
    RK --> RT{"Complexity Router"}
    RT -- "75% Lookup / Snippet" --> T1["Tier-1 Fast LLM"]
    RT -- "25% Multi-Step / Diff" --> T2["Tier-2 Frontier LLM"]
    T1 --> V{"OpenAPI AST & NLI Verifier"}
    T2 --> V
    V -- "Score >= 0.82 & Valid Params" --> R
    V -- "Unverified / Unknown Param" --> AB["Safe Abstention + Direct Doc Links"]
    R --> FB["Telemetry & Golden Eval Loop"]
    AB --> FB
```

## Ingestion & Version-Aware Indexing Pipeline

```mermaid
flowchart TD
    %% Separate source parsers feed typed, version-pinned chunks before dual indexing and CI gating
    MDX["Markdown & MDX Guides"] --> PARSE["Structure-Aware Semantic Chunker"]
    OAI["OpenAPI Specs (Per API Version)"] --> PARSE
    SDK["Official SDK Repos & Changelogs"] --> PARSE
    PARSE --> META["Metadata Tagger (api_version, language, deprecated)"]
    META --> BM25["BM25 Lexical Index (Exact Params & Error Codes)"]
    META --> VEC["Dense Vector Index (Semantic Workflows)"]
    BM25 --> SNAP["Immutable Index Snapshot + Atomic Alias Swap"]
    VEC --> SNAP
    SNAP --> EVAL["Nightly Golden Eval Regression Gate (500 Queries)"]
    EVAL -- "Pass: Precision >= 95%" --> PROD["Promote to Serving Cluster"]
    EVAL -- "Fail: Any Regression" --> BLOCK["Block Promotion & Alert Docs Eng"]
```

---

## Navigation Index

| Artifact | Purpose |
|---|---|
| [01 — Problem, Personas & Metrics](docs/01-problem-and-metrics.md) | Developer DX friction, target personas, VISR North Star & guardrail metrics, 18-week rollout & A/B test plan |
| [02 — RAG System Architecture](docs/02-rag-architecture.md) | Doc/OpenAPI/SDK chunking, version-aware indexing, hybrid retrieval, verification & abstention, security guardrails, eval loop |
| [03 — Build vs. Buy Evaluation](docs/03-build-vs-buy.md) | Weighted scoring matrix comparing Full Build, Hosted RAG SaaS, General LLM APIs, and Hybrid architecture |
| [04 — Unit Economics & ROI](docs/04-unit-economics.md) | Token budgets, caching, model routing, monthly cost at 100K/1M/5M queries, sensitivity grid, and deflection ROI |
| [scripts/cost_model.py](scripts/cost_model.py) | Zero-dependency Python 3 script reproducing every cost table and sensitivity scenario |
| [deck/index.html](deck/index.html) | Standalone 10-slide daylight-editorial deck with inline SVG charts, keyboard nav, and print-to-PDF support |

---

## Reproducing the Cost Model

Requires Python 3.9+ (standard library only):

```bash
python scripts/cost_model.py --format markdown
python scripts/cost_model.py --format json
```

### Verified Cost Snapshot (Illustrative Base Case — Hybrid Router)

- **Variable cost per 1K queries:** `$3.44` (`$0.002` embeddings, `$0.425` reranker, `$0.437` Tier-1 LLM, `$2.428` Tier-2 LLM, `$0.151` verifier)
- **Monthly total cost (100K / 1M / 5M queries):** `$1,545` (`$15.45/1K`) / `$7,244` (`$7.24/1K`) / `$28,718` (`$5.74/1K`)
- **Corpus embedding refresh (54.0M corpus tokens, 50.4M tokens/mo delta):** `$1.01/mo`
- **Deflection ROI at 1M queries/mo (illustrative):** `2,500` tickets deflected × `$22.00` = `$55,000` gross savings (`$47,756` net savings, **7.6x ROI**)

---

<div align="center">
  <a href="https://github.com/iHarshalDawande">
    <img src="./assets/hrshl-mark.png" alt="hrshl." width="110" />
  </a>
  <br/>
  <sub>Built by <a href="https://github.com/iHarshalDawande">Harshal Dawande</a> · <a href="https://github.com/iHarshalDawande/portfolio-showcase-site">Portfolio</a> · MIT License</sub>
</div>
