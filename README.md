# AI-Powered Developer Documentation Assistant for Stripe

> **Portfolio Concept Note — Independent Product Strategy Case Study**
> This repository is an independent product strategy and AI systems architecture concept note created for portfolio demonstration. It is not affiliated with Stripe, Inc., and is **not** a course submission. All cost, traffic, latency, and support-deflection figures are clearly labeled illustrative estimates.

## Executive Summary

Stripe’s documentation is a core competitive moat, yet integrating payments across **pinned API versions**, **7+ official SDK languages**, and **multi-step webhooks/state machines** still creates measurable friction for developers. A generic chatbot strapped onto docs fails developers fast: it hallucinates deprecated parameters, mixes SDK versions, leaks ungrounded code snippets, and erodes trust in a domain where a single wrong parameter breaks checkout or compliance.

**Proposal:** Build a **Grounded Docs Copilot**—a hybrid RAG (Retrieval-Augmented Generation) integration assistant engineered specifically for version-sensitive API documentation. Instead of optimizing for chatty fluency, the assistant optimizes for **citation fidelity, version accuracy, fast abstention, and copy-pasteable SDK correctness**.

### Headline Strategic Recommendations

| Decision Area | Recommendation | Rationale |
|---|---|---|
| **Product Wedge** | Launch inside Docs Search (`Cmd+K`) + API Reference side panel first; defer IDE extensions | Captures highest-intent integration moments with lower surface area and cleaner attribution |
| **Architecture** | Hybrid BM25 + dense vector retrieval, strict metadata filtering (`api_version`, `language`, `product`), AST/OpenAPI parameter verifier, and abstention gate | Eliminates cross-version hallucinations and ungrounded parameter inventions |
| **Build vs. Buy** | **Hybrid strategy**: Buy managed vector/search + frontier LLM APIs; **build** chunking, version indexing, router, verifier, and eval harness in-house | Protects Stripe’s core differentiator (accuracy & version control) without running custom GPU clusters |
| **Model Economics** | Exact + semantic caching (30% combined hit rate) + 75/25 Tier-1/Tier-2 model routing | Cuts variable LLM cost by **72%** vs. all-frontier baseline (**$3.44** vs. **$12.43** per 1K queries) |
| **Business Case** | Illustrative **7.6x ROI** at 1M queries/mo ($7,244 total cost vs. $55,000 support-ticket deflection) | Conservative 0.25% net deflection assumption; upside from faster first-API-call activation |

---

## High-Level RAG Architecture

```mermaid
flowchart LR
    U[Developer Query\n+ Context: api_version, lang] --> G[Input Guardrails\nPII / Secret Scrub\nInjection Check]
    G --> C{Exact & Semantic\nCache}
    C -- Hit (~30%) --> R[Grounded Response\n+ Citations]
    C -- Miss (~70%) --> RET[Hybrid Retrieval\nBM25 + Dense Vector\nMetadata Filters]
    RET --> RK[Cross-Encoder\nReranker Top 25 → 6]
    RK --> RT{Complexity\nRouter}
    RT -- 75% Simple/Lookup --> T1[Tier-1 Fast LLM\nGPT-4o-mini / Flash class]
    RT -- 25% Multi-step/Debug --> T2[Tier-2 Frontier LLM\nGPT-4o / Sonnet class]
    T1 --> V[Citation Verifier &\nOpenAPI Param Check]
    T2 --> V
    V -- Grounded --> R
    V -- Low Confidence --> AB[Safe Abstention +\nDirect Doc Links]
    R --> FB[Feedback & Offline\nGolden Eval Loop]
```

---

## Navigation Index

| Artifact | Purpose |
|---|---|
| [01 — Problem, Personas & Metrics](docs/01-problem-and-metrics.md) | Developer DX friction, target personas, North Star & guardrail metrics, phased rollout & A/B test plan |
| [02 — RAG System Architecture](docs/02-rag-architecture.md) | Doc/OpenAPI/SDK chunking, version-aware indexing, hybrid retrieval, verification & abstention, security guardrails, eval loop |
| [03 — Build vs. Buy Evaluation](docs/03-build-vs-buy.md) | Weighted scoring matrix comparing In-House, Hosted RAG Vendors, General LLM APIs, and Hybrid architecture |
| [04 — Unit Economics & ROI](docs/04-unit-economics.md) | Token budgets, caching, model routing, monthly cost at 100K/1M/5M queries, sensitivity table, and deflection ROI |
| [scripts/cost_model.py](scripts/cost_model.py) | Zero-dependency Python 3 script reproducing every cost table and sensitivity scenario |
| [deck/index.html](deck/index.html) | Standalone interactive daylight-editorial concept-note slide deck (keyboard navigation, zero external dependencies) |

---

## Reproducing the Cost Model

Requires Python 3.9+ (standard library only):

```bash
python scripts/cost_model.py --format markdown
python scripts/cost_model.py --format json
```

### Key Snapshot (Illustrative Base Case — Hybrid Router)

- **Variable cost per 1K queries:** `$3.44` (`$0.002` embeddings, `$0.425` reranker, `$0.437` Tier-1 LLM, `$2.428` Tier-2 LLM, `$0.151` verifier)
- **Blended cost at 100K / 1M / 5M queries/mo:** `$1,545` (`$15.45/1K`) / `$7,244` (`$7.24/1K`) / `$28,718` (`$5.74/1K`)
- **Corpus embedding refresh (54M tokens, incremental delta + quarterly re-index):** `$1.01/mo`
- **Deflection ROI at 1M queries/mo (illustrative):** `2,500` tickets deflected × `$22.00` = `$55,000` gross savings (`$47,756` net savings, **7.6x ROI**)

See [docs/04-unit-economics.md](docs/04-unit-economics.md) for full assumptions and sensitivity bands.
