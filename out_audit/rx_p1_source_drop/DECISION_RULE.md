# P1-1 source-drop-and-revote — decision rule (written BEFORE running)

Goal: test whether a genuine source-level denial rule shows selectivity on the
three primary endpoints at the audit seed.

Construction:
- Sources: rf_morgan2048, rf_maccs167, ridge_desc (calibrated probabilities p_i).
- For each compound, spread = max(p_i) - min(p_i).
- S4drop = drop the single source farthest from the median of the three, then
  re-vote on the remaining two using the same majority rule and the same three
  S4 guards.
- Comparator: S1 naive majority on all three sources, identical test set.
- Price: reference tuple (5,1,0.5), c on the same grid as S4 vs S1.

Preregistered verdict rule (do not change after seeing results):
1. If c*(S4drop - S1) > c*(S4 - S1) at the audit seed on >=2 of 3 endpoints,
   AND the decided-set error rate of S4drop is lower than S1 on those endpoints,
   then source-level denial shows selectivity -> title object is operationally
   real and the paper gains a positive result.
2. If c*(S4drop - S1) <= c*(S4 - S1) on all 3 endpoints, no source-level denial
   selectivity is detectable -> negative result upgraded to a mechanism-class
   statement and the title must be revised to priced abstention.
3. Mixed: report per endpoint; keep title only if 2+ satisfy rule 1.

No endpoint substitution, no threshold re-tuning, no seed switching.
