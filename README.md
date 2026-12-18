# Search divergence

**How much do independent web-search backends actually agree?**

We ran 45 queries through three production search APIs on the same day, took the top 10
results from each, normalised the URLs, and joined the sets. Three runs across seven weeks.

The answer each time: **roughly 75–85% of what a search backend returns is returned by no
other backend.** Three credible engines, same query, same day, agree on only 3–7% of their
results. An agent using one of them sees about a quarter of the candidate set that is
actually reachable.

| | 2026-10-29 | 2026-11-02 | 2026-12-18 |
|---|---|---|---|
| Distinct URLs (45 queries) | **1,040** | **1,017** | **1,127** |
| Returned by all 3 backends | 5.9% | 7.1% | 3.4% |
| Returned by 2 of 3 | 17.7% | 18.1% | 11.8% |
| **Returned by exactly 1** | **76.4%** | **74.8%** | **84.8%** |
| Mean distinct URLs per query | 23.1 | 22.6 | 25.0 |

Any single backend returns 10 results. The three-way merge returns ~23. That gap is the
whole argument for querying several backends and showing the caller where they disagree.

## Why this repo exists

Anybody can assert that search engines diverge. Almost nobody can show it, because showing
it means running the join yourself and publishing the join key. So:

- **The instrument is fixed and published.** [`queries/queries-v1.json`](queries/queries-v1.json)
  — 45 queries, three classes of 15 (discovery, selection, verification). The queries are
  not edited between runs; they are the constant.
- **The raw data is published.** Every backend's top-10 per query, with latency and error
  state. Not a summary of the data — the data.
- **The arithmetic is published.** [`src/analyze.py`](src/analyze.py) recomputes every
  number in the reports from the raw files. No network, no dependencies, deterministic.
- **The disagreements are published.** Where a number would not recompute exactly, the
  discrepancy is documented rather than smoothed. See [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Datasets

| Run | Backends | Distinct URLs | Notes |
|---|---|---|---|
| [`2026-10-29`](datasets/2026-10-29/) | brave, exa, tavily, firecrawl | 1,040 (trio) | First run. Firecrawl failed 45/45 — internal adapter bug, documented in the report. |
| [`2026-11-02`](datasets/2026-11-02/) | brave, exa, tavily, firecrawl | 1,017 (trio) · 1,098 (all four) | Re-run with the fixed adapter. Trio replication, plus the four-backend test that retired Firecrawl as a voting backend. |
| [`2026-12-18`](datasets/2026-12-18/) | brave, exa, tavily | 1,127 (trio) | Third dated point, same instrument. 0 errors; single-source share widened to 84.8%. |

Each dataset contains `raw.json` (one record per query × backend), `summary.json` (the
computed matrix for the backends in that run — older runs also carry `summary-trio.json`
and `summary-all-backends.json`), and `findings.md`, the public record of that run.

## Reproduce

```bash
git clone https://github.com/Fonara-Labs/search-divergence
cd search-divergence

# every published number, recomputed from raw — no keys, no network
python src/analyze.py datasets/2026-10-29/raw.json --trio

# both runs at once
python src/analyze.py --all datasets/
```

Expected on the 2026-10-29 trio: `distinct_urls: 1040`, `consensus {1: 795, 2: 184, 3: 61}`,
`mean_distinct_per_query: 23.1`.

To run the instrument again against live APIs (BYOK), see [`METHOD.md`](METHOD.md) and
`python src/run.py --dry-run`.

## What this is not

- **Not a benchmark.** 45 queries, one sitting, one locale, one day, top-10 only. It
  measures agreement, not relevance. It says nothing about which backend is *better*.
- **Not provider content.** The dataset stores URLs only — no titles, no snippets, no page
  text. A URL list is a fact about where a result pointed; it is not a redistribution of a
  provider's index, and that is deliberate.
- **Not stable over time.** Tavily's p50 moved from 1,401 ms to 131 ms between the two runs.
  Treat any single figure as a timestamp, not a property.

Read [METHOD.md](METHOD.md) before citing a number, and the threats-to-validity section in
each report before arguing from one.

## Licence

Data: [CC BY 4.0](DATA-LICENSE) — use it, including commercially, with attribution.
Code: [MIT](LICENSE).

## Cite

```bibtex
@dataset{fonara_search_divergence_2026,
  title  = {Search divergence: cross-backend agreement in web search results},
  author = {{Fonara Labs}},
  year   = {2026},
  note   = {45-query instrument, two runs (2026-10-29, 2026-11-02), top-10 per backend},
  url    = {https://github.com/Fonara-Labs/search-divergence}
}
```

Maintained by [Fonara Labs](https://fonaralabs.com). The same measurement runs inside
[Fonara Search MCP](https://fonaralabs.dev/searchmcp) on every request.
