# Run 2026-12-18 — third dated point, same instrument

**Purpose:** add a new dated snapshot to the series without changing the instrument.
Same 45 queries in three classes of 15, top-10 per backend, three backends
(Brave, Exa, Tavily), one sitting, same normalisation and counting as 2026-10-29.
**Status:** complete. 135/135 records returned results; 0 errors.

Raw data: [`raw.json`](raw.json) · computed matrix: [`summary.json`](summary.json)

---

## Headline

| Metric (trio) | 2026-10-29 | 2026-11-02 | **2026-12-18** |
|---|---|---|---|
| Distinct URLs | 1,040 | 1,017 | **1,127** |
| Returned by all 3 | 5.9% | 7.1% | **3.4%** |
| Returned by 2 of 3 | 17.7% | 18.1% | **11.8%** |
| Returned by exactly 1 | 76.4% | 74.8% | **84.8%** |
| Mean distinct per query | 23.1 | 22.6 | **25.0** |
| Consensus counts (1/2/3) | 795 / 184 / 61 | 761 / 184 / 72 | **956 / 133 / 38** |

The direction of the claim is unchanged — roughly four in five results are returned by
exactly one of the three backends — but the gap widened by ~10 points in a single sitting.
This move is well outside the 10-29 → 11-02 replication band (76.4% vs 74.8%). Treat it as
evidence that the figure is a timestamp, not a constant, and that the published copy should
not present "about 75%" as a fixed property.

## Backend health

| Backend | OK / 45 | p50 | p90 | Mean results |
|---|---|---|---|---|
| Brave | 45/45 | 1,226 ms | 1,354 ms | 9.9 |
| Exa | 45/45 | 572 ms | 662 ms | 10.0 |
| Tavily | 45/45 | 1,043 ms | 1,697 ms | 10.0 |

Brave returned 7 results on one query (`langchain python documentation`); every other
record returned 10. Latency across all three backends was higher than the 2026-11-02 run
(see that report's note: latency is a timestamp, not a property).

## Unique contribution (of own results, trio)

| Backend | Unique URLs | Own URLs | Unique % |
|---|---|---|---|
| Brave | 285 | 446 | 63.9% |
| Exa | 324 | 450 | 72.0% |
| Tavily | 347 | 440 | 78.9% |

All three remain far above the 20% slot threshold.

## Pairwise agreement

| Pair | Mean Jaccard | Mean shared top-10 | #1 agreement |
|---|---|---|---|
| Brave ↔ Exa | 0.157 | 2.6 | 28.9% |
| Brave ↔ Tavily | 0.111 | 1.8 | 4.4% |
| Exa ↔ Tavily | 0.062 | 1.1 | 6.7% |

All pairwise Jaccard values remain well under the 0.50 ceiling. Rank correlation is
directional and small-n (n with ≥4 shared results: 10 / 6 / 2) and should not be used
alone.

## Threats to validity

Same as METHOD.md §7: 45 queries, one sitting, one locale, top-10 only, our own broker is
the instrument, Jaccard is binary, URLs drift. The 2026-12-18 run is a timestamp in the
same series, not a benchmark. Spend was not metered by the harness.
