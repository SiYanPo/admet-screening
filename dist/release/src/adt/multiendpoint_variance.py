# -*- coding: utf-8 -*-
"""P2 多端点真实标签方差审计（2026-12-09）。

在 ≥3 个 TDC 端点 + hERG 上重复：
1) leave-one-out kNN 真实标签方差（k=10）
2) novelty/variance 的 Spearman 与 top-k Jaccard
3) 距离控制审计（novelty 分层后 variance-high 分布）
回答审稿人："单端点正交性是否是端点特异性现象？"
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import sys

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

from adt.tdc_name_to_smiles import collect_endpoints, CACHE, _load_cache

R3 = rdFingerprintGenerator.GetMorganGenerator(radius=3, fpSize=2048)
OUT = "out_audit/p2_multiendpoint"


def _fp(smi):
    m = Chem.MolFromSmiles(smi or "")
    return R3.GetFingerprint(m) if m is not None else None


def _spearman(a, b):
    def rank(x):
        idx = sorted(range(len(x)), key=lambda i: x[i])
        r = [0] * len(x)
        for pos, i in enumerate(idx):
            r[i] = pos + 1
        return r
    ra, rb = rank(a), rank(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((ra[i] - ma) * (rb[i] - mb) for i in range(n))
    da = sum((ra[i] - ma) ** 2 for i in range(n))
    db = sum((rb[i] - mb) ** 2 for i in range(n))
    return round(num / math.sqrt(da * db), 4) if da * db else None


def audit_one(records, k=10, topfrac=0.25):
    """records: [{compound_id, smiles, label}]"""
    rows = [r for r in records if r.get("smiles")]
    fps = [_fp(r["smiles"]) for r in rows]
    ok = [i for i, f in enumerate(fps) if f is not None]
    ys = [float(r["label"]) for r in rows]
    out = []
    for i in ok:
        sims = sorted(((DataStructs.TanimotoSimilarity(fps[i], fps[j]), ys[j])
                       for j in ok if j != i), key=lambda x: -x[0])[:k]
        if not sims:
            continue
        lab = [y for _, y in sims]
        mean = sum(lab) / float(len(lab))
        var = sum((y - mean) ** 2 for y in lab) / float(len(lab))
        out.append(dict(compound_id=rows[i]["compound_id"],
                        novelty=round(1.0 - sims[0][0], 4),
                        local_variance=round(var, 4)))
    if len(out) < 20:
        return dict(n=len(out), status="insufficient")
    nov = [r["novelty"] for r in out]
    var = [r["local_variance"] for r in out]
    rho = _spearman(nov, var)
    kt = max(1, int(len(out) * topfrac))
    nt = {r["compound_id"] for r in sorted(out, key=lambda x: -x["novelty"])[:kt]}
    vt = {r["compound_id"] for r in sorted(out, key=lambda x: -x["local_variance"])[:kt]}
    jac = round(len(nt & vt) / float(len(nt | vt)), 4)
    # 距离控制：5 层
    s = sorted(out, key=lambda r: r["novelty"])
    bins = [s[int(len(s) * i / 5):int(len(s) * (i + 1) / 5)] for i in range(5)]
    vth = sorted(var)[int(len(var) * 0.75)]
    fracs = []
    for b in bins:
        nh = sum(1 for r in b if r["local_variance"] >= vth)
        fracs.append(nh / float(len(b)) if b else 0.0)
    spread = round(max(fracs) - min(fracs), 4)
    return dict(
        n=len(out), status="ok",
        spearman=rho, topk_jaccard=jac, overlap=len(nt & vt), k_top=kt,
        variance_nonzero=sum(1 for v in var if v > 0),
        median_variance=round(sorted(var)[len(var) // 2], 4),
        distance_spread=spread,
        distance_verdict=("common_mode_detected" if spread > 0.30 else "no_common_mode"),
    )


def main():
    os.makedirs(OUT, exist_ok=True)
    cache = _load_cache()
    data = collect_endpoints("instances/v350/tdc/tdc_adme_measurements.csv",
                             ["tdc_pgp_substrate", "tdc_caco2_permeability",
                              "tdc_bioavailability"], max_per_endpoint=120)
    results = {}
    for ep, d in data.items():
        recs = []
        for r in d["records"]:
            smi = cache.get(r["compound_id"])
            if smi:
                recs.append(dict(compound_id=r["compound_id"], smiles=smi,
                                 label=r["label"]))
        results[ep] = audit_one(recs)
        print(ep, results[ep], flush=True)

    # hERG 自带 SMILES + y
    hers = list(csv.DictReader(io.open("out_ext/external/herg_holdout_rows.csv",
                                       encoding="utf-8-sig")))
    results["hERG"] = audit_one([
        dict(compound_id=r["chembl_id"], smiles=r["smiles"], label=float(r["y"]))
        for r in hers
    ])
    print("hERG", results["hERG"], flush=True)

    with io.open(os.path.join(OUT, "multiendpoint_summary.json"), "w",
                 encoding="utf-8", newline="\n") as fh:
        json.dump(dict(
            results=results,
            note=("k=10 leave-one-out on TDC endpoints (names→SMILES via PubChem) "
                  "and hERG holdout with real y labels. "
                  "Spearman/Jaccard now measured across 4 endpoints to test "
                  "whether decoupling is endpoint-specific."),
        ), fh, ensure_ascii=False, indent=2)
        fh.write("\n")


if __name__ == "__main__":
    main()
