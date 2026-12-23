# -*- coding: utf-8 -*-
"""P2：真实标签方差替代全 0 代理（2026-12-09）。

问题：原 abstention_decouple.py 用 NPASS 结构作参照集，但该集无 hERG 标签，
local_variance 全 0，导致 novelty/variance 正交审计被审稿人反驳为
"方差信号是常数，所谓正交是伪相关"。

方案：用 hERG holdout 自带的真实 y 标签（959 分子，602 阳性/357 阴性），
做 leave-one-out kNN 标签方差——每个分子从其余 958 个中找 k=10 个最近邻，
计算邻居真实标签的方差。这是真实的局部标签方差，不依赖任何外部数据。

同时执行用户引用的"距离控制"审计：按 novelty 距离分位数分层后，
检查 novelty-high 与 variance-high 的分配是否仍正交（共模误差检查）。
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
from collections import Counter

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

R3 = rdFingerprintGenerator.GetMorganGenerator(radius=3, fpSize=2048)
K = 10


def _fp(smi):
    m = Chem.MolFromSmiles(smi or "")
    return R3.GetFingerprint(m) if m is not None else None


def hERG_real_variance(csv_path, k=K):
    """返回 [{compound_id, novelty, local_variance, max_tanimoto, label}]。"""
    rows = list(csv.DictReader(io.open(csv_path, encoding="utf-8-sig")))
    fps = [_fp(r.get("smiles")) for r in rows]
    ok = [i for i, f in enumerate(fps) if f is not None]
    ys = [float(r.get("y") or 0) for r in rows]

    out = []
    for i in ok:
        sims = sorted(
            ((DataStructs.TanimotoSimilarity(fps[i], fps[j]), ys[j])
             for j in ok if j != i),
            key=lambda x: -x[0],
        )
        top = sims[:k]
        lab = [y for _, y in top]
        mean = sum(lab) / float(len(lab))
        var = sum((y - mean) ** 2 for y in lab) / float(len(lab))
        max_sim = top[0][0] if top else 0.0
        out.append(dict(
            compound_id=rows[i].get("chembl_id", "row_%d" % i),
            label=ys[i],
            max_tanimoto=round(max_sim, 4),
            novelty=round(1.0 - max_sim, 4),
            local_variance=round(var, 4),
            n_neighbors=len(top),
        ))
    return out


def distance_controlled_audit(rows, q=0.75, n_bins=5):
    """按 novelty 距离分位数分层后，检查 variance-high 在各层的分布。

    若 variance-high 在各距离层均匀分布 → 正交性不是距离共模造成的。
    若方差高集中在某一距离层 → 共模效应存在，须写进 Limitations。
    """
    s = sorted(rows, key=lambda r: r["novelty"])
    bins = [s[int(len(s) * i / n_bins):int(len(s) * (i + 1) / n_bins)]
            for i in range(n_bins)]
    vt = sorted(r["local_variance"] for r in rows)[int(len(rows) * q)]
    tiers = []
    for bi, b in enumerate(bins):
        n_vhigh = sum(1 for r in b if r["local_variance"] >= vt)
        tiers.append(dict(
            distance_bin=bi + 1,
            novelty_range=[round(b[0]["novelty"], 4), round(b[-1]["novelty"], 4)],
            n=len(b),
            n_variance_high=n_vhigh,
            frac_variance_high=round(n_vhigh / float(len(b)), 4) if b else 0.0,
        ))
    fracs = [t["frac_variance_high"] for t in tiers]
    spread = round(max(fracs) - min(fracs), 4) if fracs else None
    verdict = ("common_mode_detected" if spread is not None and spread > 0.30
               else "no_common_mode")
    return dict(tiers=tiers, variance_threshold=round(vt, 4),
                frac_spread_across_distance_bins=spread, verdict=verdict)


def write_csv(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow(r)


if __name__ == "__main__":
    src = "out_ext/external/herg_holdout_rows.csv"
    outdir = "out_audit/p2_real_variance"
    rows = hERG_real_variance(src)
    os.makedirs(outdir, exist_ok=True)
    write_csv(os.path.join(outdir, "herg_real_variance.csv"), rows)
    audit = distance_controlled_audit(rows)
    audit["n"] = len(rows)
    audit["label_positive"] = sum(1 for r in rows if r["label"] == 1.0)
    audit["note"] = "k=10 leave-one-out on hERG holdout with real y labels; " \
                    "replaces all-zero NPASS proxy"
    with io.open(os.path.join(outdir, "distance_controlled_audit.json"), "w",
                 encoding="utf-8", newline="\n") as fh:
        json.dump(audit, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("n=%d var>0=%d median_var=%.4f" % (
        len(rows), sum(1 for r in rows if r["local_variance"] > 0),
        sorted(r["local_variance"] for r in rows)[len(rows) // 2]))
    print("distance-control:", audit["verdict"], "spread=", audit["frac_spread_across_distance_bins"])
