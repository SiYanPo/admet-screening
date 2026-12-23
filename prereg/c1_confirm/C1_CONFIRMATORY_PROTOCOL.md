# Pre-registration protocol: out-of-family confirmatory test of non-nested source admission (S7a / S7b)

- Protocol ID: `C1-CONF-TOX14-20261223-v1`
- Author: Yanpo Si (ORCID: 0009-0004-6564-4760; Henan University of Traditional Chinese Medicine)
- Frozen on: 2026-12-23, before any model, calibrator, prediction or utility has been computed on the sealed confirmatory splits below.
- Companion authoritative anchor receipt: `ANCHOR_RECEIPT.json` and `PROTOCOL_SHA256.txt` (created after this file's SHA-256 is fixed; **this file is never edited after freezing**).

## 1. Epistemic status and relationship to prior work (explicit non-HARKing boundary)

Two admission variants—**S7a** (per-compound outlier drop) and **S7b** (endpoint-level worst-source drop)—were previously evaluated **post hoc** on 13 TDC ADMET endpoints (SourceData S54, 57 endpoint-seed runs; Fig. 7). Those 13-endpoint results were already inspected when this protocol was written and **cannot** themselves become prospective evidence.

This protocol defines a **prospective, out-of-family confirmatory test** on **14 binary toxicity endpoints** disjoint in task family from the 13 development endpoints: all 12 Tox21 assays (nuclear-receptor and stress-response panels) plus ClinTox (clinical toxicity) and Skin_Reaction.

Prior exposure disclosure: single-model AUCs of an 8-descriptor RandomForest have previously been reported on differently partitioned versions of these toxicity datasets (Tables S35 and S37; S37 used a random 80/20 split on the MoleculeNet matrix, S35 used the TDC CSV split). Those analyses did **not** run multi-source calibration, S3/S4/S7a/S7b admission, abstention or utility comparisons. For the **sealed scaffold-disjoint partitions below**, only row counts, class counts, scaffold counts and file SHA-256 hashes were inspected before freezing. The execution code was smoke-tested **only on development hERG** (seeds 0 and 1), where its S7a/S7b/S4 outputs matched S54 exactly on `cov_S3`, `cov_2d`, `n_only_2d` and `n_only_S3`.

## 2. Frozen code identity and data seals

- Frozen execution script: `tools/rx_c1_prereg_confirm.py`
- Script SHA-256: `52e8a9011c559539838e1e6ec14dd8718e5185b3c083ed50f8e2c07dbd0a4b54`
- Dataset manifest: `prereg/c1_confirm/DATASET_MANIFEST.csv`
- Manifest SHA-256: `bf23d6306a6c0070f089b6138d2a87ec6a451c93a8d1f8eb8ba982e133f67245`
- Canonical endpoint set (exact strings; `ep_idx` is the row index below):

| ep_idx | Endpoint | N | n_train_val | n_test | pos_train | pos_test | split CSV SHA-256 |
|---:|---|---:|---:|---:|---:|---:|---|
| 0 | ClinTox | 1454 | 1163 | 291 | 76 | 23 | `2825b03cd07d2d8c54d4ec1aada3364b5764ae6edade5d1ddefcd0c5030955c6` |
| 1 | Skin_Reaction | 404 | 323 | 81 | 220 | 54 | `393e84ccee4441cdc14219a596d76720f88605194ed9cf8feb9d2d3c32fbc951` |
| 2 | Tox21_NR-AR | 7258 | 5806 | 1452 | 272 | 36 | `43b26e24a24cd0cae6e1a54f88a1af4f3ac4af58ef53db8140f697fb1871db7d` |
| 3 | Tox21_NR-AR-LBD | 6751 | 5401 | 1350 | 201 | 36 | `de6ca9a8f5433317b0fbbe2aabafcf3eb286bc531a6141c5579235e48d5bbff6` |
| 4 | Tox21_NR-AhR | 6542 | 5234 | 1308 | 666 | 102 | `e35fa59af0489869452603cd6fe657c104c8510620a1e683fd1f4115815bcd4b` |
| 5 | Tox21_NR-Aromatase | 5815 | 4652 | 1163 | 246 | 54 | `56d02977f337d72a28fc216f8478fea5f0399615eff06c30f656cca3068844a5` |
| 6 | Tox21_NR-ER | 6186 | 4949 | 1237 | 676 | 115 | `3b2755b76c54f269458333d32e0272f871cffc9ebbacc337643a0f5e300dce09` |
| 7 | Tox21_NR-ER-LBD | 6948 | 5558 | 1390 | 311 | 38 | `516a168303126fc8d69326e721cc4c4291739af95b21aab0ad10d142e5c8ac0b` |
| 8 | Tox21_NR-PPAR-gamma | 6443 | 5154 | 1289 | 136 | 50 | `557b55a2818baceb3fb5722a11422dca18d63249e295a362c8f9cbfc29e6d617` |
| 9 | Tox21_SR-ARE | 5825 | 4660 | 1165 | 772 | 170 | `8d7bdb269ffcf9e72795974e85fe84b19cb301e6c84cf3895f5cec4b4fd0bb43` |
| 10 | Tox21_SR-ATAD5 | 7065 | 5652 | 1413 | 219 | 45 | `31bb13a98e71af6d2e269a52a531d94761a696e7f55823546bd1ed6767be10a4` |
| 11 | Tox21_SR-HSE | 6460 | 5168 | 1292 | 293 | 79 | `98133f2e875e65701e1fa8efd2167b6e533fba5cadd437456b9f7e33655caa32` |
| 12 | Tox21_SR-MMP | 5804 | 4643 | 1161 | 781 | 137 | `deb0918b2f77a7e21efad88eff5e4e00fe0145aa5dd11b7882bd4cec6275b3be` |
| 13 | Tox21_SR-p53 | 6767 | 5414 | 1353 | 333 | 90 | `4a41fc589e79e16ab582f313fbdf9b5d72117a071a0250d919dba29321056a95` |

### Split construction (already executed deterministically to produce the sealed CSVs above; zero scaffold or SMILES overlap between train_val and test)

1. Invalid SMILES are skipped; remaining labels are cast to integer 0/1. Molecules are canonicalised with RDKit (`Chem.MolToSmiles(mol, canonical=True)`); duplicate canonical SMILES within an endpoint are deduplicated by keeping the first record after sorting by `(str(smiles), Y)` from the source table.
2. Murcko scaffold = `MurckoScaffold.MurckoScaffoldSmiles(mol=m)`; if empty (acyclic molecule), group key = `"ACYCLIC:" + canonical_smiles`.
3. Scaffold groups are ordered by key `(-len(group_members), SHA256_hex("20261223|" + group_key))` (i.e., larger scaffolds fill train first; ties broken by SHA-256 with fixed salt `20261223`).
4. With `N` unique molecules and `cutoff = int(round(0.8 * N))`, iterate groups in that order: if current `len(train) < cutoff`, append the whole group to `train_val`, otherwise append the whole group to `test`.
5. Rows inside each partition are sorted by canonical SMILES and saved as `split_<Endpoint>.csv` with UTF-8 (no BOM) and LF line endings (`lineterminator='\n'`). Any hash mismatch at runtime aborts execution.

## 3. Frozen modelling and decision rules (identical core to S54)

- Internal fit/calibration partition: from `train_val` (ordered by canonical SMILES), `idx = np.random.default_rng(0).permutation(len(train_val))`, `cut = int(0.8 * len(train_val))`; first `cut` indices form fit (`f`), remainder calibration (`c`). This permutation is fixed across seeds; seeds `s` in `{0,1,...,19}` (20 seeds per endpoint) set forest `random_state=s`.
- Three sources (exact order in matrices `names = ["rf_morgan", "ridge_desc", "rf_maccs"]`):
  - `rf_morgan`: `RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=1)` on Morgan radius-2 2048-bit bit vectors (`RK.fp_morgan`).
  - `rf_maccs`: `RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=1)` on MACCS 167-bit vectors (`RK.fp_maccs`).
  - `ridge_desc`: `RidgeClassifier(alpha=1.0)` on `StandardScaler().fit_transform` of `RK.desc_vec` descriptor vectors; raw probability score = logistic sigmoid `1/(1+exp(-decision_function))`.
- Calibration: per-source `IsotonicRegression(out_of_bounds="clip").fit(pc[k], y_cal)`; calibrated matrix `Q` is mean over sources.
- Cost triple for all 14 toxicity endpoints: `(costs[0], costs[1]) = (5.0, 1.0)` and base abstention parameter `0.5`. In utility accounting: cost of abstaining (`~d`) is the price `c` being evaluated; cost of `y==1, pred==0` (missed toxicity) is `5.0`; cost of `y==0, pred==1` (false alarm) is `1.0`; correct decision costs `0`.
- `pick_threshold(prob_cal, y_cal, target_risk=0.15)` (verbatim `RK.pick_threshold`): scan `t` in `np.linspace(0.05, 0.95, 19)`; eligible thresholds have `keep.sum() >= max(10, 0.2*len(prob_cal))` where `keep = prob_cal >= t`; among eligible thresholds with decided-set classification error rate `(pred[keep] != y_cal[keep]).mean() <= 0.15` (predictions `prob_cal >= 0.5`), pick the `t` maximising coverage `cov` (`best` starts `(0.0, None)`, strict `cov > best[0]`); if none qualifies return `0.5`.
- Comparators:
  - **S1 naive majority**: `maj = (sum_j 1[P_raw,j >= 0.5] >= 1.5)`, `pred = maj`, `d = True` for all compounds.
  - **S3 calibration-targeted abstention**: score `mean_pc = Q.mean(axis=1)`, `thr` from `pick_threshold` on calibration `mean_pc`; `d3 = mean_pc >= thr`, `pred3 = (mean_pc >= 0.5)`. (`thr` is the abstention boundary directly on `mean_pc`, matching the frozen primary pipeline.)
  - **S4 full admission**: `d4 = d3 & (max_Tanimoto_to_fit >= 0.35) & (raw_spread <= 0.30)` (since `disagree = spread > 0.30`, `in_ad = ad_sim >= 0.35`), `pred4 = (mean_pc >= 0.5)`. Tanimoto on Morgan 2048-bit vectors is dot/(sum_i+sum_j−dot+1e-9), maximum over fit molecules (`k=1` max).
- **S7a (per-compound outlier drop)**:
  - When `raw_spread = max_j P_raw - min_j P_raw > 0.30` on a compound, drop source `j* = argmax_j |Q_j - mean_{t != j} Q_t|` (`np.argmax`, ties → lowest index in `names`), aggregate score `m` = mean of the two remaining calibrated probabilities; otherwise `m = Q.mean(axis=1)`. The **same rule** (using calibration `P_raw_cal` and `Q_cal`) is applied to the calibration set to compute `m_cal_a` and re-derive `thr_a = pick_threshold(m_cal_a, y_cal, 0.15)`. On test: `d7a = m_te_a >= thr_a`, `pred7a = (m_te_a >= 0.5)`. S7a does **not** apply the AD or spread abstention veto of S4; it re-votes on the admitted two-source subset.
- **S7b (endpoint-level worst-source drop)**:
  - Compute raw-source calibration AUC `aucs[k] = roc_auc_score(y_cal, pc[k])` (uncalibrated `pc` as in S54); drop `worst = min(names, key=lambda k: aucs[k])` (first minimum in `names` order on ties), keeping the other two sources globally for the endpoint. Score `m` = mean of the two remaining calibrated probabilities. Re-derive `thr_b = pick_threshold(m_cal_b, y_cal, 0.15)` on calibration. On test: `d7b = m_te_b >= thr_b`, `pred7b = (m_te_b >= 0.5)`.
- Linear c* (secondary descriptive only): `utility(c) = -mean(cost(c))`; fit `np.polyfit(GRID, du, 1)` on `GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]` for `du = utility_new - utility_ref`; root `c* = -a/b` if `|b| > 1e-9` else undefined (`None`).

## 4. Primary confirmatory hypotheses, estimands and decision rules

### 4.1 Co-primary claim H_utility: net utility superiority over S3 at the inherited reference price c = 0.10

`c = 0.10` is inherited verbatim from the frozen C1 script column `du_vs_S3_at_010` (index 2 of GRID); it is not chosen from confirmatory results.

- For compound `i` and seed `s`, define per-compound utility difference `delta_{i,s} = u_{V,i,s}(0.10) - u_{S3,i,s}(0.10)` (positive = better than S3). Average over the 20 seeds for each compound: `d_i = (1/20) * sum_s delta_{i,s}`. **Compound is the independent inferential unit** (20 seeds are Monte Carlo replicates of the learners and are averaged within compound, not counted as independent observations).
- Point estimate `G(ep, V) = mean_i(d_i)`. Positive `G` means S7 outperforms S3 in net utility at abstention price 0.10.
- Non-parametric compound bootstrap, `B = 4000`: seed `rng = np.random.default_rng(20261223 + 100*ep_idx + v_idx)` where `v_idx = 0` for S7a and `v_idx = 1` for S7b; draw in 20 batches of `200` via `rng.integers(0, n, size=(200, n))`, compute sample means of `d`; 95% percentile CI = `np.percentile(boots, [2.5, 97.5])`.
- Raw two-sided p-value with continuity correction:
  `p_raw = min(1.0, 2.0 * min((count(boots <= 0) + 1)/4001, (count(boots >= 0) + 1)/4001))`.
  Minimum attainable `p_raw` is `2/4001 = 0.0004999`, below the Holm step-1 threshold `0.05/28 = 0.001786`.
- Multiplicity: **one single Holm–Bonferroni family across all 28 tests** (14 endpoints × 2 variants), two-sided family-wise `alpha = 0.05`, monotone step-down adjusted p (`p_holm_28`).
- Endpoint-level pass `H_utility(ep, V)` requires **all three**:
  1. `p_holm_28 <= 0.05` and `G(ep, V) > 0`;
  2. median-over-seeds test coverage `median(cov_V) >= 0.05`;
  3. median-over-seeds decided count `median(cov_V * n_test) >= 30` (non-trivial decided set floor).
  (In code these two floor conditions are stored under field `risk_floor_ok`.)
- Global confirmatory claim **`H_utility_V` is supported iff at least 8 of 14 endpoints pass `H_utility(ep, V)`** (strict majority). If 1–7 pass, the pre-registered label is **partial / endpoint-specific**, never majority superiority.

### 4.2 Co-primary claim H_struct: score-driven non-nesting at S3's frozen threshold

Motivation: re-deriving S7's threshold changes `thr`, which by itself can produce two-sided mask differences even without voting-set change. To isolate **pure score/voting-set change**, we additionally apply **S3's own frozen threshold `thr_S3`** to S7's aggregated score `m_te`: `dec_fixed = (m_te_V >= thr_S3)` and compare against `d3`.

- Per seed: `a = count(dec_fixed & ~d3)` (`n_only_2d_fixed_thr`, newly decided by score change), `b = count(d3 & ~dec_fixed)` (`n_only_S3_fixed_thr`, newly abstained by score change).
- A seed passes fixed-threshold non-nesting iff **`a >= 3` and `b >= 3`**.
- Endpoint `H_struct(ep, V)` passes iff the seed pass rate is **>= 0.5 (at least 10 of 20 seeds)**.
- Global confirmatory claim **`H_struct_V` is supported iff at least 8 of 14 endpoints pass `H_struct(ep, V)`**.

### 4.3 Pre-committed outcome codes and mandatory manuscript wording

For each variant `V` independently, code outcome from `(H_utility_V, H_struct_V)`:

- **Outcome A (`True, True`)**: variant supported on both utility and fixed-threshold non-nesting. Permitted claim: *"In a pre-registered out-of-family confirmatory test on 14 toxicity endpoints (protocol DOI <protocol DOI>), S7x confirmed both score-driven non-nesting relative to S3 and net utility superiority at c_abstain = 0.10 on a majority of endpoints."*
- **Outcome B (`False, True`)**: structural non-nesting supported, utility superiority not majority-confirmed. Mandatory claim: *"S7x changed voting decisions non-nestedly beyond threshold re-tuning in the pre-registered toxicity test, but did not achieve net utility superiority over S3 on a majority of endpoints; the development-stage utility/price upgrade is therefore restricted accordingly."*
- **Outcome C (`True, False`)**: utility gain supported on a majority, fixed-threshold non-nesting not majority-supported. Mandatory claim: *"S7x achieved net utility gains over S3 on a majority of toxicity endpoints, but gains arose predominantly through threshold/guard re-tuning rather than score-driven non-nesting at S3's fixed threshold."*
- **Outcome D (`False, False`)**: both co-primary claims fail. Mandatory claim: *"Neither score-driven non-nesting nor majority net utility superiority over S3 was confirmed for S7x in the pre-registered out-of-family test; S7a/S7b findings are retained only as post-hoc development observations (S54) and the upgraded 'admission prices discrimination' narrative is withdrawn."*

Under all outcomes A–D, Table S59, SourceData `S59_C1_PREREG` and Supplementary Note 2 report **all 14 endpoints × 2 variants**, exact pass counts, failure floors and outcome codes without selective omission. Abstract, Results, Discussion and cover letter must state Outcome A–D explicitly; on Outcome D or on utility-failure Outcome B the cover letter and abstract claims derived from post-hoc S54 must be weakened or removed per the wording above. S4's nested status on S54 is not re-tested here and is unchanged.

## 5. Secondary descriptive outputs (not confirmatory; no inferential selection allowed)

Re-thresholded `n_only_2d`/`n_only_S3`, `cov_2d` vs `cov_S3` (original S54 gate), median `du_vs_S3_at_010`, median `c_star_vs_S3` and `c_star_vs_S1` over the 20 seeds (plus available per-seed range), S4 per-seed summary, and S7b `worst_source` frequencies.

## 6. Execution integrity, blinding and stopping rule

1. Single fixed design: 14 endpoints × 20 seeds = 280 endpoint-seed model fits; `B=4000` utility bootstrap. **Fixed n, one unblinding, no sample-size top-up, no seed top-up, no endpoint replacement, no re-splitting.**
2. Machine-enforced pre-execution gate (`check_anchors_and_hashes`): the script aborts before training unless `prereg/c1_confirm/ANCHOR_RECEIPT.json` exists, matches the current SHA-256 of this protocol file and the script file, has `zenodo_protocol_doi_verified: true` with a non-empty `zenodo_protocol_doi`, and points to an existing RFC3161 `.tsr` token file. All 14 split CSVs are SHA-256 checked against `DATASET_MANIFEST.csv`.
3. Progress-only stdout: during the confirmatory run the script prints only `progress: k/14 endpoints complete` and elapsed seconds—**no coverages, utilities, p-values or c* values are printed until all 14 endpoints finish** and `c1_confirmatory_result.json` is written. Only then is the verdict dictionary printed.
4. If the process fails for infrastructure reasons before any metric is written to disk, restarting the **unmodified** script (hash-verified) is permitted and must be logged in `ANCHOR_RECEIPT.json` (`restart_log`). Any edit to the script, protocol, split CSVs or analysis rules after confirmatory run start is a protocol amendment and must be labelled post-execution deviation; it cannot be called confirmatory.
5. Seed determinism: all learner seeds (0–19), fit/cal split seed (0), bootstrap seeds (`20261223 + 100*ep_idx + v_idx`) are fixed above. Parallel worker count (default 4) does not affect per-endpoint RNG state because RNGs are instantiated inside each `(ep_idx, v_idx)` unit.

## 7. Pinned software environment

- Python `3.11.9`; NumPy `2.4.6`; scikit-learn `1.9.1`; SciPy `1.17.1`; pandas `3.1.2`; RDKit `2026.09.2` (execution venv `D:/WorkBuddy/_venv_adm2/.venv`).
- `run_keystone.py` SHA-256: `a887c2b536444068e88f4f0f7e0af2ee27a565444ad6b17cb3d51a283545d7fd` (repo root module providing `fp_morgan`, `fp_maccs`, `desc_vec`, `pick_threshold`, `strategies`, `AD_THRESHOLD=0.35`).

## 8. Timestamp and public registration anchors (stored externally in ANCHOR_RECEIPT.json)

Before running: (1) SHA-256 of this file written to `PROTOCOL_SHA256.txt`; (2) RFC3161 timestamp query over this file's digest submitted to FreeTSA (`https://freetsa.org/tsr`) and verified with OpenSSL; (3) public GitHub commit and Release on `SiYanPo/admet-screening` (Zenodo GitHub integration) so that Zenodo mints a **pre-execution protocol version DOI** under concept DOI `10.5281/zenodo.24550753`. All anchor values (timestamps, serial numbers, commit hash, tag, DOI, record URL, HTTP 200 verification results) are recorded in `ANCHOR_RECEIPT.json` and subsequently reported in Supplementary Note 2 and Table S59.
