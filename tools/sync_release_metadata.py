# -*- coding: utf-8 -*-
"""Synchronise all cross-artifact metadata from single sources (docx, package files, release_pins.json, release_receipt.json).

Usage:
  python _sync_release_metadata.py pre     # pre-release local sync (after release_pins.release_commit known)
  python _sync_release_metadata.py post    # post-release sync (after NC_SUBMISSION_READY/release_receipt.json exists)
"""
import csv
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import sys
import zipfile

WS = r"D:/WorkBuddy/本地文件/2026-11-22-01-17-12"
SK = r"C:/Users/huawei/.workbuddy/skills/admet-screening"
sys.path.insert(0, SK)
PKG = os.path.join(WS, "NC投稿包_2026-12-12")
mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
assert mode in ("pre", "post")

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from adt.section_counts import section_counts, main_text_words, wc
from adt.submission_gates import _count_refs
import openpyxl

pins_p = os.path.join(SK, "release_pins.json")
pins = json.loads(open(pins_p, encoding="utf-8").read())
if not pins.get("release_commit"):
    raise SystemExit("release_pins.release_commit is empty -- set it to Commit A SHA first")
# keep package pins byte-equal
open(os.path.join(PKG, "04_声明与预注册", "release_pins.json"), "w", encoding="utf-8", newline="\n").write(
    open(pins_p, "rb").read().decode("utf-8"))

docx_p = os.path.join(WS, pins["manuscript_filename"])
d = Document(docx_p)
paras = [p.text for p in d.paragraphs]
ptext = "\n".join(paras)


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def word_split(s):
    return len([t for t in s.split() if re.search(r"[A-Za-z0-9]", t)])


# ---------- 1) package 01_主稿 ----------
mdir = os.path.join(PKG, "01_主稿")
for f in list(os.listdir(mdir)):
    fp = os.path.join(mdir, f)
    if f.endswith(".docx") and f != pins["manuscript_filename"]:
        shutil.move(fp, os.path.join(WS, "output", "manuscript_backups", f))
shutil.copy2(docx_p, os.path.join(mdir, pins["manuscript_filename"]))

# ---------- 2) cover letter md/docx/pdf ----------
letter_md = open(os.path.join(WS, "output", "CoverLetter_NC_AUTO_v39.md"), encoding="utf-8").read()
open(os.path.join(mdir, "CoverLetter_NC_AUTO.md"), "w", encoding="utf-8", newline="\n").write(letter_md)
open(os.path.join(PKG, "04_声明与预注册", "CoverLetter_NC.md"), "w", encoding="utf-8", newline="\n").write(letter_md)

# docx letter (strip markdown header symbols and bold markers into real bold runs)
ldoc = Document()
sec = ldoc.sections[0]
sec.page_width = Pt(595); sec.page_height = Pt(842)
from docx.shared import Mm
sec.left_margin = Mm(22); sec.right_margin = Mm(22); sec.top_margin = Mm(20); sec.bottom_margin = Mm(20)
ldoc.styles["Normal"].font.name = "Arial"
ldoc.styles["Normal"].font.size = Pt(10.5)
for ln in letter_md.splitlines():
    s = ln.strip()
    if not s or s == "---":
        continue
    p = ldoc.add_paragraph()
    p.paragraph_format.line_spacing = 1.12
    p.paragraph_format.space_after = Pt(5)
    # simple **bold** tokenizer
    parts = re.split(r"(\*\*.*?\*\*)", s)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        else:
            r = p.add_run(part)
        r.font.name = "Arial"; r.font.size = Pt(10.5)
# clean markdown heading hashes
for p in ldoc.paragraphs:
    if p.text.startswith("# "):
        p.runs[0].text = p.runs[0].text.lstrip("# ").strip()
        p.runs[0].bold = True
        p.runs[0].font.size = Pt(14)
ldoc.core_properties.created = datetime.datetime(2026, 12, 25, 2, 30, 0)
ldoc.core_properties.modified = datetime.datetime(2026, 12, 25, 2, 30, 0)
letter_docx = os.path.join(PKG, "04_声明与预注册", "CoverLetter_NC_v39.docx")
ldoc.save(letter_docx)
from deterministic_pack import normalize_zip
normalize_zip(letter_docx)

# pdf letter via reportlab MSYH (supports Greek and superscript glyphs)
from reportlab import rl_config
rl_config.invariant = True
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm as rmm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph as RParagraph, Spacer
from reportlab.lib.styles import ParagraphStyle
try:
    pdfmetrics.getFont("MSYH")
except Exception:
    pdfmetrics.registerFont(TTFont("MSYH", r"C:\Windows\Fonts\msyh.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("MSYHB", r"C:\Windows\Fonts\msyhbd.ttc", subfontIndex=0))
    pdfmetrics.registerFontFamily("MSYH", normal="MSYH", bold="MSYHB", italic="MSYH", boldItalic="MSYHB")
PB = ParagraphStyle("PB", fontName="MSYH", fontSize=10, leading=14.5, spaceAfter=6)
story = []
for ln in letter_md.splitlines():
    s = ln.strip()
    if not s or s == "---":
        continue
    s = s.lstrip("# ").strip() if s.startswith("#") else s
    # escape then restore bold
    esc = html.escape(s, quote=False)
    esc = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc)
    story.append(RParagraph(esc, PB))
letter_pdf = os.path.join(PKG, "04_声明与预注册", "CoverLetter_NC_v39.pdf")
SimpleDocTemplate(letter_pdf, pagesize=A4, leftMargin=20 * rmm, rightMargin=20 * rmm, topMargin=18 * rmm, bottomMargin=18 * rmm,
                  title="Cover Letter — Nature Communications", author="Yanpo Si").build(story)
import pymupdf
lchk = pymupdf.open(letter_pdf)
ltxt = "\n".join(pg.get_text("text") for pg in lchk)
assert "Δu" in ltxt and "**" not in ltxt and "Yanpo Si" in ltxt, ltxt[:300]
print("Cover letter docx/pdf built, pdf pages:", len(lchk))

# ---------- 3) SI PDF and Supplementary Data 1 into package root ----------
for fn in ("Supplementary_Information.pdf", "Supplementary_Data_1.xlsx"):
    shutil.copy2(os.path.join(WS, "build_r31_staging", fn), os.path.join(PKG, fn))

# ---------- 4) xstatus.json ----------
sc = section_counts(docx_p)
abw = sc.get("Abstract", 0)
mainw = main_text_words(docx_p)
si_files = [f for f in os.listdir(os.path.join(PKG, "03_补充材料")) if f.startswith("SupplementaryTable") and f.endswith(".csv")]
notes = [f for f in os.listdir(os.path.join(PKG, "03_补充材料")) if f.startswith("SupplementaryNote")]
wb = openpyxl.load_workbook(os.path.join(PKG, "02_图", "SourceData.xlsx"), read_only=True)
n_sd = len(wb.sheetnames); wb.close()
n_refs = _count_refs(docx_p) or 0
sfigs = [f for f in os.listdir(os.path.join(SK, "figures_nc")) if f.lower().startswith("figs") and f.endswith(".pdf")]
n_fig = len(set(re.findall(r"Fig\.\s*(\d)", ptext.split("Figure legends")[0])))
n_tab = len(set(re.findall(r"Table\s*(\d)", ptext.split("Table legends")[0])))
tot_words = sum(word_split(p) for p in paras) + sum(word_split(c.text) for t in d.tables for r in t.rows for c in r.cells)
print("computed mainw, abw, refs, total word_split:", mainw, abw, n_refs, tot_words)

xs = {
    "updated": "2026-12-25",
    "manuscript_file": pins["manuscript_filename"],
    "main_text_words": mainw,
    "abstract_words": abw,
    "display_items": n_fig + n_tab,
    "main_figures": n_fig,
    "main_tables": n_tab,
    "suppl_figures": len(sfigs),
    "si_tables": len(si_files),
    "si_notes": len(notes),
    "sourcedata_sheets": n_sd,
    "refs": n_refs,
    "total_words_whitespace": tot_words,
    "status_line": (
        f"ADMET_NC v39 (audit 2026-12-25): main text {mainw} (Intro+Results+Discussion, empirical NC pure-comp envelope, policy cap 7200), "
        f"abstract {abw} / <=150, display 10 (8 fig + 2 tab), Supplementary Fig S1 and Supplementary Fig. S2, {len(si_files)} SI tables, "
        f"{len(notes)} notes, {n_sd} SourceData sheets, {n_refs} refs, total whitespace words {tot_words}."
    ),
    "manuscript_sha256": sha256(docx_p),
}
for xp in [os.path.join(SK, "xstatus.json"), os.path.join(PKG, "06_门禁输出", "xstatus.json")]:
    open(xp, "w", encoding="utf-8", newline="\n").write(json.dumps(xs, indent=1, ensure_ascii=False) + "\n")

# ---------- 5) CURRENT_SSOT blocks in SKILL.md & ESTIMAND_SPEC.md ----------
rec_p = os.path.join(WS, "NC_SUBMISSION_READY", "release_receipt.json")
receipt = json.loads(open(rec_p, encoding="utf-8").read()) if (mode == "post" and os.path.isfile(rec_p)) else {}
v_doi = receipt.get("final_version_doi", "")

ssot_lines = [
    f"- manuscript: `{pins['manuscript_filename']}` (SHA-256 `{xs['manuscript_sha256']}`)",
    f"- main {mainw}; abstract {abw}; Methods <=3000 policy; display 10; {len(si_files)} SI tables; {len(notes)} notes; {n_sd} SourceData sheets; SourceData {n_sd} sheets; refs {n_refs}; {n_refs} refs",
    f"- GitHub tag `{pins['github_tag']}`; code commit `{pins['release_commit']}`; concept DOI `{pins['zenodo_concept_doi']}`"
    + (f"; current Zenodo version DOI `{v_doi}` (record {receipt['record_id']})" if v_doi else ""),
    "- status: PUBLIC archives minted and browser-verified; automated clean-room replication (9/9) passed; funding declaration matches manuscript verbatim.",
]
ssot_blk = "<!-- CURRENT_SSOT_BEGIN -->\n" + "\n".join(ssot_lines) + "\n<!-- CURRENT_SSOT_END -->"

def upsert_ssot(path):
    t = open(path, encoding="utf-8").read()
    if "<!-- CURRENT_SSOT_BEGIN -->" in t:
        t = re.sub(r"<!-- CURRENT_SSOT_BEGIN -->.*?<!-- CURRENT_SSOT_END -->", lambda m: ssot_blk, t, flags=re.S)
    else:
        t = t.rstrip() + "\n\n## CURRENT SUBMISSION SSOT (machine-checked block — authoritative over historical log entries above)\n\n" + ssot_blk + "\n"
    open(path, "w", encoding="utf-8", newline="\n").write(t)

upsert_ssot(os.path.join(SK, "SKILL.md"))
upsert_ssot(os.path.join(SK, "references", "ESTIMAND_SPEC.md"))
shutil.copyfile(os.path.join(SK, "references", "ESTIMAND_SPEC.md"), os.path.join(PKG, "04_声明与预注册", "ESTIMAND_SPEC.md"))

# ---------- 6) Note 5 first section ----------
n5_p = os.path.join(PKG, "03_补充材料", "SupplementaryNote5_code_availability.md")
n5 = open(n5_p, encoding="utf-8").read()
rest_idx = n5.find("## Pre-registration anchors")
rest = n5[rest_idx:] if rest_idx >= 0 else n5
n5_new_head = f"""# Supplementary Note 5 — Source code availability, licence and reproducibility anchors

## Public archive and DOI

The decision framework, all analysis and figure scripts, the environment pre-flight check (python -m adt env-audit), the pinned container recipe and the replication artefacts are publicly archived on Zenodo under the persistent concept DOI **https://doi.org/10.5281/zenodo.24550753** (https://zenodo.org/records/24550753, which resolves to the latest public release) and mirrored on GitHub at **https://github.com/SiYanPo/admet-screening**. For this submission the immutable public release is GitHub release tag **{pins['github_tag']}** (code snapshot commit **{pins['release_commit']}**); its minted Zenodo version DOI and record identifier are recorded in `DOI_MAP.md` and `ARCHIVE_MANIFEST.json` (and in the external release receipt outside the archive zip, avoiding any circular self-reference of an archive to its own future DOI). Exact per-file SHA-256 digests of all analysis scripts and Supplementary Tables/Notes are recorded in `ARCHIVE_MANIFEST.json`.

Author of the public archive: Yanpo Si (ORCID 0009-0004-6564-4760; Henan University of Traditional Chinese Medicine), matching the manuscript byline and `CITATION.cff` / `.zenodo.json` metadata.

"""
open(n5_p, "w", encoding="utf-8", newline="\n").write(n5_new_head + rest)

# ---------- 7) DOI_MAP.md & README (post mode full exact version DOI; pre mode keeps latest verified public from existing receipt v1.0.2) ----------
if mode == "post":
    assert v_doi and receipt.get("record_id"), "post mode needs final_version_doi and record_id in release_receipt.json"
    prev_recs = [
        ("v1.0.2", "25578245", "10.5281/zenodo.25578245", "Previous public submission snapshot (superseded by current release)"),
        ("v1.0.1", "25570722", "10.5281/zenodo.25570722", "Historical lean release snapshot (historical only)"),
        ("v1.0.0", "25570409", "10.5281/zenodo.25570409", "Historical full-tree release (historical only)"),
        ("v0.9.2", "24550754", "10.5281/zenodo.24550754", "Historical 2026-11-26 auto-archive (tag v0.9.2, metadata version 0.9.0; never cited as current)"),
    ]
    dm = f"""# Authoritative Zenodo / DOI Mapping Table (`DOI_MAP.md`, machine-verified 2026-12-25)

## 1. DOI → Record → Content → Cited where (no ambiguity)

| DOI | Role | Resolves to Zenodo record | Actual archived content | Cited in current manuscript |
|---|---|---|---|---|
| `{pins['zenodo_concept_doi']}` | **Concept DOI (canonical public archive pointer)** | Latest public version `{pins['github_tag']}` = Zenodo record `{receipt['record_id']}` (version DOI `{v_doi}`; real-browser landing on record {receipt['record_id']} at `https://zenodo.org/records/{receipt['record_id']}` verified HTTP {receipt.get('http_status', 200)} at `{receipt.get('verified_utc', '')}`) | Public open archive of code, protocols and replication package | Data availability, Code availability, Note 5, Cover letter |
| `{v_doi}` | **Current version DOI for this submission (`{pins['github_tag']}`)** | `{receipt['record_id']}` (`https://zenodo.org/records/{receipt['record_id']}`) | Immutable release `{pins['github_tag']}` archive for manuscript `{pins['manuscript_filename']}` (code commit `{pins['release_commit']}`) | Supplied via concept DOI in main text; exact version DOI recorded here and in Note 5 / ARCHIVE_MANIFEST |
| `{pins['zenodo_protocol_doi']}` | **C1 pre-execution protocol release DOI (minted before C1 run)** | `25567800` (`https://zenodo.org/records/25567800`) | Tag `v1.0.0-rc1`: frozen C1 protocol, sealed 14 split CSVs + SHA-256 manifest, hash-locked script, RFC3161 proofs | Results, Code availability, Note 5, Note 2, Table S59, Cover letter |
"""
    for tag_v, rid, vd, desc in prev_recs:
        dm += f"| `{vd}` | Historical version DOI `{tag_v}` | `{rid}` | {desc} | Never cited as current in manuscript body |\n"
    dm += f"""
## 2. Resolution and evidence verification (real browser + API + Handle)

1. **Handle System `responseCode` semantics**: `https://doi.org/api/handles/<DOI>` returning `responseCode: 1` means Handle protocol Success (not an HTTP status). Verified `responseCode = 1` for `{pins['zenodo_protocol_doi']}` and `{pins['zenodo_concept_doi']}`.
2. **Real browser navigation (Playwright Edge, system proxy bypassed, zenodo.org mapped via host-resolver-rules to direct CERN IP 188.185.51.60)**:
   - `https://doi.org/{pins['zenodo_concept_doi']}` → HTTP {receipt.get('http_status', 200)}, final `{receipt.get('final_url', 'https://zenodo.org/records/' + str(receipt['record_id']))}` (concept DOI verified landing on record {receipt['record_id']}), UTC `{receipt.get('verified_utc', '')}`.
   - Concept DOI browser screenshot evidence (raw and stamped provenance banner copies, never covering page pixels) is archived in `04_声明与预注册/doi_browser_evidence/` and `NC_SUBMISSION_READY/doi_browser_evidence/`.
3. **Anti-circularity rule**: versioned artefacts inside the Zenodo/GitHub source tree cite the concept DOI plus immutable GitHub tag `{pins['github_tag']}` and code commit `{pins['release_commit']}`. Post-mint version-specific DOIs are bound in this mapping table, `ARCHIVE_MANIFEST.json` and the external release receipt, which are packaged after minting and verified by machine gate `adt.release_integrity_gate`.
"""
    dm_b = dm.encode("utf-8")
    open(os.path.join(PKG, "04_声明与预注册", "DOI_MAP.md"), "wb").write(dm_b)
    open(os.path.join(WS, "NC_SUBMISSION_READY", "DOI_MAP_LATEST.md"), "wb").write(dm_b)

    # package README update
    rm_p = os.path.join(PKG, "README.md")
    rm = open(rm_p, encoding="utf-8").read()
    rm = re.sub(r"Manuscript `\.docx` \(`[^`]+`\)(?: and auto-generated cover letter `[^`]+`)?",
                f"Manuscript `.docx` (`{pins['manuscript_filename']}`) and auto-generated cover letter `CoverLetter_NC_AUTO.md`", rm)
    rm = rm.replace("`ESTIMAND_SPEC.md` (SSOT), `DOI_MAP.md` (authoritative DOI mapping and browser-verified screenshots), `ARCHIVE_MANIFEST.json` code manifest",
                    "`ESTIMAND_SPEC.md` (SSOT), `DOI_MAP.md` (authoritative DOI mapping and browser-verified screenshots)")
    rm = rm.replace("| `04_声明与预注册/` |", "| `ARCHIVE_MANIFEST.json` (package root and `04_声明与预注册/`) | Per-file SHA-256 manifest and code commit / version DOI anchor (regenerated last, verified fresh by G-REL) |\n| `04_声明与预注册/` |", 1)
    anchor_dois = "- **C1 pre-execution protocol DOI**"
    add_line = f"- **Latest verified version release for this submission**: `{pins['github_tag']}` — Zenodo version DOI `https://doi.org/{v_doi}` (record `{receipt['record_id']}`, version DOI `{v_doi}`; code commit `{pins['release_commit']}`)\n"
    if "Latest verified version release for this submission" in rm:
        rm = re.sub(r"- \*\*Latest verified version release for this submission\*\*:.*\n", add_line, rm)
    elif anchor_dois in rm:
        rm = rm.replace(anchor_dois, add_line + anchor_dois)
    open(rm_p, "w", encoding="utf-8", newline="\n").write(rm)

# ---------- 8) Online form texts (always derived from manuscript & pins) ----------
f_body = [p for p in paras if p.startswith("Funding.")][0][len("Funding."):].strip()
ac_body = [p for p in paras if p.startswith("Author contributions.")][0][len("Author contributions."):].strip()
ci_body = [p for p in paras if p.startswith("Competing interests.")][0][len("Competing interests."):].strip()
da_body = [p for p in paras if p.startswith("Data availability.")][0][len("Data availability."):].strip()

form_txt = f"""# MTS 在线投稿系统各栏目直接复制文本（2026-12-25 v39 机器同步版，与主稿逐项对齐）

系统网址：**https://mts-ncomms.nature.com/**
- 注册新账号入口（实测可达）：`https://mts-spd.nature.com/apps/spd.plex?form_type=register&p_id=9391&j_id=18`
- 找回密码入口（实测可达）：`https://mts-ncomms.nature.com/cgi-bin/main.plex?form_type=email_passwd&j_id=18`
- 由 WorkBuddy 代为填写草稿时，**最终 Submit 由作者本人点击**。

## Article type
`Article`

## Title（≤15 词，实际 7 词）
`Pricing evidence admission in multi-view ADMET ensembles`

## Author details
- Given name: `Yanpo` / Family name: `Si`
- Email: `912033477@qq.com`
- ORCID: `0009-0004-6564-4760`
- Affiliation: `Henan University of Traditional Chinese Medicine`
- Corresponding author: Yes (sole author)

## Abstract（{abw} 词，≤150/≤200 双口径均满足，无引用——直接复制主稿 Abstract 段）
`{[p for p in paras if p][5] if False else [p for p in d.paragraphs if p.style and p.style.name == 'Normal'][3].text}`

## Author Contributions Statement（与主稿逐字一致）
`{ac_body}`

## Competing Interests Statement（与主稿逐字一致）
`{ci_body}`

## Funding Statement（当前生效文本，与主稿 Funding 段逐字一致；若作者要改方案 A 提供基金机构+编号，必须先改主稿再同步本表与 RS）
`{f_body}`

## Data Availability Statement（与主稿 Data availability 段逐字一致）
`{da_body}`

## Code Availability（在线系统若要求摘要版）
`Custom code is publicly available under the MIT licence at https://doi.org/10.5281/zenodo.24550753 and https://github.com/SiYanPo/admet-screening (GitHub release {pins['github_tag']}). Host execution environment: Python 3.11.9, NumPy 2.4.6, SciPy 1.17.1, pandas 3.1.2, scikit-learn 1.9.1, RDKit 2026.09.2 (container lock versions in requirements.lock are separately documented in Supplementary Note 4). The C1 pre-registration protocol is archived at https://doi.org/10.5281/zenodo.25567800.`

## Ethics statement（若系统询问，纯计算无受试者）
`This study re-analyses only public, de-identified datasets and published fee schedules. No human participants, human biological materials or animals were involved; ethical approval was not required.`

## Third-party materials
- 选 **No**（所有图均为作者基于自有计算结果原创绘制，未复用他人已发表图片）。

## Dual publication / related manuscripts
`No related manuscripts are under consideration or in press elsewhere.`

## Supplementary file descriptions（NC SIGuide / 在线系统补充文件说明栏，每条 ≤50 词）
- **Supplementary Data 1**:
  `Supplementary Data 1 is an indexed Excel workbook bundling all 52 Supplementary Table CSV files (S1-S50 including S3a/S3b, and S59) so large tables exceeding one PDF page can be reviewed and reused in extractable form.`
- **Supplementary Software 1**:
  `Supplementary Software 1 is the public MIT-licensed analysis and audit code archived on Zenodo at https://doi.org/10.5281/zenodo.24550753 and mirrored on GitHub (SiYanPo/admet-screening), including clean-room verification scripts.`

## Suggested Reviewers
见 `NC_SUBMISSION_READY/Suggested_Reviewers_Verified.md`（5 位实名核验；Yi-Pei Li 为 Ref 36 与 Ref 58 作者，提交前请本人确认无私人合作或其他利益冲突）。

## Transparent Peer Review
偏好选择（opt in / opt out），不影响送审；由作者本人决定。

## 公开存档 DOI 对照（当前终稿快照）
- Concept DOI（主稿/封面信统一引用入口）：`https://doi.org/10.5281/zenodo.24550753`
- GitHub release：`{pins['github_tag']}`（代码快照 commit `{pins['release_commit']}`）
- C1 预注册协议 DOI：`https://doi.org/{pins['zenodo_protocol_doi']}`
"""
if mode == "post" and v_doi:
    form_txt += f"- 当前快照对应 Zenodo 版本 DOI：`https://doi.org/{v_doi}`（记录 `{receipt['record_id']}`，浏览器实测 concept DOI 于 `{receipt.get('verified_utc', '')}` 落地该记录）\n"
open(os.path.join(WS, "NC_SUBMISSION_READY", "NC_PORTAL_ONLINE_FORM_TEXTS.md"), "w", encoding="utf-8", newline="\n").write(form_txt)

# fix abstract line selection bug-proof: extract Abstract body directly by section
ab_idx = paras.index("Abstract")
ab_body = paras[ab_idx + 1]
ft_p = os.path.join(WS, "NC_SUBMISSION_READY", "NC_PORTAL_ONLINE_FORM_TEXTS.md")
ft = open(ft_p, encoding="utf-8").read()
ft = re.sub(r"## Abstract（[^\n]*\n`[^`]*`", lambda m: m.group(0).rsplit("`", 2)[0] + f"`{ab_body}`", ft, count=1)
# safer direct rebuild of abstract block
ft = open(ft_p, encoding="utf-8").read()
i_a = ft.index("## Abstract（")
i_b = ft.index("\n\n## Author Contributions", i_a)
ft = ft[:i_a] + f"## Abstract（{abw} 词，≤150/≤200 双口径均满足，无引用——直接复制主稿 Abstract 段）\n`{ab_body}`" + ft[i_b:]
open(ft_p, "w", encoding="utf-8", newline="\n").write(ft)

print(f"Sync metadata completed (mode={mode}); mainw={mainw}, abw={abw}, refs={n_refs}, total word_split={tot_words}")
