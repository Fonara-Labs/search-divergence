# Run 2026-10-29 — first run, backend selection

**Purpose:** decide which search backends merit a voting slot in a multi-backend merge,
on measurement rather than reputation.
**Status:** first run of the series. 45 queries, 4 candidate backends, one sitting.

---

## Method

| Item | Value |
|---|---|
| Queries | 45, in three classes of 15: **discovery** (*"what is X"*), **selection** (*"best X for Y"*), **verification** (*"official docs / pricing / is X legit"*) |
| Depth | top 10 per backend per query, fixed params, same day |
| Backends | Brave · Exa · Tavily · Firecrawl |
| Broker | the production adapter functions, so the measurement reflects the code that ships |
| URL normalisation | lowercase host (strip `www.`), path without trailing slash, query and fragment dropped, path case preserved |
| Metrics | pairwise Jaccard · shared results in top-10 · #1-result agreement · rank correlation on shared results · unique contribution |

---

## Result 1 — 76% of results come from exactly one backend

Across **1,040 distinct URLs** returned by the three live backends:

| Returned by | Count | Share |
|---|---|---|
| **all 3 backends** | 61 | **5.9%** |
| 2 of 3 | 184 | 17.7% |
| **only 1 backend** | 795 | **76.4%** |

Mean distinct URLs per query: **23.1**, out of 30 slots returned — overall duplication is
only ~23%. Three credible backends, same query, same day, agreed on 5.9% of what they
returned. An agent using one of them sees roughly a quarter of what is reachable.

## Result 2 — pairwise: Exa is the outlier, Brave ↔ Tavily overlap most

| Pair | Mean Jaccard | Shared in top-10 | #1 agreement | Rank corr. |
|---|---|---|---|---|
| brave ↔ exa | **0.121** | 2.1 | 20.0% | 0.20 *(n=7)* |
| exa ↔ tavily | **0.092** | 1.6 | **2.2%** | 0.40 *(n=2)* |
| brave ↔ tavily | **0.310** | 4.4 | 15.6% | 0.02 *(n=29)* |

Exa shares almost nothing with either — it is the most independent signal in the set.
Brave and Tavily overlap most (0.310) and are still far below the 0.50 ceiling. **#1-result
agreement on exa ↔ tavily is 2.2%**: on 43 of 45 queries the two put a different result first.

*Caveat:* rank correlation is computed only where ≥4 results are shared, which is 2–29
queries depending on the pair, and is sensitive to how tied positions are ranked. It is
directional, not precise — see `REPRODUCIBILITY.md`. Jaccard, consensus and unique
contribution are the robust numbers.

## Result 3 — unique contribution: all three earn a slot

| Backend | Unique % of own results | discovery | selection | verification |
|---|---|---|---|---|
| **Exa** | **76.4%** | 76.0% | 80.7% | 72.7% |
| Tavily | 52.5% | 45.0% | **63.5%** | 49.0% |
| Brave | 48.2% | 44.7% | 55.3% | 44.7% |

Against the acceptance rule (unique ≥ 20%, pairwise Jaccard ≤ 50%): **all three pass with
wide margins.** Tavily's weakest class is discovery (45.0%) and its strongest is selection
(63.5%) — a better third vote for commercial and comparison queries than for definitions.

## Result 4 — latency and reliability

| Backend | OK / 45 | p50 | p90 | Mean results |
|---|---|---|---|---|
| Exa | 45/45 | **485 ms** | 523 ms | 10 |
| Brave | 45/45 | 619 ms | 731 ms | 10 |
| Tavily | 45/45 | 1,401 ms | 1,925 ms | 10 |
| Firecrawl | **0/45** | — | — | 0 |
| Parallel | **0/3** (probe) | — | — | 0 |

A three-way merge therefore lands at roughly **1.4–1.9 s p90**, bounded by Tavily.

---

## Two backends could not be evaluated — both were defects in our broker

**Parallel — two independent faults:**
1. **Adapter bug.** The search call posted `{"query": …, "num_results": …}`. The API requires
   `search_queries` (an array) and rejects `query` as an extra field → **422 on every call**.
   The adapter had never worked.
2. **No credit on the account.** With the corrected body the endpoint returned
   **402 Insufficient credit**.

**Firecrawl — 45/45 failures:** `400 Bad Request` and `429 Too Many Requests` — request shape
and/or plan limit, not a transient outage. (Diagnosed and fixed for the 2026-11-02 run: see
[that report](../2026-11-02/findings.md).)

**Consequence:** the product had four working backends, not six. Any claim of six providers
was wrong. This is the clearest argument for publishing the broker code alongside the data:
the instrument can be the defect, and here it was, twice.

---

## Decision — launch trio: Brave + Exa + Tavily

- All three pass the independence rule by a wide margin.
- Together they return 23.1 distinct URLs per query against 10 from any single backend.
- Tavily earns the third slot on evidence, not reputation: highest overlap with Brave
  suggests a SERP-shaped upstream, but 52.5% unique contribution makes it a genuine third vote.
- Firecrawl was not evaluable and its search layer aggregates rather than owns an index;
  Parallel is deep-research-shaped (13.6 s in published benchmarks) and excluded on latency
  shape, staying a candidate for a later deep-research surface rather than a third vote.

## Threats to validity

- 45 queries in one sitting, one locale (provider default), one day. Not a benchmark.
- Top-10 only; agreement at depth 50/100 is untested.
- The adapters are our own broker code, so a backend failing here may be our bug — Parallel
  proved exactly that.
- Single region; Brave and Tavily geo-behaviour untested.
- Jaccard treats a result as present or absent — it does not weight by position or quality.
