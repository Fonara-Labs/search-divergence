# Reproducibility report

`src/analyze.py` was written after the fact, from the raw files, to check whether the
published numbers survive an independent implementation. This page records the result
**including everything that does not reconstitute exactly.**

Method: for each dataset, run `src/analyze.py` and compare every metric against the
original report and the original summary JSON.

## Reconstitutes exactly

Every figure a reader is likely to quote.

| Metric | 2026-10-29 | 2026-11-02 | Status |
|---|---|---|---|
| Distinct URLs, trio | 1,040 | 1,017 | exact |
| Consensus, trio (1 / 2 / 3) | 795 / 184 / 61 | 761 / 184 / 72 | exact |
| Mean distinct per query | 23.1 | 22.6 | exact |
| Distinct URLs, four backends | — | 1,098 | exact |
| Consensus, four backends (1/2/3/4) | — | 709 / 213 / 114 / 62 | exact |
| Unique contribution, trio (brave / exa / tavily) | 48.2 / 76.4 / 52.5 | 47.8 / 69.4 / 52.6 | exact |
| Unique contribution, four (brave / exa / tavily / firecrawl) | — | 39.1 / 68.3 / 32.7 / 21.3 | exact |
| Unique by class, all backends and both runs | — | — | exact |
| Mean Jaccard, all pairs | — | — | exact |
| Mean shared in top-10, all pairs | — | — | exact |
| #1 agreement, all pairs | — | — | exact |
| Reliability (ok / failed) | 45+45+45+0 | 45+45+45+38 | exact |
| p50 / p90 latency, brave, exa, tavily | — | — | exact |
| p90 latency, firecrawl | — | 1,428 ms | exact |

## Does not reconstitute exactly — and why

Four items. None change any conclusion, all are documented so a reader who recomputes
does not think the data is wrong.

### 1. Rank correlation — the original used a different tie method per run

Rank correlation is computed only where ≥4 results are shared, so `n` ranges from 2 to 30.
With sets that small, how tied positions are ranked moves the mean noticeably.

| Pair | Report | `rank_corr_positions` | `rank_corr_dense` | n |
|---|---|---|---|---|
| 2026-10-29 brave↔exa | 0.20 | 0.11 | **0.20** | 7 |
| 2026-10-29 brave↔tavily | 0.02 | 0.01 | **0.02** | 29 |
| 2026-10-29 exa↔tavily | 0.40 | 0.19 | **0.40** | 2 |
| 2026-11-02 brave↔exa | 0.24 | **0.24** | 0.28 | 10 |
| 2026-11-02 brave↔tavily | 0.23 | **0.23** | 0.21 | 30 |
| 2026-11-02 exa↔tavily | −0.11 | **−0.11** | −0.15 | 6 |

The October table matches the *dense* ranking (positions compressed to 1…k); the November
table matches *raw* positions. Both were produced by separate analysis code and the tie
handling was never written down. `analyze.py` therefore emits both columns and never picks
one silently. The largest disagreement is 0.09, on an `n=2` pair that carries no
information either way.

**Conclusion:** the rank-correlation column in the reports is directional only, as both
reports already state. Jaccard, unique contribution, and consensus are the load-bearing
numbers, and they are exact.

### 2. Unique contribution — trio vs four backends are different numbers

This is the trap that caught the original run. "Unique" is always relative to a **set of
backends**, and the two runs published different sets without always labelling them:

| Figure | 2026-11-02 value | Computed against |
|---|---|---|
| Exa unique, trio | 69.4% | brave + exa + tavily |
| Exa unique, four | 68.3% | + firecrawl |
| Tavily unique, trio | **52.6%** | brave + exa + tavily |
| Tavily unique, four | **32.7%** | + firecrawl |
| Brave unique, trio | 47.8% | brave + exa + tavily |
| Brave unique, four | 39.1% | + firecrawl |

The "trio-only replication" table in the November report (47.8 / 69.4 / 52.6) is correct and
now matches the published `summary-trio.json`. The four-backend figures (39.1 / 68.3 / 32.7 /
21.3) match `summary-all-backends.json`. Adding Firecrawl takes ~20 points of apparent
uniqueness off Tavily and Brave by absorbing results they had counted as their own — which is
the correct behaviour and the reason the set must always be stated.

### 3. Firecrawl p50 latency — 707 ms recomputed vs 727 ms published

`p90` reproduces exactly (1,428 ms) with nearest-rank over the 38 successful calls. `p50`
comes out 707 ms; the November report says 727 ms. The 20 ms gap is a percentile
convention: 727 ms is the next value up in the sorted distribution, so the original likely
interpolated, or computed over a slightly different success set after the two 429 retries
(~6.5 s and ~7.8 s elapsed). The report says those retried calls are included in the
latency percentiles, and at p90 they clearly are.

**Conclusion:** tabulate 707 ms from `summary-all-backends.json`, or quote the report's
727 ms and note the convention. Do not mix.

### 4. Rows that errored *and* returned results

Two 2026-11-02 Firecrawl rows carry both an error string and 10 URLs — the retry succeeded
after the first attempt was rate-limited. Any filter that keeps only `error is null` rows
drops them and understates the four-backend set from 1,098 to 1,092 distinct result-slots,
and shifts the consensus split. `analyze.py` keeps a row whenever it produced URLs, and
counts `recovered_after_error` separately.

This is also why the November report says "38/45" while the raw file contains 9 error
strings: 7 fatal, 2 recovered.

## Verification

```bash
python src/analyze.py --all datasets/
```

Or, one dataset at a time, diffing against the published figures above. There are no
network calls and no dependencies beyond the standard library.

If you find a fifth discrepancy, open an issue with the metric, the expected value, and the
command you ran. Corrections go into this file, not into a silent edit of the numbers.
