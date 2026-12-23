# -*- coding: utf-8 -*-
"""用 MicrobeRX 对固定基准集产生产物表，供引擎对照。

运行环境：Python 3.11 环境（micromamba），MicrobeRX 0.3.2。
产物格式与 bt / gut-micro 的 metabolites_*.csv 对齐，可直接喂 adt met-risk。
"""
from __future__ import annotations

import csv
import io
import os
import sys

from rdkit import Chem
from microberx import MetabolitePredictor as MP

PARENTS = {
    "APAP": "CC(=O)Nc1ccc(O)cc1",
    "Diclofenac": "O=C(O)Cc1ccccc1Nc1c(Cl)cccc1Cl",
    "Digoxin": "CC1OC(CC1O)OC2C(O)C(OC3CC(O)C(O)C(C)O3)C(C)O2",
    "Quercetin": "OC1=C(OC2=CC(=CC(=C2C1=O)O)O)C3=CC(O)=C(O)C=C3",
    "Terfenadine": "CC(C)(C)C1=CC=C(C=C1)C(O)(CCN2CCC(CC2)C(O)(C)C1=CC=CC=C1)C",
    "Donepezil": "COc1cc2c(cc1OC)C(=O)Cc2CC1CCN(CC1)Cc1ccccc1",
}


def main(out, top_n=20, cut_off=0.6, only=None):
    rows = []
    items = [(k, v) for k, v in PARENTS.items() if not only or k in only]
    for pid, smi in items:
        m = Chem.MolFromSmiles(smi)
        if m is None:
            print("SKIP invalid parent", pid, file=sys.stderr)
            continue
        p = MP(query=m, query_name=pid, cut_off=cut_off, biosystem="all")
        p.run_prediction()
        df = p.predicted_metabolites
        if df is None or len(df) == 0:
            print("NO PRODUCT", pid, file=sys.stderr)
            continue
        # 按置信度排序后取 top_n；重复 SMILES 去重
        if "confidence_score" in df.columns:
            df = df.sort_values("confidence_score", ascending=False)
        seen = set()
        n = 0
        for _, r in df.iterrows():
            ps = str(r.get("main_product_smiles") or "").strip()
            if not ps or ps in seen:
                continue
            seen.add(ps)
            mm = Chem.MolFromSmiles(ps)
            ik = Chem.MolToInchiKey(mm) if mm is not None else ""
            rows.append({
                "compound_id": pid,
                "metabolite_smiles": ps,
                "metabolite_inchikey": ik,
                "name": str(r.get("metabolite_id") or "")[:60],
                "reaction_type": str(r.get("bigg_reaction") or r.get("subsystem") or "")[:100],
                "enzymes": str(r.get("ec") or "")[:60],
                "biosystem": str(r.get("origin") or "")[:40],
                "source": "microberx",
                "source_version": "0.3.2",
                "provenance_url": "https://github.com/Compute-Protein-Design-Lab/MicrobeRX",
                "predictive_value": str(r.get("confidence_score") or ""),
            })
            n += 1
            if n >= top_n:
                break
        print("PREDICT", pid, "kept", n, "of", len(df), file=sys.stderr)

    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    cols = list(rows[0].keys())
    with io.open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print("WROTE", len(rows), "->", out, file=sys.stderr)


if __name__ == "__main__":
    only = os.environ.get("MRX_ONLY", "")
    main(sys.argv[1], only=set(only.split(",")) if only else None)
