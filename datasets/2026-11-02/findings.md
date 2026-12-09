# Run 2026-11-02 — replication, and the fourth-backend test

**Purpose:** re-run the 2026-10-29 instrument with the corrected Firecrawl adapter, to (a)
confirm the trio fragmentation replicates and (b) decide on measurement whether Firecrawl
earns a voting slot.
**Status:** second run. Same 45 queries, same three classes of 15, same normalisation, same
broker code (patched). Firecrawl paced at 3 s between calls with one retry on `429`.

Raw data: [`raw.json`](raw.json) · computed matrix: [`summary-trio.json`](summary-trio.json),
[`summary-all-backends.json`](summary-all-backends.json)

---

## Result 0 — the fix, and what the 429s were

The 2026-10-29 Firecrawl failure was entirely a body-shape bug: the request sent
`maxResults` where the API requires `limit`, so every call returned `400 unrecognized_keys`.
The account was never out of quota. **Zero 400s in 45 calls this time.**

The remaining failures are burst rate limits: even at 3 s pacing with one retry, a sustained
45-query run tripped the limiter 9 times — **7 fatal, 2 recovered on retry** (those two rows
carry both an error string and results; `analyze.py` keeps them and counts them separately).

| Backend | OK / 45 | p50 | p90 | Mean results |
|---|---|---|---|---|
| Brave | 45/45 | 219 ms | 355 ms | 10 |
| Exa | 45/45 | 178 ms | 230 ms | 10 |
| Tavily | 45/45 | **131 ms** | 139 ms | 10 |
| Firecrawl | **38/45** | 707 ms | 1,428 ms | 10 |

Tavily's p50 collapsed from 1,401 ms (Oct 29) to 131 ms. Either their side improved or
Oct 29 was an outlier day — watch it, do not assume. Latency is a timestamp, not a property.

## Result 1 — does Firecrawl earn a voting slot? **No.**

Against the acceptance rule (unique contribution ≥ 20%, pairwise Jaccard ≤ 50%):

| Test | Value | Rule | Verdict |
|---|---|---|---|
| Unique contribution, overall | 21.3% | ≥ 20% | marginal pass |
| — discovery class | **15.0%** | ≥ 20% | **fail** |
| Jaccard vs Brave | 0.360 | ≤ 0.50 | pass |
| Jaccard vs Exa | 0.137 | ≤ 0.50 | pass |
| Jaccard vs Tavily | **0.508** | ≤ 0.50 | **fail** |
| #1-result agreement with Brave | **55.3%** | — | strongest similarity in the matrix |
| Rank correlation with Brave | 0.59 *(n=31)* | — | same story |
| Reliability under pacing | 38/45 (84.4%) | — | free-plan rate limit |

Firecrawl's search layer behaves like a SERP-shaped aggregator: it agrees with Brave on the
#1 result more than half the time, overlaps Tavily above the ceiling, and contributes least
exactly where a fourth vote would help most (discovery, 15.0% unique). It fails the rule on
two counts, and its sustained rate limit is unsuitable for a burst-shaped merge path anyway.

**Conclusion:** Firecrawl is an **extraction** backend — one-off, cache-friendly work where
its rate limit does not bind — not a fourth vote.

## Result 2 — trio-only replication (same day, all three healthy)

| Metric | 2026-10-29 | 2026-11-02 |
|---|---|---|
| Distinct URLs (per query, summed over 45) | 1,040 | 1,017 |
| Returned by all 3 | 5.9% | **7.1%** |
| Returned by 2 of 3 | 17.7% | 18.1% |
| Returned by exactly 1 | 76.4% | **74.8%** |
| Mean distinct per query | 23.1 | 22.6 |
| Unique % — Exa | 76.4% | 69.4% |
| Unique % — Tavily | 52.5% | 52.6% |
| Unique % — Brave | 48.2% | 47.8% |

The fragmentation thesis replicates: ~75% of what the three backends return is single-source,
and the three-way merge still yields ~23 distinct URLs per query against 10 from any single
engine.

*These unique figures are computed against the trio only.* Against all four backends they
drop to Brave 39.1% / Exa 68.3% / Tavily 32.7% / Firecrawl 21.3%, because Firecrawl absorbs
results the others had counted as their own. Always state the set — see [REPRODUCIBILITY.md](../../REPRODUCIBILITY.md).

## Four-backend consensus (for the record)

1,098 distinct result-slots across the 45 queries: exactly-1 **709 (64.6%)**, 2 → 213,
3 → 114, all-4 **62 (5.6%)**. A URL returned by all four backends is rare.

## Threats to validity

- Firecrawl answered 38/45; its pair metrics cover those 38 queries. The 7 rate-limited
  queries are excluded from its pairwise numbers, not imputed.
- Two Firecrawl calls succeeded only after a 429 retry; their wall-clock elapsed time
  (~6.5 s and ~7.8 s) is in the latency distribution, which is why its p90 is 1,428 ms.
- Same caveats as the first run: one sitting, one locale, top-10 only, our own broker as the
  measurement instrument.
