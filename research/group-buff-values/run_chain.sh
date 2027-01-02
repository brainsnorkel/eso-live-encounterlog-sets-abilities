#!/usr/bin/env bash
# The survey's steps after the scan, in order, as the paper's section 8 lists them.
# Reports a script prints go to out/<name>.txt; a script that writes its own report logs to logs/.
set -u
cd "$(dirname "$0")"
step() {  # step <script> <stdout file> [args...]
  local s="$1" o="$2"; shift 2
  local t0=$(date +%s)
  if python -X utf8 "$s" "$@" > "$o" 2> "logs/${s%.py}.err"; then
    echo "ok   $s $(( $(date +%s) - t0 )) s"
  else
    echo "FAIL $s (see logs/${s%.py}.err)"; tail -5 "logs/${s%.py}.err"; exit 1
  fi
}
step build_pairs.py logs/build_pairs.log
step standard.py logs/standard.log
step build_critpairs.py logs/build_critpairs.log
step zen_scan.py logs/zen_scan.log
step zen_count.py out/zen_count.txt
step effects.py out/effects.txt
step critmult.py out/critmult.txt
step statpairs.py out/statpairs.txt
step critrate.py out/critrate.txt
step armour_model.py out/armour_model.txt
step armour_buckets.py out/armour_buckets.txt "Minor Breach" "Major Breach" "Crusher" "Roar of Alkosh" "Exploitation"
step reach.py out/reach.txt
step horn.py out/horn.txt
step provided.py out/provided.txt
step uplift.py out/uplift.txt
step checks.py out/checks.txt
step brought.py logs/brought.log
step roles_all.py logs/roles_all.log
step snapshot.py out/snapshot.txt
step sister_by_version.py logs/sister_by_version.log
step patched_check.py out/patched_check.txt
step id_census.py out/id_census.txt
step instances_all.py out/instances_all.txt 16
step cast_groups.py out/cast_groups.txt
# knife_scan.py reads the raw logs only: its output is v0.6's own, copied
step knife_join.py logs/knife_join.log
step status_knife.py logs/status_knife.log
step knife_gaps.py logs/knife_gaps.log
step knife_gaps_check.py logs/knife_gaps_check.log
step wild_adaptation.py logs/wild_adaptation.log
# glyphic_pulses.py reads the raw logs only: its output is v0.6's own, copied
step glyphic_strength.py logs/glyphic_strength.log
step glyphic_checks.py logs/glyphic_checks.log
step make_tables.py logs/make_tables.log
echo "chain done"
