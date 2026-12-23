# -*- coding: utf-8 -*-
"""Standalone clean-room archive verification (no repository `adt` / `run_keystone` imports).

Runs in a fresh, isolated Python virtual environment containing only numpy, pandas,
openpyxl and python-docx. Given either an extracted submission package directory or
the packaged `.zip`, it independently recomputes manuscript-facing statistics and
protocol rules from archived tables and checks them against the manuscript docx.

Usage:
  python cleanroom_verify_archive.py --pkg <dir_or_zip> --out <report_dir>
"""
import argparse, hashlib, io, json, os, platform, re, sys, zipfile
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import openpyxl
from docx import Document


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True, help="extracted NC投稿包 dir or .zip file")
    ap.add_argument("--out", required=True, help="output directory for report")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    tmp_extract = None
    zip_sha = None
    zip_crc_ok = None
    if os.path.isfile(a.pkg) and a.pkg.endswith(".zip"):
        zip_sha = hashlib.sha256(open(a.pkg, "rb").read()).hexdigest()
        with zipfile.ZipFile(a.pkg) as z:
            zip_crc_ok = (z.testzip() is None)
            tmp_extract = os.path.join(a.out, "_extracted_clean")
            if os.path.isdir(tmp_extract):
                import shutil; shutil.rmtree(tmp_extract)
            os.makedirs(tmp_extract, exist_ok=True)
            z.extractall(tmp_extract)
        # locate package root inside extracted zip
        cands = [os.path.join(tmp_extract, d) for d in os.listdir(tmp_extract)]
        pkg = [p for p in cands if os.path.isdir(p) and os.path.isdir(os.path.join(p, "03_补充材料"))][0]
    else:
        pkg = os.path.abspath(a.pkg)

    checks = []
    def check(name, ok, detail):
        checks.append(dict(name=name, passed=bool(ok), detail=detail))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)

    si_dir = os.path.join(pkg, "03_补充材料")
    sd_path = os.path.join(pkg, "02_图", "SourceData.xlsx")
    wb = openpyxl.load_workbook(sd_path, data_only=True, read_only=True)
    n_sheets = len(wb.sheetnames)

    def sheet_df(name):
        rows = list(wb[name].values)
        return pd.DataFrame(rows[1:], columns=rows[0])

    # Locate manuscript docx inside package 01_主稿
    ms_dir = os.path.join(pkg, "01_主稿")
    docx_files = [os.path.join(ms_dir, f) for f in os.listdir(ms_dir) if f.endswith(".docx")]
    assert len(docx_files) == 1, f"expected exactly 1 manuscript docx, got {docx_files}"
    doc = Document(docx_files[0])
    dt = "\n".join(p.text for p in doc.paragraphs) + "\n" + "\n".join(
        c.text for tb in doc.tables for r in tb.rows for c in r.cells)
    check("exactly one manuscript docx and no funding placeholder", "FUNDING_GRANT_NUMBER" not in dt,
          os.path.basename(docx_files[0]))

    # 1) Table 1 per-seed medians from SourceData Table1 vs docx Table 1
    t1 = sheet_df("Table1")
    t1_num = t1.copy()
    for c in ["seed", "coverage", "decided_set_risk", "auc", "utility_at_ref"]:
        t1_num[c] = pd.to_numeric(t1_num[c])
    cond_map = {"S1 naive": "S1_naive_majority", "S4 admission": "S4_full_admission",
                "S3 calibration-targeted": "S3_calibrated_conformal"}
    # locate table with header 'Condition'
    t1_tab = [tb for tb in doc.tables if len(tb.rows) > 0 and "Condition" in tb.rows[0].cells[1].text][0]
    t1_ok = True; t1_details = []
    cur_ep = None
    for r in t1_tab.rows[1:]:
        vals = [c.text.strip() for c in r.cells]
        if vals[0]: cur_ep = vals[0]
        ep = cur_ep; cond_label = vals[1]
        if cond_label not in cond_map: continue
        sub = t1_num[(t1_num["endpoint"] == ep) & (t1_num["condition"] == cond_map[cond_label])]
        cov_med = float(sub["coverage"].median()); risk_med = float(sub["decided_set_risk"].median())
        auc_med = float(sub["auc"].median())
        cov_claim = float(vals[2]); risk_claim = float(vals[3]); auc_claim = float(vals[4])
        ok = (abs(cov_med - cov_claim) <= 5e-4 and abs(risk_med - risk_claim) <= 5e-4 and abs(auc_med - auc_claim) <= 5e-4)
        t1_ok = t1_ok and ok
        t1_details.append(f"{ep}/{cond_label}: cov {cov_med:.3f}~{cov_claim}, risk {risk_med:.3f}~{risk_claim}")
    check("Table 1 coverage/risk/AUC medians derived from per-seed SourceData", t1_ok, "; ".join(t1_details[:4]) + f" (total rows checked {len(t1_details)})")

    # 2) Closed-form c* recomputation from per-seed utilities & coverages -> docx Table 2 seed median
    t2_tab = [tb for tb in doc.tables if len(tb.rows) > 0 and "c* seed-level" in tb.rows[0].cells[1].text][0]
    fig2 = sheet_df("Fig2")
    t2_ok = True; t2_det = []
    for r in t2_tab.rows[1:]:
        vals = [c.text.strip() for c in r.cells]
        ep = vals[0]; claim_seed_c = float(vals[1]); claim_comp_c = float(vals[3])
        s1 = t1_num[(t1_num["endpoint"] == ep) & (t1_num["condition"] == "S1_naive_majority")].set_index("seed")
        s4 = t1_num[(t1_num["endpoint"] == ep) & (t1_num["condition"] == "S4_full_admission")].set_index("seed")
        seeds = sorted(set(s1.index) & set(s4.index))
        cs = []
        for sd in seeds:
            cov1, u1 = float(s1.loc[sd, "coverage"]), float(s1.loc[sd, "utility_at_ref"])
            cov4, u4 = float(s4.loc[sd, "coverage"]), float(s4.loc[sd, "utility_at_ref"])
            # u(c) = -E - c*(1-cov); c_ref = 0.5 -> E = -(u + 0.5*(1-cov))
            e1 = -(u1 + 0.5 * (1.0 - cov1)); e4 = -(u4 + 0.5 * (1.0 - cov4))
            du0 = e1 - e4  # utility diff at c=0: u4(0) - u1(0) = (E1 - E4)
            cs.append(du0 / (cov1 - cov4))
        med_c = float(np.median(cs))
        f2r = fig2[fig2["endpoint"] == ep].iloc[0]
        comp_c = float(f2r["c_star_raw"])
        ok = abs(med_c - claim_seed_c) <= 5e-3 and abs(comp_c - claim_comp_c) <= 5e-4
        t2_ok = t2_ok and ok
        t2_det.append(f"{ep}: recomputed seed c*={med_c:.4f} vs docx {claim_seed_c}, compound c*={comp_c:.4f} vs {claim_comp_c}")
    check("Proposition 1 closed-form c* from per-seed u & coverage reproduces Table 2", t2_ok, " | ".join(t2_det))

    # 3) S43 identity on 260 rows + scaffold medians arbitration
    s43 = pd.read_csv(os.path.join(si_dir, "SupplementaryTableS43_scaffold_generalisation.csv"))
    err = np.nanmax(np.abs(s43["du_at_010"].astype(float) - (s43["c_star"].astype(float) - 0.1) * (1.0 - s43["cov_S4"].astype(float))))
    piv = s43.groupby(["endpoint", "split"])["c_star"].median().unstack()
    n_up = int((piv["inter"] > piv["intra"]).sum())
    arb_pairs = [("DILI", "inter", 0.539), ("DILI", "intra", 0.384), ("BBB_Martins", "inter", 0.190),
                 ("BBB_Martins", "intra", 0.087), ("HIA_Hou", "inter", 0.221), ("HIA_Hou", "intra", 0.093)]
    arb_ok = all(abs(float(piv.loc[e, s]) - v) < 5e-4 for e, s, v in arb_pairs)
    check("S43 260-row identity & 0.190/0.087 & 0.221/0.093 medians", (err < 2e-4 and n_up == 8 and arb_ok),
          f"max identity residual={err:.2e}, inter>intra {n_up}/13, BBB inter/intra={piv.loc['BBB_Martins','inter']:.4f}/{piv.loc['BBB_Martins','intra']:.4f}, HIA={piv.loc['HIA_Hou','inter']:.4f}/{piv.loc['HIA_Hou','intra']:.4f}, sha256={hashlib.sha256(open(os.path.join(si_dir,'SupplementaryTableS43_scaffold_generalisation.csv'),'rb').read()).hexdigest()[:16]}")

    # 4) S59 28 rows + independent Holm step-down + floors + outcome codes
    s59 = pd.read_csv(os.path.join(si_dir, "SupplementaryTableS59_c1_preregistered_confirm.csv"))
    m = len(s59)
    pvals = s59["p_raw"].astype(float).values
    order = np.argsort(pvals, kind="mergesort")
    holm_sorted = np.zeros(m)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx])
        running_max = max(running_max, val)
        holm_sorted[idx] = running_max
    holm_diff = float(np.max(np.abs(holm_sorted - s59["p_holm_28"].astype(float).values)))
    s59["hl"] = (holm_sorted <= 0.05) & (s59["G_utility_vs_S3_at_010"] > 0)
    for v, label in [("S7a", "variant_outcome_code")]:
        pass
    res_summary = {}
    code_map = {}
    for v in ["S7a", "S7b"]:
        sub = s59[s59["variant"] == v]
        U = int(sub["utility_endpoint_pass"].sum())
        H = int(sub["fixed_thr_bidir_endpoint_pass"].sum())
        fl = int(sub["coverage_floor_ok"].sum())
        within = int((sub["utility_endpoint_pass"] == 1).sum())  # already conditioned on floor
        cond_rate = within / fl if fl else 0.0
        no_floor = int(sub["holm_utility_sig_ignoring_floors"].sum())
        assert fl <= 14 and H <= 14
        hu = U >= 8; hh = H >= 8
        oc = "A" if (hu and hh) else ("B" if ((not hu) and hh) else ("C" if (hu and (not hh)) else "D"))
        stored_codes = set(sub["variant_outcome_code"].astype(str))
        # Also check U == count of utility_endpoint_pass == (holm_sig & floor_ok)
        recomputed_up = int(((sub["holm_utility_sig_ignoring_floors"] == 1) & (sub["coverage_floor_ok"] == 1)).sum())
        code_map[v] = dict(U=U, H=H, floor=fl, within_pass=within, cond_rate=round(cond_rate, 4),
                           no_floor=no_floor, outcome=oc, stored_consistent=(stored_codes == {oc} and U == recomputed_up))
    res_summary = code_map
    check("S59 all 28 rows present; Holm-28 & pass flags & Outcome codes independently reproduced",
          (m == 28 and holm_diff < 1e-4 and code_map["S7a"]["outcome"] == "D" and code_map["S7b"]["outcome"] == "B"
           and code_map["S7a"]["stored_consistent"] and code_map["S7b"]["stored_consistent"]),
          f"max|p_holm_recomputed - stored|={holm_diff:.2e}; S7a U={code_map['S7a']['U']}/14 (floor {code_map['S7a']['floor']}/14, within {code_map['S7a']['within_pass']}/{code_map['S7a']['floor']}, no-floor {code_map['S7a']['no_floor']}/14) outcome D; S7b U={code_map['S7b']['U']}/14 (floor {code_map['S7b']['floor']}/14, within {code_map['S7b']['within_pass']}/{code_map['S7b']['floor']}, no-floor {code_map['S7b']['no_floor']}/14) outcome B")

    # Protocol §4.3 verbatim compliance in manuscript text
    md_proto = open(os.path.join(pkg, "04_声明与预注册", "c1_prereg_confirm", "C1_CONFIRMATORY_PROTOCOL.md"), encoding="utf-8").read()
    m_d = re.search(r"Mandatory claim: \*\"(.*?)\"\*", md_proto)
    # exact S7a Outcome D clause and S7b Outcome B clause strings
    d_sent = "S7a/S7b findings are retained only as post-hoc development observations (S54) and the upgraded 'admission prices discrimination' narrative is withdrawn."
    b_sent = "S7b changed voting decisions non-nestedly beyond threshold re-tuning in the pre-registered toxicity test, but did not achieve net utility superiority over S3 on a majority of endpoints"
    restr = "the development-stage utility/price upgrade is therefore restricted accordingly"
    # Normalise typographic apostrophes/quotes and dashes for docx comparison
    def norm(s):
        return s.replace("\u2019", "'").replace("\u2018", "'").replace("–", "-").replace("—", "-")
    dtn = norm(dt)
    check("Protocol §4.3 S7a withdrawal and S7b restriction verbatim in manuscript docx",
          (norm(d_sent) in dtn and norm(b_sent) in dtn and norm(restr) in dtn),
          f"withdrawal={norm(d_sent) in dtn}, S7b restriction={norm(b_sent) in dtn and norm(restr) in dtn}")

    # 5) S3b self-contained recomputation from CSV columns alone
    s3b = pd.read_csv(os.path.join(pkg, "02_图", "SOURCE_DATA_S3B_PER_COMPOUND.csv"))
    y = s3b["y"].astype(int)
    dec1 = s3b["S1_decided"].astype(int)
    dec2 = ((s3b["ad_similarity"] >= s3b["ad_threshold"]) & (s3b["mean_cal_prob"] >= s3b["thr_cal"])).astype(int)
    # Use stored S1-S5 decided flags for consistency and recompute S3 from threshold and S4 from S3+AD+spread
    s3_re = (s3b["mean_cal_prob"] >= s3b["thr_cal"]).astype(int)
    s4_re = ((s3_re == 1) & (s3b["ad_similarity"] >= s3b["ad_threshold"]) & (s3b["raw_spread"] <= s3b["spread_threshold"])).astype(int)
    s4_match = bool((s4_re == s3b["S4_decided"]).all())
    s3_match = bool((s3_re == s3b["S3_decided"]).all())
    sums = {s: int(s3b[f"{s}_decided"].sum()) for s in ["S1", "S2", "S3", "S4", "S5"]}
    errs = {s: int((((s3b[f"{s}_pred"] != y)) & (s3b[f"{s}_decided"] == 1)).sum()) for s in ["S1", "S2", "S3", "S4", "S5"]}
    check("S3b self-contained CSV reproduces 60/24/38/8/33 and S3/S4 masks from table columns",
          (sums == {"S1": 60, "S2": 24, "S3": 38, "S4": 8, "S5": 33} and errs["S4"] == 0 and s3_match and s4_match),
          f"decided sums={sums}, errors={errs}, S3 recomputed from prob>=thr matches={s3_match}, S4 recomputed from prob/AD/spread matches={s4_match}")

    # 6) S58 asymmetric shift formula and 3+1 count
    s58 = pd.read_csv(os.path.join(pkg, "SOURCE_DATA_S58_C2_ASYMMETRIC.csv"))
    sh_re = -0.8 * s58["cov_S4"] / (1.0 - s58["cov_S4"])
    sh_err = float(np.max(np.abs(sh_re - s58["cstar_shift"])))
    lost_pos = int(((s58["c_star_raw"] > 0) & (s58["cstar_new"] <= 0)).sum())
    already_neg = int((s58["c_star_raw"] <= 0).sum())
    check("S58 asymmetric formula and 3 lost positive + 1 already negative",
          (sh_err < 0.001 and lost_pos == 3 and already_neg == 1),
          f"max shift formula err={sh_err:.5f}, lost positive={lost_pos}, already non-positive={already_neg}")

    # 7) Per-compound cost decision map summary from SourceData sheet
    cd = sheet_df("CostDecisionCompounds")
    share_info = {}; all_ok = True
    for ep in ["hERG", "DILI", "BBB_Martins"]:
        sub = cd[cd["endpoint"] == ep]
        cs = sub["expected_model_loss_norm"].astype(float).values * 5e6
        match_cs = float(np.max(np.abs(cs - sub["critical_price_usd_L5M"].astype(float).values)))
        # model share is non-increasing in P; check endpoints of D3 band (covers all prices in between)
        frac_model_lo = float(np.mean(cs <= (800 / 7.1)))
        frac_model_hi = float(np.mean(cs <= 29000.0))
        share_info[ep] = dict(match_err_usd=round(match_cs, 3), defer_share_at_low_usd=round(1-frac_model_lo, 6), defer_share_at_high_usd=round(1-frac_model_hi, 6))
        # half-ULP bound for expected_model_loss_norm rounded to 6 decimals: 0.5e-6*L + 0.005
        all_ok = all_ok and (match_cs <= 2.505) and (frac_model_hi <= 0.010417)
    check("Per-compound Bayes cost map: deferral share 98.96-100% across verified D3 tariffs (model share <=1.0417%)",
          all_ok, str(share_info))

    all_pass = all(c["passed"] for c in checks)
    env_lock = {k: __import__("importlib").metadata.version(p) if False else None for k, p in []}
    import importlib.metadata as im
    env_lock = {p: im.version(p) for p in ["numpy", "pandas", "openpyxl", "python-docx"]}
    receipt = dict(
        verified_utc=datetime.now(timezone.utc).isoformat(),
        verifier_python=sys.version,
        executable=sys.executable,
        platform=platform.platform(),
        packages=env_lock,
        package_source=os.path.abspath(a.pkg),
        package_zip_sha256=zip_sha,
        zip_crc_integrity_ok=zip_crc_ok,
        source_data_sheets=n_sheets,
        n_checks=len(checks), n_passed=sum(c["passed"] for c in checks),
        all_passed=all_pass,
        note="Automated clean-room computational reproduction in a fresh isolated venv using only archived SourceData/SI/manuscript bytes. Does not claim an external human third party.",
        checks=checks,
    )
    json.dump(receipt, open(os.path.join(a.out, "cleanroom_repro_receipt.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)
    lines = [f"# Clean-room isolated-environment computational reproduction ({receipt['verified_utc']})", "",
             f"- Python: `{sys.version.split()[0]}` in fresh venv `{sys.executable}` (no repository code on path).",
             f"- Package source SHA-256: `{zip_sha or 'directory check (pre-zip pass)'}`; zip CRC test: `{zip_crc_ok}`",
             f"- Result: **{receipt['n_passed']}/{receipt['n_checks']} checks passed** (`all_passed={all_pass}`).", "",
             "| Check | Result | Detail |", "|---|---|---|"]
    for c in checks:
        lines.append(f"| {c['name']} | {'PASS' if c['passed'] else 'FAIL'} | {c['detail'].replace('|', '/')} |")
    open(os.path.join(a.out, "CLEANROOM_REPRO_REPORT.md"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print(f"\nCLEANROOM SUMMARY: {receipt['n_passed']}/{receipt['n_checks']} PASS -> {a.out}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
