#!/usr/bin/env python3
"""
analyze.py — recompute every published number in the Fonara provider-divergence
dataset from a raw run file.

No network. Deterministic. Reads <run>/raw.json, writes <run>/summary.json (and
prints it). Every headline figure in the reports is reproduced here; see
REPRODUCIBILITY.md for the one column (rank correlation) that is tie-method
sensitive.

Usage:
    python src/analyze.py datasets/2026-10-29/raw.json
    python src/analyze.py datasets/2026-10-29/raw.json --trio
    python src/analyze.py --all datasets/
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from itertools import combinations
from pathlib import Path

TRIO = ["brave", "exa", "tavily"]


# ---------------------------------------------------------------- normalisation

def norm(url: str) -> str:
    """The normalisation the broker applied at capture time; idempotent.

    Host is lowercased; the PATH KEEPS ITS CASE. That detail is load-bearing:
    lowercasing the path merges distinct URLs (reddit.com/r/LLMDevs vs
    /r/llmdevs) and moves the 2026-10-29 headline from 1,040 to 1,039.
    """
    u = url.strip()
    for scheme in ("https://", "http://"):
        if u.startswith(scheme):
            u = u[len(scheme):]
    u = u.split("#", 1)[0].split("?", 1)[0]
    host, _, path = u.partition("/")
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    path = path.rstrip("/")
    return f"{host}/{path}" if path else host


# ------------------------------------------------------------------- statistics

def pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 4:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs)
    dy = sum((y - my) ** 2 for y in ys)
    den = (dx * dy) ** 0.5
    return num / den if den else None


def dense_ranks(vals: list[int]) -> list[int]:
    """Compress positions to 1..k while preserving order (ties keep order)."""
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    out = [0] * len(vals)
    for r, i in enumerate(order, 1):
        out[i] = r
    return out


def pct(a: int, b: int) -> float | None:
    return round(100 * a / b, 1) if b else None


# ---------------------------------------------------------------------- analysis

def analyze(raw: list[dict], only: list[str] | None = None) -> dict:
    # A row counts if it produced urls, even when an error was recorded after a
    # retry succeeded. 2 of the 2026-11-02 Firecrawl rows are exactly that;
    # dropping them understates the four-backend set by 6 result-slots.
    rows = [r for r in raw if r.get("urls")]
    present = sorted({r["backend"] for r in raw})
    use = [b for b in (only or present) if b in present]
    if only:
        rows = [r for r in rows if r["backend"] in only]

    queries = sorted({r["query"] for r in rows})
    cls_of = {r["query"]: r.get("class") for r in raw}

    # ---- reliability + latency (over every raw row, including failures)
    status = {}
    for b in use:
        braw = [r for r in raw if r["backend"] == b]
        got = [r for r in braw if r.get("urls")]
        lat = [r["ms"] for r in got if r.get("ms") is not None]
        lat.sort()
        def q(p: float) -> int | None:
            # nearest-rank over successful calls (p90 reproduces the report exactly)
            return lat[max(0, math.ceil(p * len(lat)) - 1)] if lat else None
        status[b] = {
            "queries": len(braw),
            "ok": len(got),
            "failed": len(braw) - len(got),
            "recovered_after_error": sum(1 for r in got if r.get("error")),
            "p50_ms": q(0.50),
            "p90_ms": q(0.90),
            "mean_results": round(sum(len(r["urls"]) for r in got) / len(got), 1) if got else None,
        }

    # ---- per query -> backend -> ordered normalised urls
    per_q: dict[str, dict[str, list[str]]] = {}
    for r in rows:
        per_q.setdefault(r["query"], {})[r["backend"]] = [norm(u) for u in r["urls"]]

    # ---- consensus over distinct (query, url) pairs
    consensus = {str(n): 0 for n in range(1, len(use) + 1)}
    distinct = 0
    for q in queries:
        seen: dict[str, int] = {}
        for b in use:
            for u in set(per_q.get(q, {}).get(b, [])):
                seen[u] = seen.get(u, 0) + 1
        distinct += len(seen)
        for c in seen.values():
            consensus[str(c)] = consensus.get(str(c), 0) + 1

    # ---- unique contribution: results no other backend in the set returned
    unique = {}
    for b in use:
        own = uniq = 0
        by = {c: {"unique": 0, "own": 0} for c in sorted({cls_of[q] for q in queries if cls_of.get(q)})}
        for q in queries:
            mine = set(per_q.get(q, {}).get(b, []))
            others = set()
            for o in use:
                if o != b:
                    others |= set(per_q.get(q, {}).get(o, []))
            c = cls_of.get(q) or "unknown"
            by.setdefault(c, {"unique": 0, "own": 0})
            own += len(mine)
            u = len(mine - others)
            uniq += u
            by[c]["own"] += len(mine)
            by[c]["unique"] += u
        for v in by.values():
            v["pct"] = pct(v["unique"], v["own"])
        unique[b] = {
            "unique_urls": uniq,
            "own_urls": own,
            "unique_pct_of_own": pct(uniq, own),
            "by_class": by,
        }

    # ---- pairwise
    pairs = {}
    for a, b in combinations(use, 2):
        jac, shared, top1 = [], [], []
        rho_pos, rho_dense = [], []
        for q in queries:
            la, lb = per_q.get(q, {}).get(a, []), per_q.get(q, {}).get(b, [])
            sa, sb = set(la), set(lb)
            if not sa and not sb:
                continue
            union = sa | sb
            jac.append(len(sa & sb) / len(union) if union else 0.0)
            sh = sa & sb
            shared.append(len(sh))
            if la and lb and la[0] == lb[0]:
                top1.append(1)
            if len(sh) >= 4:                      # same threshold as the reports
                both = [u for u in la if u in sh]
                pa = [la.index(u) + 1 for u in both]
                pb = [lb.index(u) + 1 for u in both]
                r1 = pearson(pa, pb)              # positions as ranks (Spearman)
                r2 = pearson(dense_ranks(pa), dense_ranks(pb))
                if r1 is not None:
                    rho_pos.append(r1)
                if r2 is not None:
                    rho_dense.append(r2)
        pairs[f"{a}|{b}"] = {
            "queries": len(jac),
            "mean_jaccard": round(sum(jac) / len(jac), 3) if jac else None,
            "mean_shared_top10": round(sum(shared) / len(shared), 1) if shared else None,
            "top1_agreement_pct": pct(sum(top1), len(jac)),
            "rank_corr_positions": round(sum(rho_pos) / len(rho_pos), 2) if rho_pos else None,
            "rank_corr_dense": round(sum(rho_dense) / len(rho_dense), 2) if rho_dense else None,
            "n_with_corr": len(rho_pos),
        }

    return {
        "backends": use,
        "queries": len(queries),
        "distinct_urls": distinct,
        "mean_distinct_per_query": round(distinct / len(queries), 1) if queries else None,
        "consensus": consensus,
        "consensus_pct": {k: pct(v, distinct) for k, v in sorted(consensus.items())},
        "status": status,
        "unique": unique,
        "pairs": pairs,
    }


# -------------------------------------------------------------------------- cli

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", nargs="?", help="path to <run>/raw.json")
    ap.add_argument("--all", help="directory containing <date>/raw.json datasets")
    ap.add_argument("--trio", action="store_true", help="restrict the set to brave/exa/tavily")
    ap.add_argument("--write", action="store_true", help="write summary.json beside raw.json")
    args = ap.parse_args()
    only = TRIO if args.trio else None

    if args.all:
        out = {}
        for f in sorted(Path(args.all).glob("*/raw.json")):
            out[f.parent.name] = analyze(json.loads(f.read_text()), only)
        print(json.dumps(out, indent=1))
        return 0

    if not args.raw:
        ap.error("give a raw.json path or --all DIR")

    path = Path(args.raw)
    summary = analyze(json.loads(path.read_text()), only)
    if args.write:
        dest = path.parent / "summary.json"
        dest.write_text(json.dumps(summary, indent=1) + "\n")
        print(f"wrote {dest}", file=sys.stderr)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
