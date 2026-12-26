# 02 — RAG System Architecture

The defining requirement for a Stripe Docs Copilot is **not** conversational elegance—it is **deterministic grounding against pinned API specs and versioned SDKs**. A standard “split markdown every 500 tokens → cosine similarity → prompt LLM” pipeline breaks down immediately on OpenAPI specs, code tabs, and breaking API version diffs.

---

## 1. End-to-End Component Architecture

```mermaid
flowchart TB
    subgraph Ingestion ["Offline & Incremental Ingestion Pipeline"]
        S1[Markdown / MDX Guides] --> P[Structure-Aware Parser\nAST + Heading Tree]
        S2[OpenAPI Specs\nPer API Version] --> P
        S3[Official SDK Repos\n& Changelog Diffs] --> P
        P --> CH[Typed Chunk Builder\n~450 tok + Parent Context]
        CH --> EMB[Embedding Service\nDense Vectors]
        CH --> LEX[BM25 Lexical Index\nExact Endpoints & Error Codes]
        EMB --> VDB[(Hybrid Vector +\nMetadata Store)]
        LEX --> VDB
    end

    subgraph Serving ["Online Query Path (TTFT ≤ 1.2s, Total p95 ≤ 4.0s)"]
        Q[Developer Query\napi_version, sdk_lang, page_ctx] --> IG[Input Guardrail Layer\nSecret Redaction + Injection Filter]
        IG --> EC{Exact & Semantic\nCache - Redis}
        EC -- Hit --> RESP[Response Formatter\nCopy-Paste Code + Citations]
        EC -- Miss --> QR[Query Rewriter &\nIntent Classifier]
        QR --> HYB[Hybrid Retrieval\nMetadata-Filtered BM25 + Vector]
        HYB --> RRF[Reciprocal Rank Fusion\nTop 100 → Top 25]
        RRF --> CE[Cross-Encoder Reranker\nTop 25 → Top 6 Chunks]
        CE --> RT{Complexity Router}
        RT -- Simple Lookup 75% --> T1[Tier-1 Fast LLM]
        RT -- Multi-Step / Diff 25% --> T2[Tier-2 Frontier LLM]
        T1 --> VER[Dual Verifier:\n1. OpenAPI Param Check\n2. Tier-1 Citation Entailment]
        T2 --> VER
        VER -- Score ≥ τ --> RESP
        VER -- Score < τ --> ABS[Safe Abstention:\nExplicit Gap + Doc Links]
    end

    VDB --> HYB
    RESP --> LOG[Telemetry, Feedback\n& Golden Eval Queue]
    ABS --> LOG
```

---

## 2. Ingestion & Chunking Strategy (Doc / OpenAPI / SDK)

Different source types have different atomic meaning units, so they must **not** share a naive fixed-character splitter:

| Source Corpus | Atomic Chunk Unit | Target Size | Critical Metadata Attached |
|---|---|---|---|
| **Conceptual Guides (MDX)** | Section node preserving parent `H1 > H2 > H3` breadcrumb + callout boxes | 350–550 tokens | `doc_type=guide`, `product`, `url`, `anchor`, `last_updated`, `region_availability` |
| **OpenAPI Specifications** | Single endpoint+method **or** single nested object schema (never split mid-enum) | 250–650 tokens | `doc_type=openapi`, `http_method`, `path`, `api_version`, `deprecated`, `required_fields` |
| **Official SDK Snippets** | Complete runnable method example + imports (language-isolated, no mixed tabs) | 200–500 tokens | `doc_type=sdk`, `language`, `sdk_major_version`, `api_version_range`, `source_repo_sha` |
| **Changelog & Migration Guides** | Single breaking-change entry (`before_version` → `after_version` diff block) | 250–450 tokens | `doc_type=changelog`, `from_version`, `to_version`, `breaking=true/false`, `affected_endpoints` |
| **Error Codes & Webhooks** | Exact error code (`card_declined`, `idempotency_error`) or event type (`invoice.paid`) | 150–350 tokens | `doc_type=error/webhook`, `code_key`, `http_status`, `retryable` |

### Version-Aware Indexing Rules
- **Hard version isolation on breaking docs:** Every OpenAPI and changelog chunk carries `introduced_in` and `deprecated_in` timestamps (`YYYY-MM-DD`). By default, retrieval enforces `introduced_in <= target_api_version` and excludes superseded breaking examples unless the query explicitly asks for a **migration diff**.
- **Default version fallback:** If the developer is logged out or hasn't selected an API version, default to the account/docs **latest GA pinned version** and display that version chip prominently above every code block.
- **Incremental freshness:** CI webhooks trigger delta re-indexing whenever docs/OpenAPI PRs merge (2% daily corpus churn target). Each index snapshot is immutable with atomic alias swap—eliminating partial-index skew during major API releases.

---

## 3. Hybrid Retrieval & Metadata Filtering

Pure dense embeddings underperform on exact identifiers (`payment_intent.amount_capturable_updated`, `sk_test_`, `transfer_data[destination]`). Pure BM25 underperforms on conceptual questions (*"how do I hold funds until a seller ships?"*).

1. **Mandatory pre-filters (hard predicates):**
   - `api_version` (from logged-in account setting, explicit selector, or latest GA)
   - `language` (when set; boosts matching SDK snippets while still allowing `curl`/conceptual guides)
   - `deprecated = false` (unless query intent classifier flags `migration_upgrade`)
2. **Dual-channel retrieval:**
   - **BM25 lexical channel:** Exact matches on endpoint paths, parameter keys, HTTP status codes, and webhook event names (`top_k = 50`).
   - **Dense vector channel:** Semantic matches for natural-language workflows and architectural questions (`top_k = 50`).
3. **Fusion & reranking:**
   - Reciprocal Rank Fusion (RRF, `k=60`) merges both candidate sets into `top_25`.
   - Lightweight **cross-encoder reranker** scores `(query, chunk)` pairs jointly and emits the final **6 context chunks** (~`2,700` tokens total) sent to the generator.

---

## 4. Citation Verification & Abstention Gate

No answer is streamed as "final" until it passes two deterministic/lightweight checks:

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant UI as Docs Copilot UI
    participant API as RAG Orchestrator
    participant LLM as Tier-1 / Tier-2 LLM
    participant OAI as OpenAPI Validator
    participant NLI as Citation Verifier

    Dev->>UI: Ask "How do I create a delayed capture PaymentIntent in Node?"
    UI->>API: POST /v1/docs-assistant/query (api_version, lang=node)
    API->>API: Scrub secrets + check cache + hybrid retrieve & rerank
    API->>LLM: Prompt (700 cached sys + 2,700 ctx + 300 query)
    LLM-->>API: Draft answer + inline [doc_id] citations + code snippet
    par Deterministic & Model Checks
        API->>OAI: Extract API params/enums from code → validate vs pinned OpenAPI
        API->>NLI: Check each factual claim is entailed by cited chunk
    end
    alt Valid params AND entailment ≥ τ (0.82)
        API-->>UI: Render answer + pinned version badge + clickable citations
    else Unsupported param OR entailment < τ
        API-->>UI: Safe Abstention + top 3 direct doc links + "Ask Support" CTA
    end
```

### Abstention Triggers (Fail Closed, Not Hallucinate)
The assistant **must abstain** (return structured "I couldn't verify this reliably in Stripe docs for `api_version`" + direct doc links) when any of the following occur:
- Max reranker relevance score falls below retrieval threshold `r_min` (calibrated on the golden unanswerable set).
- OpenAPI validator flags an unknown endpoint, enum value, or removed parameter for the target `api_version`.
- Citation entailment verifier scores any core claim as unsupported after one self-repair retry.
- Query asks for account-specific live data (charge status, merchant disputes, payout ETA), which docs RAG cannot know.

---

## 5. Security, Privacy & Prompt-Injection Guardrails

| Threat Vector | Concrete Mitigation |
|---|---|
| **Secret / Live Key Leakage** | Regex + entropy scanner runs **before** caching, logging, or LLM egress. Patterns matching `sk_live_*`, `rk_live_*`, `whsec_*`, bearer tokens, or PAN-like 13–19 digit Luhn strings are masked (`[REDACTED_STRIPE_KEY]`) with an inline warning banner. |
| **Prompt Injection via User Input or Issues** | Strict XML delimiter separation (`<context>` vs. `<user_query>`), system instruction hierarchy, no tool-execution privileges (read-only docs index), and classifier screening for override patterns. |
| **Cross-Tenant Data Contamination** | Docs Copilot indexes **only public documentation**—zero merchant account data, private tickets, or internal Slack threads. Semantic cache keys include `(normalized_query, api_version, language)`. |
| **Zero-Retention Vendor Contracts** | Enterprise API agreements enforcing zero training on prompts/completions and zero retention beyond abuse-monitoring windows. |
| **Output Safety** | Code blocks are rendered as sanitized plain text (no client-side execution) with mandatory reminders on webhook signature verification and test-mode keys. |

---

## 6. Continuous Feedback & Evaluation Loop

1. **Golden Eval Dataset (CI Gate):** Start with 500 curated queries across all personas, covering:
   - Single-endpoint lookups (25%)
   - Multi-step cross-product workflows (25%)
   - Version-diff / breaking-change questions (15%)
   - Error-code debugging (15%)
   - Unanswerable / out-of-scope / adversarial injection prompts (20%)
2. **Automated Nightly Regression:** Every prompt, chunker, embedding, reranker, or model upgrade runs against the golden set measuring **Citation Precision**, **Hallucinated-Parameter Rate**, **Version Accuracy**, and **Abstention Recall**. Merging requires zero regressions on release-gate thresholds.
3. **Production Feedback Flywheel:** Thumbs-down votes, "copied snippet → immediate reformulation", and escalated support tickets referencing a Copilot session are scrubbed of PII and sampled weekly into the golden dataset—turning real failures into permanent regression tests.
