# -*- coding: utf-8 -*-
"""SoM 方案 A 可行性原型：用 RDKit MCS 从母体-产物对反推修饰位点。

这不是完整功能，只回答一个问题：在当前 17 个真实产物上，结构 diff 能否在
原子层面定位修饰，并且定位结果与 reaction_type 文本自洽？

若一致率高 → 方案 A 可进路线图；若低（例如质子化/互变异构导致 MCS 对不齐）
→ 需要重新评估，不能只看"成本低"就判断它值得做。
"""
from __future__ import annotations

import csv
import io
import os
import sys

from rdkit import Chem
from rdkit.Chem import rdFMCS

PARENTS = {
    "APAP": "CC(=O)Nc1ccc(O)cc1",
    "caffeic_acid": "O=C(O)C=Cc1ccc(O)c(O)c1",
    # quercetin：PubChem CID 5280343，C15H10O7，InChIKey
    # REFJWTPEDVJJIY-UHFFFAOYSA-N（此前凭记忆写的 FXNFXLAZJIZMTK... 是错的，
    # 已用 PubChem PUG-REST 核实并修正）
    "quercetin": "OC1=C(OC2=CC(=CC(=C2C1=O)O)O)C3=CC(O)=C(O)C=C3",
}


def _norm(smi):
    m = Chem.MolFromSmiles(smi or "")
    if m is None:
        return None
    # 去掉显式氢，标准化电荷不影响 MCS 比对
    return Chem.RemoveHs(m)


def diff(parent_smi, meta_smi):
    pm, mm = _norm(parent_smi), _norm(meta_smi)
    if pm is None or mm is None:
        return None
    # 严格环匹配 + 精确键级。注意：产物侧出现长的 C/O 交替片段（如
    # COCCOCOCOCOO）是**正常的**——那就是葡糖醛酸基团 C6O6，不是假阳性。
    # 曾两度误读：先以为是产物污染，再以为是 MCS 错配；实际两者都对，
    # 错的是 reaction_type 文本标注（见 consistency 的注释）。
    res = rdFMCS.FindMCS(
        [pm, mm],
        timeout=15,
        atomCompare=rdFMCS.AtomCompare.CompareElements,
        bondCompare=rdFMCS.BondCompare.CompareOrderExact,
        matchChiralTag=False,
        matchValences=False,
        ringMatchesRingOnly=True,
        ringCompare=rdFMCS.RingCompare.StrictRingFusion,
    )
    if res.numAtoms == 0:
        return None
    mcs = Chem.MolFromSmarts(res.smartsString)
    p_match = pm.GetSubstructMatch(mcs)
    m_match = mm.GetSubstructMatch(mcs)
    p_set, m_set = set(p_match), set(m_match)
    p_diff = [pm.GetAtomWithIdx(i).GetSymbol() for i in range(pm.GetNumAtoms()) if i not in p_set]
    m_diff = [mm.GetAtomWithIdx(i).GetSymbol() for i in range(mm.GetNumAtoms()) if i not in m_set]
    denom = min(pm.GetNumAtoms(), mm.GetNumAtoms())
    return dict(
        mcs_atoms=res.numAtoms,
        parent_atoms=pm.GetNumAtoms(),
        meta_atoms=mm.GetNumAtoms(),
        coverage=round(res.numAtoms / float(denom), 3) if denom else 0.0,
        parent_diff="".join(p_diff),
        meta_diff="".join(m_diff),
        n_parent_diff=len(p_diff),
        n_meta_diff=len(m_diff),
    )


def consistency(reaction_type, d):
    """结构差异是否与文本标注一致——**本函数也用来测文本标注本身的质量**。

    关键发现：out_case/gut 里若干产物结构上明确是葡糖苷酸化（meta_diff 为
    C6O6 糖基），但 reaction_type 被标成 "Decarboxylation of aromatic
    L-amino acid"。这类不一致不是结构 diff 失败，而是上游反应类型标注错误。
    因此 low consistency 不能直接解读为"方案 A 不可行"，只能解读为
    "不能用 reaction_type 作为方案 A 的真值来源"。
    """
    if d is None:
        return "unresolved"
    rt = (reaction_type or "").lower()
    md = d["meta_diff"]
    pd = d["parent_diff"]
    # 结构侧先独立判定修饰类型（不依赖文本）
    if md.count("C") >= 5 and md.count("O") >= 5:
        struct = "conjugation"       # 糖基化/结合反应
    elif d["meta_atoms"] > d["parent_atoms"] and md.count("O") >= 1:
        struct = "oxygenation"
    elif d["parent_atoms"] > d["meta_atoms"]:
        struct = "loss"
    else:
        struct = "other"

    if "glucuronid" in rt or "sulfat" in rt or "methyl" in rt or "acetyl" in rt:
        return "yes" if struct == "conjugation" else "no"
    if "decarboxyl" in rt:
        return "yes" if struct == "loss" else "no"
    if "dealkyl" in rt or "demethyl" in rt:
        return "yes" if struct == "loss" else "no"
    if "hydroxyl" in rt or "oxidation" in rt:
        return "yes" if struct in ("oxygenation", "loss") else "no"
    if "hydrolysis" in rt or "reduc" in rt:
        return "yes" if struct in ("loss", "other") else "no"
    return "unclassified"


def main(path, out):
    rows = []
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append(r)

    out_rows = []
    for r in rows:
        pid = (r.get("compound_id") or "").strip()
        psmi = PARENTS.get(pid)
        msmi = (r.get("metabolite_smiles") or "").strip()
        if not psmi or not msmi:
            continue
        d = diff(psmi, msmi)
        cons = consistency(r.get("reaction_type", ""), d)
        out_rows.append(dict(
            parent_id=pid,
            name=(r.get("name") or "")[:40],
            reaction_type=(r.get("reaction_type") or "")[:70],
            mcs_atoms=d["mcs_atoms"] if d else 0,
            coverage=d["coverage"] if d else 0.0,
            parent_diff=d["parent_diff"] if d else "",
            meta_diff=d["meta_diff"] if d else "",
            consistent=cons,
        ))

    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with io.open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "parent_id", "name", "reaction_type", "mcs_atoms", "coverage",
            "parent_diff", "meta_diff", "consistent",
        ])
        w.writeheader()
        for x in out_rows:
            w.writerow(x)

    # quercetin 母体身份自检
    q = Chem.MolFromSmiles(PARENTS["quercetin"])
    qk = Chem.MolToInchiKey(q) if q else "?"
    print("quercetin 母体 InChIKey:", qk,
          "(PubChem CID 5280343: REFJWTPEDVJJIY-UHFFFAOYSA-N)")
    print("产物数:", len(out_rows))
    counts = {}
    for x in out_rows:
        counts[x["consistent"]] = counts.get(x["consistent"], 0) + 1
    print("一致性判定:", counts)
    covs = [x["coverage"] for x in out_rows]
    if covs:
        print("MCS 覆盖率 min/median/max: %.3f / %.3f / %.3f"
              % (min(covs), sorted(covs)[len(covs)//2], max(covs)))
    for x in out_rows[:6]:
        print("  %-14s cov=%.2f  P[%s] -> M[%s]  %s  %s"
              % (x["parent_id"], x["coverage"], x["parent_diff"][:14],
                 x["meta_diff"][:14], x["consistent"], x["reaction_type"][:40]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
