# -*- coding: utf-8 -*-
"""G-REL: cross-artifact version / number / status / identity anti-drift machine gate (round 31).

Single source of truth: release_pins.json (skill root == package copy) + live recomputation
from manuscript, SourceData, SI CSVs, notes, environment and GitHub/Zenodo release pins.

Checks (all hard; any FAIL -> exit code 1):
  R1  release_pins byte parity; xstatus parity & identity/count/hash sync
  R2  manuscript chain: _build_docx output name, ledger DOCX_DEFAULT, 01_主稿 unique copy,
      and markdown source -> docx paragraph/table identity (no unsynced manual edits)
  R3  DOI / GitHub tag alignment in Note 5, DOI_MAP (package == DOI_MAP_LATEST), README,
      ARCHIVE_MANIFEST.json (skill == package, commit pin, snapshot DOI, and per-file SHA-256 freshness)
  R4  Funding statement single-source consistency: manuscript 'Funding.' body must appear verbatim
      (whitespace-normalised) in the flat Reporting Summary PDF, and RS generator must derive it
      rather than hardcode a grant claim
  R5  Environment identity: running interpreter versions == pins.host_execution_env, and manuscript
      Methods, Note 4 and Reporting Summary all state the host execution versions while explicitly
      distinguishing container-lock versions
  R6  Official word/display/reference caps + total manuscript word target window; per-legend <=350 hard
      (not merely printed as INFO); xstatus totals match actual counts
  R7  Clean typography & zero placeholders in docx; S55 bootstrap CI self-containment; Fig. 7b / S54 /
      mapping-table run-count reconciliation; CURRENT_SSOT marker blocks in SKILL.md & ESTIMAND_SPEC.md

Usage:
  python -m adt.release_integrity_gate --docx <docx> --letter <letter> --package <pkg> --figdir <dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

BAD = [0]


def ok(name, cond, detail=""):
    print("  %-5s %-48s %s" % ("OK" if cond else "FAIL", name, str(detail)[:150]))
    if not cond:
        BAD[0] += 1


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def read_text(path):
    return open(path, encoding="utf-8").read()


def ws_norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def word_split(s):
    return len([t for t in s.split() if re.search(r"[A-Za-z0-9]", t)])


def extract_block(text, tag="CURRENT_SSOT"):
    m = re.search(rf"<!--\s*{tag}_BEGIN\s*-->(.*?)<!--\s*{tag}_END\s*-->", text, flags=re.S)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--letter", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--figdir", default="figures_nc")
    a = ap.parse_args()

    from docx import Document
    import openpyxl
    from adt.section_counts import section_counts, wc

    pkg = os.path.abspath(a.package)
    ws = os.path.dirname(pkg)
    doc = Document(a.docx)
    paras = [p.text for p in doc.paragraphs]
    ptext = "\n".join(paras)
    full_text = ptext + "\n" + "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)

    print("=" * 78)
    print("G-REL 跨产物版本 / 数字 / 状态 / 身份防漂移机器门禁")
    print("=" * 78)

    # ---------- R1 pins & xstatus ----------
    pins_path = os.path.join(ROOT, "release_pins.json")
    pins = json.loads(read_text(pins_path))
    pp_pins = os.path.join(pkg, "04_声明与预注册", "release_pins.json")
    ok("R1 release_pins skill == package (bytes)",
       os.path.isfile(pp_pins) and open(pins_path, "rb").read() == open(pp_pins, "rb").read())

    sk_xs = json.loads(read_text(os.path.join(ROOT, "xstatus.json")))
    pk_xs_path = os.path.join(pkg, "06_门禁输出", "xstatus.json")
    pk_xs = json.loads(read_text(pk_xs_path)) if os.path.isfile(pk_xs_path) else None
    ok("R1 xstatus skill == package", pk_xs == sk_xs)

    sc = section_counts(a.docx)
    abw = sc.get("Abstract", 0)
    mainw = sum(sc.get(k, 0) for k in ("Introduction", "Results", "Discussion"))
    methw = sc.get("Methods", 0) + sc.get("Statistics and reproducibility", 0)
    si_dir = os.path.join(pkg, "03_补充材料")
    si_files = [f for f in os.listdir(si_dir) if f.startswith("SupplementaryTable") and f.endswith(".csv")]
    notes = [f for f in os.listdir(si_dir) if f.startswith("SupplementaryNote")]
    wb = openpyxl.load_workbook(os.path.join(pkg, "02_图", "SourceData.xlsx"), read_only=True)
    n_sd = len(wb.sheetnames)
    wb.close()
    from adt.submission_gates import _count_refs
    n_refs = _count_refs(a.docx) or 0
    sfigs = [f for f in os.listdir(a.figdir) if f.lower().startswith("figs") and f.endswith(".pdf")]
    n_fig = len(set(re.findall(r"Fig\.\s*(\d)", ptext.split("Figure legends")[0])))
    n_tab = len(set(re.findall(r"Table\s*(\d)", ptext.split("Table legends")[0])))

    tot_para_words = sum(word_split(p) for p in paras)
    tot_tab_words = sum(word_split(c.text) for t in doc.tables for r in t.rows for c in r.cells)
    tot_words = tot_para_words + tot_tab_words
    # exclude References section paragraphs for reporting
    in_refs = False
    excl_ref_words = 0
    for p in doc.paragraphs:
        if p.style is not None and p.style.name == "Heading 1":
            in_refs = p.text.strip() == "References"
            if p.text.strip() == "References":
                excl_ref_words += word_split(p.text)
            continue
        if not in_refs:
            excl_ref_words += word_split(p.text)
    excl_ref_words += tot_tab_words

    facts = {
        "main_text_words": mainw, "abstract_words": abw,
        "display_items": n_fig + n_tab, "main_figures": n_fig, "main_tables": n_tab,
        "suppl_figures": len(sfigs), "si_tables": len(si_files), "si_notes": len(notes),
        "sourcedata_sheets": n_sd, "refs": n_refs,
    }
    for k, v in facts.items():
        ok(f"R1/R6 xstatus {k} == actual", sk_xs.get(k) == v, f"{sk_xs.get(k)} vs {v}")
    ok("R1 xstatus manuscript_file matches pins & basename",
       sk_xs.get("manuscript_file") == pins["manuscript_filename"] == os.path.basename(a.docx),
       sk_xs.get("manuscript_file"))
    ok("R1 xstatus manuscript_sha256 matches actual", sk_xs.get("manuscript_sha256") == sha256(a.docx))
    ok("R1 xstatus total_words_whitespace matches actual", sk_xs.get("total_words_whitespace") == tot_words,
       f"{sk_xs.get('total_words_whitespace')} vs {tot_words}")
    ok("R1 xstatus status_line quotes current main text count", f"main text {mainw}" in sk_xs.get("status_line", ""))

    # ledger CSV must be written into package 06_门禁输出 (not stray --docx dir) and all 15 OK
    lcsv = os.path.join(pkg, "06_门禁输出", "reconciliation_ledger.csv")
    ok("R1 package 06_门禁输出/reconciliation_ledger.csv exists (no stray --docx dir)", os.path.isfile(lcsv))
    ok("R1 no stray --docx directory in skill root", not os.path.isdir(os.path.join(ROOT, "--docx")))
    if os.path.isfile(lcsv):
        lrows = list(csv.DictReader(open(lcsv, encoding="utf-8-sig")))
        ok("R1 ledger CSV has 15 items all OK", len(lrows) == 15 and all(r.get("verdict") == "OK" for r in lrows), len(lrows))

    # ---------- R2 manuscript source chain ----------
    build_path = os.path.join(ws, "_build_docx.py")
    ok("R2 _build_docx.py exists in workspace", os.path.isfile(build_path))
    if os.path.isfile(build_path):
        bsrc = read_text(build_path)
        ok("R2 _build_docx target filename == pins",
           pins["manuscript_filename"] in bsrc and "v38_2026-12-24.docx" not in bsrc)
        try:
            spec = importlib.util.spec_from_file_location("_build_docx_grel", build_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            md_path = os.path.join(ws, pins["markdown_source"])
            fresh = mod.build_document(md_path)
            fresh_paras = [p.text for p in fresh.paragraphs]
            fresh_tabs = [[[c.text for c in r.cells] for r in t.rows] for t in fresh.tables]
            cur_tabs = [[[c.text for c in r.cells] for r in t.rows] for t in doc.tables]
            ok("R2 markdown source -> docx paragraphs identical", fresh_paras == paras,
               f"{len(fresh_paras)} vs {len(paras)} paragraphs")
            ok("R2 markdown source -> docx tables identical", fresh_tabs == cur_tabs)
        except Exception as e:
            ok("R2 markdown rebuild parity runs without exception", False, repr(e))
    from adt.reconciliation_ledger import DOCX_DEFAULT
    ok("R2 ledger DOCX_DEFAULT == pins filename", os.path.basename(DOCX_DEFAULT) == pins["manuscript_filename"])
    mdir = os.path.join(pkg, "01_主稿")
    mdocs = [f for f in os.listdir(mdir) if f.endswith(".docx") and not f.startswith("~$")]
    ok("R2 package 01_主稿 has exactly one docx and byte-equal",
       len(mdocs) == 1 and sha256(os.path.join(mdir, mdocs[0])) == sha256(a.docx), mdocs)
    pkg_readme = os.path.join(pkg, "README.md")
    if os.path.isfile(pkg_readme):
        rt = read_text(pkg_readme)
        ok("R2 package README cites current manuscript filename", pins["manuscript_filename"] in rt)

    # ---------- R3 DOI / tag / manifest freshness ----------
    n5p = os.path.join(si_dir, "SupplementaryNote5_code_availability.md")
    n5 = read_text(n5p)
    rec_p = os.path.join(ws, "NC_SUBMISSION_READY", "release_receipt.json")
    ok("R3 post-mint release_receipt.json present in NC_SUBMISSION_READY", os.path.isfile(rec_p))
    receipt = json.loads(read_text(rec_p)) if os.path.isfile(rec_p) else {}
    v_doi = receipt.get("final_version_doi", "")
    v_rec = str(receipt.get("record_id", ""))
    ok("R3 Note 5 cites concept DOI, immutable GitHub tag and code commit pin",
       all(x in n5 for x in (pins["zenodo_concept_doi"], pins["github_tag"], pins.get("release_commit", "NONE"))))
    ok("R3 Note 5 does not describe superseded v1.0.1 as verified current",
       "verified version snapshot v1.0.1" not in n5 and "25570722" not in n5.split("## Pre-registration")[0])

    doi_pkg = os.path.join(pkg, "04_声明与预注册", "DOI_MAP.md")
    doi_latest = os.path.join(ws, "NC_SUBMISSION_READY", "DOI_MAP_LATEST.md")
    ok("R3 DOI_MAP files exist (package and NC_SUBMISSION_READY)",
       os.path.isfile(doi_pkg) and os.path.isfile(doi_latest))
    if os.path.isfile(doi_pkg) and os.path.isfile(doi_latest):
        ok("R3 DOI_MAP package == DOI_MAP_LATEST (bytes)",
           open(doi_pkg, "rb").read() == open(doi_latest, "rb").read())
        dt = read_text(doi_pkg)
        concept_rows = [ln for ln in dt.splitlines() if "10.5281/zenodo.24550753" in ln and ln.startswith("|")]
        ok("R3 DOI_MAP concept row points to receipt latest record & tag",
           bool(concept_rows) and v_rec in concept_rows[0] and pins["github_tag"] in concept_rows[0],
           concept_rows[0][:110] if concept_rows else "missing")
        ok("R3 DOI_MAP records concept landing on receipt record",
           f"records/{v_rec}" in dt or f"record {v_rec}" in dt or f"on {v_rec}" in dt)
    if os.path.isfile(pkg_readme):
        ok("R3 package README cites current receipt version DOI & tag",
           v_doi in read_text(pkg_readme) and pins["github_tag"] in read_text(pkg_readme))

    ok("R3 manuscript availability cites concept & protocol DOI, never historical version DOIs",
       "https://doi.org/10.5281/zenodo.24550753" in ptext and "10.5281/zenodo.25567800" in ptext
       and "10.5281/zenodo.24550754" not in ptext and "10.5281/zenodo.25570722" not in ptext)

    man_sk_p = os.path.join(ROOT, "ARCHIVE_MANIFEST.json")
    man_pk_p = os.path.join(pkg, "ARCHIVE_MANIFEST.json")
    man_pk4_p = os.path.join(pkg, "04_声明与预注册", "ARCHIVE_MANIFEST.json")
    ok("R3 ARCHIVE_MANIFEST exists in skill root and package root",
       os.path.isfile(man_sk_p) and os.path.isfile(man_pk_p))
    if os.path.isfile(man_sk_p) and os.path.isfile(man_pk_p):
        ok("R3 ARCHIVE_MANIFEST skill == package root (bytes)",
           open(man_sk_p, "rb").read() == open(man_pk_p, "rb").read())
        if os.path.isfile(man_pk4_p):
            ok("R3 ARCHIVE_MANIFEST 04_ copy == skill (bytes) or absent duplicate",
               open(man_pk4_p, "rb").read() == open(man_sk_p, "rb").read())
        man = json.loads(read_text(man_sk_p))
        ok("R3 manifest snapshot DOI == receipt final version DOI",
           bool(v_doi) and man.get("zenodo_verified_snapshot_doi") == v_doi, man.get("zenodo_verified_snapshot_doi"))
        ok("R3 manifest doi_status is PUBLIC and concept DOI matches",
           str(man.get("doi_status", "")).startswith("PUBLIC") and man.get("zenodo_concept_doi") == pins["zenodo_concept_doi"])
        ok("R3 manifest commit_hash == pins release_commit",
           bool(pins.get("release_commit")) and man.get("commit_hash") == pins["release_commit"],
           str(man.get("commit_hash"))[:12])
        stale_hashes = []
        for rel, h in man.get("files_sha256", {}).items():
            fp = os.path.join(pkg, rel[len("package/"):]) if rel.startswith("package/") else os.path.join(ROOT, rel)
            if not os.path.isfile(fp) or sha256(fp) != h:
                stale_hashes.append(rel)
        ok("R3 manifest per-file SHA-256 all fresh on disk", not stale_hashes, stale_hashes[:5])

    # ---------- R4 funding single source ----------
    f_paras = [p for p in paras if p.startswith("Funding.")]
    ok("R4 exactly one Funding paragraph in manuscript", len(f_paras) == 1)
    f_body = f_paras[0][len("Funding."):].strip() if f_paras else ""
    rs_candidates = [
        os.path.join(ws, "NC_SUBMISSION_READY", "ReportingSummary_NC_filled_flat.pdf"),
        os.path.join(pkg, "04_声明与预注册", "ReportingSummary_NC_filled_flat.pdf"),
    ]
    rs_texts = []
    for rp in rs_candidates:
        ok(f"R4 Reporting Summary PDF present: {os.path.basename(os.path.dirname(rp))}/{os.path.basename(rp)}",
           os.path.isfile(rp))
        if os.path.isfile(rp):
            from pypdf import PdfReader
            rt = " ".join(pg.extract_text() or "" for pg in PdfReader(rp).pages)
            rs_texts.append(ws_norm(rt))
    for idx, rsn in enumerate(rs_texts):
        ok(f"R4 RS PDF #{idx + 1} funding matches manuscript verbatim",
           bool(f_body) and ws_norm(f_body) in rsn)
    rs_gen = os.path.join(ws, "_r27_b6_forms.py")
    if os.path.isfile(rs_gen):
        src_rs = read_text(rs_gen)
        ok("R4 RS generator contains no hardcoded Henan grant claim",
           "supported by a Henan Province research project" not in src_rs and "grant number supplied by author" not in src_rs)

    # ---------- R5 environment identity ----------
    import numpy as _np, scipy as _sp, pandas as _pd, sklearn as _sk, rdkit as _rd
    actual_env = {
        "python": sys.version.split()[0], "numpy": _np.__version__, "scipy": _sp.__version__,
        "pandas": _pd.__version__, "scikit-learn": _sk.__version__, "rdkit": _rd.__version__,
    }
    ok("R5 running interpreter == pins.host_execution_env", actual_env == pins["host_execution_env"],
       f"{actual_env} vs {pins['host_execution_env']}")
    he = pins["host_execution_env"]
    ok("R5 manuscript Methods states host execution versions",
       all(s in ptext for s in (f"NumPy {he['numpy']}", f"SciPy {he['scipy']}", f"pandas {he['pandas']}", f"RDKit {he['rdkit']}")))
    ok("R5 manuscript Methods labels 2.5.4/1.18.1 explicitly as container lock (not execution lock)",
       "requirements.lock" in ptext and "Locked environment: scikit-learn 1.9.1, NumPy 2.5.4" not in ptext)
    n4 = read_text(os.path.join(si_dir, "SupplementaryNote4_reproducibility_statement.md"))
    ok("R5 Note 4 host environment matches pins",
       f"NumPy {he['numpy']}" in n4 and f"SciPy {he['scipy']}" in n4)
    if rs_texts:
        ok("R5 RS PDF states host execution NumPy & SciPy versions",
           all(f"numpy {he['numpy']}" in ws_norm(r).lower() and f"scipy {he['scipy']}" in ws_norm(r).lower() for r in rs_texts))

    # ---------- R6 word/display caps ----------
    pol = pins["word_budget_policy"]
    ok("R6 Abstract <= cap (wc)", abw <= pol["abstract_wc_cap"], f"{abw} <= {pol['abstract_wc_cap']}")
    ok("R6 Main text <= policy cap (wc)", mainw <= pol["main_text_wc_cap"], f"{mainw} <= {pol['main_text_wc_cap']}")
    mlo, mhi = pol.get("main_text_wc_target_range", [0, pol["main_text_wc_cap"]])
    ok("R6 Main text inside empirical target range", mlo <= mainw <= mhi, f"{mainw} in [{mlo}, {mhi}]")
    ok("R6 Methods <= typical cap (wc, incl Statistics subsection)", methw <= pol["methods_wc_cap"], f"{methw} <= {pol['methods_wc_cap']}")
    ok("R6 Display items <= 10", (n_fig + n_tab) <= 10, f"{n_fig}+{n_tab}")
    ok("R6 References <= guide cap 70", n_refs <= pol["refs_guide_cap"], str(n_refs))
    ok("R6 Statistics is inside Methods (not standalone Heading 1)",
       "Statistics and reproducibility" not in sc)
    lo_w, hi_w = pol["total_docx_words_whitespace_target_range"]
    ok("R6 total docx word count (whitespace, incl tables) in 15,000 target window",
       lo_w <= tot_words <= hi_w, f"{tot_words} in [{lo_w}, {hi_w}] (excl refs ~ {excl_ref_words})")

    # ---------- R7 clean typography, S55 CI, Fig7b, SSOT blocks ----------
    ok("R7 no literal backslash-star, backticks, raw pipe separators or 'not yet public'",
       all(x not in ptext for x in ("\\*", "`", "|---", "not yet public")))
    placeholders = [p for p in ("TO_BE_SUPPLIED", "PENDING_PLACEHOLDER", "[Corresponding Author]", "[DOI", "TODO", "TBD", "XXX") if p in ptext]
    ok("R7 zero placeholder tokens in manuscript", not placeholders, placeholders)
    # payoff matrix must be a real editable Word table (not raw markdown text)
    has_payoff_tbl = False
    for _t in doc.tables:
        for _r in _t.rows[:2]:
            _rowtxt = " ".join(_c.text for _c in _r.cells)
            if "predicted 0" in _rowtxt and "predicted 1" in _rowtxt:
                has_payoff_tbl = True
    ok("R7 payoff matrix rendered as editable Word table", has_payoff_tbl)
    # S55 CI columns present in CSV and SourceData, all ci_lo > 0
    s55csv = os.path.join(pkg, "SOURCE_DATA_S55_D1_EXTERNAL_ADMET.csv")
    rows55 = list(csv.DictReader(open(s55csv, encoding="utf-8-sig"))) if os.path.isfile(s55csv) else []
    ok("R7 S55 CSV carries c4ai bootstrap CI columns and all exclude zero",
       len(rows55) == 5 and all("c4ai_boot95_lo" in r and "c4ai_boot95_hi" in r and float(r["c4ai_boot95_lo"]) > 0 and float(r["c4ai_boot95_hi"]) > float(r["c4ai_boot95_lo"]) for r in rows55))
    # Fig 7b / S54 / mapping / text consistency
    s54 = list(csv.DictReader(open(os.path.join(pkg, "SOURCE_DATA_S54_C1_2D.csv"), encoding="utf-8-sig")))
    s7a = [r for r in s54 if r["variant"] == "S7a_outlier_drop"]
    tot_runs = sum(int(r["n_seeds"]) for r in s7a)
    cov_runs = sum(int(r["seeds_cov_gt_S3"]) for r in s7a)
    bi_runs = sum(int(r["seeds_both_directions"]) for r in s7a)
    n_cov_ep = sum(int(r["seeds_cov_gt_S3"]) > 0 for r in s7a)
    n_bi_ep = sum(int(r["seeds_both_directions"]) > 0 for r in s7a)
    mrows = list(csv.DictReader(open(os.path.join(pkg, "02_图", "FIGURE_SOURCE_MAPPING.csv"), encoding="utf-8-sig")))
    f7_rows = [r for r in mrows if r.get("display_item") == "Fig. 7"]
    mnote = " ".join(" ".join(r.values()) for r in f7_rows)
    ok("R7 S54 run totals recompute to 57 / 22 / 13 on 7 & 6 endpoints",
       (tot_runs, cov_runs, bi_runs, n_cov_ep, n_bi_ep) == (57, 22, 13, 7, 6),
       (tot_runs, cov_runs, bi_runs, n_cov_ep, n_bi_ep))
    ok("R7 FIGURE_SOURCE_MAPPING Fig. 7 carries exact 22/57 and 13/57",
       f"{cov_runs}/{tot_runs}" in mnote and f"{bi_runs}/{tot_runs}" in mnote)
    leg_p = []
    in_l = False
    for p in doc.paragraphs:
        if p.style is not None and p.style.name == "Heading 1":
            in_l = p.text.strip() == "Figure legends"
            continue
        if in_l and p.text.strip().startswith("Fig. 7 "):
            leg_p.append(p.text)
    ok("R7 Fig. 7 legend reconciles run counts and unequal seeds",
       len(leg_p) == 1 and f"{cov_runs}/{tot_runs}" in leg_p[0] and f"{bi_runs}/{tot_runs}" in leg_p[0] and "nine endpoints" in leg_p[0])
    ok("R7 Fig. 7 body cites 22 of 57 runs", "22 of 57" in ptext)

    # per-legend <=350 in G-REL too (independent of G10)
    legs = []
    in_lg = False
    for p in doc.paragraphs:
        if p.style is not None and p.style.name == "Heading 1":
            in_lg = p.text.strip() == "Figure legends"
            continue
        if in_lg and p.text.strip() and p.text.strip().startswith(("Fig.", "Extended Data Fig.", "Supplementary Fig.")):
            legs.append(wc(p.text))
    ok("R7 every figure legend <=350 words", bool(legs) and max(legs) <= pol["figure_legend_wc_cap"],
       f"n={len(legs)} max={max(legs) if legs else 'NA'}")

    for fn, target in [("SKILL.md", "refs"), ("ESTIMAND_SPEC.md", "refs")]:
        fp = os.path.join(ROOT, fn) if fn == "SKILL.md" else os.path.join(ROOT, "references", "ESTIMAND_SPEC.md")
        st = read_text(fp) if os.path.isfile(fp) else ""
        blk = extract_block(st)
        ok(f"R7 CURRENT_SSOT block exists in {fn}", blk is not None)
        if blk is not None:
            needed = [f"refs {n_refs}", f"{len(si_files)} SI tables", f"{len(notes)} notes",
                      f"{n_sd} SourceData sheets", f"main {mainw}", f"abstract {abw}",
                      pins["manuscript_filename"], pins["github_tag"], pins.get("release_commit", "NONE"), v_doi]
            ok(f"R7 CURRENT_SSOT block in {fn} matches all current facts",
               all(x in blk for x in needed), [x for x in needed if x not in blk])
    # legacy xaudit SSOT requirements also satisfied by block presence
    skl = read_text(os.path.join(ROOT, "SKILL.md"))
    sst = read_text(os.path.join(ROOT, "references", "ESTIMAND_SPEC.md"))
    ok("R7 SKILL.md & ESTIMAND_SPEC satisfy xaudit totals strings",
       f"{n_refs} refs" in skl and f"{len(si_files)} SI" in skl
       and f"{n_sd} SourceData sheets" in skl and f"refs {n_refs}" in sst)

    # letter no contradictory DOI / not-yet-public
    lt = read_text(a.letter) if os.path.isfile(a.letter) else ""
    ok("R7 cover letter has no unfulfilled DOI / not-yet-public claim",
       "not yet public" not in lt and "will be public" not in lt.lower() and "10.5281/zenodo.24550754" not in lt)

    print("=" * 78)
    print("G-REL RESULT: %s (%d FAIL)" % ("PASS" if BAD[0] == 0 else "FAIL", BAD[0]))
    return 0 if BAD[0] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
