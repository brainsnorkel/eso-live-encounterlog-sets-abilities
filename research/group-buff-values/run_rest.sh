#!/usr/bin/env bash
# The probes and the Above and Beyond scripts whose figures the paper types (run_chain.sh makes the rest).
set -u
cd "$(dirname "$0")"
for p in review_c/a1_statpairs review_c/c1_uplift_joint review_d/d1_corpus review_d/d2_more review_b/r4_crit_model review_b/r5_ranking review_b/r6_abilities formula/crit_by_holder formula/paper_v041_numbers formula/cap_model_aab; do
  t0=$(date +%s)
  if python -X utf8 "$p.py" > "$p.txt" 2> "$p.err"; then echo "ok   $p $(( $(date +%s) - t0 )) s"; else echo "FAIL $p"; tail -5 "$p.err"; fi
done
echo "rest done"
