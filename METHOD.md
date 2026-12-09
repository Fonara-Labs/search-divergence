# Method

Everything needed to re-run this measurement, and the exact definitions behind every
number in the reports.

## 1. Instrument

| Item | Value |
|---|---|
| Queries | 45 — three classes of 15: **discovery** (*"what is X"*), **selection** (*"best X for Y"*), **verification** (*"official docs / pricing / is X legit"*) |
| Depth | top 10 per backend per query |
| Params | fixed per backend, no per-query tuning |
| Locale | provider default, single region |
| Query set | [`queries/queries-v1.json`](queries/queries-v1.json) — frozen. Not edited between runs. |
| Backends measured | Brave Search API · Exa · Tavily · Firecrawl (search endpoint) |
| Broker | the same adapter functions the shipping product uses, so the measurement reflects production code |

The query set is the constant. If the queries change, the runs stop being comparable and
the series restarts. Add a `queries-v2.json` instead of editing v1.

## 2. Normalisation

Applied to every URL before any comparison (`norm()` in `src/analyze.py`):

1. strip `http://` / `https://`
2. drop the fragment, then the query string
3. **lowercase the host only** — strip a leading `www.`
4. strip the trailing slash from the path

**The path keeps its case.** This is not cosmetic: lowercasing the path merges distinct
URLs (`reddit.com/r/LLMDevs` vs `/r/llmdevs`) and moves the 2026-10-29 headline from
1,040 distinct to 1,039. If you reimplement this, reimplement it exactly.

## 3. Metrics

For one query, let $A$ and $B$ be the normalised URL sets returned by two backends.

| Metric | Definition |
|---|---|
| **Distinct URLs** | $\lvert \bigcup_b A_b \rvert$ summed over all queries. A URL appearing under two different queries counts twice — these are result-slots, not global page counts. |
| **Consensus** | For each distinct (query, URL) pair, the number of backends that returned it. Reported as the distribution over 1…N backends. |
| **Mean distinct / query** | Distinct URLs per query, averaged over the 45. Compare against 10 from any single backend. |
| **Unique contribution** | $\lvert A \setminus \bigcup_{b \ne a} A_b \rvert \div \lvert A \rvert$ for backend $a$, over its own results. "What share of this backend's results would we lose by dropping it?" Always state the backend **set** this is computed against — trio and four-backend numbers are different numbers (see REPRODUCIBILITY.md). |
| **Jaccard** | $\lvert A \cap B \rvert \div \lvert A \cup B \rvert$, averaged over queries. 0 = no shared results, 1 = identical sets. |
| **Shared in top-10** | $\lvert A \cap B \rvert$, averaged over queries. |
| **#1 agreement** | Share of queries where both backends returned the same first result. |
| **Rank correlation** | Spearman over positions, computed only where ≥4 results are shared. Directional, small n, tie-method sensitive — reported with its n. Never drive a decision on this column alone. |
| **p50 / p90 latency** | Nearest-rank over successful calls only. Failures are counted separately, never imputed. |

## 4. The slot rule

A backend earns a voting slot in the merge if **both** hold:

- unique contribution ≥ **20%**
- pairwise Jaccard ≤ **0.50** against every backend already in the set

A backend that passes contributes an independent signal. A backend that fails is either
redundant (high overlap) or too thin (low unique) to justify its latency and cost.

## 5. Run log

### 2026-10-29 — first run, backend selection

Four candidates. Firecrawl answered 0/45 (`400` on every call: the broker sent
`maxResults`, the API requires `limit`); Parallel was probed separately and failed on two
counts (adapter posted `query` where the API requires `search_queries` → `422`; the account
also returned `402`). Both are defects in the internal broker, not findings about the
providers — which is why the adapter code is part of the measurement and part of this repo.

**Outcome:** Brave + Exa + Tavily pass the rule with wide margins. Exa is the outlier
(lowest overlap, highest unique). Brave ↔ Tavily overlap most (Jaccard 0.310) and are still
far below the ceiling. `#1` agreement on Exa ↔ Tavily is 2.2% — on 43 of 45 queries the two
put a different result first.

### 2026-11-02 — replication, plus the fourth-backend test

Same 45 queries, same three classes, same normalisation, fixed adapter. Firecrawl paced at
3 s with one retry to stay inside its rate limit: 38/45 succeeded, 9 rate-limit trips of
which 2 recovered on retry.

**Outcome:** the trio fragmentation replicates (76.4% → 74.8% single-source). Firecrawl
fails the slot rule on two counts — 15.0% unique in the discovery class, Jaccard 0.508
against Tavily — and its `#1` agreement with Brave (55.3%) says it behaves like a
SERP-shaped aggregator rather than an independent index. It is retained as an
**extraction** backend, where the work is one-off and cache-friendly, not as a fourth vote.

## 6. Re-running

```bash
export BRAVE_API_KEY=...      # or the names your plan issues
export EXA_API_KEY=...
export TAVILY_API_KEY=...
export FIRECRAWL_API_KEY=...

python src/run.py --dry-run                       # validate the instrument, no calls
python src/run.py --out datasets/$(date +%F)      # live run -> raw.json
python src/analyze.py datasets/$(date +%F)/raw.json --trio --write
```

Then add the dataset directory, a `manifest.json`, and a report. Keep the old runs. A
single run is an anecdote; the series is the asset.

## 7. Threats to validity

State these whenever you cite a number.

- **Not a benchmark.** 45 queries, one sitting, one locale, one day. Agreement, not quality.
- **Top-10 only.** Agreement at depth 50 or 100 is untested and probably lower.
- **Our own broker is the instrument.** A backend that fails here may be our bug — Firecrawl
  and Parallel both proved exactly that on 2026-10-29.
- **Single region.** Brave and Tavily geo-behaviour untested; results are locale-dependent.
- **Jaccard is binary.** It treats a result as present or absent, position-blind. It does not
  weight by result quality.
- **One URL can hide one document.** Different URLs may point at the same content; we measure
  the index, not the answer.
- **URLs drift.** Pages move and rot; this dataset records what was returned on the day, and
  re-checking a URL today is not a re-run of the experiment.
