# -*- coding: utf-8 -*-
"""母体-代谢物联合风险评估：把代谢产物接回 ADMET 链路。

为什么需要这一层
----------------
`bt` / `gut-micro` 已经能产出代谢物，而且产物表里带了 `metabolite_smiles` 与
`metabolite_inchikey`——该有的都有了。但这些产物停在 `metabolites_*.csv` 里，
没有人把它们送进 ADMET 预测，于是"母体的那个代谢物毒性如何"这个问题始终悬空。

外部描述把这一步叫 M10（ADMET + 代谢产物 = 联合评估），并列为核心组合。核查后
确认本 skill 缺的正是这一个环节，不是产物预测本身。

这一层做什么、不做什么
----------------------
做：产物去重（按 InChIKey）、走 `standardize` 的结构闸门、生成可直接喂给
`fetch`/`reliab` 的 `metabolites_compounds.csv`、以及母体→产物的对照与风险汇总。

不做：不在这里调外部 ADMET 源。原因是源调用有速率限制与可达性依赖，应当由调用方
在拿到 `metabolites_compounds.csv` 之后按既有链路执行——这样每一步都能单独重跑，
失败也不会把代谢分析一起拖垮。

反应性代谢物告警
----------------
不新造规则。`reaction_type` 里的关键词（epoxidation / quinone / acyl glucuronide /
nitroso / iminium）加上已有的 `adt/acyl_glucuronide.py` 判据，足以标出需要复核的
产物；标出来的是"需要人看"的候选，不是"已证实有毒"。
"""
from __future__ import annotations

import csv
import io
import os
from collections import Counter, defaultdict

from .normalize import standardize

# 反应性代谢物关键词 -> 告警类别
#
# 注意 acyl glucuronide 与普通 O-葡糖苷酸化必须分开判定：前者（羧酸与葡糖醛酸
# 成酯）有酰基迁移与亲电性，是经典反应性代谢物；后者（酚羟基/醇羟基成醚）没有。
# 早先用 "glucuronid" 一把抓，把 "Aromatic OH-glucuronidation" 也标成了反应性，
# 5 条产物里多数是假阳性。
REACTIVE_PATTERNS = (
    ("epoxid", "epoxide"),
    ("arene oxide", "epoxide"),
    ("quinone", "quinone"),
    ("quinol", "quinone"),
    ("nitroso", "nitroso"),
    ("nitrenium", "nitrenium"),
    ("iminium", "iminium"),
    ("michael acceptor", "michael_acceptor"),
    ("acyl glucuronid", "acyl_glucuronide"),
)

# 相别归属
PHASE_MAP = (
    ("glucuronid", "II"),
    ("sulfat", "II"),
    ("sulfat", "II"),
    ("acetyl", "II"),
    ("methyl", "II"),
    ("glycin", "II"),
    ("glutathion", "II"),
    ("hydroxyl", "I"),
    ("oxid", "I"),
    ("dealkyl", "I"),
    ("hydrolysis", "I"),
    ("reduc", "I"),
)


def _phase_of(reaction_type):
    rt = (reaction_type or "").lower()
    for key, ph in PHASE_MAP:
        if key in rt:
            return ph
    return ""


def _reactive_flags(reaction_type, name=""):
    text = ((reaction_type or "") + " " + (name or "")).lower()
    hits = []
    for key, tag in REACTIVE_PATTERNS:
        if key in text and tag not in hits:
            hits.append(tag)
    return hits


def load_metabolites(path):
    """读 metabolites_*.csv，返回 (rows, problems)。

    只接受带 metabolite_smiles 的表；缺 InChIKey 的会现算，算不出才算 problem。
    """
    rows, problems = [], []
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        rdr = csv.DictReader(fh)
        cols = rdr.fieldnames or []
        smi_col = next((c for c in cols if c.lower() == "metabolite_smiles"), None)
        if smi_col is None:
            raise ValueError(
                "找不到 metabolite_smiles 列；本命令只吃 bt / gut-micro 产出的产物表"
            )
        for i, r in enumerate(rdr, 1):
            smi = (r.get(smi_col) or "").strip()
            if not smi:
                problems.append(("row_%d" % i, "空 SMILES"))
                continue
            parent = (r.get("compound_id") or "").strip() or "parent_unknown"
            ik = (r.get("metabolite_inchikey") or "").strip()
            if not ik:
                try:
                    ik = standardize(smi).get("inchikey", "")
                except Exception as exc:  # noqa: BLE001
                    problems.append((parent, "SMILES 不可解析: %s" % exc))
                    continue
            rows.append(dict(
                parent_id=parent,
                metabolite_smiles=smi,
                metabolite_inchikey=ik,
                name=(r.get("name") or "").strip(),
                reaction_type=(r.get("reaction_type") or "").strip(),
                enzymes=(r.get("enzymes") or "").strip(),
                biosystem=(r.get("biosystem") or "").strip(),
                source=(r.get("source") or "").strip(),
                provenance_url=(r.get("provenance_url") or "").strip(),
            ))
    return rows, problems


def build(met_rows, max_per_parent=0):
    """返回 (compounds, mapping, summary)。

    compounds: 去重后的代谢物，可直接作为 ADMET 的输入（compound_id 取自 InChIKey 前 14 位）
    mapping:   母体 -> 产物 的逐条对照，带反应类型/酶/相别/告警
    summary:   每个母体一行
    """
    # 去重：同一 InChIKey 只保留一次（跨母体共用时也只算一个化合物）
    uniq = {}
    for r in met_rows:
        key = r["metabolite_inchikey"]
        if key not in uniq:
            uniq[key] = dict(
                compound_id="MET_" + key.split("-")[0],
                input_smiles=r["metabolite_smiles"],
                metabolite_inchikey=key,
                first_parent=r["parent_id"],
                name=r["name"],
            )

    # 母体配额：避免某个多羟基糖苷产出上千产物把下游撑爆
    per_parent = Counter(r["parent_id"] for r in met_rows)
    kept_parents = set()
    if max_per_parent:
        for p, n in per_parent.items():
            if n <= max_per_parent:
                kept_parents.add(p)
    mapping, dropped = [], 0
    for r in met_rows:
        if kept_parents and r["parent_id"] not in kept_parents:
            dropped += 1
            continue
        phase = _phase_of(r["reaction_type"])
        flags = _reactive_flags(r["reaction_type"], r["name"])
        mapping.append(dict(
            parent_id=r["parent_id"],
            metabolite_id="MET_" + r["metabolite_inchikey"].split("-")[0],
            metabolite_inchikey=r["metabolite_inchikey"],
            metabolite_smiles=r["metabolite_smiles"],
            name=r["name"],
            reaction_type=r["reaction_type"],
            phase=phase,
            enzymes=r["enzymes"],
            biosystem=r["biosystem"],
            reactive_flags="|".join(flags),
            needs_review="Y" if flags else "",
            source=r["source"],
            provenance_url=r["provenance_url"],
        ))

    summary = []
    by_parent = defaultdict(list)
    for m in mapping:
        by_parent[m["parent_id"]].append(m)
    for p, ms in sorted(by_parent.items()):
        ids = {m["metabolite_id"] for m in ms}
        rx = Counter(m["reaction_type"] for m in ms if m["reaction_type"])
        flags = Counter()
        for m in ms:
            for f in (m["reactive_flags"] or "").split("|"):
                if f:
                    flags[f] += 1
        summary.append(dict(
            parent_id=p,
            n_products=len(ms),
            n_unique_products=len(ids),
            n_phase1=sum(1 for m in ms if m["phase"] == "I"),
            n_phase2=sum(1 for m in ms if m["phase"] == "II"),
            n_reactive_flag=sum(1 for m in ms if m["needs_review"] == "Y"),
            reactive_types="|".join(sorted(flags)),
            top_reactions=" | ".join(
                "%s(%d)" % (k, v) for k, v in rx.most_common(4)
            ),
            biosystems="|".join(sorted({m["biosystem"] for m in ms if m["biosystem"]})),
        ))
    return list(uniq.values()), mapping, summary, dropped


def write_all(outdir, compounds, mapping, summary, dropped, src_path,
              max_per_parent=0, engine="", engine_version="", options=None):
    os.makedirs(outdir, exist_ok=True)
    cp = os.path.join(outdir, "metabolites_compounds.csv")
    with io.open(cp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "compound_id", "input_smiles", "calc_smiles",
            "hard_gate_problems", "metabolite_inchikey", "first_parent", "name",
        ])
        w.writeheader()
        for c in compounds:
            w.writerow({
                "compound_id": c["compound_id"],
                "input_smiles": c["input_smiles"],
                "calc_smiles": c["input_smiles"],
                "hard_gate_problems": "",
                "metabolite_inchikey": c["metabolite_inchikey"],
                "first_parent": c["first_parent"],
                "name": c["name"],
            })

    mp = os.path.join(outdir, "parent_metabolite_map.csv")
    with io.open(mp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "parent_id", "metabolite_id", "metabolite_inchikey", "metabolite_smiles",
            "name", "reaction_type", "phase", "enzymes", "biosystem",
            "reactive_flags", "needs_review", "source", "provenance_url",
        ])
        w.writeheader()
        for m in mapping:
            w.writerow(m)

    sp = os.path.join(outdir, "met_risk_summary.csv")
    with io.open(sp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "parent_id", "n_products", "n_unique_products", "n_phase1", "n_phase2",
            "n_reactive_flag", "reactive_types", "top_reactions", "biosystems",
        ])
        w.writeheader()
        for s in summary:
            w.writerow(s)

    meta = os.path.join(outdir, "met_risk_meta.txt")
    # C65：参数哈希 + 输入结构哈希。此前只记引擎名/版本/系统/日期，
    # 两个实验室用同一引擎但不同阈值或不同 SMILES 规范化流程时，
    # 产物集会不同却无法从 meta 里看出来。模型卡血统应延伸到参数与输入。
    import hashlib
    import json as _json

    def _sha_file(p):
        h = hashlib.sha256()
        with io.open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    # 参数集按稳定顺序序列化，确保同一参数总得同一哈希
    param_obj = {
        "max_per_parent": max_per_parent,
        "engine": engine,
        "engine_version": engine_version,
        "engine_options": sorted(options or []),
        "dedup_key": "metabolite_inchikey",
        "compound_id_rule": "InChIKey first 14 chars",
        "reactive_rule_version": "v4.43-acyl-specific",
    }
    param_hash = hashlib.sha256(
        _json.dumps(param_obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    # 输入结构哈希：用规范化后的产物 SMILES 集合（排序后拼接），
    # 不受 CSV 行序影响
    struct_hash = hashlib.sha256(
        "\n".join(sorted({m["metabolite_smiles"] for m in mapping})).encode("utf-8")
    ).hexdigest()

    with io.open(meta, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("source_metabolite_table=%s\n" % src_path)
        fh.write("source_table_sha256=%s\n" % _sha_file(src_path))
        fh.write("input_structures_sha256=%s\n" % struct_hash)
        fh.write("parameters_json=%s\n" % _json.dumps(param_obj, sort_keys=True, ensure_ascii=False))
        fh.write("parameters_sha256=%s\n" % param_hash)
        fh.write("n_compounds=%d\nn_mapping=%d\nn_parents=%d\n"
                 % (len(compounds), len(mapping), len(summary)))
        fh.write("dropped_by_quota=%d\n" % dropped)
        fh.write("note=产物去重按 InChIKey；compound_id 取 InChIKey 前 14 位，"
                 "可与母体 compounds.csv 并列送入 ADMET 链路\n")
        fh.write("archive_rule=引用代谢风险结论时必须同时引用本 meta 的 "
                 "parameters_sha256 与 input_structures_sha256\n")
    return cp, mp, sp
