# 03 — Build vs. Buy vs. Hybrid Evaluation

A strategic PM decision is knowing **what constitutes Stripe’s core moat** (build) versus **undifferentiated commodity plumbing** (buy).

---

## 1. Strategic Options Evaluated

1. **Full Build (In-House End-to-End):** Self-hosted open-weights LLMs (vLLM on GPU clusters), self-hosted vector DB (pgvector/Qdrant/OpenSearch), custom chunking, routing, verifier, and eval harness.
2. **Full Buy (Turnkey Hosted RAG / Docs-AI Vendor):** Drop-in third-party docs chatbot SaaS managing crawling, chunking, embeddings, retrieval, prompting, and UI widget.
3. **General LLM API Only (Minimal Wrapper):** Send user question + naively scraped docs or rely on LLM parametric memory / built-in web search without a curated versioned index or verifier.
4. **Hybrid (Recommended):** **Buy** managed hybrid search/vector infra + commercial LLM APIs (zero-retention enterprise tier); **build** structure-aware doc/OpenAPI/SDK ingestion, version-isolation rules, model router, OpenAPI/citation verifier, guardrails, and golden eval harness in-house.

---

## 2. Weighted Scoring Matrix

Scores range from **1 (Weak)** to **5 (Strong)**. Weights reflect Stripe’s domain constraints where a hallucinated payment parameter is far more costly than marginal infrastructure savings.

| Evaluation Dimension | Weight | Full Build (In-House) | Full Buy (Hosted SaaS) | General LLM API Only | **Hybrid (Recommended)** |
|---|---:|---:|---:|---:|---:|
| **Citation Fidelity & Anti-Hallucination** | 25% | 4.5 | 2.5 | 1.5 | **5.0** |
| **API Version & SDK Control** | 20% | 5.0 | 2.0 | 1.0 | **5.0** |
| **Security, Privacy & Compliance** | 20% | 5.0 | 3.0 | 3.0 | **4.5** |
| **Latency (TTFT & Total p95)** | 15% | 4.0 | 4.0 | 2.5 | **4.5** |
| **3-Year TCO (Infra + Eng Headcount)** | 10% | 2.0 | 4.0 | 4.5 | **4.0** |
| **Time-to-Market (MVP → Beta)** | 10% | 1.5 | 5.0 | 5.0 | **4.0** |
| **Weighted Score** | **100%** | **4.08** | **3.13** | **2.50** | **4.63** |

*Every weighted total equals `Σ (score × weight)` rounded to two decimals.*

---

## 3. Dimension-by-Dimension Trade-Offs

### Why NOT Full Buy (Turnkey Docs Chatbot SaaS)?
- **Opaque crawling & chunking:** External crawlers flatten MDX tabs, split OpenAPI enums mid-object, and struggle to bind a parameter to its exact `api_version` date.
- **No deterministic OpenAPI verifier:** Turnkey vendors rely on prompt-level instructions ("only cite context") rather than validating generated code snippets against the live versioned OpenAPI schema.
- **Vendor lock-in on evals & telemetry:** Developer query traces and citation failures become trapped inside a vendor dashboard rather than integrated into Stripe’s docs CI pipeline.

### Why NOT Full Build (Self-Hosted GPUs)?
- **Unnecessary ops burden:** GPU autoscaling, KV-cache tuning, and open-weights quantization require a dedicated ML-infra team for marginal gains on public documentation Q&A.
- **Slow time-to-market:** Delays closed beta by 2–3 quarters while frontier API prices continue dropping rapidly.
- **Quality gap on complex synthesis:** Multi-step Connect/Billing architectural questions still benefit disproportionately from Tier-2 frontier reasoning models.

### Why NOT General LLM API Only?
- **Unacceptable hallucination risk:** Parametric memory lags Stripe’s rapid API releases and blends outdated v2/v3 patterns with current specs.
- **High cost & latency:** No semantic caching, no version-scoped retrieval, and no Tier-1/Tier-2 routing (see [04 — Unit Economics](04-unit-economics.md) where All-Frontier costs **3.6×** more variable cost than Hybrid Router).

---

## 4. Recommended Architecture Split (Hybrid)

| Layer | Decision | Justification |
|---|---|---|
| **Doc / OpenAPI / SDK Ingestion & Chunking** | **BUILD** | Direct access to source MDX, OpenAPI AST, and SDK repos—core accuracy advantage |
| **Hybrid Vector + BM25 Index** | **BUY** (Managed cloud service) | Commodity HA scaling, atomic alias swaps, low ops overhead |
| **Cross-Encoder Reranker** | **BUY** (Managed API initially; revisit self-host at >5M QPS) | Fast iteration with clear upgrade path if latency/cost requires |
| **Semantic Cache (Redis)** | **BUY** (Managed Redis/Valkey) | Battle-tested sub-10ms cache layer |
| **LLM Inference (Tier-1 & Tier-2)** | **BUY** (Multi-provider enterprise API, zero-retention) | Best price/quality frontier; provider-agnostic adapter prevents single-vendor lock-in |
| **OpenAPI Param Verifier & Guardrails** | **BUILD** | Unique Stripe moat—deterministic check no generic vendor offers |
| **Golden Eval Suite & Docs CI Gate** | **BUILD** | Keeps quality tied directly to docs/API release engineering |

### Exit & Evolution Triggers
Re-evaluate self-hosting Tier-1 / reranker models **only if**:
1. Monthly query volume exceeds **10M queries/mo** and self-hosting cuts blended variable cost by **≥ 40%** net of SRE cost, **or**
2. Regulatory/data-residency requirements mandate sovereign on-prem inference for specific enterprise regions.
