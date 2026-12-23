# -*- coding: utf-8 -*-
"""SwissADME / pkCSM 结果导入器：把人工导出的 CSV 转成合规长表。

为什么需要这个模块
------------------
`source_health` 的 DEFAULT_PROBE 里有 pkcsm 与 swissadme，说明这两个源被视为
源池的一部分；但 `adt/adapters/` 下没有对应实现——只能探测可达性，取不到数。
实际工作流是：用户去网页跑完，导出 CSV，再想办法塞进长表。此前没有这条路。

为什么不写爬虫
--------------
两者都无公开 API（SwissADME 明确只有 CSV 图标与剪贴板两种导出方式）。网页
表单爬取既脆弱又违反其使用条款。把"导出文件"作为契约入口，既稳定又符合本
skill 一贯的可审计原则：每一次进入长表的数值都能指回一个用户可复查的文件。

三条硬规则（与本 skill 的既有哲学一致）
--------------------------------------
1. **单位必须显式**。映射表里没有单位的列一律拒绝，不猜。溶解度同时存在
   log S、mg/mL、mol/L 三种表示，猜错会把结论反过来。
2. **未映射的列必须报告**，不静默丢。SwissADME 47 列里只有一部分能进本框架的
   端点体系，剩下的写进 unmapped 报告供人工判断。
3. **版本必须由调用方给出**。模型版本决定了数值含义，默认 not_disclosed 而不是
   编一个。
"""
from __future__ import annotations

import csv
import io
import os

# 列名 -> (endpoint, unit, kind)
#   kind: num = 连续量；cls = 类别量（YES/NO 等原样保留）
# 单位取值参考 SwissADME 输出面板；缺失单位的列不进入本表。
SWISSADME_FIELDS = {
    "MW": ("mol_weight", "g/mol", "num"),
    "Consensus Log P": ("logp_consensus", "log", "num"),
    "iLOGP": ("logp_ilogp", "log", "num"),
    "XLOGP3": ("logp_xlogp3", "log", "num"),
    "WLOGP": ("logp_wlogp", "log", "num"),
    "MLOGP": ("logp_mlogp", "log", "num"),
    "Silicos-IT Log P": ("logp_silicosit", "log", "num"),
    "TPSA": ("tpsa", "angstrom^2", "num"),
    "MR": ("molar_refractivity", "cm^3/mol", "num"),
    "#Rotatable bonds": ("n_rotatable_bonds", "count", "num"),
    "#H-bond acceptors": ("n_hba", "count", "num"),
    "#H-bond donors": ("n_hbd", "count", "num"),
    "Fraction Csp3": ("fraction_csp3", "fraction", "num"),
    "ESOL Log S": ("solubility_logs_esol", "log mol/L", "num"),
    "ESOL Solubility (mg/ml)": ("solubility_mg_ml_esol", "mg/mL", "num"),
    "ESOL Class": ("solubility_class_esol", "class", "cls"),
    "Ali Log S": ("solubility_logs_ali", "log mol/L", "num"),
    "Ali Solubility (mg/ml)": ("solubility_mg_ml_ali", "mg/mL", "num"),
    "Silicos-IT LogSw": ("solubility_logsw_silicosit", "log mol/L", "num"),
    "GI absorption": ("hia_absorption", "class", "cls"),
    "BBB permeant": ("bbb_permeant", "class", "cls"),
    "Pgp substrate": ("pgp_substrate", "class", "cls"),
    "CYP1A2 inhibitor": ("cyp1a2_inhibition", "class", "cls"),
    "CYP2C19 inhibitor": ("cyp2c19_inhibition", "class", "cls"),
    "CYP2C9 inhibitor": ("cyp2c9_inhibition", "class", "cls"),
    "CYP2D6 inhibitor": ("cyp2d6_inhibition", "class", "cls"),
    "CYP3A4 inhibitor": ("cyp3a4_inhibition", "class", "cls"),
    "log Kp (cm/s)": ("skin_permeability_logkp", "cm/s", "num"),
    "Lipinski #violations": ("lipinski_violations", "count", "num"),
    "Ghose #violations": ("ghose_violations", "count", "num"),
    "Veber #violations": ("veber_violations", "count", "num"),
    "Egan #violations": ("egan_violations", "count", "num"),
    "Muegge #violations": ("muegge_violations", "count", "num"),
    "Bioavailability Score": ("bioavailability_score", "probability", "num"),
    "PAINS #alerts": ("pains_alerts", "count", "num"),
    "Brenk #alerts": ("brenk_alerts", "count", "num"),
    "Leadlikeness #violations": ("leadlikeness_violations", "count", "num"),
    "Synthetic Accessibility": ("synthetic_accessibility", "score_1_10", "num"),
}

# pkCSM 的导出是"每行一个 (Model, Unit, Value)"的纵向表，也见过横向宽表。
# 纵向表的列名在此登记；宽表则按属性名直接落到同名 endpoint。
PKCSM_LONG_COLS = {
    "model": "model",
    "unit": "unit",
    "value": "value",
    "property": "model",
    "prediction": "value",
}

# pkCSM 的 property 名 -> endpoint。只登记单位明确的项。
PKCSM_FIELDS = {
    "Molecular Weight": ("mol_weight", "g/mol", "num"),
    "LogP": ("logp_consensus", "log", "num"),
    "Water solubility": ("solubility_logs", "log mol/L", "num"),
    "Caco2 permeability": ("caco2_papp_ab", "log Papp in 10^-6 cm/s", "num"),
    "Intestinal absorption (human)": ("hia_absorption", "percent", "num"),
    "Skin Permeability": ("skin_permeability_logkp", "log Kp", "num"),
    "P-glycoprotein substrate": ("pgp_substrate", "class", "cls"),
    "P-glycoprotein I inhibitor": ("pgp_inhibition_i", "class", "cls"),
    "P-glycoprotein II inhibitor": ("pgp_inhibition_ii", "class", "cls"),
    "VDss (human)": ("vdss", "log L/kg", "num"),
    "Fraction unbound (human)": ("fraction_unbound", "fraction", "num"),
    "BBB permeability": ("bbb_permeant", "log BB", "num"),
    "CNS permeability": ("cns_permeability", "log PS", "num"),
    "CYP2D6 substrate": ("cyp2d6_substrate", "class", "cls"),
    "CYP3A4 substrate": ("cyp3a4_substrate", "class", "cls"),
    "CYP1A2 inhibitor": ("cyp1a2_inhibition", "class", "cls"),
    "CYP2C19 inhibitor": ("cyp2c19_inhibition", "class", "cls"),
    "CYP2C9 inhibitor": ("cyp2c9_inhibition", "class", "cls"),
    "CYP2D6 inhibitor": ("cyp2d6_inhibition", "class", "cls"),
    "CYP3A4 inhibitor": ("cyp3a4_inhibition", "class", "cls"),
    "Total Clearance": ("total_clearance", "log mL/min/kg", "num"),
    "Renal OCT2 substrate": ("oct2_substrate", "class", "cls"),
    "AMES toxicity": ("ames", "class", "cls"),
    "Max. tolerated dose (human)": ("max_tolerated_dose", "log mg/kg/day", "num"),
    "hERG I inhibitor": ("cardiac_herg_inhibition_i", "class", "cls"),
    "hERG II inhibitor": ("cardiac_herg_inhibition_ii", "class", "cls"),
    "Oral Rat Acute Toxicity (LD50)": ("ld50_rat_oral", "mol/kg", "num"),
    "Oral Rat Chronic Toxicity (LOAEL)": ("loael_rat_oral", "log mg/kg_bw/day", "num"),
    "Hepatotoxicity": ("dili", "class", "cls"),
    "Skin Sensitisation": ("skin_sensitisation", "class", "cls"),
    "T.Pyriformis toxicity": ("tox_tetrahymena", "log ug/L", "num"),
    "Minnow toxicity": ("tox_minnow", "log mM", "num"),
    "NR-AR": ("nr_ar", "class", "cls"),
    "NR-AR-LBD": ("nr_ar_lbd", "class", "cls"),
    "NR-AhR": ("nr_ahr", "class", "cls"),
    "NR-Aromatase": ("nr_aromatase", "class", "cls"),
    "NR-ER": ("nr_er", "class", "cls"),
    "NR-ER-LBD": ("nr_er_lbd", "class", "cls"),
    "NR-PPAR-gamma": ("nr_ppar_gamma", "class", "cls"),
    "SR-ARE": ("sr_are", "class", "cls"),
    "SR-ATAD5": ("sr_atad5", "class", "cls"),
    "SR-HSE": ("sr_hse", "class", "cls"),
    "SR-MMP": ("sr_mmp", "class", "cls"),
    "SR-p53": ("sr_p53", "class", "cls"),
}

_NULLS = {"", "na", "n/a", "nan", "none", "-", "null", "not_disclosed"}


def _cell(v):
    return (v or "").strip()


def _is_null(v):
    return _cell(v).lower() in _NULLS


def _as_num(v):
    s = _cell(v).replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _key_of(compound_id, smiles, i):
    cid = _cell(compound_id) or ("mol_%03d" % i)
    return cid, _cell(smiles)


def import_swissadme(path, source_version="not_disclosed"):
    """返回 (rows, unmapped, dropped)。rows 直接可喂 schema。

    一行一分子（宽表）。每列按 SWISSADME_FIELDS 落成一条 measurement。
    """
    rows, unmapped, dropped = [], [], []
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        rdr = csv.DictReader(fh)
        cols = [c for c in (rdr.fieldnames or [])]
        known = {c for c in cols if c in SWISSADME_FIELDS}
        name_col = next((c for c in cols if c.lower() == "molecule"), None)
        smi_col = next((c for c in cols if c.lower() in
                        ("canonical smiles", "smiles", "smile")), None)
        for c in cols:
            if c not in SWISSADME_FIELDS and c not in (name_col, smi_col):
                unmapped.append(c)
        if smi_col is None:
            raise ValueError("找不到 SMILES 列（Canonical SMILES / SMILES）")
        if not known:
            raise ValueError("没有任何列能映射到本框架端点，检查是否为 SwissADME 导出的 CSV")
        for i, r in enumerate(rdr, 1):
            cid, smi = _key_of(r.get(name_col), r.get(smi_col), i)
            if not smi:
                dropped.append((cid, "无 SMILES"))
                continue
            for col in known:
                ep, unit, kind = SWISSADME_FIELDS[col]
                raw = _cell(r.get(col))
                if _is_null(raw):
                    continue
                if kind == "num":
                    v = _as_num(raw)
                    if v is None:
                        dropped.append((cid, "%s 非数值: %r" % (col, raw)))
                        continue
                else:
                    v = raw
                rows.append(dict(
                    compound_id=cid, endpoint=ep, value=v, unit=unit,
                    source="swissadme", source_version=source_version,
                    domain_flag="predicted",
                    uncertainty="",
                    provenance_url="http://www.swissadme.ch/",
                    note="imported from SwissADME CSV column %r" % col,
                ))
    return rows, sorted(set(unmapped)), dropped


def import_pkcsm(path, source_version="not_disclosed"):
    """pkCSM 支持两种导出：纵向 (Model/Unit/Value) 与横向宽表。

    纵向表每行一个属性；宽表每列一个属性。两者都按 PKCSM_FIELDS 映射。
    """
    rows, unmapped, dropped = [], [], []
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        rdr = csv.DictReader(fh)
        cols = [c for c in (rdr.fieldnames or [])]
        lower = {c.lower(): c for c in cols}
        is_long = all(k in lower for k in ("model",)) and (
            "value" in lower or "prediction" in lower
        )
        if is_long:
            mcol = lower["model"]
            vcol = lower.get("value") or lower["prediction"]
            ucol = lower.get("unit")
            idcol = next((lower[k] for k in ("compound", "name", "molecule", "id")
                          if k in lower), None)
            smicol = next((lower[k] for k in ("smiles", "canonical smiles")
                           if k in lower), None)
            for c in cols:
                if c not in (mcol, vcol, ucol, idcol, smicol):
                    unmapped.append(c)
            for i, r in enumerate(rdr, 1):
                prop = _cell(r.get(mcol))
                if prop not in PKCSM_FIELDS:
                    if prop:
                        unmapped.append(prop)
                    continue
                cid, smi = _key_of(r.get(idcol) if idcol else None,
                                   r.get(smicol) if smicol else "", i)
                raw = _cell(r.get(vcol))
                if _is_null(raw):
                    continue
                ep, unit, kind = PKCSM_FIELDS[prop]
                if kind == "num":
                    v = _as_num(raw)
                    if v is None:
                        dropped.append((cid, "%s 非数值: %r" % (prop, raw)))
                        continue
                else:
                    v = raw
                # 单位以导出文件为准——但 pkCSM 的 Unit 列常写的是**类型**
                # （numeric / Categorical (Yes/No)）而非单位。把类型词当真单位
                # 会把 mol_weight 的 g/mol 覆盖成 "numeric"。类型词一律忽略。
                file_unit = _cell(r.get(ucol)) if ucol else ""
                TYPE_WORDS = {
                    "numeric", "categorical", "categorical (yes/no)",
                    "numeric (log)", "string", "text",
                }
                note = "imported from pkCSM property %r" % prop
                if file_unit and file_unit.lower() in TYPE_WORDS:
                    note += "; 导出文件的 Unit 列为类型标注 %r，已忽略" % file_unit
                elif file_unit and file_unit != unit:
                    note += "; 文件单位=%r 与本表登记=%r 不一致，按文件值记录" % (file_unit, unit)
                    unit = file_unit
                rows.append(dict(
                    compound_id=cid, endpoint=ep, value=v, unit=unit,
                    source="pkcsm", source_version=source_version,
                    domain_flag="predicted", uncertainty="",
                    provenance_url="https://biosig.lab.uq.edu.au/pkcsm/", note=note,
                ))
        else:
            smi_col = next((lower[k] for k in ("smiles", "canonical smiles")
                            if k in lower), None)
            idcol = next((lower[k] for k in ("compound", "name", "molecule", "id")
                          if k in lower), None)
            known = [c for c in cols if c in PKCSM_FIELDS]
            for c in cols:
                if c not in PKCSM_FIELDS and c not in (smi_col, idcol):
                    unmapped.append(c)
            if not known:
                raise ValueError("pkCSM CSV 中没有任何列能映射到端点（宽表与纵向表均未命中）")
            for i, r in enumerate(rdr, 1):
                cid, smi = _key_of(r.get(idcol) if idcol else None,
                                   r.get(smi_col) if smi_col else "", i)
                for col in known:
                    raw = _cell(r.get(col))
                    if _is_null(raw):
                        continue
                    ep, unit, kind = PKCSM_FIELDS[col]
                    if kind == "num":
                        v = _as_num(raw)
                        if v is None:
                            dropped.append((cid, "%s 非数值" % col))
                            continue
                    else:
                        v = raw
                    rows.append(dict(
                        compound_id=cid, endpoint=ep, value=v, unit=unit,
                        source="pkcsm", source_version=source_version,
                        domain_flag="predicted", uncertainty="",
                        provenance_url="https://biosig.lab.uq.edu.au/pkcsm/",
                        note="imported from pkCSM column %r" % col,
                    ))
    return rows, sorted(set(unmapped)), dropped


TOOLS = {"swissadme": import_swissadme, "pkcsm": import_pkcsm}


def import_any(tool, path, source_version="not_disclosed"):
    fn = TOOLS.get((tool or "").lower())
    if fn is None:
        raise ValueError("未知工具 %r，可选：%s" % (tool, ", ".join(sorted(TOOLS))))
    return fn(path, source_version=source_version)


def write_long_table(path, rows):
    cols = ["compound_id", "endpoint", "value", "unit", "source", "source_version",
            "retrieved_at", "domain_flag", "uncertainty", "provenance_url", "note"]
    from ..schema import now  # 延迟导入避免循环
    ts = now()
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({**{k: r.get(k, "") for k in cols}, "retrieved_at": r.get("retrieved_at") or ts})
    return len(rows)
