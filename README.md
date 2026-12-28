# stripe docs copilot

a product strategy and hybrid RAG architecture concept note for a version-aware developer documentation assistant. instead of optimizing for chatty fluency, it optimizes for citation fidelity, pinned API-version accuracy, fast fail-closed abstention, and reproducible unit economics.

not affiliated with Stripe, Inc. all traffic, cost, latency, and deflection numbers are illustrative estimates reproduced by `scripts/cost_model.py`.

![stripe docs copilot interactive deck](./assets/preview.png)

## reproduce the cost model

requires Python 3.9+ (standard library only):

```bash
python scripts/cost_model.py --format markdown
python scripts/cost_model.py --format json
```

## key findings (illustrative base case)

| dimension | recommended approach | baseline |
| :--- | :--- | :--- |
| build vs. buy score | **4.63 / 5.00** (hybrid) | 4.08 full build · 3.13 full buy · 2.50 LLM only |
| variable cost / 1K queries | **$3.44** (hybrid router, 30% cache) | $12.43 all-frontier (-72.3%) |
| monthly cost (100K / 1M / 5M) | **$1,545 / $7,244 / $28,718** | $16,231 at 1M all-frontier |
| deflection ROI at 1M / mo | **7.6x** ($55,000 gross savings) | 3.4x all-frontier |
| release gates | ≥ 95% citation precision · ≤ 0.5% hallucinated params | fallback to classic search on error > 2% |

## architecture

```mermaid
flowchart LR
  Q["Query + api_version + lang"] --> G["PII, Secret & Injection Gate"]
  G --> C{"Semantic Cache (~30% hit)"}
  C -- "hit" --> R["Cited Answer + Version Badge"]
  C -- "miss" --> RET["Hybrid Retrieval (BM25 + Vector)"]
  RET --> RK["Reranker (Top 25 to 6)"]
  RK --> RT{"Complexity Router"}
  RT -- "75% lookup" --> T1["Tier-1 Fast LLM"]
  RT -- "25% multi-step" --> T2["Tier-2 Frontier LLM"]
  T1 --> V{"OpenAPI AST & NLI Verifier"}
  T2 --> V
  V -- "pass" --> R
  V -- "fail" --> AB["Safe Abstention + Doc Links"]
```

## contents

| file | purpose |
| :--- | :--- |
| [docs/01-problem-and-metrics.md](docs/01-problem-and-metrics.md) | DX friction, personas, VISR north star, guardrails, 18-week rollout |
| [docs/02-rag-architecture.md](docs/02-rag-architecture.md) | chunking, version-aware indexing, hybrid retrieval, verifier, eval loop |
| [docs/03-build-vs-buy.md](docs/03-build-vs-buy.md) | weighted evaluation across build, buy, LLM-only, and hybrid |
| [docs/04-unit-economics.md](docs/04-unit-economics.md) | token budgets, caching, routing, sensitivity grid, deflection ROI |
| [scripts/cost_model.py](scripts/cost_model.py) | zero-dependency Python script reproducing all cost scenarios |
| [deck/index.html](deck/index.html) | standalone 10-slide HTML deck (inline SVGs, print/PDF styles, zero deps) |

## open the deck

[view the live interactive deck](https://iharshaldawande.github.io/stripe-docs-ai-strategy/deck/) (arrow keys navigate, `Print / PDF` exports cleanly). you can also open `deck/index.html` locally with no build step or server required.

## license

[MIT](./LICENSE)

---

<div align="center">
  <a href="https://github.com/iHarshalDawande">
    <img src="./assets/hrshl-mark.png" alt="hrshl." width="96" />
  </a>
</div>
