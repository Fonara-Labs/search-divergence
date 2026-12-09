#!/usr/bin/env python3
"""
run.py — execute the 45-query divergence instrument against live search backends.

One record per (query, backend), written to <out>/raw.json in the schema
analyze.py consumes:

    {"backend": "exa", "query": "...", "ms": 178,
     "urls": ["host/path", ...], "error": null, "class": "discovery"}

Standard library only. Keys from the environment. No other side effects.

    python src/run.py --dry-run
    python src/run.py --out datasets/2026-12-09
    python src/run.py --out /tmp/probe --backends brave,exa --queries 3
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TOP = 10
ROOT = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------------ adapters
# Each returns a list of URLs. Keep this in sync with the production broker: if the
# broker changes shape, the measurement must change with it, and that is a new run.


def _post(url: str, body: dict, headers: dict, timeout: int = 30) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _get(url: str, headers: dict, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def brave(query: str) -> list[str]:
    key = os.environ["BRAVE_API_KEY"]
    q = urllib.parse.quote(query)
    d = _get(
        f"https://api.search.brave.com/res/v1/web/search?q={q}&count={TOP}",
        {"Accept": "application/json", "X-Subscription-Token": key},
    )
    return [r["url"] for r in (d.get("web", {}) or {}).get("results", [])][:TOP]


def exa(query: str) -> list[str]:
    key = os.environ["EXA_API_KEY"]
    d = _post(
        "https://api.exa.ai/search",
        {"query": query, "numResults": TOP, "type": "auto", "contents": {"text": False}},
        {"x-api-key": key},
    )
    return [r["url"] for r in d.get("results", [])][:TOP]


def tavily(query: str) -> list[str]:
    key = os.environ["TAVILY_API_KEY"]
    d = _post(
        "https://api.tavily.com/search",
        {"api_key": key, "query": query, "max_results": TOP, "search_depth": "basic"},
        {},
    )
    return [r["url"] for r in d.get("results", [])][:TOP]


def firecrawl(query: str) -> list[str]:
    key = os.environ["FIRECRAWL_API_KEY"]
    # `limit`, not `maxResults` — the 2026-10-29 total failure in one word.
    d = _post(
        "https://api.firecrawl.dev/v1/search",
        {"query": query, "limit": TOP},
        {"Authorization": f"Bearer {key}"},
    )
    return [r["url"] for r in d.get("data", [])][:TOP]


ADAPTERS = {"brave": brave, "exa": exa, "tavily": tavily, "firecrawl": firecrawl}
ENV = {
    "brave": "BRAVE_API_KEY",
    "exa": "EXA_API_KEY",
    "tavily": "TAVILY_API_KEY",
    "firecrawl": "FIRECRAWL_API_KEY",
}
PACE = {"firecrawl": 3.0}  # free-plan burst limit; see the 2026-11-02 report


# --------------------------------------------------------------------------- driver

def call(backend: str, query: str, retries: int = 1) -> tuple[list[str], int, str | None]:
    """Run one adapter with one rate-limit retry. Errors are data, not exceptions."""
    last = None
    for attempt in range(retries + 1):
        t0 = time.perf_counter()
        try:
            urls = ADAPTERS[backend](query)
            return urls, int((time.perf_counter() - t0) * 1000), None
        except Exception as e:  # noqa: BLE001 — every failure is recorded verbatim
            ms = int((time.perf_counter() - t0) * 1000)
            last = (ms, f"{type(e).__name__}: {e}")
            rate_limited = isinstance(e, urllib.error.HTTPError) and e.code in (429, 503)
            if not rate_limited or attempt == retries:
                break
            time.sleep(PACE.get(backend, 1.0) * 2)
    return [], last[0], last[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="output directory (default datasets/<today>)")
    ap.add_argument("--backends", default="brave,exa,tavily,firecrawl")
    ap.add_argument("--queries", type=int, default=None, help="limit to the first N (probe)")
    ap.add_argument("--dry-run", action="store_true", help="validate instrument, make no calls")
    args = ap.parse_args()

    instrument = json.loads((ROOT / "queries" / "queries-v1.json").read_text())
    items = instrument["items"][: args.queries] if args.queries else instrument["items"]
    backends = [b.strip() for b in args.backends.split(",") if b.strip()]
    unknown = [b for b in backends if b not in ADAPTERS]
    if unknown:
        ap.error(f"unknown backend(s): {unknown}; known: {list(ADAPTERS)}")

    if args.dry_run:
        missing = [b for b in backends if ENV[b] not in os.environ]
        print(f"instrument  : {instrument['version']} — {len(items)} queries")
        print(f"backends    : {', '.join(backends)}")
        print(f"calls       : {len(items) * len(backends)}")
        print(f"keys missing: {missing or 'none — ready to run'}")
        print(f"est. time   : ~{len(items) * (2 + sum(PACE.get(b, 0) for b in backends)) / 60:.1f} min")
        return 0 if not missing else 2

    missing = [ENV[b] for b in backends if ENV[b] not in os.environ]
    if missing:
        ap.error(f"missing env keys: {missing}")

    out = Path(args.out or f"datasets/{time.strftime('%Y-%m-%d')}")
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for i, item in enumerate(items, 1):
        for b in backends:
            urls, ms, err = call(b, item["query"])
            records.append({
                "backend": b,
                "query": item["query"],
                "ms": ms,
                "urls": urls,
                "error": err,
                "class": item["class"],
            })
            status = f"{len(urls)} results" if urls else "FAILED"
            print(f"[{i:02d}/{len(items)}] {b:9s} {status:12s} {ms:>6} ms  {item['query'][:44]}")
            time.sleep(PACE.get(b, 0))
        (out / "raw.json").write_text(json.dumps(records, indent=1) + "\n")  # write-through

    print(f"\nwrote {out/'raw.json'} ({len(records)} records)")
    print(f"next: python src/analyze.py {out}/raw.json --trio --write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
