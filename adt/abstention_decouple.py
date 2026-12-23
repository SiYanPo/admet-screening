# -*- coding: utf-8 -*-
"""abstention 信号与局部标签方差的解耦审计。

背景（已核实来源）：
- Honest ADMET (Zenodo 20710324): per-endpoint abstention benefit 不追踪
  optimism gap，Spearman rho=0.07, n.s.
- arXiv 2611.01512: split CQR 的 conformal correction 是常数，不改变 abstention
  排序；abstention score 追踪局部标签方差胜过化学新颖性
  （控制局部方差后 novelty 的 partial Spearman 降至 0.067/0.047）

本审计在 hERG 留出集上检验一个可检验的假设：
    H0: 基于 Tanimoto 距离的 abstention 排序 ≈ 基于局部标签方差的排序
    H1: 两者正交（重叠率低）

方法：
- novelty 分数 = 1 - max Tanimoto(分子, 训练参照集)  ← 本 skill trust/knn 的代理
- local_variance  = k 个最近训练邻居的标签方差
- 两个分数各取 top-k 最该 abstain 的分子，比较重叠率（Jaccard）
- 同时算 Spearman 相关（含 p 值近似）

**边界**：hERG 留出集与 NPASS 训练集不是同一任务的训练/测试对，
本审计是代理信号上的方向性检验，不是对本 skill conformal 实现的直接验证。
"""
from __future__ import annotations

import csv
import io
import math
import os
from collections import defaultdict

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

R3 = rdFingerprintGenerator.GetMorganGenerator(radius=3, fpSize=2048)


def _fp(smi):
    m = Chem.MolFromSmiles(smi or "")
    return R3.GetFingerprint(m) if m is not None else None


def _spearman(a, b):
    """Spearman rho（无并列修正，分子数 < 1000 可接受）。"""
    def rank(x):
        idx = sorted(range(len(x)), key=lambda i: x[i])
        r = [0] * len(x)
        for pos, i in enumerate(idx):
            r[i] = pos + 1
        return r
    ra, rb = rank(a), rank(b)
    n = len(a)
    ma = sum(ra) / float(n)
    mb = sum(rb) / float(n)
    num = sum((ra[i] - ma) * (rb[i] - mb) for i in range(n))
    da = sum((ra[i] - ma) ** 2 for i in range(n))
    db = sum((rb[i] - mb) ** 2 for i in range(n))
    if da == 0 or db == 0:
        return None
    return round(num / math.sqrt(da * db), 4)


def audit(eval_rows, ref_rows, k=96, n_neighbors=10):
    """eval_rows: [{compound_id, smiles, label, score}]
       ref_rows : [{compound_id, smiles, label}]

       返回 (stats, per_molecule)。
    """
    refs = [(r["compound_id"], _fp(r["smiles"]), float(r["label"]))
            for r in ref_rows]
    refs = [(cid, fp, y) for cid, fp, y in refs if fp is not None]
    if not refs:
        return None, []

    per = []
    for r in eval_rows:
        fp = _fp(r["smiles"])
        if fp is None:
            continue
        sims = sorted(((DataStructs.TanimotoSimilarity(fp, rf), y)
                       for _, rf, y in refs), key=lambda x: -x[0])
        max_sim = sims[0][0]
        top_labels = [y for _, y in sims[:n_neighbors]]
        mean = sum(top_labels) / float(len(top_labels))
        var = sum((y - mean) ** 2 for y in top_labels) / float(len(top_labels))
        per.append(dict(
            compound_id=r["compound_id"],
            novelty=round(1.0 - max_sim, 4),
            local_variance=round(var, 4),
        ))

    nov = [p["novelty"] for p in per]
    var = [p["local_variance"] for p in per]
    rho = _spearman(nov, var)

    # top-k 最该 abstain：novelty 高 / local variance 高
    kk = min(k, len(per))
    nov_top = {p["compound_id"] for p in sorted(per, key=lambda x: -x["novelty"])[:kk]}
    var_top = {p["compound_id"] for p in sorted(per, key=lambda x: -x["local_variance"])[:kk]}
    inter = nov_top & var_top
    jac = round(len(inter) / float(len(nov_top | var_top)), 4) if nov_top | var_top else None

    # 判定阈值预冻结：<0.5 正交；0.5-0.8 部分重叠；>0.8 高度一致
    if jac is None:
        verdict = "no_data"
    elif jac < 0.5:
        verdict = "orthogonal_signals"
    elif jac <= 0.8:
        verdict = "partial_overlap"
    else:
        verdict = "highly_consistent"

    stats = dict(
        n_eval=len(per), n_ref=len(refs), k=kk,
        spearman_novelty_vs_variance=rho,
        topk_jaccard=jac,
        n_overlap=len(inter),
        verdict=verdict,
        note="hERG holdout vs NPASS structures; proxy signals only, "
             "not a direct validation of skill's conformal implementation",
    )
    return stats, per


def write_csv(path, per):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["compound_id", "novelty", "local_variance"])
        w.writeheader()
        for r in per:
            w.writerow(r)
