# 01 — Problem Statement, Personas & Metrics

> **Framing note:** Metrics targets, funnel friction patterns, and traffic figures below are illustrative strategic hypotheses for this concept note, not internal Stripe telemetry.

---

## 1. Developer DX Friction Analysis

Even with best-in-class documentation, integrating payment infrastructure is unusually unforgiving compared to typical CRUD REST APIs. Developer friction clusters into five high-cost failure modes:

| Friction Pattern | Root Cause | Developer Impact |
|---|---|---|
| **Version Drift** | Stripe pins API versions by date (e.g., `2024-06-20` vs. `2025-02-24`) alongside independent SDK major releases | Copy-pasting snippets with renamed/deprecated fields fails at runtime or silently drops webhook fields |
| **Cross-Product Orchestration** | Real integrations span multiple primitives (Checkout Sessions, PaymentIntents, Subscriptions, Connect, Tax, Radar) | Developers stitch together 4–7 separate doc pages and miss state-transition edge cases |
| **Language & Framework Parity** | Guidance differs across Node.js, Python, Go, Ruby, Java, .NET, PHP, and curl/REST | Translating examples mentally introduces typing, async, and webhook signature-verification bugs |
| **Error-Code Triage** | Generic HTTP 400/402 errors mask subtle causes (SCA/3DS, idempotency key conflicts, Connect account capabilities) | Slow debugging loops and avoidable L1/L2 support tickets |
| **Keyword Search Blindness** | Standard keyword search works when you know the exact endpoint name, not when describing a business flow | High abandonment to StackOverflow or stale third-party LLM answers |

### Why a Generic Chatbot Fails Here
An ungrounded LLM or naive “chat over markdown” wrapper actively **increases** developer cost when it:
1. Invents plausible-sounding parameter names (`payment_method_types: ["upi_autopay"]` when the actual spec differs).
2. Cites an outdated API version without surfacing the developer’s pinned version.
3. Refuses to say *“I cannot verify this in the docs”*, causing silent production bugs.

---

## 2. Target Personas

| Persona | Primary Job-to-be-Done | Key Environment | Success Definition | Top Risk If Wrong |
|---|---|---|---|---|
| **Startup Integrator** (Full-stack dev, 1–50 employees) | Ship a working checkout or subscription flow in < 1 day without becoming a payments specialist | Node/Python/Next.js, latest API version, Stripe CLI | Copy-pasteable, end-to-end working snippet + webhook verification in minutes | Abandoning integration or introducing security flaws (missing webhook sig check) |
| **Enterprise Architect** (Staff/Principal eng, high-volume platform) | Design multi-region Connect, Billing, or Treasury flows with compliance, SCA, and idempotency guarantees | Pinned older API versions, Java/Go/.NET, strict infosec review | Accurate architectural trade-offs, exact API version behavior, explicit edge cases + citations | Incorrect compliance/idempotency assumptions causing payout/audit incidents |
| **Integration Maintainer** (Backend/SRE keeping legacy code alive) | Upgrade pinned API versions, resolve breaking changes, debug production webhook/402 errors | Mixed legacy + new SDK versions, production error logs | Exact diff between version A and B, root-cause diagnosis with log-safe guidance | Pasting secret keys into prompts; silent regressions during API version upgrades |

---

## 3. Metrics Framework: North Star & Guardrails

### North Star Metric
**Verified Integration Success Rate (VISR):** % of assistant sessions where a developer copies/uses a cited answer **and** either completes the target API call / leaves a positive resolution signal without opening a support ticket or repeating a reformulated query within 30 minutes.

*(Why not raw deflection alone? Raw deflection can be gamed by hiding the "Contact Support" button or giving confident-sounding wrong answers that bounce developers to StackOverflow.)*

### Primary Outcome Metrics

| Metric | Definition | Baseline (Illustrative) | Target (6 mo post-GA) |
|---|---|---|---|
| **Time to First Successful API Call (TTF-API)** | Median elapsed time from docs session start to first `200 OK` test-mode call (for new accounts with docs telemetry) | 42 min | **≤ 28 min (-33%)** |
| **Verified Support Ticket Deflection** | % reduction in docs-originated L1/L2 integration tickets per 1K active docs sessions | 0% | **≥ 25% of ticket-intent sessions** |
| **Developer Self-Serve Resolution** | % of queries with no follow-up reformulation, no negative vote, and no escalation within 24h | 54% (search only) | **≥ 72%** |
| **Answer CSAT (Thumbs Up %)** | Helpful / (Helpful + Not Helpful) on responses with explicit feedback | N/A | **≥ 82%** |

### Non-Negotiable Quality & Safety Guardrails

| Guardrail Metric | Definition | Release Gate (Ship Blocker) | Alert / Auto-Fallback Threshold |
|---|---|---|---|
| **Citation Precision** | % of inline citations that actually support the claim/parameter directly next to them (eval + human audit) | **≥ 95%** | < 92% (page on-call; tighten abstention) |
| **Hallucinated-Parameter Rate** | % of code snippets containing an API parameter, enum, or endpoint absent from the pinned OpenAPI spec | **≤ 0.5%** | > 1.0% (auto-route to safe abstention) |
| **Version-Mismatch Rate** | % of responses returning syntax/fields incompatible with the query's target `api_version` | **≤ 1.0%** | > 2.0% |
| **Safe Abstention Recall** | % of unanswerable / out-of-scope / missing-doc golden-set queries where assistant properly abstains | **≥ 90%** | < 85% |
| **Latency (TTFT & Total p95)** | Time to first token (streaming) / full verified response | TTFT **≤ 1.2s**, Total p95 **≤ 4.0s** | Total p95 > 6.0s |
| **Secret-Leakage Incidents** | User-pasted `sk_live_*` / `rk_live_*` keys echoed, logged, or sent to third-party LLMs | **0 incidents** | Immediate kill-switch |

---

## 4. Phased Rollout & A/B Experiment Plan

### Rollout Phases

```mermaid
flowchart LR
    P0[Phase 0: Offline Eval\nWeeks 1–3\n500-query golden set\nZero user traffic] --> P1[Phase 1: Internal Dogfood\nWeeks 4–6\nStripe Eng & Solutions\nArch + ticket shadow]
    P1 --> P2[Phase 2: Closed Beta\nWeeks 7–10\n5% logged-in test-mode\ndevs; opt-in toggle]
    P2 --> P3[Phase 3: Controlled A/B\nWeeks 11–14\n25% vs 25% traffic\nFull guardrail gating]
    P3 --> P4[Phase 4: GA Ramp\nWeeks 15–18\n100% Docs Search +\nAPI Ref side panel]
```

### Experiment Design (Phase 3 A/B Test)
- **Randomization unit:** Persistent anonymous session / authenticated account ID (stratified by new vs. returning developer and primary SDK language) to prevent cross-contamination of multi-turn sessions and ticket attribution.
- **Control (A):** Existing keyword + semantic docs search experience.
- **Treatment (B):** Existing search results **plus** grounded Docs Copilot answer panel with explicit API version selector and inline verified citations.
- **Primary decision rule:** Ship to GA only if:
  1. Statistically significant improvement (`p < 0.01`, ≥ 4 weeks to capture billing/webhook ticket lag) in **Self-Serve Resolution** (+8pp min detectable effect) **or** **TTF-API** (-15%+).
  2. **Zero** regressions across all release-gate guardrails (hallucinated-param ≤ 0.5%, citation precision ≥ 95%, latency p95 ≤ 4.0s, 0 secret-leak incidents).
- **Kill-switch & graceful degradation:** If verifier latency or LLM provider error rate exceeds 2% over 5 minutes, the UI silently collapses to classic deterministic docs search with zero blocking error banners.
- **Counterfactual measurement:** Hold out a permanent **5% global baseline** for 1 quarter post-GA to measure true long-term support deflection and prevent novelty bias from inflating ROI.
