#!/usr/bin/env python3
"""
tests/test_pipeline.py — stdlib unittest, no network, no keys.

Two things are checked:

1. The published numbers are a regression test. If someone edits raw.json or the
   analysis, the headline claims break loudly.
2. run.py -> analyze.py round-trips: fake adapters produce a raw.json the analyzer
   accepts, so the driver and the analyzer agree on the schema.

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import analyze  # noqa: E402
import run as runner  # noqa: E402


def _load(date: str) -> list[dict]:
    return json.loads((ROOT / "datasets" / date / "raw.json").read_text())


class TestPublishedNumbers(unittest.TestCase):
    """The claims in README.md, recomputed from the shipped raw files."""

    def test_2026_10_29_trio(self):
        s = analyze.analyze(_load("2026-10-29"), ["brave", "exa", "tavily"])
        self.assertEqual(s["distinct_urls"], 1040)
        self.assertEqual(s["consensus"], {"1": 795, "2": 184, "3": 61})
        self.assertEqual(s["mean_distinct_per_query"], 23.1)
        self.assertEqual(
            {b: v["unique_pct_of_own"] for b, v in s["unique"].items()},
            {"brave": 48.2, "exa": 76.4, "tavily": 52.5},
        )
        self.assertEqual(s["pairs"]["brave|tavily"]["mean_jaccard"], 0.31)
        self.assertEqual(s["pairs"]["exa|tavily"]["top1_agreement_pct"], 2.2)

    def test_2026_11_02_trio_replicates(self):
        s = analyze.analyze(_load("2026-11-02"), ["brave", "exa", "tavily"])
        self.assertEqual(s["distinct_urls"], 1017)
        self.assertEqual(s["consensus"], {"1": 761, "2": 184, "3": 72})
        # the headline replicates within 2 points
        self.assertLess(abs(100 * 761 / 1017 - 100 * 795 / 1040), 2.0)

    def test_2026_12_18_trio(self):
        s = analyze.analyze(_load("2026-12-18"), ["brave", "exa", "tavily"])
        self.assertEqual(s["distinct_urls"], 1127)
        self.assertEqual(s["consensus"], {"1": 956, "2": 133, "3": 38})
        self.assertEqual(s["mean_distinct_per_query"], 25.0)
        self.assertEqual(
            {b: v["unique_pct_of_own"] for b, v in s["unique"].items()},
            {"brave": 63.9, "exa": 72.0, "tavily": 78.9},
        )
        self.assertEqual(s["pairs"]["exa|tavily"]["mean_jaccard"], 0.062)
        self.assertEqual(s["status"]["brave"]["failed"], 0)

    def test_2026_11_02_four_backends(self):
        s = analyze.analyze(_load("2026-11-02"))
        self.assertEqual(s["distinct_urls"], 1098)
        self.assertEqual(s["consensus"], {"1": 709, "2": 213, "3": 114, "4": 62})
        self.assertEqual(
            {b: v["unique_pct_of_own"] for b, v in s["unique"].items()},
            {"brave": 39.1, "exa": 68.3, "firecrawl": 21.3, "tavily": 32.7},
        )
        # 7 fatal + 2 recovered = 9 error strings, 38 rows with results
        self.assertEqual(s["status"]["firecrawl"]["ok"], 38)
        self.assertEqual(s["status"]["firecrawl"]["recovered_after_error"], 2)
        self.assertEqual(s["status"]["firecrawl"]["p90_ms"], 1428)

    def test_path_case_is_not_lowered(self):
        # lowercase would merge these and move the headline to 1,039
        self.assertEqual(analyze.norm("https://www.Reddit.com/r/LLMDevs/"), "reddit.com/r/LLMDevs")
        self.assertNotEqual(analyze.norm("reddit.com/r/LLMDevs"), analyze.norm("reddit.com/r/llmdevs"))

    def test_normalisation_is_idempotent(self):
        for r in _load("2026-10-29")[:40]:
            for u in r["urls"][:3]:
                self.assertEqual(analyze.norm(analyze.norm(u)), analyze.norm(u))


class TestRoundTrip(unittest.TestCase):
    """run.py writes a raw.json that analyze.py consumes, unchanged."""

    FAKE = {
        "brave": ["a.com/1", "a.com/2", "shared.com/x"],
        "exa": ["shared.com/x", "b.com/1"],
    }

    def setUp(self):
        for k in ("BRAVE_API_KEY", "EXA_API_KEY", "TAVILY_API_KEY", "FIRECRAWL_API_KEY"):
            os.environ.setdefault(k, "test")

    def test_fake_run_analyzes(self):
        calls = []

        def fake(backend, query, retries=1):
            calls.append((backend, query))
            return list(self.FAKE[backend]), 42, None

        original = runner.call
        runner.call = fake
        try:
            with tempfile.TemporaryDirectory() as d:
                argv = sys.argv
                sys.argv = ["run.py", "--out", d, "--backends", "brave,exa", "--queries", "2"]
                try:
                    rc = runner.main()
                finally:
                    sys.argv = argv
                self.assertEqual(rc, 0)
                raw = json.loads((Path(d) / "raw.json").read_text())
                self.assertEqual(len(raw), 4)  # 2 queries x 2 backends
                self.assertEqual(set(raw[0]), {"backend", "query", "ms", "urls", "error", "class"})
                s = analyze.analyze(raw)
                self.assertEqual(s["queries"], 2)
                self.assertEqual(s["distinct_urls"], 8)  # 4 distinct per query x 2 queries
        finally:
            runner.call = original

    def test_failures_are_recorded_not_raised(self):
        def boom(backend, query, retries=1):
            return [], 12, "HTTPError: 429"

        original = runner.call
        runner.call = boom
        try:
            with tempfile.TemporaryDirectory() as d:
                argv = sys.argv
                sys.argv = ["run.py", "--out", d, "--backends", "brave", "--queries", "1"]
                try:
                    runner.main()
                finally:
                    sys.argv = argv
                raw = json.loads((Path(d) / "raw.json").read_text())
                self.assertEqual(raw[0]["error"], "HTTPError: 429")
                self.assertEqual(analyze.analyze(raw)["distinct_urls"], 0)
        finally:
            runner.call = original


if __name__ == "__main__":
    unittest.main(verbosity=2)
