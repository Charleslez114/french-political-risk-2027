"""Run the full analysis on data/raw and publish the results.

Outputs:
    reports/ANALYSIS.md      human-readable report with every table
    reports/results.json     headline numbers
    reports/tables/*.csv     all result tables
    site/index.html          interactive dashboard (GitHub Pages)

Usage:
    python scripts/run_analysis.py              # everything
    python scripts/run_analysis.py --no-forecast  # Stage 1 and dashboard only (fast)
"""

from __future__ import annotations

import argparse
import sys
import time
import warnings

from fpr import config
from fpr.analysis import stage1
from fpr.forecast import stage2
from fpr.report import site, tables


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-forecast", action="store_true", help="skip Stage 2 (walk-forward takes ~5 min)")
    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")

    t = time.time()
    print("==> Stage 1")
    s1 = stage1.run(config.DATA_RAW)
    print(f"    done in {time.time() - t:.0f}s, errors: {s1['errors'] or 'none'}")

    s2: dict = {"errors": {}}
    if not args.no_forecast:
        t = time.time()
        print("==> Stage 2")
        s2 = stage2.run(s1["weekly"], config.DATA_RAW, cache=tables.REPORTS / "tables" / "walk_forward.csv")
        print(f"    done in {time.time() - t:.0f}s, errors: {s2['errors'] or 'none'}")

    head = tables.headline(s1, s2)
    tables.save_tables(s1, s2)
    md = tables.write_markdown(s1, s2, head)
    page = site.build(config.DATA_RAW, s1, s2, head)
    print(f"==> wrote {md.relative_to(config.ROOT)} and {page.relative_to(config.ROOT)}")
    return 1 if head["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
