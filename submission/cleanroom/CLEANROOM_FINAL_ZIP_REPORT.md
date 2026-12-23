# Clean-room isolated-environment computational reproduction (2026-12-23T18:13:53.077493+00:00)

- Python: `3.11.9` in fresh venv `D:\WorkBuddy\_cleanroom_r28\venv\Scripts\python.exe` (no repository code on path).
- Package source SHA-256: `fab3fa5518e8ca21ce8b9d0cdff64d5aaa58dc1773ee9cd131729235703043ad` (zip CRC integrity test: **True**, 595 entries); zip CRC test: `None`
- Result: **9/9 checks passed** (`all_passed=True`).

| Check | Result | Detail |
|---|---|---|
| exactly one manuscript docx and no funding placeholder | PASS | ADMET_NC_全稿_v38_2026-12-24.docx |
| Table 1 coverage/risk/AUC medians derived from per-seed SourceData | PASS | hERG/S1 naive: cov 1.000~1.0, risk 0.174~0.174; hERG/S3 calibration-targeted: cov 0.553~0.553, risk 0.074~0.074; hERG/S4 admission: cov 0.182~0.182, risk 0.103~0.103; DILI/S1 naive: cov 1.000~1.0, risk 0.167~0.167 (total rows checked 9) |
| Proposition 1 closed-form c* from per-seed u & coverage reproduces Table 2 | PASS | hERG: recomputed seed c*=0.2602 vs docx 0.26, compound c*=0.2778 vs 0.278 / DILI: recomputed seed c*=0.5150 vs docx 0.515, compound c*=0.4940 vs 0.494 / BBB_Martins: recomputed seed c*=0.1555 vs docx 0.156, compound c*=0.1544 vs 0.154 |
| S43 260-row identity & 0.190/0.087 & 0.221/0.093 medians | PASS | max identity residual=9.47e-05, inter>intra 8/13, BBB inter/intra=0.1900/0.0869, HIA=0.2209/0.0927, sha256=6e6e027bf29b0f5c |
| S59 all 28 rows present; Holm-28 & pass flags & Outcome codes independently reproduced | PASS | max/p_holm_recomputed - stored/=5.00e-05; S7a U=3/14 (floor 5/14, within 3/5, no-floor 7/14) outcome D; S7b U=4/14 (floor 6/14, within 4/6, no-floor 7/14) outcome B |
| Protocol §4.3 S7a withdrawal and S7b restriction verbatim in manuscript docx | PASS | withdrawal=True, S7b restriction=True |
| S3b self-contained CSV reproduces 60/24/38/8/33 and S3/S4 masks from table columns | PASS | decided sums={'S1': 60, 'S2': 24, 'S3': 38, 'S4': 8, 'S5': 33}, errors={'S1': 25, 'S2': 10, 'S3': 10, 'S4': 0, 'S5': 9}, S3 recomputed from prob>=thr matches=True, S4 recomputed from prob/AD/spread matches=True |
| S58 asymmetric formula and 3 lost positive + 1 already negative | PASS | max shift formula err=0.00005, lost positive=3, already non-positive=1 |
| Per-compound Bayes cost map: deferral share 98.96-100% across verified D3 tariffs (model share <=1.0417%) | PASS | {'hERG': {'match_err_usd': 2.48, 'defer_share_at_low_usd': 1.0, 'defer_share_at_high_usd': 1.0}, 'DILI': {'match_err_usd': 2.49, 'defer_share_at_low_usd': 0.989583, 'defer_share_at_high_usd': 0.989583}, 'BBB_Martins': {'match_err_usd': 2.5, 'defer_share_at_low_usd': 1.0, 'defer_share_at_high_usd': 0.990148}} |
