# -*- coding: utf-8 -*-
"""联合风险 action：把"未知"显式化，并让它阻断判定。

对应 2026-11-29 追问的四个结构性缺口：

1. FDA/CIOMS ≥10% 阈值：abundance_threshold_flag 三值，unknown 阻断 PASS/FAIL
2. 代谢物 ADMET 适用域悖论：metabolite_domain_flag，域外比例过高阻断判定
3. 引擎没找到 vs 真的没有：coverage_fingerprint + not_assessable
4. 动力学不对称：kinetic_caveat，FAIL 且母体 PASS 时强制声明

设计原则：
    **不合成综合风险分。不把"没查到"写成"没有"。**
    任何一路证据缺失，action 只能是 UNDETERMINED，而不是默认 PASS。
"""
from __future__ import annotations

import csv
import io
import os
from collections import Counter, defaultdict

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

# 化学结构前体 SMARTS：出现这些前体但引擎规则集不覆盖时，阴性结论不可信
PRECURSOR_SMARTS = {
    "carboxylic_acid": "[CX3](=O)[OX2H1]",          # -> acyl glucuronide
    "aromatic_ring": "c1ccccc1",                     # -> 环氧化 / 羟基化
    "alkene": "[CX3]=[CX3]",                        # -> 环氧化
    "amine": "[NX3;H2,H1;!$(NC=O)]",                 # -> N-氧化 / 亚胺
}

# 各引擎暴露的反应类型覆盖（由 CLI --option 与适配器规则集确定）
ENGINE_COVERAGE = {
    "biotransformer": {
        "CYP450", "EC-BASED", "PHASEII", "HGUT", "ENVMICRO",
        "ALLHUMAN", "SUPERBIO", "MULTIBIO", "ABIOTICBIO",
    },
    "sygma": {"PHASE1_GENERIC", "PHASE2_GENERIC"},
    "microberx": {"CSRR_HUMAN", "CSRR_MICROBIAL"},
}

# 前体 -> 需要引擎具备的反应能力
PRECURSOR_NEED = {
    "carboxylic_acid": {"PHASEII", "ALLHUMAN", "SUPERBIO", "PHASE2_GENERIC",
                        "CSRR_HUMAN", "CSRR_MICROBIAL"},
    "aromatic_ring": {"CYP450", "EC-BASED", "ALLHUMAN", "SUPERBIO",
                      "PHASE1_GENERIC", "CSRR_HUMAN"},
    "alkene": {"CYP450", "ALLHUMAN", "PHASE1_GENERIC", "CSRR_HUMAN"},
    "amine": {"CYP450", "ALLHUMAN", "PHASE1_GENERIC", "CSRR_HUMAN"},
}

KINETIC_CAVEAT = (
    "代谢物风险基于其自身预测暴露，未校正"
    "'形成的代谢物 vs 预先形成的代谢物'的 AUC 差异"
    "(Safety testing of metabolites, 2008); 该 FAIL 是结构警报级别的假设，"
    "不是暴露校正后的风险结论。"
)


def _has_precursors(smiles):
    m = Chem.MolFromSmiles(smiles or "")
    if m is None:
        return []
    return [name for name, sma in PRECURSOR_SMARTS.items()
            if m.HasSubstructMatch(Chem.MolFromSmarts(sma))]


def _fps(smiles_list):
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    out = []
    for s in smiles_list:
        m = Chem.MolFromSmiles(s or "")
        out.append(gen.GetFingerprint(m) if m is not None else None)
    return out


def domain_flags(metabolite_smiles, background_smiles, threshold=0.40):
    """近邻 Tanimoto 距离近似适用域。

    这是**近似**判定：背景集是本次代谢物集合，不是源模型的真实训练集。
    因此输出 out_of_domain_approximate 而非 out_of_domain。
    """
    mfs = _fps(metabolite_smiles)
    bfs = _fps(background_smiles)
    valid = [f for f in bfs if f is not None]
    if not valid:
        return ["unknown"] * len(mfs)
    res = []
    for f in mfs:
        if f is None:
            res.append("unknown")
            continue
        sims = [DataStructs.TanimotoSimilarity(f, b) for b in valid]
        res.append("in_domain" if max(sims) >= threshold else "out_of_domain_approximate")
    return res


def coverage_gap(parent_smiles, engine, options):
    """引擎阴性是否可判读。返回 (可判读?, 缺口说明)。"""
    cov = set(options or ENGINE_COVERAGE.get(engine, set()))
    precs = _has_precursors(parent_smiles)
    missing = []
    for p in precs:
        need = PRECURSOR_NEED.get(p, set())
        if need and not (need & cov):
            missing.append("%s 需要 %s" % (p, "|".join(sorted(need))))
    if missing:
        return False, "not_assessable (engine coverage gap): " + "; ".join(missing)
    return True, ""


def joint_action(rows, parent_flags=None, abundance_map=None, engine="biotransformer",
                 options=None, domain_threshold=0.40, ood_ratio_limit=0.30,
                 parent_smiles_map=None):
    """rows: parent_metabolite_map.csv 的行。

    parent_flags: {parent_id: "PASS"|"FAIL"}，缺省视为未知（不会产出 FAIL）
    abundance_map: {metabolite_id: "meets_10pct"|"below_10pct"|"unknown"}
    parent_smiles_map: {parent_id: 母体 SMILES}。覆盖判定必须看母体结构，
        不能拿产物 SMILES 代替——产物带羧酸不代表母体带羧酸。
    """
    parent_flags = parent_flags or {}
    abundance_map = abundance_map or {}
    parent_smiles_map = parent_smiles_map or {}
    by_parent = defaultdict(list)
    for r in rows:
        by_parent[r["parent_id"]].append(r)

    bg = [r["metabolite_smiles"] for r in rows]
    dom = domain_flags(bg, bg, domain_threshold)
    for r, d in zip(rows, dom):
        r["_domain"] = d

    out = []
    for pid, rs in sorted(by_parent.items()):
        reactive = [r for r in rs if r.get("reactive_flags")]
        ood = sum(1 for r in rs if r.get("_domain") == "out_of_domain_approximate")
        ood_ratio = ood / float(len(rs)) if rs else 0.0

        # 丰度：只要有一个阳性警报的产物丰度未知，就不能判 PASS/FAIL
        ab_states = []
        for r in reactive:
            mid = r.get("metabolite_id") or r.get("metabolite_inchikey", "")
            ab_states.append(abundance_map.get(mid, "unknown"))
        if any(s == "meets_10pct" for s in ab_states):
            abundance = "meets_10pct"
        elif ab_states and all(s == "below_10pct" for s in ab_states):
            abundance = "below_10pct"
        else:
            abundance = "unknown"

        # 引擎覆盖缺口：母体含前体但引擎无对应能力时，阴性不可判读。
        # 必须用母体结构；产物 SMILES 不能代替（产物带羧酸不代表母体带羧酸）。
        probe = parent_smiles_map.get(pid) or (
            rs[0].get("parent_smiles", "") if rs else ""
        )
        if probe:
            assessable, gap_note = coverage_gap(probe, engine, options)
        else:
            # 没有母体结构时不能声称"可判读"——保守标为不可判读
            assessable, gap_note = (
                False, "not_assessable (parent structure unavailable; "
                "cannot check engine coverage against structural precursors)"
            )

        pflag = parent_flags.get(pid, "UNKNOWN")
        if reactive:
            action = "FAIL" if abundance == "meets_10pct" else "UNDETERMINED"
            reason = []
            if abundance == "unknown":
                reason.append("abundance unverified; FDA/CIOMS >=10% threshold not met")
            if ood_ratio > ood_ratio_limit:
                reason.append("metabolite ADMET applicability domain unverified")
            if not assessable:
                reason.append(gap_note)
            if action == "FAIL" and pflag == "PASS":
                reason.append(KINETIC_CAVEAT)
            detail = "; ".join(reason)
            action_text = action if action == "FAIL" else "UNDETERMINED (%s)" % detail
        else:
            if not assessable:
                action_text = ("not_assessable (engine coverage gap); "
                               "本引擎未产生反应性代谢物≠该母体不经过活化路径")
            elif ood_ratio > ood_ratio_limit:
                action_text = "UNDETERMINED (metabolite ADMET applicability domain unverified)"
            else:
                action_text = "NO_REACTIVE_FLAG (under engine %s; not proof of absence)" % engine

        out.append(dict(
            parent_id=pid,
            n_metabolites=len(rs),
            n_reactive=len(reactive),
            reactive_flags="|".join(sorted({r["reactive_flags"] for r in reactive})),
            abundance_threshold_flag=abundance,
            metabolite_domain_flag=(
                "out_of_domain_approximate" if ood_ratio > ood_ratio_limit else "in_domain"
            ),
            ood_ratio=round(ood_ratio, 3),
            engine=engine,
            engine_coverage="|".join(sorted(set(options or ENGINE_COVERAGE.get(engine, set())))),
            coverage_assessable="Y" if assessable else "N",
            coverage_note=gap_note,
            parent_flag=pflag,
            joint_action=action_text,
            kinetic_caveat=KINETIC_CAVEAT if (reactive and action == "FAIL" and pflag == "PASS") else "",
        ))
    return out


# B1（2026-12-07）：abstention 双信号运行时分级。
# 依据：abstention_decouple.py 在 hERG 959 上测得 novelty 与 local_variance
# 的 abstention top-96 重叠仅 8/96（J=0.0435）——两者近乎正交。
# 因此二元 UNDETERMINED 会把两种处置含义完全不同的情况压成同一个信号。
DUAL_TIER = {
    (False, False): ("T1_PASS", "dual_signal_clear", ""),
    (True, False): ("T2_WATCH", "novelty_only_concern",
                    "化学空间外推，需正交验证（非标签证据）"),
    (False, True): ("T3_WATCH", "variance_only_concern",
                    "局部标签不一致，优先补重复测量/高精度实验"),
    (True, True): ("T4_ABSTAIN", "dual_signal_blocked",
                   "novelty 与局部标签方差同时升高，阻断"),
}


def dual_signal_tier(novelty, variance, threshold=0.5,
                     novelty_threshold=None, variance_threshold=None,
                     degenerate=None):
    """(novelty, variance) -> (tier, flag, note)。

    threshold 是向后兼容的共用阈值；novelty_threshold/variance_threshold
    优先，支持两个信号各自校准（B1-续）。

    degenerate: 由 calibrate_thresholds 标记的退化信号集合，
    例如 variance 全为 0（参照集无真实标签）时不得声称"低方差已验证"。
    """
    nt = novelty_threshold if novelty_threshold is not None else threshold
    vt = variance_threshold if variance_threshold is not None else threshold
    try:
        n = float(novelty) >= nt
        v = float(variance) >= vt
    except (ValueError, TypeError):
        return ("UNKNOWN", "dual_signal_unavailable",
                "缺少 novelty 或 local_variance，无法分级")
    tier, flag, note = DUAL_TIER[(n, v)]
    if degenerate:
        d = [x for x in ("novelty", "variance") if x in degenerate]
        if d:
            note = (note + " | 退化信号 %s：本批次该信号无区分力，tier 不可用于该维度"
                    % "/".join(d)).strip(" |")
    return tier, flag, note


def resolve_variance_signals(dual_rows, conformal_rows=None, ensemble_rows=None):
    """B1-再续：variance 信号源优先级链。

    优先级：
      1. conformal 区间宽度（有 conformal 输出时）
      2. ensemble 多源方差
      3. kNN 标签方差（仅当参照集真实标签可用）
      4. degenerate（均不可用）

    返回 (resolved_rows, meta)。resolved_rows 每行带
    variance_source / variance_value；meta 记录各来源使用比例。
    这是把"variance 全 0 的数据缺陷"变成"有优先级的多源信号选择"的关键。
    """
    conf = {r.get("compound_id", ""): r for r in (conformal_rows or [])}
    ens = {r.get("compound_id", ""): r for r in (ensemble_rows or [])}
    out, counts = [], Counter()

    def _num(v):
        try:
            f = float(v)
            return f if f == f else None  # 排除 NaN
        except (ValueError, TypeError):
            return None

    for r in dual_rows:
        cid = r.get("compound_id", "")
        src, val = "degenerate", None
        uncalib = None

        # 优先级 1：conformal 区间宽度（先查校准有效性）
        c = conf.get(cid)
        if c is not None:
            w = _num(c.get("width"))
            if w is not None:
                mcg = _num(c.get("mcg", c.get("mcg_gap")))
                if mcg is not None and mcg > 0.05:
                    # 类条件覆盖缺口大：宽度不能当作该分子的不确定性
                    uncalib = "conformal MCG=%.3f>0.05" % mcg
                else:
                    src, val = "conformal_width", w

        # 优先级 2：ensemble 多源方差
        if val is None and cid in ens:
            v2 = _num(ens[cid].get("variance"))
            if v2 is not None:
                src, val = "ensemble_variance", v2

        # 优先级 3：kNN 标签方差（仅当参照集有真实标签，即 >0）
        if val is None:
            kv = _num(r.get("local_variance"))
            if kv is not None and kv > 0:
                src, val = "knn_label_variance", kv

        counts[src] += 1
        x = dict(r)
        x["variance_source"] = src
        x["variance_value"] = val
        if uncalib:
            x["conformal_uncalibrated"] = uncalib
        out.append(x)

    n = len(out) or 1
    meta = dict(
        n=len(out),
        source_counts=dict(counts),
        source_fractions={k: round(v / float(n), 4) for k, v in sorted(counts.items())},
        note=("variance 来源优先级：conformal 区间宽度 > ensemble 方差 > "
              "kNN 标签方差 > degenerate；degenerate 不参与双信号分级"),
    )
    return out, meta


def calibrate_thresholds(dual_rows, quantile=0.75):
    """批次内分位数校准（B1-续）。

    返回 (thresholds, meta)。固定阈值 0.5 在 hERG 上把 956/959 个分子推到
    novelty=high（中位数 0.858），四层退化成单层。分位数让分层随批次分布变化。

    **退化检测**：若某信号的最大值与最小值相同（如 variance 全 0），
    分位数等于该常数，不能声称已校准——标记 degenerate 并在输出中降权。
    """
    out = {}
    degenerate = set()
    for sig in ("novelty", "local_variance"):
        vals = []
        for r in dual_rows:
            try:
                vals.append(float(r.get(sig)))
            except (ValueError, TypeError):
                continue
        if not vals:
            out[sig] = 0.5
            degenerate.add(sig)
            continue
        s = sorted(vals)
        q = s[min(len(s) - 1, int(len(s) * quantile))]
        out[sig] = q
        if s[0] == s[-1]:
            degenerate.add(sig)
    meta = dict(
        quantile=quantile,
        thresholds={k: round(v, 4) for k, v in out.items()},
        degenerate=sorted(degenerate),
        n=len(dual_rows),
        note=("分位数阈值取自本批次分布；退化信号（全同值）不可用于分层，"
              "输出 tier 仅反映另一路信号"),
    )
    return out, meta


def detect_three_column_conflict(actions):
    """B3：三列冲突检测。三列并列的价值只在冲突场景显现。

    out_ext/reliability.csv 的 20538 单元中 n_conflict_cases=0，
    所以该字段在当前数据恒为 no_conflict；一旦真实冲突出现即激活。
    """
    for a in actions:
        pf = (a.get("parent_flag") or "").upper()
        reactive = bool(a.get("reactive_flags"))
        exp = (a.get("abundance_threshold_flag") or "").lower()
        # 冲突定义：母体 PASS 但代谢物有反应性警报；或母体 FAIL 却无警报且丰度确认
        conflict = (pf == "PASS" and reactive) or (
            pf == "FAIL" and not reactive and exp == "meets_10pct"
        )
        a["conflict_detector"] = "three_column_conflict" if conflict else "no_conflict"
        if conflict:
            a["evidence_note"] = (
                "三列冲突，综合分在此场景下不可替代；"
                "parent=%s, reactive_flags=%s, abundance=%s"
                % (pf, a.get("reactive_flags", ""), exp)
            )
            # 冲突一律升级为 UNDETERMINED，保持原 action 可追溯
            if not a["joint_action"].startswith("UNDETERMINED"):
                a["joint_action"] = "UNDETERMINED (three_column_conflict) | " + a["joint_action"]
    return actions


def apply_dual_signals(actions, dual_rows, threshold=0.5, quantile=None,
                       conformal_rows=None, ensemble_rows=None):
    from collections import Counter
    """把双信号分级附加到 joint_action 输出行。

    quantile 不为 None 时启用批次分位数校准（B1-续），否则用固定 threshold。
    conformal_rows / ensemble_rows 为可选的外部不确定性信号（B1-再续优先级链）。

    若 dual_rows 已经过 resolve_variance_signals()（带 variance_value），
    直接复用；否则在此解析。
    """
    if dual_rows and "variance_value" in dual_rows[0]:
        # 已解析过（调用方显式传了优先级链结果），不再二次解析覆盖掉 conformal
        resolved = dual_rows
        n = len(resolved) or 1
        counts = Counter(r.get("variance_source", "degenerate") for r in resolved)
        var_meta = dict(
            n=len(resolved), source_counts=dict(counts),
            source_fractions={k: round(v / float(n), 4) for k, v in sorted(counts.items())},
        )
    else:
        resolved, var_meta = resolve_variance_signals(
            dual_rows, conformal_rows=conformal_rows, ensemble_rows=ensemble_rows
        )
    # B1-再续-三：分位数敏感性由调用方传入 q；这里只用当前 q
    calib_meta = None
    # 校准时基于 resolved 的 variance_value（不是原始全 0 的 local_variance）
    calib_input = [dict(novelty=r.get("novelty"), local_variance=r.get("variance_value"))
                   for r in resolved]
    if quantile is not None:
        th, calib_meta = calibrate_thresholds(calib_input, quantile)
        nt, vt = th.get("novelty"), th.get("local_variance")
        deg = set(calib_meta["degenerate"])
        calib_meta["variance_sources"] = var_meta
    else:
        nt = vt = threshold
        deg = {s for s, c in var_meta["source_counts"].items()
               if s == "degenerate" and c > 0}
        deg = {"variance"} if deg else set()

    lookup = {r.get("compound_id", ""): r for r in resolved}
    tiers = []
    for a in actions:
        r = lookup.get(a["parent_id"])
        if r is None:
            a["dual_signal_tier"] = "UNKNOWN"
            a["dual_signal_flag"] = "dual_signal_unavailable"
            a["dual_signal_note"] = "未提供该母体的双信号表"
            continue
        tier, flag, note = dual_signal_tier(
            r.get("novelty", ""), r.get("variance_value", ""), threshold,
            novelty_threshold=nt, variance_threshold=vt, degenerate=deg
        )
        # B2-续：近重复是双信号的共模误差来源。近重复会让 novelty 虚低
        # （参照集里有几乎相同结构）、variance 也可能虚低（近邻标签几乎一致）。
        nd = bool(r.get("near_duplicate")) or bool(r.get("near_duplicate_confound"))
        if nd:
            note = (note + " | near_duplicate_confound：与训练集近重复，"
                    "novelty 可能被近重复压低，tier 判定须谨慎").strip(" |")
            a["near_duplicate_confound"] = "Y"
            # T1_PASS 必须同时排除近重复与退化，否则不能宣称"双信号清晰"
            if tier == "T1_PASS":
                tier, flag = "T2_WATCH", "near_duplicate_confound"
                note = ("降级自 T1：存在近重复，novelty 低可能是近重复造成的假象，"
                        "不可据此宣称清晰")
        a["dual_signal_tier"] = tier
        a["dual_signal_flag"] = flag
        a["dual_signal_note"] = note
        a["variance_source"] = r.get("variance_source", "degenerate")
        a["dual_signal_calibration"] = ("quantile=%.2f" % quantile) if quantile is not None else "fixed"
        # B1-续-三：tier 是对 q 条件性的相对分级，不是客观分类
        if quantile is not None:
            a["tier_conditional_on_q"] = "%.2f" % quantile
        else:
            a["tier_conditional_on_q"] = "fixed"
        tiers.append(tier)
        if tier == "T4_ABSTAIN":
            a["joint_action"] = "UNDETERMINED (dual_signal_blocked) | " + a["joint_action"]

    if calib_meta is not None:
        from collections import Counter
        calib_meta["observed_tiers"] = dict(Counter(tiers))
    return calib_meta


def build_audit_footprint(actions, dual_meta=None, conflict_rows=None,
                          protocol_rows=None, extra=None):
    """B6-续：把 joint-action 的完整决策链结构化，供下次运行做对照基线。

    不是给审稿人看的"我们做了审计"，而是一份可 diff 的足迹：
    结果变化时，footprint 告诉你变化来自 q、variance 来源、近重复还是数据本身。
    """
    from collections import Counter

    tiers = Counter(a.get("dual_signal_tier", "none") for a in actions)
    n_nd = sum(1 for a in actions if a.get("near_duplicate_confound") == "Y")
    n_conf = sum(1 for a in actions
                 if a.get("conflict_detector") == "three_column_conflict")
    q_vals = {a.get("tier_conditional_on_q") for a in actions
              if a.get("tier_conditional_on_q")}
    calib = "quantile" if dual_meta and dual_meta.get("quantile") is not None else "fixed"

    fp = {
        "generated_by": "adt joint-action",
        "n_actions": len(actions),
        "dual_signal": {
            "calibration": calib,
            "q_values_seen": sorted(q_vals),
            "tier_distribution": dict(tiers),
            "tier_distribution_note": (
                "tier 为按 q 的相对分级，非客观分类；q 变化会改变比例"),
        },
        "variance_sources": (dual_meta or {}).get("variance_sources", {}),
        "near_duplicate": {
            "n_confound_flagged": n_nd,
            "rule": "near_duplicate 时 T1_PASS 降级为 T2_WATCH",
        },
        "conflict_detector": {
            "n_conflict_cases": n_conf,
            "activation_status": ("inactive_on_real_data" if n_conf == 0
                                  else "active"),
        },
        "protocol_deviation": {
            "n_rows": len(protocol_rows or []),
        },
    }
    if extra:
        fp.update(extra)
    return fp


def write_audit_footprint(path, footprint):
    import json
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(footprint, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def write_actions(path, actions):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    cols = list(actions[0].keys()) if actions else ["parent_id"]
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for a in actions:
            w.writerow(a)
    return len(actions)
