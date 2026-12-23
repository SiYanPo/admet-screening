# Source-level evidence admission in ADMET prediction

Reproducibility bundle for the manuscript. All numbers in the paper are
regenerated from `src/results/` plus the public datasets named in `REUSE.md`.

## Environment check

    pip install -r src/references/requirements.txt  # if present
    python -m adt env-audit

Expected versions are pinned in `src/references/VERSION_POLICY.yaml`.
A non-zero exit from `env-audit` means the environment does not match.

## Rebuild the headline numbers

    python -m adt.a1_mechanism            # mechanism audit (Table 1 mechanism claims)
    python -m adt.a2_compound_bootstrap   # compound-level intervals
    python -m adt.a3_assay_cost_algebra   # decision-cost residuals
    python -m adt.b2_external_delta       # external cohort
    python -m adt.reconciliation_ledger   # 15-item numeric ledger
    python -m adt.submission_gates --docx <manuscript>
    python -m adt.nc_compliance --docx <manuscript> --letter <cover letter>

## Licence

Code: MIT. Data derivatives: CC BY 4.0. Third-party datasets are not
redistributed; see `REUSE.md`.
