# REUSE compliance statement

This repository is licensed under the **MIT License** (see `LICENSE`). The following
clarifies, file by file, the licensing of material that is not authored here.

## Code

All Python source under `adt/`, `tools/`, `run_keystone.py`, and helper modules is
licensed MIT, copyright 2026 admet-screening contributors.

## Third-party model weights (not redistributed)

- `assets/models/molformer/` holds files downloaded from IBM's public
  `ibm-research/MoLFormer-XL-both-10pct` release on Hugging Face. The model code and
  weights are **not** covered by this repository's MIT licence; they remain under the
  license attached to IBM's release (Apache-2.0 for the MoLFormer model code). These
  files are cached locally for reproducibility only and are excluded from the
  archived source snapshot; downstream users must obtain them from the upstream
  release and comply with that license. The analysis is fully specified by
  `tools/rx_p1_modern_molformer.py` and Table S45 without redistributing weights.

## Data

All datasets are third-party public datasets (TDC, DILIrank, oneADMET, BindingDB,
OpenADMET, MoleculeNet, ChEMBL, Tox21). Their licenses are recorded per source in
Supplementary Note 1 and the Methods "Additional panels and external cohorts" section.
No dataset is redistributed here; only derived summary statistics ship in the
supplementary tables.

## Manuscript and supplementary material

The manuscript, figures and supplementary tables distributed with the submission are
licensed CC-BY-4.0.

## How to verify provenance

`ARCHIVE_MANIFEST.json` records the exact commit hash, the reserved Zenodo DOI, and
SHA-256 checksums of every script and supplementary table in the submission snapshot.
