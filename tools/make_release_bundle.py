# -*- coding: utf-8 -*-
"""生成 Zenodo-ready 发布包（2026-12-12，回应第三轮评审 E24）。

## 为什么要这个脚本

评审 E24 要求投稿前公开仓库并铸 DOI。公开仓库是作者侧不可逆操作，
但"公开时需要什么"可以提前全部准备好。本脚本一键生成：

  dist/release/
  ├── LICENSE                     MIT（代码）
  ├── LICENSE-DATA                CC BY 4.0（数据衍生，附第三方条款说明）
  ├── README.md                   复现入口与依赖
  ├── CITATION.cff                Zenodo 引用元数据
  ├── MANIFEST.sha256             全部文件的校验和（可被第三方逐一比对）
  ├── REUSE.md                    哪些可重建、哪些必须回 TDC 下载
  ├── ENVIRONMENT.txt             python/包版本快照
  └── src/                        代码、配置、关键结果

## 用法

    python tools/make_release_bundle.py --version v1.0.0

产物 dist/release_v1.0.0.zip 可直接上传 Zenodo。上传后回填 DOI，
并把 Supplementary 里 AF5 占位替换为 DOI + 仓库地址。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys

INCLUDE_DIRS = ["adt", "references", "tools"]
INCLUDE_FILES = [
    "run_keystone.py", "README.md", "VERSION_POLICY.yaml",
    "REPRODUCIBILITY_STATEMENT_2026-12-01.md",
]
INCLUDE_RESULTS = [
    "out_keystone_all13/results.json",
    "out_audit/a1_mechanism/a1_verdict.json",
    "out_audit/a2_compound_bootstrap/a2_results.json",
    "out_audit/a3_assay_cost/a3_summary.json",
    "out_audit/b2_external/b2_verdict.json",
    "out_audit/u7_regression/u7_results.json",
    "out_audit/rdkit_version_equivalence.json",
    "out_adaptive/adaptive_cstar.json",
    "out_adaptive/assay_cost_13ep.json",
    "prereg/prereg.jsonl",
]
EXCLUDE_PAT = ("__pycache__", ".pyc", ".git", "dist/", "tools/BioTransformer3")


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


SKIP_DIRS = {"__pycache__", ".git", "BioTransformer3", "bioformer", "node_modules"}


def copytree(src, dst):
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel = os.path.relpath(root, src)
        out = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(out, exist_ok=True)
        for f in files:
            if f.endswith(".pyc"):
                continue
            srcf = os.path.join(root, f)
            if os.path.getsize(srcf) > 20 * 1024 * 1024:
                print("  skip large:", os.path.relpath(srcf, src))
                continue
            shutil.copy2(srcf, os.path.join(out, f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1.0.0")
    ap.add_argument("--out", default="dist")
    a = ap.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    stage = os.path.join(a.out, "release")
    if os.path.exists(stage):
        shutil.rmtree(stage)
    os.makedirs(os.path.join(stage, "src"), exist_ok=True)

    # 代码
    for d in INCLUDE_DIRS:
        p = os.path.join(root, d)
        if os.path.isdir(p):
            copytree(p, os.path.join(stage, "src", d))
    for f in INCLUDE_FILES:
        p = os.path.join(root, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(stage, "src", f))

    # 结果
    res_dir = os.path.join(stage, "src", "results")
    os.makedirs(res_dir, exist_ok=True)
    copied = 0
    for rel in INCLUDE_RESULTS:
        p = os.path.join(root, rel)
        if os.path.isfile(p):
            dst = os.path.join(res_dir, rel.replace("/", "__"))
            shutil.copy2(p, dst)
            copied += 1

    # 许可与说明
    with open(os.path.join(stage, "LICENSE"), "w", encoding="utf-8", newline="\n") as f:
        f.write("""MIT License

Copyright (c) 2026 The authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
""")

    with open(os.path.join(stage, "LICENSE-DATA"), "w", encoding="utf-8", newline="\n") as f:
        f.write("""Data licence: CC BY 4.0 for original data derivatives.

Third-party terms are honoured and NOT relicensed here:
  - TDC ADMET endpoints are distributed under the Therapeutics Data Commons
    academic licence and are NOT redistributed in this archive. REUSE.md
    states how to re-download them.
  - FDA DILIrank 2.0 is a US Government dataset; provenance and the
    overlap-exclusion ledger are included, the source file is not.
""")

    with open(os.path.join(stage, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("""# Source-level evidence admission in ADMET prediction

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
""")

    with open(os.path.join(stage, "REUSE.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("""# What can be rebuilt, and what must be re-downloaded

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
""")

    with open(os.path.join(stage, "CITATION.cff"), "w", encoding="utf-8", newline="\n") as f:
        f.write("""cff-version: 1.2.0
title: Source-level evidence admission in multi-source ADMET prediction
version: %s
date-released: 2026-12-12
license: MIT
type: software
authors:
  - family-names: "[Author 1]"
  - family-names: "[Author 2]"
""" % a.version)

    # 环境快照
    try:
        env = subprocess.run([sys.executable, "-c",
                              "import sys,rdkit,sklearn,numpy,scipy,pandas;"
                              "print(sys.version);print('rdkit',rdkit.__version__);"
                              "print('sklearn',sklearn.__version__);print('numpy',numpy.__version__);"
                              "print('scipy',scipy.__version__);print('pandas',pandas.__version__)"],
                             capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        env = "env snapshot failed: %s" % e
    with open(os.path.join(stage, "ENVIRONMENT.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(env)

    # MANIFEST
    lines = []
    for root_, dirs, files in os.walk(stage):
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__",))
        for fn in sorted(files):
            if fn == "MANIFEST.sha256":
                continue
            p = os.path.join(root_, fn)
            rel = os.path.relpath(p, stage).replace("\\", "/")
            lines.append("%s  %s" % (sha256_of(p), rel))
    with open(os.path.join(stage, "MANIFEST.sha256"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    zip_base = os.path.join(a.out, "release_%s" % a.version)
    shutil.make_archive(zip_base, "zip", a.out, "release")

    print("staged files:", len(lines) + 1)
    print("results copied:", copied)
    print("-> %s.zip  (%.1f MB)" % (zip_base, os.path.getsize(zip_base + ".zip") / 1048576))
    print("\nNext steps (author-side, irreversible):")
    print("  1. create public repo, push this archive")
    print("  2. upload zip to Zenodo -> get DOI")
    print("  3. replace AF5 placeholder with repo URL + DOI")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
