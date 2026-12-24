# -*- coding: utf-8 -*-
"""XA: full cross-audit between manuscript, SI, SourceData, package and skill.

Checks (all hard):
  A. xstatus.json (skill == package) exists and equals actual counted facts
  B. display items / abstract / main-text words / refs == manifest
  C. SI table count == manifest; every Table S cited; every cited S exists
  D. notes, SourceData sheets, supplemental figure files == manifest
  E. numeric spot-checks SI CSV <-> docx text (S30 S31 S33 S35 S36 S37 S38)
  F. skill ESTIMAND_SPEC.md == package copy (byte-identical)
  G. required status strings present in SKILL.md / ESTIMAND_SPEC.md; stale
     phrases ("2 notes", "35 SI tables", "25 SourceData", "0.879-0.982") absent
  H. package zip contains the current docx byte-identical (sha256)

Usage: python -m adt.xaudit --docx <docx> --package <dir> --figdir <dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import statistics
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from adt.nc_compliance import text_of_docx, words, section  # noqa: E402
from adt.submission_gates import _count_refs  # noqa: E402

SKILL = ROOT
SI_DIR = "03_补充材料"


def ok(bad_box, name, cond, detail=""):
    print("  %-5s %-46s %s" % ("OK" if cond else "FAIL", name, detail))
    if not cond:
        bad_box[0] += 1


def read_si(pkg, name):
    return list(csv.DictReader(open(os.path.join(pkg, SI_DIR, name), encoding="utf-8-sig")))


def num_in_text(t, v, nd=3):
    """find a number token in t within half a unit of last decimal of v."""
    toks = re.findall(r"\d+\.\d+", t)
    target = float(v)
    tol = 0.5 * 10 ** (-nd) + 1e-9
    return any(abs(float(x) - target) <= tol for x in toks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--figdir", default="figures_nc")
    a = ap.parse_args()
    bad = [0]
    t = text_of_docx(a.docx)
    pkg = a.package
    print("=" * 66)
    print("XA 全量跨文档审计（manuscript / SI / SourceData / skill）")
    print("=" * 66)

    # ---------- facts ----------
    sk = json.load(open(os.path.join(SKILL, "xstatus.json"), encoding="utf-8"))
    pk_path = os.path.join(pkg, "06_门禁输出", "xstatus.json")
    pk = json.load(open(pk_path, encoding="utf-8")) if os.path.isfile(pk_path) else None
    ok(bad, "xstatus.json package copy identical", pk == sk)

    # counts
    from adt.section_counts import main_text_words as _mtw
    abw = words(section(t, "Abstract", "Introduction"))
    mainw = _mtw(a.docx)
    n_fig = len(set(re.findall(r"Fig\.\s*(\d)", t.split("Figure legends")[0])))
    n_tab = len(set(re.findall(r"Table\s*(\d)", t.split("Table legends")[0])))
    refs = _count_refs(a.docx) or 0
    si_files = sorted(f for f in os.listdir(os.path.join(pkg, SI_DIR))
                      if f.startswith("SupplementaryTable") and f.endswith(".csv"))
    si_nums = sorted(set(int(re.search(r"SupplementaryTableS(\d+)", f).group(1)) for f in si_files))
    notes = [f for f in os.listdir(os.path.join(pkg, SI_DIR)) if f.startswith("SupplementaryNote")]
    try:
        import openpyxl
        wb = openpyxl.load_workbook(os.path.join(pkg, "02_图", "SourceData.xlsx"), read_only=True)
        n_sheets = len(wb.sheetnames)
    except Exception as e:  # noqa: BLE001
        print("  WARN  SourceData open failed:", e)
        n_sheets = -1
    sfigs = [f for f in os.listdir(a.figdir) if f.lower().startswith("figs") and f.endswith(".pdf")]

    import hashlib as _hl
    _dsha = _hl.sha256(open(a.docx, "rb").read()).hexdigest()
    ok(bad, "xstatus manuscript_file matches docx basename", sk.get("manuscript_file") == os.path.basename(a.docx),
       "%s vs %s" % (sk.get("manuscript_file"), os.path.basename(a.docx)))
    ok(bad, "xstatus manuscript_sha256 matches actual docx", sk.get("manuscript_sha256") == _dsha,
       str(_dsha)[:16])
    for k, got in [("main_text_words", mainw), ("abstract_words", abw), ("display_items", n_fig + n_tab),
                   ("main_figures", n_fig), ("main_tables", n_tab), ("suppl_figures", len(sfigs)),
                   ("si_tables", len(si_files)), ("si_notes", len(notes)),
                   ("sourcedata_sheets", n_sheets), ("refs", refs)]:
        ok(bad, f"fact {k} == xstatus", got == sk.get(k), f"got {got} vs {sk.get(k)}")

    # ---------- SI citations ----------
    cited = set()
    for m in re.finditer(r"S(\d+)", t):
        pre = t[max(0, m.start() - 60):m.start()]
        if "Table" in pre:
            cited.add(int(m.group(1)))
    ok(bad, "cited Table S all exist", not (cited - set(si_nums)), str(sorted(cited - set(si_nums))))
    ok(bad, "every SI table cited", set(si_nums) <= cited, str(sorted(set(si_nums) - cited)))
    note_nums = sorted(set(int(re.search(r"SupplementaryNote(\d+)", f).group(1)) for f in notes))
    uncited_notes = [n for n in note_nums if ("Note %d" % n) not in t]
    ok(bad, "every Supplementary Note cited", not uncited_notes, str(uncited_notes))

    # ---------- numeric spot checks ----------
    s30 = read_si(pkg, "SupplementaryTableS30_multigene_concordance.csv")
    r30 = statistics.median(float(r["pearson"]) for r in s30)
    a30 = statistics.median(float(r["agree_at_6"]) for r in s30)
    b30 = sum(1 for r in s30 if float(r["agree_at_6"]) < 0.6)
    ok(bad, "S30 median pearson in text", num_in_text(t, r30), f"{r30:.4f}")
    ok(bad, "S30 median agreement in text", num_in_text(t, a30), f"{a30:.4f}")
    ok(bad, "S30 below-0.6 fraction in text", f"{b30}/{len(s30)}" in t, f"{b30}/{len(s30)}")

    s31 = read_si(pkg, "SupplementaryTableS31_cross_species_concordance.csv")
    k31 = [r for r in s31 if r["duplicate_suspect"] == "0"]
    r31 = statistics.median(float(r["pearson"]) for r in k31)
    a31 = statistics.median(float(r["agree_at_6"]) for r in k31)
    ok(bad, "S31 kept count matches text", f"{len(k31)} HUMAN-RAT" in t, str(len(k31)))
    ok(bad, "S31 median pearson in text", num_in_text(t, r31), f"{r31:.4f}")
    ok(bad, "S31 median agreement in text", num_in_text(t, a31), f"{a31:.4f}")

    s33 = read_si(pkg, "SupplementaryTableS33_duplicate_column_audit.csv")
    cyp_eq = [float(r["equal_share"]) for r in s33 if "CYP" in r["col_a"]]
    rng = f"{min(cyp_eq):.3f}-{max(cyp_eq):.3f}"
    ok(bad, "S33 CYP equal-range in text", rng in t and "0.879-0.982" not in t, rng)

    s35 = read_si(pkg, "SupplementaryTableS35_extra_tox_endpoints.csv")
    ok(bad, "S35 median AUC in text", num_in_text(t, statistics.median(float(r["auc"]) for r in s35), nd=2), "0.80")
    s36 = read_si(pkg, "SupplementaryTableS36_moleculenet_extra.csv")
    for r in s36[:3]:
        ok(bad, f"S36 {r['dataset']} AUC in text", num_in_text(t, r["auc_random_split"]), r["auc_random_split"])
    s37 = read_si(pkg, "SupplementaryTableS37_tox21_full12.csv")
    ok(bad, "S37 median AUC in text", num_in_text(t, statistics.median(float(r["auc"]) for r in s37)), "0.813")
    s38 = read_si(pkg, "SupplementaryTableS38_modern_baselines.csv")
    for col in ["RF_desc_rho", "RF_morgan_rho", "HGB_desc_rho", "MLP_desc_rho"]:
        ok(bad, f"S38 {col} median in text", num_in_text(t, statistics.median(float(r[col]) for r in s38), 3))

    # ---------- skill <-> package identity ----------
    ssv = os.path.join(SKILL, "references", "ESTIMAND_SPEC.md")
    psv = os.path.join(pkg, "04_声明与预注册", "ESTIMAND_SPEC.md")
    same = open(ssv, "rb").read() == open(psv, "rb").read()
    ok(bad, "ESTIMAND_SPEC skill == package (bytes)", same)
    skl = open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8").read()
    sst = open(ssv, encoding="utf-8").read()
    need_ssot = [f"{sk['si_tables']} SI tables", f"{sk['si_notes']} notes",
                 f"SourceData {sk['sourcedata_sheets']} sheets", f"refs {sk['refs']}"]
    ok(bad, "SSOT carries current totals",
       all(x in sst for x in need_ssot), " ; ".join(need_ssot))
    ok(bad, "SKILL carries current totals",
       f"{sk['si_tables']} SI" in skl and f"{sk['sourcedata_sheets']} SourceData sheets" in skl
       and f"{sk['refs']} refs" in skl)
    i_ss = sst.rfind("## 31.")
    i_sk = skl.rfind("## v4.63")
    cur = (sst[i_ss:] if i_ss > 0 else sst[-3000:]) + "\n" + (skl[i_sk:] if i_sk > 0 else skl[-2000:])
    stale = ["2 notes", "35 SI tables", "25 SourceData sheets", "0.879-0.982"]
    ht = [(s, s in cur) for s in stale if s in cur]
    ok(bad, "no stale status phrases in current blocks", not ht, str(ht))

    # ---------- zip ----------
    zp = os.path.join(os.path.dirname(pkg.rstrip("/\\")), os.path.basename(pkg.rstrip("/\\")) + ".zip")
    if os.path.isfile(zp):
        want = hashlib.sha256(open(a.docx, "rb").read()).hexdigest()
        with zipfile.ZipFile(zp) as z:
            cand = [n for n in z.namelist() if n.endswith(os.path.basename(a.docx))]
            got = hashlib.sha256(z.read(cand[0])).hexdigest() if cand else None
        ok(bad, "zip contains current docx (sha256)", got == want)
    else:
        ok(bad, "package zip exists", False, zp)

    print("=" * 66)
    print("XA RESULT: %s (%d FAIL)" % ("PASS" if bad[0] == 0 else "FAIL", bad[0]))
    return 0 if bad[0] == 0 else 1


if __name__ == "__main__":
    import sys as _sys
    _sys.exit(main())
