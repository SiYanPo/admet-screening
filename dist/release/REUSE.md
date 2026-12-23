# What can be rebuilt, and what must be re-downloaded

## Rebuildable from this archive

- The thirteen-endpoint x nine-cost-point result table (`src/results/`)
- The mechanism audit, compound-level bootstrap, decision-cost residuals
- The 15-item numeric reconciliation ledger
- All six figures, from `SourceData/` shipped with the manuscript

## Must be re-downloaded (not redistributed)

| Dataset | Why | How |
|---|---|---|
| TDC ADMET group endpoints | academic licence, no redistribution | `from tdc.single_pred import ADMET` (see `src/adt/run_keystone.py`) |
| FDA DILIrank 2.0 | government dataset, provenance included only | https://www.fda.gov/science-research/liver-toxicity-knowledge-base-ltkb |

## Not deterministic across machines

- Random-forest fits depend on the BLAS build; seeds are fixed but
  floating-point reduction order is not. Reproduced values may differ in the
  fourth decimal. The manuscript reports medians across seeds, which are
  stable to that order (see the seed-count ablation, Supplementary Table S8).
