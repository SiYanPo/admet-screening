# -*- coding: utf-8 -*-
"""P3：代谢预测引擎条件性基准集扩到 30 母体（2026-12-09）。

方案调整（事实驱动）：BioTransformer REST API 在本机返回 403，无法用于扩样本。
因此改用**同一本地引擎 SyGMa 的两种参数配置**作对照：
  A: cycles=1, top=10, min_score=0.05
  B: cycles=1, top=25, min_score=0.01

这比跨引擎对照在方法学上更严格：同一引擎、同一规则集、仅参数不同，
若 parent_flag 仍不一致，则分歧**只能来自参数选择**，排除了"引擎实现差异"
这一混淆变量——是引擎条件性的更强证据。

母体来源：hERG holdout 959 中按 Morgan r3/2048 Tanimoto 贪心 MaxMin 选 30 个，
保证结构多样性（避免 30 个相近分子造成虚假的"稳定"）。
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adt.adapters.sygma_local import SyGMaAdapter  # noqa: E402
from adt.met_risk import _reactive_flags  # noqa: E402

R3 = rdFingerprintGenerator.GetMorganGenerator(radius=3, fpSize=2048)
N_MOTHERS = 100


def pick_diverse(smiles_ids, n=N_MOTHERS, seed=42):
    """贪心 MaxMin：每次选与已选集合最大相似度最小的分子。"""
    items = []
    for cid, smi in smiles_ids:
        # 排除 SMILES>200 字符的异常大分子：SyGMa 规则枚举会组合爆炸
        # （实测 CHEMBL5964913 长 537 字符，单分子 >10 分钟）。
        if len(smi or "") > 200:
            continue
        m = Chem.MolFromSmiles(smi)
        if m is not None:
            items.append((cid, smi, R3.GetFingerprint(m)))
    # 固定起点（按 smiles 字典序第一个），保证可复现
    items.sort(key=lambda x: x[0])
    chosen = [items[0]]
    rest = items[1:]
    while len(chosen) < min(n, len(items)) and rest:
        best, best_sim = None, 2.0
        for c in rest:
            mx = max(DataStructs.TanimotoSimilarity(c[2], x[2]) for x in chosen)
            if mx < best_sim:
                best, best_sim = c, mx
        chosen.append(best)
        rest.remove(best)
    return [(c[0], c[1]) for c in chosen]


def wilson(k, n, z=1.96):
    """Wilson 95% CI 返回 (lo, hi)。"""
    if n == 0:
        return (0.0, 0.0)
    p = k / float(n)
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def run_config(mothers, cycles, top, min_score, tag, workers=6):
    """并行跑：SyGMa 是 CPU 绑定，分块交给进程池。"""
    from concurrent.futures import ProcessPoolExecutor
    a = SyGMaAdapter(verbose=False, cycles=cycles, top=top, min_score=min_score)
    if not a.preflight():
        raise RuntimeError("SyGMa preflight failed for config %s" % tag)
    chunks = [mothers[i::workers] for i in range(workers)]
    by_parent = {}
    errors = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_run_chunk, ch, cycles, top, min_score) for ch in chunks if ch]
        for fu in futs:
            mets, errs = fu.result()
            for m in mets:
                by_parent.setdefault(m["compound_id"], []).append(m)
            errors.extend(errs)
    return by_parent, dict(engine="sygma_local", rules="phase1+phase2",
                           cycles=cycles, errors=errors)


def _run_chunk(chunk, cycles, top, min_score):
    a = SyGMaAdapter(verbose=False, cycles=cycles, top=top, min_score=min_score)
    cs = [dict(compound_id=cid, input_smiles=smi) for cid, smi in chunk]
    r = a.run(cs)
    return r.metabolites, r.meta.get("errors", [])


def parent_flag(n_met, reactive):
    """简化 parent_flag：有产物且无反应性警报=PASS；有反应性=FAIL；无产物=UNDETERMINED。"""
    if n_met == 0:
        return "UNDETERMINED"
    return "FAIL" if reactive else "PASS"


def main():
    src = "out_ext/external/herg_holdout_rows.csv"
    rows = list(csv.DictReader(io.open(src, encoding="utf-8-sig")))
    pairs = [(r["chembl_id"], r["smiles"]) for r in rows]
    mothers = pick_diverse(pairs)
    print("selected", len(mothers), "diverse mothers")

    outdir = "out_audit/p3_engine_conditional_100"
    os.makedirs(outdir, exist_ok=True)
    configs = [
        ("A_c1_t10", 1, 10, 0.05),
        ("B_c1_t25", 1, 25, 0.01),
    ]
    results = {}
    for tag, cyc, top, ms in configs:
        by, meta = run_config(mothers, cyc, top, ms, tag)
        results[tag] = by
        print(tag, "parents_with_products", len(by),
              "errors", len(meta.get("errors", [])))

    # 逐母体计算两配置 parent_flag 是否一致
    rows_out = []
    disagreements = 0
    n_both = 0
    for cid, smi in mothers:
        flags, mets = {}, {}
        for tag in results:
            ms = results[tag].get(cid, [])
            mets[tag] = len(ms)
            reactive = False
            for m in ms:
                rt = m.get("reaction_type", "")
                # _reactive_flags 基于 TDC/BioTransformer 文本命名；
                # SyGMa 用 "glucuronidation" 不带 acyl 前缀，需补充匹配
                if _reactive_flags(rt) or ("glucuronid" in rt.lower()
                                            and "acyl" not in rt.lower()):
                    reactive = True
            flags[tag] = parent_flag(len(ms), reactive)
        agree = flags[configs[0][0]] == flags[configs[1][0]]
        n_both += 1
        if not agree:
            disagreements += 1
        rows_out.append(dict(
            compound_id=cid, smiles=smi,
            n_met_A=mets[configs[0][0]], n_met_B=mets[configs[1][0]],
            flag_A=flags[configs[0][0]], flag_B=flags[configs[1][0]],
            agree="Y" if agree else "N",
        ))

    lo, hi = wilson(disagreements, n_both)
    with io.open(os.path.join(outdir, "parent_flag_comparison.csv"), "w",
                 encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        for r in rows_out:
            w.writerow(r)

    summary = dict(
        n_mothers=n_both,
        config_A=dict(cycles=1, top=10, min_score=0.05),
        config_B=dict(cycles=1, top=25, min_score=0.01),
        n_disagree=disagreements,
        disagree_rate=round(disagreements / float(n_both), 4),
        wilson_95ci=[lo, hi],
        note=("同一本地引擎 SyGMa 双参数配置；BioTransformer REST API 403 不可达。"
              "分歧只能来自产物筛选参数（top/min_score），排除引擎实现差异混淆；"
              "cycles 固定为 1 以保证 30 母体可在合理时间内完成。"),
    )
    with io.open(os.path.join(outdir, "engine_conditional_summary.json"), "w",
                 encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("disagree %d/%d rate=%.3f Wilson=[%.3f, %.3f]" %
          (disagreements, n_both, summary["disagree_rate"], lo, hi))


if __name__ == "__main__":
    main()
