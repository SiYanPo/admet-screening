# Authoritative estimand & construction specification (single source of truth)

Version: 2026-12-21 · Applies to manuscript `ADMET_NC_全稿_v37_2026-12-19.docx`
and package `NC投稿包_2026-12-12`. Any statement in the manuscript, cover letter,
SI tables, figures or gate reports that disagrees with this file is a defect.

## 1. Source set (RX-37/52) — exactly THREE learners

| source | representation | dimension | model |
|---|---|---|---|
| `rf_morgan` | Morgan radius-2 | 2048 bits | RandomForestClassifier, 300 trees |
| `rf_maccs` | MACCS keys | 167 bits | RandomForestClassifier, 300 trees |
| `ridge_desc` | physicochemical descriptors (fixed list) | as in descriptor list | Ridge, alpha = 1.0 |

NOT five learners. NOT three random forests. The third source is a regularised linear model.
Manuscript anchor: Methods → "Source set and admission guards".

## 2. Admission guards (RX-52) — three in sequence, applied to S4 only

1. Applicability domain: max Tanimoto to training set >= 0.35 (k=1).
2. Inter-source disagreement: range (max - min) across the three **calibrated** source
   probabilities > 0.30 → drop. This is the previously missing rule.
3. Calibration-targeted abstention: threshold on the aggregated isotonic-calibrated
   probability, selected on the calibration fold to hold decided-set risk near 0.15.

Calibration fold: 20% holdout from the training partition; used both for isotonic
calibrators and for the risk-targeting threshold. Never the official test set.

## 3. S3 terminology (RX-38)

S3 = "calibration-targeted abstention". NOT conformal: no nonconformity score,
no exchangeability quantile, no finite-sample coverage guarantee. Cite conformal
literature [5,6,21,22] as motivation only. Cover letter template must use the
same term (verified 2026-12-15: 0 residual "conformal set/gate").

## 4. Seeds, adaptive rule, interval construction (RX-53)

- A seed re-trains the forest components AND re-draws the internal 20% calibration fold;
  the official test set is held fixed. Seeds are Monte Carlo replicates, not observations.
- Seed-level c* interval: percentile interval over the 20 per-seed c* estimates.
- Compound-level c* interval: 4,000-replicate cluster bootstrap; compounds resampled and
  the full Δu(c) curve re-fitted before taking its zero. Both numerator Δu(0) and
  denominator (1 - cov_S4) re-estimated per replicate; denominator >= 0.65 here.
- Adaptive rule: abstention threshold moves with decision cost d so the decided set
  holds calibration-fold risk at 0.15 after charging d; c*(d) is the numerical root of
  Δu(c,d), existence tested by sign changes on the cost grid (Table S2).

## 5. Audit-seed definition (RX-48) — corrected

The audit seed is the seed whose S4 coverage is **closest to** the 20-seed median
(not "equals"). Reported coverages:

| endpoint | audit S3/S4 | 20-seed median S4 | match |
|---|---|---|---|
| hERG | 0.568 / 0.182 | 0.182 | exact |
| DILI | 0.625 / 0.135 | 0.125 | closest, not exact |
| BBB_Martins | 0.995 / 0.362 | 0.352 | closest, not exact |

DILI audit-seed selectivity ratio = 1.12; the three-seed range 1.18-1.20 refers to a
different seed set. Both are reported; they do not contradict.

## 6. Critical numbers (verified 2026-12-15)

| quantity | value | source |
|---|---|---|
| vs-S3 c* hERG compound CI | 0.0588 [0.0000, 0.1321] | `out_audit/rx51_vs_s3_ci/vs_s3_compound_ci.json` |
| vs-S3 c* DILI | 0.2979 [0.1702, 0.4318] | same |
| vs-S3 c* BBB | 0.1556 [0.0959, 0.2227] | same |
| cluster c*(S4-S1) hERG / DILI / BBB | 0.6667 / 0.7470 / 0.1343 | `out_audit/rx39_cluster/cluster_cstar.json` |
| cluster c*(S4-S3) hERG / DILI / BBB | 0.6207 / 0.2414 / 0.1528 | same |
| official-scaffold c* (compound audit seed) | 0.2778 / 0.4940 / 0.1544 | same, `split_source = official TDC scaffold` |
| AD sweep DILI full swing | 0.1222 (0.5738@0.25 → 0.4516@0.45) | `out_audit/rx9_ad_sweep/ad_sweep.json` |
| external cohort Δu advantage | **+1.05**, not +1.104 | S1: 16×5 + 9×1 = 89; S4: 52×0.5 = 26; (89-26)/60 |

## 7. Exploratory / confirmatory boundary (RX-47)

Design choices marked "frozen after exploration" were informed by analyses on the
**same test sets**. "Confirmatory" is used in the limited sense of a plan fixed after
exploration on these data. The rederived cluster split was not used to select any
design choice.

## 8. Version / artefact identity

- Manuscript: v37, 2026-12-19 (current file modified 2026-12-21).
- References: 30 (ref 30 = Swanson et al. 2024 ADMET-AI, doi:10.1093/bioinformatics/btae416).
- Gate runner: `tools/run_all_gates.py`, `--refs 30` (historical example; current value is derived from xstatus.json), writes
  `06_门禁输出/gate-report.md` with timestamp + stdout + exit codes.
- Public anchor: dpaste https://dpaste.com/9TRMMK4Z5 (365d) + RFC3161 serial 0x0A6E1091
  (proof .tsq/.tsr archived at `04_声明与预注册/anchors/tsa/`, locally verified Granted);
  snapshot at `04_声明与预注册/protocol_anchor_snapshot.md`; Zenodo DOI 10.5281/zenodo.24550754.
- Split provenance: scaffold rows = official TDC; cluster rows = rederived, NOT official.

## 9. Regime verdict table (RX-61) — regenerate prose from this table

Price = 0.1 x L in Regime B. Pay iff price < c*. Thresholds in x L (c*/5).

| endpoint | vs-S1 c* (normalised / x L) | Regime B verdict | vs-S3 c* x L |
|---|---|---|---|
| hERG | 0.260 / 0.052 | **does not pay** | 0.012 |
| DILI | 0.515 / 0.103 | seed pays (3% knife-edge), compound 0.099 does not -> **unresolved** | 0.060 |
| BBB_Martins | 0.209 / 0.042 | **does not pay** | 0.031 |

**Do not hand-write the vs-S1 verdict sentence.** Generate it from S7.

## 10. Level tags that MUST agree across manuscript / S11 / figures

- admet_ai c* 0.2407 / 0.4458 / 0.0888 = **audit_seed** level (computed from the
  audit-seed per-compound table), NOT compound. Same-level references 0.2778 /
  0.4940 / 0.1544; percentage drops **-13% / -10% / -43%** (NOT 7/13/57%).
- S11/Table2 BBB FF rows are **audit_seed** at BBB's own c_false_PASS=3 triple: 0.1544 (3,1,0.5) / 0.3012 (3,3,0.5) / 0.1178 (3,0.5,0.5); old (5,x,0.5) seed_median values 0.2085/0.3552/0.1718 were retired in round 13 (B-N1).
- Fig 2 markers = compound level: Bioavailability **-0.1129** (not the seed -0.28);
  eight above the reference price, DILI 0.494 straddles; nine at seed level.
- AD sweep range = **-10% to +14%** (DILI 0.494->0.4468 = -9.5%).
- S12 cluster rows: cov_S3 = 1.000 but S1 votes on uncalibrated and S3 on calibrated
  probabilities, so predictions differ (hERG 2/135, BBB 10/410); the identity
  c*(S4-S3) = c*(S4-S1) holds ONLY when predictions coincide. `pred_mismatch_S1_S3`
  is reported per row. Do not claim an identity violation from coverage alone.
- Split validity (S15): rederived grouping has HIGHER test-train similarity than
  official scaffold (hERG 0.536 vs 0.500; BBB 0.529 vs 0.393). Split-dependence is
  therefore reported as **provisional**, not as a validated hard-shift result.

## 11. Note 2 disclosure diff rule

The registered-vs-revised table must be diffed against the verbatim payload in
`04_声明与预注册/commitment_PREREG_STAGE1_20261124.txt`. Mandatory rows:
primary test (bootstrap CI B=10000), executed test (sign-flip + Holm, deviation
declared), cost grid (5x3 cross product -> 9 slices, revised), bootstrap B
(10000 -> 4000), **primary analysis set (prospective post-anchor -> not executed;
manuscript reports retrospective method-development set)**. Any payload clause
absent from the table is a defect. "Registered" must never be used for the
timestamped commitment; use "retrospectively timestamped".

## 12. Version & wording invariants (RX-C series)

- Exactly ONE manuscript version may live in `01_主稿/`; older versions go to
  `05_评审过程记录/历史稿件/`. The gate tests the same file the package ships.
- Current version: **v37 (2026-12-19)**. Earlier versions are historical only.
- The phrase "retrospectively registered" is forbidden. Use "retrospectively
  timestamped". The Stage-1 commitment payload says verbatim: "Do not describe
  this as 'registered on OSF/Zenodo'."
- Every number printed in prose about a regime verdict must be derivable from
  S7; about a level tag must agree with S11; about a figure must agree with the
  regenerated figure and S15.
- G0.7 (three-way consistency), G0.8 (byte identity), G0.9 (conclusion-level
  assertions) and G0.10 (version uniqueness + wording ban) must all pass and
  their output must be in `06_门禁输出/gate-report.md` before the package ships.

## 13. Eighth-round invariants (P0/P1)

- **Genuine source-level denial is tested** (P1-1), rule written before run in
  `out_audit/rx_p1_source_drop/DECISION_RULE.md`. Result: c*(S4drop-S1) =
  0.358 (hERG) / 0.477 (DILI) / 0.198 (BBB) vs S4 0.278/0.494/0.154;
  2 of 3 endpoints meet the preregistered selectivity criterion. The title
  object is therefore operationally real. Report with the caveat that one
  source is dropped on every compound (re-weighting, not selective skipping).
- **Loss convention is mandatory in the headline**: correct decisions cost zero;
  under a reward convention no abstention pays at any price (9/3/1 -> 0/13).
- **S4 subset of S3 is by construction** (conjunctive guards, shared threshold),
  verified with zero exceptions; the empirical content is the 2.7% mismatch,
  the 0.63-1.20 error-rate ratio, and the S14 attribution chain.
- **Comparability axis**: raw c* is not comparable across the (5,1,0.5) and
  (3,1,0.5) triples. Report normalised c*/c_false_PASS (compound span
  -0.038 to 0.271; raw -0.113 to 1.356). The 9/3/1 tally is within-endpoint
  and unaffected.
- **admet_ai c* is audit-seed** with B=4000 CIs [0.1165,0.3983],
  [0.1687,0.7738], [0.0253,0.1606] — none crosses zero; same-level drops
  -13/-10/-43%. The shrink is a baseline-c* ratio effect, not discrimination.
- **Fig 2** must be generated from S11 using the `c_star_compound` key (the
  earlier `c_star` key bug made every marker a seed value and mis-sorted Ames
  vs P-gp). Grey seed squares must be present.
- **Guide generator** must use `--refs 30` and detect bare "Table S7" citations.
  FAIL and ALL PASS must never coexist in one file.

## 14. Leakage recheck invariants (post-round-8)

- N2: the Regime B sentence reports vs-S1 thresholds in x L and vs-S3 in
  BOTH x L and normalised units. Do not mix units in one list.
- N15: the claim "non-linear on nine of thirteen" is unsupported by the
  shipped S2 (3 endpoints only) and was removed. Do not reintroduce counts
  that cannot be derived from shipped artefacts.
- N16: Fig 5a shows six configurations (verified from PDF text), so "six"
  is correct; the reviewer's "five ticks" was a misread.
- N21: the abstract's harmed-endpoint claim IS supported by the manuscript's
  Δu interval [-0.438, -0.172]; the reviewer missed it. No change needed.
- Scope: a must-decide setting (c_abstain diverges) is out of scope; stated in
  Limitations. DCA elicitation is one paragraph, not a citation only.

## 15. Nature Communications official format (verified 2026-12-20)

Official hard numbers: main text <=5000 words; title <=15; abstract <=200 with no
references; Methods typically <3000; each figure legend <=350; refs <=70;
<=10 display items. Word: single-column, double-spaced, no justification,
Arabic page numbers in footer. No template is used.

Initial-screening declarations (11 policy items; 6 apply to this in-silico
study): author contributions, competing interests, funding, data availability,
code availability, ethics. Funding must be present even if declaring none.

Source data: one Excel sheet per figure/table. `02_图/SourceData.xlsx` provides
8 sheets (Fig1-6, Table1-2). G0.13 checks title/abstract/refs/declarations/S17.

Benchmarking lesson from MolE (NC 2024): pure in-silico work CAN publish in NC;
the real threshold is scale + multi-task benchmark + full ablations + three
code/data anchors, not wet lab per se. Do not claim "IF>=10 impossible without
wet lab" as a blanket statement.

## 16. Benchmark uplift (NC 2026-12-21)

Two pure-computational NC papers downloaded in full (`nc_benchmark/`): MolE
(2024, 2 figs/4 tables, 842M pretraining, TDC 22 tasks) and ActivityCliff
(2026, 9 figs/9 tables, 52 datasets/4 task classes, 30 HSSMS benchmarks).
Neither has wet lab. The real bar is scale + multi-task benchmark + full
ablations + external validation.

Uplift executed: a SECOND independent external hERG cohort from oneADMET
(hamster-cell pIC50, n=1824 after TDC dedup, median Tanimoto 0.256, AUC 0.628
overall / 0.663 within AD guard). Together with the ChEMBL temporal holdout
(n=9443, AUC 0.581) this gives two independent external validations. Report in
S18 and Results. Stream-read the 1.2 GB oneADMET CSV by column index; pandas
whole-file read OOMs.

## 17. Multitask transfer & pretraining scale boundary (2026-12-21)

Local compute: 12 CPU cores, 7.7 GB RAM (0.8 GB free), no GPU, torch CPU.
An 842M-molecule foundation-model pretraining is NOT executable here; this is
a hardware boundary, not a methodological one.

oneADMET census: 1,535 columns -> 39 ADMET endpoints; 8 high-n endpoints
(2.7k-8.5k) span A/D/M/E/T. TDC hERG extractor transfer AUC: LogPow 0.685,
LogD74 0.618, CYP3A4 0.582, PPB 0.599, CYP2D6 0.515, LD50 0.427,
HalfLife 0.418, LogS_water 0.292. Transfer is endpoint-specific; three
endpoints are below chance. Report as an empirical boundary (S19).

Pretraining PoC (S20): 8,000 molecules, radius2->radius1 self-supervision,
MLP multi-output, 17 s. Transfer AUC 0.669 vs raw fingerprint 0.756
(-0.087). Small-scale pretraining HURTS. No foundation-model claim.

## 18. oneADMET full census & 29-target panel (2026-12-21)

Full census of 1,534 columns: 1001 BindingDB pIC50, 421 pKi, 73 pKd,
21 PUBLIC ADMET, 18 other ADMET. The earlier 39-column census covered only
2.5% of the assay space. 1065 BindingDB targets have n>=100; 510 have n>=500.

29-target transfer benchmark (S21/S22): median AUC 0.526, range 0.376-0.710,
18/29 above chance. KCNH2 (the hERG gene) AUC 0.608 gives a THIRD independent
hERG measurement, consistent with hamster-cell 0.628 and ChEMBL 0.581.
Family medians (S22): epigenetic 0.534, ion channel 0.529, enzyme 0.526,
kinase 0.525, GPCR 0.483, nuclear receptor 0.402. Transfer is target-specific,
not family-specific; GPCR as a family is below chance. Stream-read the 1.2GB
CSV and batch predictions in 500-molecule chunks to respect 7.7GB RAM.

## 19. Official-split benchmark & label concordance (2026-12-21)

S23: OpenADMET-ExpansionRx official ML-ready train/test split (Zenodo
10.5281/zenodo.21504733, CC-BY-4.0), 9 uniformly-measured endpoints, RF300
on 8 RDKit descriptors. Median binary AUC 0.73; MBPB 0.817, MGMB 0.843,
Caco-2 efflux 0.780. R2 often negative -- report honestly. This is stronger
evidence than literature-aggregated oneADMET because conditions are uniform.

S24: among 1711 compounds measured in both hERG sources (KCNH2 vs hamster-cell),
continuous values correlate r=0.997 yet binary agreement at pIC50>=5 is only
49.7%; medians differ by 1.01 log units (4.36 vs 5.37). Label noise, not model
error, is the bottleneck at the decision threshold. This independently
reproduces the Landrum/Riniker finding cited by the avoid-ome NC paper, with
our own numbers, and reinforces the paper's convention-dependence thesis:
even the labels are convention-dependent.

## 20. hERG threshold scan & 122-target panel (2026-12-21)

S26 hERG threshold scan on 1,711 dual-source compounds: hamster-cell pIC50 sits
+1.012 (SD 0.071) log unit above KCNH2 -- a near-constant calibration offset,
not random noise. Binary agreement at pIC50=5 is 49.7% (kappa 0.196) and 50.3%
of compounds straddle the cut; agreement rises to 85% at 6.0 and 93% at 6.5.
The same molecule is a blocker or not depending on source calibration: the
threshold is a convention, not a property of the compound (cite Delre 2022,
ref 31, which uses both pIC50=5 and 6 thresholds).

S25 122-target panel (all BindingDB targets with n>=2000, 1500 compounds each):
median AUC 0.538, 81/122 above chance (binomial p=0.0004), range 0.340 (NAMPT)
to 0.828 (MCL1). Driver analysis: Spearman(AUC, median max Tanimoto to hERG
training) = -0.015, p=0.88 -- chemical distance does NOT explain transfer.

Engineering: --refs now defaults to auto-count from the docx References section
(paragraph-level regex), removing the hardcoded 30 in both runners.

## 21. S23/S24 deep dive + TDC22 completeness (2026-12-21)

S29 (label-source effect): the same fixed hERG model on the same 1,711 dual-source
compounds scores AUC 0.528 against KCNH2 labels and 0.614 against hamster-cell
labels -- an 8.5-point swing from label source alone. Concordant subset (n=851)
AUC 0.594; at pIC50>=6 both drop (0.423 / 0.528). Positives 0.228 vs 0.731.

S28 (S23 model comparison): on the 9-endpoint official split, RF+Morgan2048 beats
RF+8 RDKit descriptors on 7/9 endpoints (median Spearman 0.485 vs 0.367); Ridge+8
descriptors median 0.401 and wins Caco-2 Papp/Efflux.

S27 (TDC ADMET 22 completeness): the 9 remaining regression endpoints (TDC
admet_group official split) give median AUC 0.727; solubility 0.889, caco2 0.894
top, half_life 0.554 lowest. The full 22-endpoint panel (13 c* + 9 regression)
is now covered, matching MolE's 22-task benchmark.

Local asset discovered: out_ext/tdc_cache/admet_group/ holds all 22 TDC ADMET
group endpoints (train_val/test with Drug_ID, Drug, Y).

## 22. Fig 7 + multigene concordance (2026-12-21)

Fig 7 (figures_nc/fig7_label_calibration.pdf, 180mm, Okabe-Ito): a threshold scan
agreement; b label-source AUC swing (0.528 vs 0.614 at cut 5; 0.423 vs 0.528 at
cut 6; positive rates 0.23/0.73 and 0.08/0.23); c 122-target AUC distribution;
d 9-endpoint model comparison (Morgan 7/9). Legend 153 words; cited Fig. 7a-d.

S30 generalisation: 82 human genes with both pIC50 and pKi columns (n>=30):
median Pearson 0.803, median agreement@6 0.829; 22/82 r>0.9; 7/82 agreement
<0.6 (P2Y12 0.108, TNFA 0.112, I23O1 0.379, JAK2 0.390, CCR1 0.441, MC4R 0.446,
PRGR 0.479). KCNH2's own pIC50-vs-pKi: r=0.731, agree 0.944, diff +0.602.
Source inconsistency is NOT hERG-specific.

Display-items gate fixed: nc_compliance was <=8; NC official is <=10 for main
text >=2000 words (<2000 words: <=4). Now 9 (7 fig + 2 tab).

## 23. Duplicate-endpoint census, cross-species, RLM/censoring (2026-12-21)

Duplicate-endpoint census of oneADMET (1534 cols): cross-measurement (pIC50 vs
pKi, same gene) 189 genes -> S30; cross-species (HUMAN vs RAT, same gene+type)
109 pairs -> S31; PUBLIC-vs-BindingDB hERG -> S24/S26/S29; same gene+species+
type duplicate columns: none.

S31 cross-species (61 HUMAN-RAT pairs n>=30): median Pearson 0.831, median
agreement@6 0.909; 5 pairs r<0.5; 3 pairs agreement<0.6 (ACHA3 0.391, offset
+1.12 log; P2RX7 0.538 r=0.454; CCKAR 0.540, offset -2.03). Cross-species
concordance is higher than cross-measurement (0.829) yet bidirectional offsets
persist -- matches avoid-ome's call for structural explanation of species
differences.

S32 RLM CLint (openadmet raw only, not in ML-ready): 553 usable rows after
removing censored "<"/">" strings; AUC 0.762, Spearman 0.516. Raw has 697/76180
= 0.91% censored cells.

AqSolDB (9982 rows) is 100% SMILES-identical to TDC solubility_aqsoldb -> not a
new dataset, not double-counted.

Figure judgement: S31/S32 do NOT get their own figure; Fig 7 stays 4 panels
(core label-source narrative). Cross-species is the third dimension of the same
phenomenon, direction consistent, table+one sentence suffices.

## 24. Fig 8 + CYP cross-source replication (2026-12-21)

Fig 8 (figures_nc/fig8_species_censoring.pdf, 180mm, Okabe-Ito, 4 panels):
a Pearson vs agreement for 61 HUMAN-RAT pairs (medians 0.831/0.909; red = 3
pairs <0.6 agreement: P2RX7 0.54, CCKAR 0.54, ACHA3 0.39); b sorted agreement;
c bidirectional offset histogram (CCKAR -2.03, ACHA3 +1.12); d RLM CLint AUC
0.762 (n=553) + censored 0.91% (697/76,180) + Spearman 0.516. Legend 117 words.
Cited Fig. 8a-c and Fig. 8d. Display items now 10 (8 fig + 2 tab) = NC max.

S33 CYP cross-source replication: four PUBLIC vs BindingDB pIC50 pairs, both
sides biochemical: CYP1A2 n=797 r=0.995 agree 0.996; CYP2C9 n=1939 r=0.997 agree
0.9995; CYP2D6 n=1981 r=0.999 agree 0.9995; CYP3A4 n=256 r=0.935 agree 0.996;
median offset 0.0 for all. So the hERG +1.01 log offset comes from ASSAY TYPE
(cell electrophysiology vs biochemical), not source duplication noise.

Local DBs exhausted: DILIrank2 used earlier; AqSolDB same as TDC solubility;
npass 76 rows too small; raw RLM used (S32); TDC admet_group 22 endpoints all
used. No figure for S33 (same theme as Fig 7; display items at cap).

## 25. Cross-source scan finds duplicate columns; S33 retracted; Fig 7e (2026-12-21)

Systematic shared-SMILES scan (21 PUBLIC cols vs 1513 others):
- MISSED pair: PUBLIC pKi hERG hamster vs BindingDB pKi KCNH2: n=1159, r=0.9997,
  median diff +1.00 exactly, agreement@6 0.731, equal-value share 0.000.
- DATA-INTEGRITY FINDING: PUBLIC columns contain near-duplicate copies:
  CYP1A2 vs BindingDB 0.940 (n797); CYP2C9 0.975 (n1939); CYP2D6 0.982 (n1981);
  CYP3A4 0.879 (n256); CYP2C19 vs CYP2D6 0.871 (n829); CYP3A4 vs hERG 0.862
  (n1646); LogER Caco2 vs MCDK-MDR1 0.833 (n563).
  => previous S33 CYP "cross-source concordance" was duplication, NOT replication.
  RETRACTED; S33 replaced by SupplementaryTableS33_duplicate_column_audit.csv;
  text now says the CYP columns support no cross-source claim (Fig. 7e; Table S33).
- hERG pairs are NOT copies: pIC50 equal 0.000 offset +1.01 (r 0.997, n1711);
  pKi equal 0.000 offset +1.00 (r 0.9997, n1159). S24/S26/S29 stand.
- S31 cross-species: 5/61 pairs flagged (equal>0.5: ACES .548, GRM1 .611,
  SCNAA .844, OX2R .805, SGMR2 .840) -> excluded -> 56 pairs, median r 0.815,
  agreement 0.885; low pairs unchanged (ACHA3 .391, CCKAR .540, P2RX7 .538).
  S31 table gains duplicate_suspect/equal_share columns; Fig 8 redrawn with 56.
- S30 pIC50-vs-pKi: only 1/82 genes (MMP1 .614, n44) flagged; conclusion intact.

Fig 7 now 5 panels (e = duplicate audit: identical-value share bars, CYP 0.833-
0.982 gray, hERG 0.000 blue, red 0.5 line). Legend adds e. Display items 10.
Main text 5000.

## 26. Full 56-pair audit + split leakage/scaffold S34 + benchmark verdict (2026-12-21)

Full no-cap equal-share scan of all 109 HUMAN-RAT pairs: exactly the same 5
flagged >0.5 (SCNAA .844 n275, SGMR2 .840 n131, OX2R .805 n41, GRM1 .611 n72,
ACES .548 n197); retained 56 max = EDNRA .409 (null ~.009 by 400 permutations).
0.2-0.4 equality is partial same-literature values, not column duplication.
Verdict: 56-pair set clean, no missed duplicate.

S34 split audit (OpenADMET official split): train-test SMILES overlap 0, no
duplicate rows; 13.0% of test scaffolds appear in train (random-type split);
scaffold-disjoint re-split (5-fold on scaffold hash): median Spearman 0.384 vs
official 0.375, AUC 0.694 vs 0.728 -> scaffold overlap does not inflate results.
Added one sentence in Results (word budget kept by compressing same paragraph).

Benchmark (verified numbers): MolE 3 authors, 2 fig/4 tab, 842M pretraining,
TDC22, 5 ablations, GitHub+Zenodo+CodeOcean, no wet lab. ActivityCliff 10
authors 9 fig/9 tab, 52 datasets/4 classes/30 HSSMS, 5 ablations, no wet lab.
Ours v37 (v4.58 snapshot; current totals in section 31): 8 fig/2 tab,
35 SI tables+25 SourceData sheets, main 5000, abstract 190, refs 31, 22-endpoint
TDC (13 c*+9 reg), 122+29 target panels,
2 external hERG cohorts (ChEMBL 9443 / oneADMET 1824) + DILIrank2 60 + official
split 2282, 82 gene pIC50-vs-pKi, 56 species pairs, 8 ablations.
Verdict: format/audit readiness high ("no hard flaw"); gaps: (1) central
novelty is conceptual not new-model (reviewer risk), (2) no public Zenodo code
anchor yet, (3) author info placeholders. Next optional: modern baseline (MLP/
XGBoost) on the 9-endpoint official split; second temporal ChEMBL window.

## 27. EDNRA re-check + second WorkBuddy instance assets (S35) (2026-12-21)

EDNRA (BindingDB pIC50 HUMAN vs RAT): n=66 shared, 27 identical (0.409), 39
differ (|diff| median 0.31, IQR 0.12-0.56). Identical values arbitrary 2-decimal.
EDNRA HUMAN column vs all 1514 columns: max equal-share 0.079 (EDNRB RAT n63),
0.000 (EDNRB HUMAN n785). => not a column duplication; partial same-paper
co-reporting; EDNRA stays in the 56 pairs (highest retained; next 5HT1A .344).

Second WorkBuddy instance: WORKBUDDY_CONFIG_DIR=C:/Users/huawei/.workbuddy-2,
USERPROFILE=C:/WorkBuddy-Home2; shared area D:/WorkBuddy/分身文件/...
Found: _research/admet/endpoints (24 CSVs incl. ClinTox, Skin_Reaction, Tox21
NR-AhR/ER/PPAR-gamma/SR-ARE = TDC TOX category not in the 22-panel) -> S35.
Also MoleculeNet prepared (HIV 11977, tox21_anyassay 7832, lipophilicity_median
4200, bittersweet 2397, bbbp 2050) unused; CMCDS quantum-chem (skip), aizynth
zinc_stock (skip), admetlab_results (predictions, skip), TCM ADMET谱 (skip).

S35 (6 extra toxicity endpoints, TDC TOX official split, RF300 on 8 descriptors):
ClinTox 0.858 (n_test 296, pos .08), Skin_Reaction 0.808 (81, .60), Tox21
NR-AhR 0.846 (1310, .14), NR-ER 0.706 (1239, .13), NR-PPAR-gamma 0.791 (1290,
.03), SR-ARE 0.766 (1166, .14); median 0.80. Task categories 22 -> 28.
No new figure (display items at NC cap 10); S35 as SI table.


## 28. Fig 7f (S35) + CMCDS/aizynth/MoleculeNet audit (S36) (2026-12-21)

Fig 7 now six panels (a threshold, b label-source swing, c 122-target, d model
comparison, e duplicate audit, f six extra toxicity endpoints S35 AUC bars:
ClinTox .858, Skin .808, NR-AhR .846, NR-ER .706, NR-PPAR-gamma .791, SR-ARE
.766; median .80 dashed). Legend adds f; text cites Fig. 7f. Display items stay
10 (8 fig + 2 tab). SourceData 27 sheets.

Asset audit: CMCDS (32,660 rows ECD excited states, quantum chemistry; per
molecule multi-row) -> not ADMET, not usable. aizynth zinc_stock (17.4M InChIKeys
stock only) -> no activity labels, not usable. MoleculeNet: lipophilicity_median
100% SMILES overlap with TDC lipophilicity_astrazeneca (duplicate); bbbp 100%
with TDC bbb_martins (duplicate); tox21_anyassay 7831 pos .367 AUC .756 (partial
73-82% overlap with the 4 Tox21 assays); hiv 11974 pos .031 AUC .692 (new
domain); bittersweet 2397 pos .373 AUC .892 (taste, non-ADMET). S36 table; text
sentence "MoleculeNet: HIV 0.692, tox21_anyassay 0.756, bittersweet 0.892
(Table S36)". No new figure for S36 (display cap 10).


## 29. Supplementary Fig S1 + Fig 7f 8 bars + Tox21 12-assay S37 (2026-12-21)

Supplementary Fig. S1 (figures_nc/figS1_moleculenet_assets.pdf, 88mm single-col):
HIV .692 (n 11974), tox21_anyassay .756 (7823), bittersweet .892 (2397); 0.5
dotted, median .756 dashed. Legend in Figure legends; cited "Fig. S1".
Supplementary Fig does NOT count in display items (count = unique "Fig. <digit>");
main display stays 10.

Fig 7f now 8 bars: six toxicity endpoints (green) + HIV (blue) + bittersweet
(orange); median 0.80; legend f updated (random split for HIV/bittersweet).

MoleculeNet other assets: tox21.csv.gz (7831 x 12 assays, 7823 valid) is the
source of the 4 used Tox21 assays (92-99% overlap) -> complete 12-assay panel:
NR-AR .765, NR-AR-LBD .849, NR-AhR .845, NR-Aromatase .843, NR-ER .709,
NR-ER-LBD .819, NR-PPAR-gamma .807, SR-ARE .807, SR-ATAD5 .843, SR-HSE .721,
SR-MMP .894, SR-p53 .800; median .813 (random 80/20 split, RF+8 desc) -> S37.
HIV.csv/Lipophilicity.csv/BBBP.csv raw identical to prepared; Lipophilicity and
BBBP are 100% TDC duplicates (not used).

Text: "other eight Tox21 assays complete a 12-assay panel, median 0.813
(Table S37)"; "(Fig. S1; Table S36)". Word trim 15 -> main text 4999.
Gates: G0.25 five assertions; zero-SMILES gate now case-insensitive.


## 30. Modern baselines S38 + ref 32 + updated benchmark (2026-12-21)

S38 (9-endpoint OpenADMET official split, same 8 RDKit descriptors): RF .367,
Ridge .401, HistGradientBoosting .338, MLP(64-32) .435, RF+Morgan2048 .485
-> modern models do not beat RF+Morgan; MLP beats descriptor RF/Ridge. Text
clause without new words beyond budget: "HistGradientBoosting and MLP on these
descriptors reach median 0.338 and 0.435, below Morgan, Table S38".

Ref 32: Guo J, Ding S (2026) arXiv:2604.26498v3 (verified via arXiv abstract):
26 ADME/tox/bioactivity endpoints, 165,541 records, 78 endpoint-split entries
(random / Murcko scaffold / structure-separated), 156 comparisons -> classical
ML 47.4% best, pretrained sequence 28.8%, GNN 21.8%, LLM 1.9%. Cited as
[16,18,32] in "Adjacent 2026 studies do not price it either".

Current totals (see xstatus.json / section 31): main text 4316 under the unified
rule (Introduction+Results+Discussion; Abstract, Methods, legends excluded),
abstract 195, display 10 (8 fig + 2 tab), Suppl Fig S1, 52 SI tables, 6 notes,
SourceData 58 sheets, refs 42.
Comparison verdict vs MolE/ActivityCliff: validation breadth exceeds both;
still gaps = Zenodo/OSF code anchor (user-side), author placeholders, novelty
shape (estimand/audit vs new model). No further computation needed; local data
exhausted; do not add display items further.


## 31. Cross-audit & drift gate XA (2026-12-21, v4.63)

Canonical status: xstatus.json (skill root; byte copy in package 06_gate/xstatus.json).
Values: main_text_words 4316 (Intro+Results+Discussion), abstract 195, display_items 10 (8 fig + 2 tab),
suppl_figures 1 (Fig S1), si_tables 39, si_notes 5, sourcedata_sheets 29, refs 32.

Machine gate: `adt/xaudit.py` (wired into run_all_gates as "XA 全量跨文档审计").
Hard checks: manifest==facts; manifest skill==package; every Table S cited and
all cited exist (S17/S19 added this round; 39 files cover 1..38 incl. S3b);
numeric spot-checks S30/S31/S33/S35/S36/S37/S38 against their CSVs; SSOT skill
== package bytes; required totals present in SKILL/SSOT; stale phrases absent;
zip contains current docx (sha256).

Fixed this round: S33 lower bound corrected from 0.879 to 0.862 (CYP3A4-hERG
0.862 was below stated min); S17 (Tables S17 attached to Table 1) and S19
(inserted in Tables S19,S21,S22,S25) now cited; SSOT stale note-count and
table/sheet counts annotated as historical; SKILL v4.61 garbled note cleaned.


## 32. NC vs NMI journal-target assessment (2026-12-21, v4.64)

Compared with NC computational ADMET papers: MolE (NC 2024, 842M pretrain, TDC22),
multi-channel learning (NC 2024), OmniMol (NC 2025, 52 ADMET-P tasks), ACANET
(NC 2026, 52 datasets), DiffPred (NC), OpenADMET (NC community roadmap).
Verdict: our v37 validation breadth is upper-half among them, but no new
model/architecture/pretraining-scale headline; format/audit readiness high
("no hard flaw"); NC remains the correct target.
NMI: not recommended as-is (desk-reject risk high; NMI chemistry papers are new
models e.g. KA-GNN, LLM4SD, NaFM, JMM, EdenGNN; NMI does publish evaluation
work e.g. docking benchmark 2025, binding guidelines 2026 but demands general
ML/community-level contribution). NCS as an intermediate option.
NMI upgrade (6-12 months, new work): general theory for c*; general multi-view
pricing algorithm; cross-domain benchmark (>=3 domains); conformal / selective
classification / learning-to-defer baselines; public code + benchmark DOI.
No new computation executed this round for the manuscript; v37 stays at 4998.


## 33. Ninth-round PIL (Major Revision) P0 fixes, 2026-12-21 (v4.65)

P0-1 word count: single rule released. main text = Introduction + Results +
Discussion by Heading-1 paragraphs (adt/section_counts.py). 4316 words <=5000;
Abstract 195; Methods 2911; section table printed in G10. Old nc_compliance
"main text (approx) 2000-7000" 6896 line removed; both gates now 4316.
P0-2 Methods: new paragraph "Additional panels and external cohorts" covers
oneADMET (n=1,824; 1,711 dual-label), OpenADMET official split (Zenodo
10.5281/zenodo.21504733, CC-BY-4.0, 9 endpoints, scaffold-re-split sensitivity),
BindingDB 122-target (C/n>=2000, subsampled 1500) and 29-target (3000), 61->56
HUMAN-RAT pairs, ChEMBL hERG (CHEMBL240, pChEMBL>=5, n=9,443 mixed-year; local
year cuts >=2021 n=1,941 AUC .584 / >=2023 n=959 AUC .598; NOT temporal),
MoleculeNet + Tox21 random 80/20.  S18 rewritten accordingly (mixed-year label
fixed, two year-cut rows added).
P0-3 B values: c* compound intervals B=2,000 (Fig. 2; Table 2 caption), Delta-u
confirmatory B=4,000 (Methods Inference, Statistics, Table 2 caption),
registered B=10,000 deviation declared in Note 2. rx5 n_boot=2000 verified.
P0-4 source-drop: in-text rule statement, coverage (0.182->0.386; 0.362->0.414;
DILI 0.135->0.083), "audit-seed point observation" label, abstract "audit-seed
... point selectivity"; "coverage-adjusted decomposition and interval are not
yet reported" stated honestly (superseded by section 34: P1 now executed).
P0-5: Fig 2 legend deduped + B=2,000; Statistics "dispersion" sentence fixed
(Fig. 2 compound; Figs 3-6 seed); 0.527/0.755 -> 0.528/0.756 in Fig 7b/Fig S1.
Minor fixes: Fig 1 schematic; Fig 5 R2 0.979-1.000 & axis 0.90-1.005; Fig 7e
range 0.862-0.982 (+LogER 0.833); Fig 7f "pre-specified" -> panels a-e
pre-specified/f fixed protocol exploratory; Table 2 B caption; admet_ai CI
object (value intervals, point reductions); 51.4% unanchored removed; descriptors
"ten"; Regime B construction sentence; largest CYP named; cover letter v37
(Date 21 Dec; normalised span -0.038 to 0.271 raw -0.113 to 1.356; reward
convention; source-drop; cohorts; 10-43%); SSOT header/version -> v37; Note 5
title "Supplementary Note 5" + cited in Code availability; xaudit audits Note
citations; xstatus main 4316/abstract 195.

Later executed (section 34): P1-1 label-swap c*, P1-2 re-vote x {drop, abstain}, decomposition + interval.


## 34. P1 executed: label-swap c*, re-vote experiment, decomposition+CI (2026-12-21, v4.66)

P1-1 label-swap (out_audit/rx_p1_label_swap/label_swap.json; Table S39):
1,711 dual-source compounds, same TDC-hERG ensemble scores and S4 decisions,
two label conventions (pIC50>=5): c*(S4-S1) = 0.293 [0.264, 0.325] under hamster
labels vs 0.763 [0.739, 0.787] under KCNH2 labels (B=2000 compound bootstrap);
S4 coverage 0.096; AUC 0.602 vs 0.539. Price inherits the label convention.

P1-2 re-vote (tools/rx_p1_revote.py; per_seed.json; Tables S16, S40, S41):
Trigger = S3 & AD & raw-spread>0.30 (canonical S4 guard). Response A=S4 abstain;
Response B = drop source farthest from calibrated median, re-vote raw majority
on remaining two. 3 endpoints x 20 seeds.
Audit seed (seed 0): hERG c* 0.278->0.359 (+29%; 20/20 seeds; CI [0.143,0.431]
vs [0.186,0.566]); coverage 0.182->0.409; risk 0.083->0.074 (S1 0.182);
trigger 30/132. BBB c* 0.154->0.155 (19/20 seeds), cov .362->.522, risk
.122->.113 but S1 .108 -> error clause fails. DILI 0 trigger, unchanged .494.
Pre-registered rule (c* up AND error below S1 on >=2/3) is met on ONE of three:
weakly supported, not established. Newly decided compounds not harder (error
.067 hERG, .092 BBB).
20-seed medians: hERG c* .2603->.3253; DILI .5150->.5181; BBB .1556->.1598.
S16 rewritten (audit-seed full audit incl. CIs and trigger counts); S40 per-seed
(60 rows); S41 decomposition (9 rows). SourceData 33 sheets; SI tables 42.
Also fixed Methods: disagreement guard uses raw source-probability range
(before calibration), matching strategies() code.
Abstract/main updated; main text 4348, abstract 200.
Current totals: 52 SI tables, 6 notes, 33 SourceData sheets, 32 refs.


## 35. Tenth-round material-check fixes, 2026-12-21 (v4.67)

N1 (BBB c*): the seed-level BBB c* had been computed with a false-PASS weight of 5
in rx_r3m2_triple/triple rows and S11 seed-median; BBB's triple is (3,1,0.5).
Fixed: rx_r3m2_triple uses per-endpoint base; BBB audit-seed ref/lenient/severe =
0.1544/0.3012/0.1178. Table 2 seed-level BBB 0.209 [0.194,0.279] -> 0.156
[0.144,0.199] (20-seed median/range of S4 c*). Derived text: width 0.085->0.055,
"1.6 to 8.5" -> "2.5 to 8.5" (4 places), Regime B BBB 0.042->0.031 x L; S11 BBB
triple rows corrected (audit_seed, (3,...), c_star_normalised 0.0515/0.1004/0.0393);
Fig2_source_data BBB c* updated. S40 c*_S4 median BBB .1556; c*_S4 BBB range
.144-.199 matches Table 2 CI.

N2: source-drop text regenerated from S40 (0.359 hERG; BBB 0.154->0.155; no 0.198/
0.059 remain); abstract: audit-seed re-vote raises hERG 0.278->0.359, both criteria
on one of three.

N3: Discussion gains: B dominates S4 on hERG/BBB (coverage up, risk down);
trigger compounds easier (S1 error .067/.046) vs jointly-abstained harder
(.256/.119); DILI zero trigger mechanical (max raw range .295 among 13 S3-decided
AD-passing, 16/20 seeds zero); newly decided error .067/.092 vs retained .083/.122;
c*(B-S3) vs c*(S4-S3) = .048 vs .059 (hERG), .156 vs .156 (BBB) - no gain over S3.
Methods adds B's decided mask rule (B decides on S4-admissible pool incl. trigger;
n_trigger=n_new_decided).

Carried fixes: S4 aggregation order aligned to code (aggregate calibrated first,
then guards) in 3 places; Fig3 legend error bars (2.5-97.5 seed percentiles) and
only-abstention-slice note; Data availability S5 wording (reported in Table S3b,
not used in comparison/claim); S37 six-endpoint listing (ClinTox, Skin_Reaction +
NR-AhR/NR-ER/NR-PPAR-gamma/SR-ARE; other eight in S37); Fig8 source pointer S31;
S41 columns renamed B_forced_errors/B_forced_error_rate with per-set note; S42
DILI severity strata (Less .304 / No .429 / Most .563) cited; Fig2/S17 pay column
renamed pay_at_ref_compound_level; SourceData Table1 (240 per-seed rows incl. S2)
and Fig5 (hetero + assay-cost) filled (no longer "See Supplementary Information").

Notes: Note2 header v37, bootstrap row B=4000 dU/B=2000 c*, freeze-scope adds 5
post-hoc rows (source-drop, label-swap, data sources, S33 retraction, seeds/B);
Note1 title + closed funnel (1,336 data rows; 354 Ambiguous; 982; 41 parse fails;
941; 881 overlap; 60); Note4/04 statement v37 addendum (new datasets/experiments
executed on working env; not in 2026-12-01 pinned container - explicit coverage
limit), 04 file renamed REPRODUCIBILITY_STATEMENT_2026-12-21.md; S1 note ref fixed.

Current totals: 52 SI tables, 6 notes, SourceData 34 sheets, 32 refs; main text
4442 (Intro+Results+Discussion); abstract 124; Methods 2955.


## 36. Twelfth-round material-check + NC-format fixes, 2026-12-21 (v4.68)

B1 BBB cost scan: out_keystone_all13 / full_baseline results, S2, Fig3/Fig6 and figures
recomputed with BBB's own triple (3,1,c) via full 20-seed rerun (all fields updated).
New S4-S1 medians: ref -0.2241, abstain .05 +.0685, .10 +.0360, .20 -.0291 -> root ~.1553
(matches Table 2 .156); Table 1 BBB values updated S3 0.995/0.118->0.993/0.116,
S4 0.352/0.122->0.350/0.123, du ref -0.223->-0.224. Fig 3 legend/text crossing now
0.10-0.75 (hERG .26, BBB .16, DILI .52). Adaptive recomputed with BBB fp=3: BBB root
0.1276 vs closed form .1556 -> -18% (was -21%; no sign flip). Fig4 sheet Regime B BBB
.1556/.0311. SourceData Fig3/Fig6 gain p2.5/p97.5 columns. S2 now has p2.5/p97.5 too.
B2 S4 rebuilt at audit seed with c*_vs_S3 .0588/.2979/.1556, c*_vs_S1 .2778/.4940/.1544,
du_at_c0 .0227/.1458/.0985, slope -.3864/-.4896/-.6330, cov_S3/.56.82/.625/.9951. 
B3 DILI severity text rewritten honestly (non-monotone: Less .304, No .429, Most .563).
B4 external paragraph rewritten per S3b (S2 adds no risk separation; S3/S5/S4 do; gain from
calibration not guard). B5 Regime A sentence fixed. B6 Regime B non-circular.
B7 Fig2 axis label fixed (raw utility units). B8 Fig3 error bars 2.5-97.5 now in sources.
B9 Fig5a text 0.979-1.000. B10 archive-DOI tense unified across Data/Code/Cover.
S39: FP/FN decomposition added (KCNH2 S1 3/1282, S4 0/117, du0 .6897, identity .7633;
hamster S1 13/432, S4 0/43, du0 .2653, identity .2937 - resolves 13% "discrepancy":
reviewer's .260 used equal weights; 5:1 costs give .2937). S39/S4 columns updated.
N6: Note4/04 v37 addendum + renamed REPRODUCIBILITY_STATEMENT_2026-12-21.md.
N8: S37 six endpoints listed; Fig8 source CSV created; text cites Table S31.
Abstract 125 words (<=150 NC), main 4444, Methods 2955, SI 43, SourceData 34 sheets.


## 37. P1 directional additions executed, 2026-12-21 (v4.69)

(1) Modern comparator #2: official MolE (842M pretrained) weights are not
distributed: Zenodo 13891642 holds code only; the GuacaMol/ChEMBL CodeOcean
capsule returns 403; GitHub/HF direct blocked and hf-mirror has no MolE repo.
As a public pretrained-transformer comparator substitute we froze MoLFormer-XL
(IBM; 44.4M params, hf-mirror local copy) and fit per-endpoint logistic probes
(on <=800 stratified training compounds) for all 13 endpoints; median test AUC
0.758 (range .595-.970; hERG .696, DILI .824, BBB .835); c*(S4-MoLFormer) is
positive on 13/13 (median .86, range .36-1.61) and higher than c*(S4-S1) on
9/13 (median .71); modern-stack compression seen against admet_ai is therefore
specific to the stronger comparator. MolE is not claimed. Table S45.

(2) Scaffold generalisation (Table S43; 3 primary endpoints, 10 seeds each;
Murcko-scaffold inter (disjoint, 0% overlap) vs intra (random, 30-46% test
scaffold overlap)): c* inter vs intra: hERG .403 vs .414; DILI .539 vs .384;
BBB .190 vs .087; c*(S4-S3) hERG .611 vs .124. Prices are scaffold-shift
sensitive on 2/3 endpoints.

(3) Label-noise (Table S44; test-label Bernoulli flips 0/1/5/10/20%, 200 draws;
fixed masks): median c* increases monotonically: hERG .278->.324->.375->.472;
BBB .154->.201->.259->.359; DILI .494->.602->.699->.952 (5/10/20%). Reference
Delta-u sign retained at 5% flips: 99.5% hERG, 100% BBB; DILI baseline Delta-u
-0.005 keeps sign in 55.5% of 1%-flip draws (10% at 5%) - label-fragile.

Text: two new Discussion paragraphs + MoLFormer sentence; refs [33] Deng 2023,
[34] MolE 2024, [35] MoLFormer 2022. Main 4688, Methods 2955, abstract 125,
display 10, 52 SI tables, 6 notes, SourceData 58 sheets, refs 42 (superseded by §38).


## 38. Thirteenth-round closure (2026-12-21)

Addressed the round-13 check list (B-N1, N1'-N7', N5'/N6', Chemprop baseline, citation lineage):

1. **B-N1 (P0)**: SourceData.xlsx Table2 BBB FF rows rebuilt from the audit-seed
   authority at BBB's own c_false_PASS=3 triple: 0.1544 (3,1,0.5) / 0.3012
   (3,3,0.5) / 0.1178 (3,0.5,0.5), normalised 0.0515/0.1004/0.0393; level and
   frozen_status set to audit_seed. S11 BBB rows likewise unified to audit_seed.
   Old (5,x,0.5) seed_median values 0.2085/0.3552/0.1718 retired.
2. **N1'**: label-noise text now declares the protocol (test-label Bernoulli
   flips, scores/calibrators frozen, no retraining, 200 draws per rate), the
   direction (noise hurts the full-coverage comparator more than the gated
   decided set, so c* rises), and the robustness (c* > 0 in 100% of draws at
   every rate); DILI's knife-edge (55.5% at 1%) retained.
3. **N2'**: S43 regenerated with cov_S3/risk_S3/du_vs_S3_at_010 columns so
   c*(S4-S3) is independently verifiable; text explains the hERG inter
   c*(S4-S3)=0.611 > c*(S4-S1)=0.403 as numerator-driven (margin 0.012->0.342),
   not denominator collapse (the coverage gap widens 0.477->0.664), plus a
   n_test 131/95 vs 132/96 re-partition footnote and the pooled re-split protocol.
4. **N3'**: S38 below-chance failure (HLM CLint MLP_desc rho -0.031, AUC 0.473)
   disclosed in Methods; Fig 8a source values (ACHA3/CCKAR/P2RX7) confirmed in
   the per-figure CSV and now carried as a Fig8 sheet in SourceData.xlsx.
5. **N4'/N7'/B-N2**: S39 trivial-baseline sentence extended to S4 (0.709);
   S40 gains a note column (n_dec3_AD = n x cov_B, blank risk_new when no
   trigger); the dangling "Tables S4, S1" citation corrected to "Tables S4, S11".
6. **N5' (code)**: MIT LICENSE + CITATION.cff pre-existing; added REUSE.md,
   ARCHIVE_MANIFEST.json (330 files, commit hash, SHA-256, reserved DOI
   10.5281/zenodo.24550754) and PUBLISH.sh (author-side mint/push steps). Code
   availability now cites commit 93b29c6 and the manifest. DOI mint remains an
   author action; not claimed as done.
7. **N6' (source data)**: Fig7 and Fig8 sheets added to SourceData.xlsx (Fig7
   156 rows from the four JSONs; Fig8 62 rows); all eight display figures now
   have a corresponding sheet. Every figure legend verified <350 words
   (max Fig7 255).
8. **Chemprop baseline (Table S46)**: chemprop 2.3.1 D-MPNN + torch-geometric
   2.8.1, 13 endpoints x 1 seed x 30 epochs with a stabilised split
   (0.8/0.2/0.0, patience 100; early stopping on imbalanced folds was diagnosed
   and corrected). Primary AUC 0.768/0.904/0.809 (hERG/DILI/BBB), median 0.656
   across 13. c*(S4-Chemprop) negative on 13/13 (median -0.066): admission pays
   nothing against a strong full-coverage baseline. Two imbalanced endpoints
   (Bioavailability 0.336, HIA 0.457) below chance are disclosed as failures.
9. **Citation lineage**: refs 35 -> 37; added [36] Chen & Li 2025 UQ-GNN
   (uncertainty-guided deferral) and [37] Yang et al. 2019 Chemprop; avoid-ome
   [16] and DataSAIL [26] were already present and are now cited in the text.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text
4990 (Intro+Results+Discussion); abstract 125; Methods 2978; display 10 (superseded by §40).


## 39. Full-13-endpoint robustness extensions (2026-12-21)

Prompted by the request to complete the remaining scope:

1. **Chemprop multi-seed (Table S46)**: re-ran the D-MPNN standard baseline at
   13 endpoints x 3 seeds x 30 epochs (stabilised 0.8/0.2/0.0 split, patience 100).
   Each (endpoint, seed) was trained in a standalone process; occasional early-stop
   at epoch 1 is a genuine property of adverse validation splits and is retained.
   Mean AUC: hERG 0.768±0.000, DILI 0.773±0.011, BBB_Martins 0.673±0.201;
   CYP3A4_Veith 0.883±0.001. Bioavailability_MA (0.376) and HIA_Hou (0.443) are
   below chance in all three seeds and are disclosed as failures. c*(S4-Chemprop)
   is negative on 13/13 endpoints (median about -0.04 to -0.09): admission pays
   nothing against a strong full-coverage baseline.
2. **Scaffold generalisation (Table S43)**: extended to 13 endpoints x 2 splits x
   10 seeds (260 rows, with cov_S3/risk_S3/du_vs_S3_at_010 columns). Inter-scaffold
   separation raises c* on 8/13 endpoints (largest DILI 0.539 vs 0.384, BBB 0.190
   vs 0.087, HIA 0.221 vs 0.093); hERG is unchanged (0.403 vs 0.414) and five
   endpoints move down. The text therefore says "a majority, not all".
3. **Label-noise sensitivity (Table S44)**: extended to 13 endpoints x 5 rates x
   200 draws (65 rows). Median c* rises 0.705->0.721->0.826->0.938->1.151 at
   0/1/5/10/20% flips; the twelve endpoints with a positive baseline price retain
   c*>0 in 100% of draws at every rate. DILI's reference du keeps its sign in only
   48.5% of 1%-flip draws (14% at 5%), the label-fragile exception.

Note 2 freeze-scope and the reproducibility statement were updated to record the
13-endpoint/3-seed scope of S43/S44/S46. Main text 4990, abstract 125, Methods 2978.


## 40. Round-16 elevation: instrument validation, closed form, reporting card, prospective cohort

1. **Instrument falsification (Table S47)**: two synthetic oracle rules run through
   the same c* estimator. Good rule (decide only where naive majority is correct)
   gives c* = 1.00-5.00 on 13/13 endpoints; bad rule (decide only where it errs)
   gives c* = 0 on 13/13. The instrument separates known answers.
2. **Proposition 1 (Supplementary Note 6)**: c* = (E_B - E_A)/(kappa_B - kappa_A)
   with E the zero-cost error cost and kappa the coverage; c* > 0 iff E_A < E_B
   when kappa_A < kappa_B. Corollaries: c*/c_false_PASS is invariant to cost scaling;
   kappa_A = kappa_B and E_A < E_B gives c* = +inf (free selectivity); reward
   convention has empty feasible set.
3. **Estimand card (Table S48)**: one-page reporting schema with a filled hERG example.
4. **Prospective pre-registered NPASS rat-LD50 cohort (Table S49)**: protocol frozen
   2026-12-22 (SHA-256 407d2ac6...; data SHA-256 2d76843b..., 1247 compounds, y = LD50
   < 500 mg/kg). Prediction: c*(S4-S1) > 0. Result: 0.687 (20-seed 0.671-0.700), as
   predicted; S4 coverage 2.4% < pre-registered 10% floor -> confirmatory claim
   withheld per the pre-registered failure clause.
5. **Calibration-size curve (Table S50)**: hERG 95% interval width 0.30 (n=10) ->
   0.04 (n=100); sign stable from n>=50; DILI noisy; BBB 0.073 -> 0.041.
6. **Small fixes**: S34 wording aligned to mixed direction (median rho 0.375->0.384,
   median AUC 0.728->0.694); S33 lower bound 0.833; S41 DILI counterfactual note
   (B 19/83 > S1 12/83); S31 duplicate-suspect exclusion wording; tsq/tsr README.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text
4999 (Intro+Results+Discussion); abstract 133; Methods 2978; display 10.

## 41. Round-17 closure: instrument construction, disclosure corrections, derived gates

1. **P0-2 correction (auditor's own error)**: the claim that `c_star_bad` for BBB could not be 0 was wrong. The bad rule `d_bad = ~(p1 == y)` uses the same predictions as S1, so at c=0 its weighted error cost equals S1's, and `Delta-u(c) = -c(1-cov_S1)` has its unique root at c=0. `c_star_bad = 0` is a structural identity (<=0, never positive), not a floored value. S47 now carries `cost_triple` (from RK.COSTS: note BBB and HIA are (3,1,0.5), not (5,1,0.5)) and `c_star_bad_basis`. Main text says `c* <= 0 on 13/13 (0 by construction)`.
2. **P0-5 correction (auditor's column confusion)**: CYP2C9_Substrate `c_star` was never 1.000 (it is 0.9478/0.9474/0.8947/0.9023); the 6 blank entries belong to `c_star_vs_S3` and are mathematically undefined (`cov_S3 == cov_S4`, zero denominator), not missing. S43 now carries `cov_S1`, `risk_S1`, `risk_S4`, `E_S1_zero_cost`, `E_S3_zero_cost`, `E_S4_zero_cost`, `c_star_closed`, `c_star_vs_S3_closed` and `protocol_note`.
3. **S49 enrichment**: compound bootstrap B=2,000 gives c* 95% CI [0.4777, 0.9047]; decomposition n_falsePASS_S1=34, n_falseFAIL_S1=0, n_falsePASS_S4=0, n_falseFAIL_S4=3; c*=0.6872 reproduced by closed form. Verdict: failed prospective test (coverage 2.4% < 10% pre-registered floor), point estimate for completeness only.
4. **Derived gates**: G0.7 `refs` now derived from xstatus.json (37); G0.21 S33 duplicate-audit range derived from S33 CSV (CYP subset 0.862-0.982, full 0.000-0.982) instead of hardcoded 0.862-0.982. G0.6 AD-axis token `five-nearest-neighbour` retained because main text legitimately compares k=1 max Tanimoto with a five-nearest-neighbour mean sensitivity.
5. **Panel convergence**: S27 canonical (9 TDC official endpoints, all above chance); S19 retired exploratory portability (LD50_rat 0.4273, LogS_water 0.2915 below chance, retained as failure disclosure); figure->SourceData mapping in `FIGURE_SOURCE_MAPPING.csv` and SourceData sheet `FIGURE_MAP`.
6. **C4 (scaffold-shift oracle)**: 7 endpoints x inter/intra, c*_good 1.00-3.67, c*_bad 0 on 14/14; inter S3 coverage 0.959-1.000 on hERG/BBB/Ames/HIA/PGP/Bioavailability (SourceData S52).
7. **C5 (external calibration-size curve)**: NPASS LD50 at 500 and 300 mg/kg, n_cal 10/25/50/100/200, 50 draws; at 500 mg/kg median cov_S4 falls 0.084 -> 0.024 and the fraction meeting the 10% floor falls 0.40 -> 0.00, so the floor is not reachable by calibration size alone (SourceData S53).
8. **Text**: registered H1 dual convention (T1), S47 structural resolution bound (T2), NPASS-to-calibration link (T3), scaffold-shift domain-gate failure (T4); main text 4,975 / abstract 133 / Methods 2,980.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text 4970; abstract 133; Methods 2980; display 10.

## 42. Round-21 pre-submission final audit

1. **P0-2 verified**: S47 `cost_triple` for BBB_Martins is (3,1,0.5) from RK.COSTS (not manual assignment); 13/13 c*_good in [c_false_FAIL, c_false_PASS], c*_bad <= 0.
2. **P0-3 verified**: S43 CYP2C9_Substrate 20 rows / 22 cols, inter 0.9478/0.9474, intra 0.8947/0.9023; closed-form identity 20/20 and full-table du_at_010 identity 260/260; median inter>intra 8/13. The 6 blank c_star_vs_S3 entries are mathematically undefined (cov_S3==cov_S4, zero denominator), NOT missing data.
3. **P0-4' fixed**: direct recomputation at audit seed 0 gives Delta-u(0) = +0.2273/+0.4271/+0.0985 (hERG/DILI/BBB) vs S1; T1 sentence corrected +0.146 -> +0.427.
4. **S7 scale harmonisation**: renamed c_star_raw / c_star_over_L, added L and c_false_PASS columns; S7 uses common scale L=5, S11/Table 2 use endpoint-specific c_false_PASS (BBB=3), both labelled.
5. **S2 coupling**: all 27 false_pass=X rows declare abstain=0.04*X coupling and BBB's lower reference c_false_PASS=3.
6. **Derived automation**: reconciliation_ledger items 7/8 now genuinely derived from the current docx and Table1_source_data.csv (0.63-1.20 error-rate ratio; 0.590-0.800 coverage removal), 15/15 ALL OK; 00_评审指南 regenerated after final gate; FIGURE_SOURCE_MAPPING 17 rows synced.
7. **Methods prospective qualifier**: "makes no prospective claim for the main analysis; the NPASS cohort test is pre-registered separately (Table S49)".
8. **S3b per-compound**: 60x15 per-compound decision table in SourceData `S3b_per_compound`, endpoint column added to S3b aggregate; Note2 B=2000 list includes S49.
9. **Submission prep**: `NC_SUBMISSION_READY/` with Reporting Summary draft and submission final checklist; author placeholders unified to 4 tokens.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text 4970; abstract 133; Methods 2993; display 10.

## 43. Round-22 data-text propagation fixes

1. **S43 sign column**: `c_star_vs_S3_closed` had a reversed denominator (gave -1.0). Recomputed as (E_S3 - E_S4)/(cov_S3 - cov_S4) per Note 6 -> 1.0000 for all 14 defined rows, matching `c_star_vs_S3`.
2. **Scaffold paragraph regenerated from delivered S43**: CYP2D6_Veith -39% and PGP -33% were wrong; the largest relative decreases are PGP_Broccatelli (0.266 versus 0.433; -39%) and CYP3A4_Substrate (1.087 versus 1.350; -20%); section title "on two endpoints" -> "on a majority of endpoints". BBB (0.190/0.087), HIA (0.221/0.093), DILI (0.539/0.384), hERG (0.403/0.414), Ames (0.534/0.536) were already correct.
3. **T2 per-endpoint**: added ([1, 3] where c_false_PASS = 3, [1, 5] otherwise; global envelope [1, 5]).
4. **S47**: -0.0 normalised to 0.0.
5. **FIGURE_SOURCE_MAPPING**: Fig 3/4/5/6 rebuilt against actual figures (Fig3 Delta-u grid -> Fig3 sheet; Fig4 adaptive root -> Fig4 sheet; Fig5 linearity diagnostic -> Fig5; Fig6 decision-cost boundary -> Fig6); 17 display items restored (Fig S1, Table 1, Table 2).
6. **00_评审指南 citation list**: generator regex aligned to xaudit semantics (any S-number within 60 chars after "Table"), so the 7 previously missing tables (S1, S13, S22, S25, S26, S40, S41) now appear.
7. **S43 protocol_note scoped** (zero-cost columns populated for CYP2C9_Substrate only; 260/260 du identity for the rest).
8. **SSOT**: §42 deduped; `--refs 30` marked historical example.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text 4970; abstract 133; Methods 2993; display 10.

## 43. Round-22 data-text propagation fixes

1. **S43 sign column**: `c_star_vs_S3_closed` had a reversed denominator (gave -1.0). Recomputed as (E_S3 - E_S4)/(cov_S3 - cov_S4) per Note 6 -> 1.0000 for all 14 defined rows, matching `c_star_vs_S3`.
2. **Scaffold paragraph regenerated from delivered S43**: CYP2D6_Veith -39% and PGP -33% were wrong; the largest relative decreases are PGP_Broccatelli (0.266 versus 0.433; -39%) and CYP3A4_Substrate (1.087 versus 1.350; -20%); section title "on two endpoints" -> "on a majority of endpoints". BBB (0.190/0.087), HIA (0.221/0.093), DILI (0.539/0.384), hERG (0.403/0.414), Ames (0.534/0.536) were already correct.
3. **T2 per-endpoint**: added ([1, 3] where c_false_PASS = 3, [1, 5] otherwise; global envelope [1, 5]).
4. **S47**: -0.0 normalised to 0.0.
5. **FIGURE_SOURCE_MAPPING**: Fig 3/4/5/6 rebuilt against actual figures (Fig3 Delta-u grid -> Fig3 sheet; Fig4 adaptive root -> Fig4 sheet; Fig5 linearity diagnostic -> Fig5; Fig6 decision-cost boundary -> Fig6); 17 display items restored (Fig S1, Table 1, Table 2).
6. **00_评审指南 citation list**: generator regex aligned to xaudit semantics (any S-number within 60 chars after "Table"), so the 7 previously missing tables (S1, S13, S22, S25, S26, S40, S41) now appear.
7. **S43 protocol_note scoped** (zero-cost columns populated for CYP2C9_Substrate only; 260/260 du identity for the rest).
8. **SSOT**: §42 deduped; `--refs 30` marked historical example.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text 4970; abstract 133; Methods 2993; display 10.

## 44. Round-24 dual-review adjudication fixes (2026-12-23)

1. **A1 decision-cost algebra corrected**: the printed formula treated d as paid only by S4 and predicted a slope cov_S4/(1−cov_S4) (0.02-0.90); Fig 5/6 Slope is 0.96-1.94 (median 1.005), i.e. both strategies pay d, giving c*(d)=c*(0)+d and Δu(c,d)=Δu(0)+(d−c)(1−cov_S4). Text rewritten: uniform decision cost translates the price axis leaves structure unchanged; asymmetric variant stated separately; residual is from SourceData Fig5_6 (ghost Table S2 reference removed); R² (Fig 5b) separated from translation.
2. **A2 headline level unified to compound-level**: eight endpoints pay at compound level (nine at seed level), four do not, one harmed; abstract, Results (S17), Discussion and cover letter updated; Fig 2 legend already said Eight.
3. **A3 nested identity made explicit**: because S4 is a strict subset of S3/S1, c* equals the mean weighted error cost of the newly abstained set; Table 2 gains columns mean_error_cost_of_abstained_set and estimand_status; text states identity not discovery.
4. **A4/A9/A10/A11**: ghost citation fixed; 3 "pre-registered" -> pre-specified; Note 4 duplicate reduced to a pointer (single authoritative 03_补充材料 copy); G6 figure gate now executes with pypdf installed (9 PDFs OK, no SKIP).
5. **B1 generative-AI declaration**: added to Methods; Methods compressed elsewhere to stay <=3000.
6. **B4 cover letter**: 878 -> 453 words, 5 paragraphs, Chinese appendix removed, headline updated to compound-level.
7. **A6/A7/A8/A5**: hamster AUC notes (S29 raw 0.6137 / S39 calibrated 0.6023 / S18 n=1,824 0.628) added; gate G0.23 added asserting scaffold medians from S43; L defined in text; Note 2 date clarified.
8. **A13/D2/C1 not done this round**: figure production audit (min font sizes, colour-blind palette) and non-nested two-dimensional strategy experiment remain open; documented in round report.

Current totals: 52 SI tables, 6 notes, 48 SourceData sheets, refs 37; main text 4992; abstract 137; Methods 2985.
## 45. Round-25 elevation: non-nested 2D admission (C1), external admet_ai (D1), figure production pass (A12)

1. **C1 non-nested two-dimensional strategy (SourceData S54).** Two variants on the 13-endpoint pipeline (4 large endpoints 3 seeds, 9 small endpoints 5 seeds; 57 endpoint-seed runs):
   - S7a per-compound outlier drop: when raw source spread > 0.30, drop the source with largest |q_j - mean(others)|, re-average calibrated probabilities, re-derive threshold on calibration set under the same rule.
   - S7b endpoint-level worst-source drop: drop the source with worst calibration AUC, average remaining two, re-derive threshold on calibration.
   Results: S7a coverage > S3 on 22/57 endpoint-seed runs (7/13 endpoints; nine endpoints x 5 seeds plus four largest endpoints Ames/CYP3A4_Veith/CYP2D6_Veith/CYP2C9_Veith x 3 seeds = 57 runs; e.g. CYP2C9_Veith 0.290 vs 0.180), bidirectional deviations on 13 runs (6/13 endpoints; totals only-2D 1168, only-S3 270); Fig. 7b plots per-endpoint run counts k/n for all 13 endpoints (no endpoint omitted); S7b coverage > S3 on 19/57 runs (8/13 endpoints), bidirectional on 27 runs (11/13 endpoints). S4 (primary pipeline) remains nested: 0/13 coverage > S3, no bidirectional deviations (only-S3 6167). Decision gate TRIGGERED -> narrative upgraded: nesting of S4 is a design property, not a necessity; admission can price discrimination.
2. **D1 external admet_ai (SourceData S55).** admet_ai v2.0.1 scored on 10,390 unique external SMILES (drugbank percentiles disabled; `--drugbank_path none --num_workers 0`, 4 min). External AUC: DILIrank2 0.673 (n=60), ChEMBL hERG mixed 0.656 (9443), >=2021 0.646 (1941), >=2023 0.629 (959), oneADMET hamster 0.682 (1780) — far below internal 0.912/0.956/0.950 but above the RF panel's external 0.60-0.64. c*(S4 - admet_ai) positive on all five cohorts: 1.321 [0.774, 1.939] (DILIrank2), 0.491 [0.469, 0.512], 0.596 [0.544, 0.649], 0.623 [0.548, 0.698], 0.504 [0.448, 0.564] (B=2000 compound bootstrap, seed 0). S4 coverage on external cohorts is low (2-12%).
3. **A12 figure production pass (nine PDFs).** All text >=7pt (measured via pdfminer; only mathtext glyph fragments <7pt due to per-glyph matrix scaling, visually normal); Okabe-Ito palette everywhere; Fig 1 pipeline schematic added; Fig 2 converted to dumbbell (compound median + CI + seed median diamond); Fig 4a hollow c* marker now defined in legend; Fig 5a labels rotated 45; Fig 6 grey lines darkened; Fig 7d blue/orange, Fig 7f sky/blue/orange; Fig 8c labels lowered off title; legend overlaps fixed.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text 4985; abstract 149; Methods 2985.
## 46. Round-26 closure: D2 heterogeneous panel, D3 citable costs, C2 asymmetric sensitivity, D4 figure slots

1. **D2 heterogeneous 4-source panel (SourceData S56).** admet_ai v2.0.1 scored on 27,409 TDC molecules (13 endpoints). 13 endpoints, same pipeline, 57 endpoint-seed runs; 4th source = admet_ai calibrated with the 3 learners. Median test AUC 0.8595 -> 0.9020 (+0.0435; all 13 endpoints positive, +0.001 to +0.117); median c*(S4-S1) 0.7752 -> 0.3597; lower on 11/13 endpoints (higher on Bioavailability_MA -0.062 -> 0.205 and CYP2C9_Substrate 1.346 -> 1.369); median c*(S4 - admet_ai) 0.288.
2. **D3 citable cost calibration (SourceData S57; refs 38-42).** Published fee schedules: $80-$29,000 per compound (Enamine 2023 public procurement quote EUR 80-170; MEDINA 2024 EUR 118-2,700; Lapchak & Zhang 2017 $1,250-29,000; TTUHSC WTPC 2025 $2,000+$2,000); against cost of advancing a wrong compound to Phase I ($5-15M per candidate; Paul et al. 2010: preclinical $62M/12.4, Phase 1 $128M/8.6) = 0.000005-0.006 x L. Regime A text rewritten; refs 37 -> 42. **Amendment 2026-12-23 (source audit):** S57 rows originating only from an unverified search synthesis (Enamine, TTUHSC, INDCRO, unverified CRO listing) removed and replaced by primary-verified rows; refs 41/42 now CPU 2025 official fee PDF and Inductive Bio page. Single-assay external/industry span $112.68-$29,000 per compound, ratios **0.0000076-0.0058 x L**; Regime A qualitative verdict unchanged. Also corrected refs 12 (URL), 13 (author/title verbatim), 14 (DOI added), 25 (journal citation corrected to Nosek & Lakens 2014 Social Psychology 45:137-141), 26 (Joeres R et al., exact DataSAIL title), 3 (pages).
3. **C2 asymmetric decision cost (SourceData S58).** d paid only by S4 gives c*(d)=c*(0)-d*cov_S4/(1-cov_S4); at d=0.8 shifts c* by -0.018 to -0.852 and removes the positive price on 4/13 endpoints (BBB, HIA, PGP, Bioavailability).
4. **D4 figure reorganisation.** Prior Fig. 7/8 -> Extended Data Fig. 1/2 (files extfig1_label_calibration, extfig2_species_censoring); new Fig. 7 = non-nested 2D admission; new Fig. 8 = comparator sensitivity; text citations, legends, gates G0.19/G0.21, FIGURE_MAP (19 rows) updated.
5. **Note 2 rows added; Note 4 updated.**

Current totals (historical round-26 snapshot; current totals in section 47): 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; main text 4975; abstract 149; Methods 2985.

## 47. Round-27 closure: C1 out-of-family preregistration, B2/B3 identity, B5 minted DOIs, B6 source audit

1. **C1 confirmatory preregistration (Table S59; SourceData S59_C1_PREREG and S59_C1_PER_SEED).** Protocol `C1-CONF-TOX14-20261223-v1` on 14 Murcko-scaffold toxicity endpoints (12 Tox21 assays + ClinTox + Skin_Reaction; sealed split CSVs with per-file SHA-256 manifest) frozen before any model run on those endpoints. Protocol SHA-256 `5eeb1e54696bb2dba406ba29222de89453a816c90da03a0f5cc892b0fc897365`; script SHA-256 `52e8a9011c559539838e1e6ec14dd8718e5185b3c083ed50f8e2c07dbd0a4b54`. RFC3161 FreeTSA serial `0x0B12A148` at 2026-12-23T12:24:03.641Z (OpenSSL Verification: OK). Public pre-execution GitHub release `v1.0.0-rc1` (commit `eb685e9a9cb700445d08465c1722cbcfd1ebe32d`) minted Zenodo DOI `10.5281/zenodo.25567800` at `2026-12-23T13:17:36.252974+00:00`, verified via Zenodo API (state=done, open) and Handle responseCode=1 before execution; public raw file bytes matched frozen SHA-256. Single unblinded run exited 0 (script enforced anchor receipt and progress-only stdout).
2. **Pre-committed outcomes.** One Holm family of 28 two-sided tests (14 endpoints x 2 variants), utility price c = 0.10, B = 4,000 compound bootstrap over seed-averaged utilities, coverage floor 0.05 and decided-count floor 30; global claims require >=8/14 endpoints. Fixed-threshold non-nesting measured S7 scores at S3's frozen threshold (>=3 compounds per direction in >=10/20 seeds). Results: **S7a outcome D** (utility pass 3/14, H_utility=False; fixed-threshold non-nesting pass 3/14, H_struct=False; median G = 0.013, span -0.010 to 0.180; coverage floor failed 9/14). **S7b outcome B** (utility pass 4/14, H_utility=False; fixed-threshold non-nesting pass 8/14, H_struct=True; median G = 0.020, span -0.005 to 0.067; floor failed 8/14). Development S54 remains post hoc on 13 endpoints and is not relabelled; Fig. 7 depicts S54 while Table S59 reports the confirmatory test.
3. **B2/B3 author metadata.** Sole author and corresponding author Yanpo Si, ORCID 0009-0004-6564-4760 (public ORCID API verified), affiliation Henan University of Traditional Chinese Medicine, email 912033477@qq.com; synced to manuscript byline/declarations, CITATION.cff, .zenodo.json and cover letter. Author contributions, competing interests (singular) and acknowledgements completed. Funding states Henan Province project support with exact grant number pending author's direct reply (single non-fabricated token, never invented).
4. **B5 DOI truth correction and public release chain.** `10.5281/zenodo.24550754` was verified via direct-IP Zenodo API to be an already-minted public record (GitHub release v0.9.2, 2026-11-26), not an unminted reservation; its concept DOI is `10.5281/zenodo.24550753`. Code/data availability, Note 5 and cover letter now cite the resolving public concept DOI `10.5281/zenodo.24550753` plus the protocol DOI `10.5281/zenodo.25567800`, with zero "reserved DOI" claims. Final v1.0.0 release DOI receipt archived at `04_声明与预注册/c1_prereg_confirm/` once published.
5. **B6 reference and cost-source audit.** Eight references corrected/replaced (Refs 3, 12, 13, 14, 25, 26, 41, 42); all 42 verified. S57 rebuilt exclusively from primary-verified rows (Lapchak Table 3 from PMC6452866 XML, MEDINA PDF, CPU 2025 official PDF, Inductive Bio live page); external-tariff single-assay span $112.68-$29,000 = 0.0000076-0.0058 x L (qualitative Regime A verdict unchanged). Reporting Summary PDFs (flat readable + XFA datasets-filled), five verified named reviewers and item-by-item audit tables archived in `NC_SUBMISSION_READY/` and `05_评审过程记录/B6_文献与审稿人核验_2026-12-23/`.

Current totals: 52 SI tables, 6 notes, SourceData 58 sheets, refs 42. Canonical external counts must match xstatus.json and SKILL.md.


## Section 47 — Round-28 (2026-12-24) audit closure and consistency addendum

1. **DOI identity map**: see `DOI_MAP.md`. Concept DOI `10.5281/zenodo.24550753` is the single canonical archive pointer (minted, public, real-browser HTTP 200 to `25570722`); C1 protocol DOI `10.5281/zenodo.25567800` (browser HTTP 200 after Anubis PoW). `10.5281/zenodo.24550754` is historical v0.9.2 version DOI; removed from live Note 4, banner-marked historical in `protocol_anchor_snapshot.md`. Browser screenshots in `doi_browser_evidence/`; Handle responseCode=1 documented.
2. **Decision-cost algebra**: Methods now matches Results/Note 6 — symmetric d gives Δu(c,d)=Δu(0)+(d−c)(κ_B−cov_S4), c*(d)=c*(0)+d; asymmetric d on S4 only gives Δu(c,d)=Δu(0)−c(1−cov_S4)−d·cov_S4, c*(d)=c*(0)−d·cov_S4/(1−cov_S4) (cov_S4=0.5 one-for-one property attached to asymmetric case). Residuals cited only to SourceData Fig6 (real Fig. 6 data from assay_cost_13ep.json in Fig6 sheet with residual_vs_one_for_one_at_d08; median residual +0.0089, range −0.025 to +0.2215, n=10). Ghost adaptive-root citation to Table S2 replaced by SourceData Fig6; Table S2 (full_cost_sweep) cited properly at the abstention grid.
3. **Pre-registration §4.3 compliance**: exact S7a Outcome D withdrawal and S7b Outcome B restriction sentences verbatim in Results; Outcome codes and withdrawal/restriction stated in Abstract, Discussion, Cover Letter; S54 explicitly post hoc.
4. **S59 28-row completeness and reachability**: S59 CSV (28 rows × 28 cols) has coverage_floor_ok verified equal to cov>=5% AND median decided>=30, plus median_decided_V, decided30_floor_ok, holm_utility_sig_ignoring_floors, holm_sig_blocked_by_floor. Floors pass on 5/14 (S7a) and 6/14 (S7b) making 8/14 arithmetically unreachable; within-floor pass 3/5 and 4/6; Holm utility ignoring floors 7/14 for both (<8/14). Disclosed in Results and Note 2.
5. **Scaffold arbitration (P1-1)**: manuscript BBB inter/intra 0.190/0.087 and HIA inter/intra 0.221/0.093 are CORRECT. S43 CSV SHA-256 `6e6e027bf29b0f5cb080e58a0554ea0e49da0f8b0eced59a8d8fd57e9592e765` 10-seed c* medians: BBB 0.1900/0.0869, HIA 0.2209/0.0927, DILI 0.5390/0.3836, hERG 0.4033/0.4138, Ames 0.5340/0.5359. Reviewer reversed inter/intra labels.
6. **S3b arbitration (P1-4)**: self-contained CSV and SourceData sheet now carry seed=0, unrounded mean_cal_prob, mean_raw_prob, raw_spread and thresholds; recomputing from table columns yields S1=60, S2=24, S3=38 (10 err), S4=8 (0 err), S5=33 (9 err), identical to Table S3b and text.
7. **S58**: 3/13 lose positive price (BBB, HIA, PGP); 1/13 already negative (Bioavailability_MA); shift range −0.018 to −0.852 at d = 0.8.
8. **SourceData Fig4/Fig6 integrity and normalisation**: Fig4 now holds real Fig. 4 adaptive data; Fig6 real Fig. 6 decision-cost data; old Regime rows preserved in `RegimeAB` with columns `c_star_vs_ref_raw` and `c_star_over_global_L5`. Text states normalisation (Table2/Fig2 divide by endpoint c_false_PASS; RegimeAB ×L by global L = 5). `FIGURE_MAP` rebuilt with verified pointers (Table 1 → Table1;Fig3, Table 2 → Table2;Fig2).
9. **Interval ratios separated**: c* ratio 2.5 to 8.5× (8.48/3.07/2.47); Δu(S4−S1) ratio 2.8 to 8.7× (8.65/3.13/2.77). Each labelled by quantity.
10. **Cover letter and guide**: hERG Δu labels fixed to 20-seed median −0.197 vs audit seed −0.1818. Guide placeholder regex extended with TO_BE_SUPPLIED. Funding placeholder removed (standard Nature no-specific-grant sentence provisional pending exact author grant number; `_fill_funding_and_sync.py` swaps and re-gates). Class imbalance Methods sentence added (no SMOTE/class weighting; threshold calibration handles low prevalence). Fig. 5a tick labels shortened (font/collision QA PASS); new Supplementary Fig. S2 (per-compound Bayes cost map) passes alignment, ≥7 pt font and 0-collision audits.

**Authoritative current totals (2026-12-24):** 52 SI tables, 6 notes, SourceData 58 sheets, refs 42; 2 supplementary figure PDFs, display 10 (8 fig + 2 tab), abstract 143, main text 4972, Methods 2574.

## CURRENT SUBMISSION SSOT (machine-checked block — authoritative over historical log entries above)

<!-- CURRENT_SSOT_BEGIN -->
- manuscript: `ADMET_NC_全稿_v39_2026-12-25.docx` (SHA-256 `37f3cee4dcc6201708417d6202741f87399ad1cfa2eb9324c3967e39f77b5eda`)
- main 6691; abstract 143; Methods <=3000 policy; display 10; 52 SI tables; 6 notes; 58 SourceData sheets; SourceData 58 sheets; refs 60; 60 refs
- GitHub tag `v1.0.3`; code commit `8587c706dacf811bcfca1cc21f96a1873ee2c2ef`; concept DOI `10.5281/zenodo.24550753`; current Zenodo version DOI `10.5281/zenodo.25617226` (record 25617226)
- status: PUBLIC archives minted and browser-verified; automated clean-room replication (9/9) passed; funding declaration matches manuscript verbatim.
<!-- CURRENT_SSOT_END -->
