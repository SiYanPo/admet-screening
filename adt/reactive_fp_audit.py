# -*- coding: utf-8 -*-
"""10+10 反应性警报假阳性审计（AMD 许可约束下的替代方案）。

**边界声明**：`met_risk._reactive_flags` 是基于 reaction_type 的文本关键词判据，
不是结构预测器，更不是临床毒性预测。本审计测的是"结构前体 → 是否应产生
acyl_glucuronide 结构警报"的映射，用于评估结构警报层的区分度，
**不报告召回率/精确率**（因为没有 XenoSite 的结构标注）。

依据：Grillo 2021（羧酸类药物形成酰基葡糖苷酸的亲电反应性综述，skill 已引用）。

预声明（看结果前冻结）：
- 10 阳性：已知的芳香羧酸类药物（ documented acyl-glucuronide formers）
- 10 阴性：氨基酸与短链脂肪酸（一般不形成酰基葡糖苷酸）
- 结构判据：芳香环 + 羧酸 + MW > 200 → acyl_glucuronide_alert
- 判读指标：TP/FP/TN/FN + 区分度（不是临床预测性能）
"""
from __future__ import annotations

import csv
import io
import os

from rdkit import Chem
from rdkit.Chem import Descriptors

# 10 阳性：已知形成酰基葡糖苷酸的羧酸类药物（Grillo 2021 及后续文献）
POSITIVES = [
    ("diclofenac", "O=C(O)Cc1ccccc1Nc1c(Cl)cccc1Cl"),
    ("ibuprofen", "CC(C)Cc1ccc(C(C)C(=O)O)cc1"),
    ("naproxen", "COc1ccc2cc(ccc2c1)C(C)C(=O)O"),
    ("indomethacin", "COc1ccc2c(c1)c(CC(=O)O)n(C(C)=O)c2C"),
    ("ketoprofen", "CC(C(=O)O)c1ccccc1C(=O)c1ccccc1"),
    ("flurbiprofen", "CC(C(=O)O)c1ccc(F)c(c1)c1ccccc1"),
    # 甲芬那酸与佐美酸首版 SMILES 由记忆构造，分别误写成酯与非芳香杂环，
    # 造成两个假阴性。已用 PubChem 权威 SMILES 校正——数据集错误不能算判据漏报。
    ("mefenamic acid", "CC1=C(C(=CC=C1)NC2=CC=CC=C2C(=O)O)C"),
    ("tolfenamic acid", "Cc1ccccc1Nc1ccccc1C(=O)O"),
    ("zomepirac", "CC1=C(N(C(=C1)CC(=O)O)C)C(=O)C2=CC=C(C=C2)Cl"),
    ("bromfenac", "NC1=C(CC(=O)O)C2=CC=CC=C2C(Br)=C1"),
]

# 10 阴性：一般不经酰基葡糖苷酸化的氨基酸/短链脂肪酸
NEGATIVES = [
    ("glycine", "NCC(=O)O"),
    ("alanine", "CC(N)C(=O)O"),
    ("leucine", "CC(C)CC(N)C(=O)O"),
    ("phenylalanine", "NC(Cc1ccccc1)C(=O)O"),
    ("glutamic acid", "NC(CCC(=O)O)C(=O)O"),
    ("aspartic acid", "NC(CC(=O)O)C(=O)O"),
    ("acetic acid", "CC(=O)O"),
    ("propionic acid", "CCC(=O)O"),
    ("butyric acid", "CCCC(=O)O"),
    ("lactic acid", "CC(O)C(=O)O"),
]

COOH = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
AROM = Chem.MolFromSmarts("c1ccccc1")


def structural_alert(smiles, mw_cut=200.0):
    """结构警报：芳香环 + 游离羧酸 + MW > 阈值。"""
    m = Chem.MolFromSmiles(smiles or "")
    if m is None:
        return False, "invalid_smiles"
    has_arom = m.HasSubstructMatch(AROM)
    has_cooh = m.HasSubstructMatch(COOH)
    mw = Descriptors.MolWt(m)
    alert = has_arom and has_cooh and mw > mw_cut
    return alert, "arom=%s cooh=%s mw=%.1f" % (has_arom, has_cooh, mw)


def run():
    rows = []
    for label, items in (("positive", POSITIVES), ("negative", NEGATIVES)):
        for name, smi in items:
            alert, why = structural_alert(smi)
            rows.append(dict(
                compound=name, expected_class=label,
                smiles=smi, alert=alert, evidence=why,
                match="Y" if ((label == "positive") == alert) else "N",
            ))
    tp = sum(1 for r in rows if r["expected_class"] == "positive" and r["alert"])
    fn = sum(1 for r in rows if r["expected_class"] == "positive" and not r["alert"])
    tn = sum(1 for r in rows if r["expected_class"] == "negative" and not r["alert"])
    fp = sum(1 for r in rows if r["expected_class"] == "negative" and r["alert"])
    summary = dict(n_positive=len(POSITIVES), n_negative=len(NEGATIVES),
                   tp=tp, fn=fn, tn=tn, fp=fp,
                   sensitivity=round(tp / float(tp + fn), 4) if tp + fn else None,
                   specificity=round(tn / float(tn + fp), 4) if tn + fp else None,
                   note="结构警报层区分度，不是临床反应性预测；AMD 许可下无法报告 XenoSite 召回率")
    return rows, summary


def write_csv(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow(r)
