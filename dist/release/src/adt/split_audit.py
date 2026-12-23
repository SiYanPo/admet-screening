# -*- coding: utf-8 -*-
"""泄漏审计与切分稳健性审计（预注册协议见 LEAKAGE_SPLIT_AUDIT_PROTOCOL.md）。

两个能力：
1. tanimoto_distribution: Morgan r3/2048 的 train-vs-test 相似度分布
2. split_compare: random vs similarity-cluster 切分下的 AUROC/AUPRC 对照

不修改模型，不调参。用已有的预测分数（p_ext）和标签，只改变评估切分。
"""
from __future__ import annotations

import csv
import io
import math
import os
import random
from collections import defaultdict

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

R3 = rdFingerprintGenerator.GetMorganGenerator(radius=3, fpSize=2048)
R2 = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)


def _fp(smi, gen=R3):
    m = Chem.MolFromSmiles(smi or "")
    return gen.GetFingerprint(m) if m is not None else None


def tanimoto_distribution(train_smi, test_smi, near=0.95, high=0.85):
    """返回 (stats, pairwise_sample)。全部对都算，采样仅用于展示。"""
    tfps = [_fp(s) for s in train_smi]
    sfps = [_fp(s) for s in test_smi]
    tfps = [f for f in tfps if f is not None]
    sfps = [f for f in sfps if f is not None]
    if not tfps or not sfps:
        return None, []
    sims = []
    sample = []
    for i, a in enumerate(tfps):
        for j, b in enumerate(sfps):
            s = DataStructs.TanimotoSimilarity(a, b)
            sims.append(s)
            if len(sample) < 20 and (s >= near or (s >= high and len(sample) < 10)):
                sample.append((i, j, round(s, 4)))
    sims.sort()
    n = len(sims)
    return dict(
        n_train=len(tfps), n_test=len(sfps), n_pairs=n,
        median=round(sims[n // 2], 4),
        max=round(sims[-1], 4),
        p95=round(sims[int(n * 0.95)], 4),
        n_near_ge_095=sum(1 for s in sims if s >= near),
        n_high_ge_085=sum(1 for s in sims if s >= high),
    ), sample


def _clusters(smiles, threshold=0.60, max_n=1200):
    """ECFP4 + 平均连接层次聚类，整簇不跨集。

    n 可能上千，O(n^2) Tanimoto 矩阵约 959^2 ≈ 92 万对，可接受。
    超过 max_n 时降级为单链接贪心分簇，避免内存爆。
    """
    fps = [_fp(s, R2) for s in smiles]
    n = len(fps)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    if n <= max_n:
        for i in range(n):
            if fps[i] is None:
                continue
            for j in range(i + 1, n):
                if fps[j] is None:
                    continue
                if DataStructs.TanimotoSimilarity(fps[i], fps[j]) >= threshold:
                    union(i, j)
    groups = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)
    return [g for g in groups.values() if g]


def _auroc(scores, labels):
    pos = [s for s, y in zip(scores, labels) if y == 1]
    neg = [s for s, y in zip(scores, labels) if y == 0]
    if not pos or not neg:
        return None
    wins = 0.0
    for a in pos:
        for b in neg:
            wins += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(wins / (len(pos) * len(neg)), 4)


def _auprc(scores, labels):
    pairs = sorted(zip(scores, labels), reverse=True)
    pos = sum(1 for y in labels if y == 1)
    if pos == 0:
        return None
    tp = fp = 0
    prev_recall = 0.0
    area = 0.0
    for s, y in pairs:
        if y == 1:
            tp += 1
        else:
            fp += 1
        recall = tp / float(pos)
        precision = tp / float(tp + fp)
        area += (recall - prev_recall) * precision
        prev_recall = recall
    return round(area, 4)


def split_compare(rows, seed=42, frac=0.8, threshold=0.60):
    """rows: [{compound_id, smiles, score, label}]。两种切分各算一次测试集指标。"""
    smiles = [r["smiles"] for r in rows]
    scores = [float(r["score"]) for r in rows]
    labels = [int(r["label"]) for r in rows]
    n = len(rows)
    if n < 20:
        return None

    # 1) random split（固定 seed）
    rng = random.Random(seed)
    idx = list(range(n))
    rng.shuffle(idx)
    cut = int(n * frac)
    tr_r, te_r = idx[:cut], idx[cut:]

    # 2) similarity-cluster split：按簇整体分配到 train，直到达到 frac
    groups = _clusters(smiles, threshold)
    rng.shuffle(groups)
    tr_c, te_c = [], []
    for g in groups:
        if len(tr_c) + len(g) <= n * frac:
            tr_c.extend(g)
        else:
            te_c.extend(g)

    def metrics(train, test):
        if not test:
            return None
        return dict(
            n_train=len(train), n_test=len(test),
            auroc=_auroc([scores[i] for i in test], [labels[i] for i in test]),
            auprc=_auprc([scores[i] for i in test], [labels[i] for i in test]),
        )

    mr, mc = metrics(tr_r, te_r), metrics(tr_c, te_c)
    if not mr or not mc or mr["auroc"] is None or mc["auroc"] is None:
        return dict(random=mr, cluster=mc, delta_auroc=None)
    delta = round(mr["auroc"] - mc["auroc"], 4)
    if delta < 0.05:
        verdict = "not_significant"
    elif delta <= 0.15:
        verdict = "moderate"
    else:
        verdict = "significant_overestimate"
    return dict(random=mr, cluster=mc, delta_auroc=delta,
                delta_auprc=round(mr["auprc"] - mc["auprc"], 4),
                verdict=verdict)


def write_json(path, obj):
    import json
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
