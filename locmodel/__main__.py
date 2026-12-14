"""CLI entry point: `python3 -m locmodel build <study>` / `verify <study>` / `list`."""

from __future__ import annotations

import argparse
import sys

from locmodel.config import list_studies
from locmodel.export import build_study, verify_study_ledger


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m locmodel", description="Shared France business location-model engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List configured studies")

    pb = sub.add_parser("build", help="Rebuild derived outputs and site HTML/JSON for a study (or 'all')")
    pb.add_argument("study", help="Study name (driving, beauty, hair, or all)")
    pb.add_argument("--fast", action="store_true", help="Reuse cached heavy multi-target HGB backtest if already present")

    pv = sub.add_parser("verify", help="Verify a study reproduces docs/review/NUMBERS.md within ±0.005 + page checker")
    pv.add_argument("study", help="Study name (driving, beauty, hair, or all)")
    pv.add_argument("--tol", type=float, default=0.005, help="Ledger tolerance (default 0.005)")

    args = ap.parse_args(argv)
    if args.cmd == "list":
        for s in list_studies():
            print(s)
        return 0

    targets = list_studies() if args.study == "all" else [args.study]
    if args.cmd == "build":
        for s in targets:
            res = build_study(s, fast=args.fast)
            print(f"BUILT {s}: {res}")
        return 0

    if args.cmd == "verify":
        all_ok = True
        for s in targets:
            ok, msgs = verify_study_ledger(s, tol=args.tol)
            for m in msgs:
                print(m)
            if not ok:
                all_ok = False
        return 0 if all_ok else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
