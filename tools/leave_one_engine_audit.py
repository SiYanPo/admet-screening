# -*- coding: utf-8 -*-
"""留一引擎决策对照：同一批母体，两种引擎产物，比较联合 action 翻转率。

这不是"仅母体 vs 联合"的完美对照（缺母体 ADMET 的独立判定），但它隔离了
"产物来源是否改变决策"这一个变量，且完全在已有资产内可完成。

用法：
    python tools/leave_one_engine_audit.py A_products.csv B_products.csv out.csv
"""
from __future__ import annotations

import csv
import io
import os
import sys

from adt import joint_action as JA
from adt import met_risk as MR

PARENT_SMILES = {
    "APAP": "CC(=O)Nc1ccc(O)cc1",
    "Diclofenac": "O=C(O)Cc1ccccc1Nc1c(Cl)cccc1Cl",
    "Digoxin": "CC1OC(CC1O)OC2C(O)C(OC3CC(O)C(O)C(C)O3)C(C)O2",
    "Quercetin": "OC1=C(OC2=CC(=CC(=C2C1=O)O)O)C3=CC(O)=C(O)C=C3",
    "Terfenadine": "CC(C)(C)C1=CC=C(C=C1)C(O)(CCN2CCC(CC2)C(O)(C)C1=CC=CC=C1)C",
    "Donepezil": "COc1cc2c(cc1OC)C(=O)Cc2CC1CCN(CC1)Cc1ccccc1",
    "WBLG-A": "", "WBLG-B": "",
}


def actions_from(path, engine, options):
    rows, problems = MR.load_metabolites(path)
    if not rows:
        raise ValueError("空产物表: %s" % path)
    _, mapping, _, _ = MR.build(rows)
    pm = {k: v for k, v in PARENT_SMILES.items() if v}
    return JA.joint_action(mapping, engine=engine, options=options,
                           parent_smiles_map=pm)


def main(path_a, path_b, out, engine_a=None, engine_b=None):
    # 默认从产物表路径猜引擎名；MicrobeRX 产物名含 microberx，SyGMa 含 sygma。
    # 显式传参优先，避免把 MicrobeRX 的结果标成 sygma。
    if engine_a is None:
        engine_a = "microberx" if "microberx" in path_b.lower() else "biotransformer"
    if engine_b is None:
        engine_b = "microberx" if "microberx" in path_b.lower() else "sygma"
    aa = actions_from(path_a, engine_a,
                      ["CYP450", "PHASEII", "HGUT", "ALLHUMAN"])
    bb = actions_from(path_b, engine_b, ["PHASE1_GENERIC", "PHASE2_GENERIC"])
    ma = {a["parent_id"]: a for a in aa}
    mb = {b["parent_id"]: b for b in bb}
    parents = sorted(set(ma) | set(mb))

    # 某引擎对某母体完全无产物时，joint_action 不会为它生成行。
    # 这不是"没有反应性代谢物"，而是"该引擎对此母体没给出任何产物"——
    # 必须显式标为 not_assessable，不能留空（空会被读成阴性）。
    for label, m in (("a", ma), ("b", mb)):
        for p in parents:
            if p not in m:
                m[p] = dict(
                    parent_id=p, n_metabolites=0, n_reactive=0,
                    reactive_flags="", abundance_threshold_flag="unknown",
                    metabolite_domain_flag="unknown",
                    joint_action=("not_assessable (engine produced no metabolites for "
                                  "this parent; absence of products is not absence of risk)"),
                )

    rows = []
    for p in parents:
        x, y = ma.get(p, {}), mb.get(p, {})
        ax, ay = x.get("joint_action", ""), y.get("joint_action", "")
        # 比较三个决策维度，而不是整句字符串
        dx = "UNDETERMINED" if ax.startswith("UNDETERMINED") else (
            "not_assessable" if ax.startswith("not_assessable") else ax.split("(")[0].strip())
        dy = "UNDETERMINED" if ay.startswith("UNDETERMINED") else (
            "not_assessable" if ay.startswith("not_assessable") else ay.split("(")[0].strip())
        rows.append(dict(
            parent_id=p,
            n_products_a=x.get("n_metabolites", 0),
            n_products_b=y.get("n_metabolites", 0),
            reactive_a=x.get("reactive_flags", ""),
            reactive_b=y.get("reactive_flags", ""),
            abundance_a=x.get("abundance_threshold_flag", ""),
            abundance_b=y.get("abundance_threshold_flag", ""),
            domain_a=x.get("metabolite_domain_flag", ""),
            domain_b=y.get("metabolite_domain_flag", ""),
            action_a=dx, action_b=dy,
            action_flip="Y" if dx != dy else "N",
            detail_a=ax[:140], detail_b=ay[:140],
        ))

    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with io.open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow(r)

    n = len(rows)
    flips = sum(1 for r in rows if r["action_flip"] == "Y")
    print("A:", path_a, "(%s)" % engine_a)
    print("B:", path_b, "(%s)" % engine_b)
    print("母体数:", n)
    print("action 翻转: %d/%d = %.1f%%" % (flips, n, 100.0 * flips / n if n else 0))
    for r in rows:
        print("  %-12s %-16s vs %-16s flip=%s (产物 %s/%s)"
              % (r["parent_id"], r["action_a"], r["action_b"],
                 r["action_flip"], r["n_products_a"], r["n_products_b"]))
    print("输出:", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
