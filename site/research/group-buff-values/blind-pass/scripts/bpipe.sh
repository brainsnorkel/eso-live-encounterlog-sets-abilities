#!/bin/bash
# The blind pass (issue #344, method v3), from the logs to the fixed list, for one set of logs.
# Every analysis choice is in the scripts. W, FW, TH and MEM (Usage, below) are run settings, the caller's or the
# defaults here (16, 8, 2, 8), recorded in the ledger's args. W changes only the speed. FW and MEM change no
# number (bjob.py records both in the job json's "rule", so they change result_<set>.json's provenance hash). TH,
# the BLAS threads of bfit's workers and of bjob, changes the fits' numbers in their last digits, more in
# ill-conditioned rows (LAPACK's factorisations and inverses depend on the thread count; matrix products do not),
# so the confirm run uses the dev run's TH.
# Logs: read from the folder the environment variable BLIND_SPLITS names (bmanifest.py, bnames.py and brun.py read
# it at run time; there is no default; a relative path is taken from this folder, where bpipe.sh runs). The
# folder's path goes into no output file, ledger line or console line: the scripts name a log by its file name,
# and a scan's or the names pass's .err file has the log's path cut to its file name.
# Stops before the ledger start line (exit 2: no ledger line, nothing deleted, no stage run), in this order:
#   - the set is not dev or confirm (the usage line);
#   - on the confirm set, result_confirm.json exists, as a file or anything else (a folder, a link): the confirm
#     run is made once. A confirm run that stopped before its result may be started again from the start; the
#     ledger keeps every start line;
#   - BLIND_SPLITS is unset, empty or not a directory (the message names the variable, never its value);
#   - W, FW, TH or MEM is not a whole number, or W, FW or TH is under 1 (the message names the setting);
#   - bpass.py's KS breaks the rule under Draws, below.
# Ledger (ledger.jsonl beside the scripts, bledger.py): the run's start (its id, its arguments, every hash, the
# environment as bledger.start_info gives it, which leaves BLIND_SPLITS out); a line for each stage that ends with
# exit code 0 (on a confirm run the freeze check before each stage writes no line of its own); in the result
# stage, before that stage's own line, bresult.py's "write" line (stage "result"; outcome and "result_sha256":
# result_<set>.json's SHA-256; "replaced": the SHA-256 of the result_<set>.json it replaced, null when there was
# none); and the run's end: "ok" with result_<set>.json's SHA-256 and the run's arguments, or the stage it stopped
# in (every command is a named stage, the freeze checks and the deletions too): "failed rc=<code>" (a command
# failed), or "aborted by SIG<name> rc=<code>" / "aborted by signal <n> rc=<code>" (Ctrl+C, a closed window, a
# kill). A run killed with no chance to record it (kill -9, a power cut) leaves a start line with no end line; the
# set's next start lists it as unfinished.
# Frozen code: first a check of every file bledger.hashes() covers (the scripts, manifest.json, and the frozen
# copies of the paper's watch.py and out/effects.csv in frozen/, which bcompare.py reads once frozen.json exists;
# not the paper's own files, which nothing blind reads; a file that cannot be read differs), and of the python,
# numpy and pandas versions, against frozen.json (bledger.py freeze confirm). The confirm set runs only if
# everything matches, checked again before every stage and before the end line; a dev run reports any difference
# and goes on.
# Bytecode: before anything runs, PYTHONPYCACHEPREFIX is unset (python reads bytecode only from the __pycache__
# beside each source) and PYTHONDONTWRITEBYTECODE=1. The stage "clean bytecode", after the freeze check (until
# then only bledger.py runs, as a script that loads no module from here), deletes the scripts' __pycache__, with
# frozen/__pycache__ and the paper's watch.py bytecode (no stage imports either: bcompare.py runs watch.py from
# its bytes); every python runs with -B, so the hashed .py files are the code that runs.
# BLAS threads: OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS are exported as 1 unless the caller set
# them (the ledger's start line records them). At TH (the fourth argument), whatever the caller set: bfit's FW
# workers (bfit sets the three variables before it starts them, and each worker loads numpy afresh:
# multiprocessing's spawn, the start method on Windows), and bjob's own process and its FW workers (bjob sets them
# before numpy loads). At 1 (or the caller's setting): every other process, that is each other stage's own
# process, bfit's included (numpy is loaded before bfit sets TH), and the manifest, names and scan workers.
# Draws: KD decoy draws, fixed here; KS sign-flip draws of each flip, bpass.py's KS (bpass reads exactly draws 0
# to KS-1 of each flip), from "bledger.py ks" before the ledger start. It parses bpass.py as text, with ast, and
# imports nothing from here. It gives n only when bpass.py binds the name KS exactly once, anywhere at any depth,
# and that one binding is a module-level statement "KS = <n>" with a single target, n an int literal (not a bool)
# of at least 1. Each of these is a binding: the name KS stored or deleted (an assignment, a tuple or starred
# target, a for, with or comprehension target, :=, an augmented or annotated assignment, del, a type alias); an
# import bound as KS, and any star import (it may bind KS); a def or class named KS; "except ... as KS"; a match
# capture named KS; a function argument named KS; a type parameter named KS; a global or nonlocal declaration of
# KS. A name bound only at run time (through exec or globals()) is not seen. On anything else, or when bpass.py
# cannot be read or parsed, bpipe.sh stops at once (exit 2, before its ledger start line).
# No stage's own print names an effect, a log or a player, or gives a figure of one effect. The console shows
# counts; figures over all effects (bpass.py's S per category, each null's mean false finds per draw at it, the
# cross-fit S and the null coverage shares; bfit.py's and bjob.py's worst duality gap; bfit.py's range of kernel
# half-width ratios); timings; SHA-256 hashes and the names of the files written; the freeze checks name the files
# that differ. A stage that fails or warns also prints python's traceback or warning, which gives the full paths
# of the scripts' and python's own files (never a log's path or the logs' folder). result_<set>.json's SHA-256 is
# the last line. The release steps are at the end.
# Usage: BLIND_SPLITS=<the logs' folder> bpipe.sh <set: dev|confirm> [scan workers W] [fit and job workers FW]
#        [BLAS threads TH] [memory budget MEM, whole GiB]
# MEM (a whole number of GiB; 0: none): the fits' and refits' memory budget (bfit.py's fifth argument, bjob.py's
# mem=; bipm.Gate): a fit waits while the fits holding would hold more than MEM GiB with it, by bipm.design_bytes'
# estimate, unless none is holding (a fit over MEM runs alone). Each worker's own data and what a job builds
# before its fit (bfit.design) are outside MEM: it bounds the fits' estimates, not the run (release step 4).
set -euo pipefail
unset PYTHONPYCACHEPREFIX
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
SET=${1:-}
case $SET in
  dev|confirm) ;;
  *) echo "usage: BLIND_SPLITS=<the logs' folder> bpipe.sh <set: dev|confirm> [scan workers W]" \
          "[fit and job workers FW] [BLAS threads TH] [memory budget MEM, whole GiB]" >&2
     exit 2 ;;
esac
if [ "$SET" = confirm ] && { [ -e result_confirm.json ] || [ -L result_confirm.json ]; }; then
  echo "result_confirm.json exists: the confirm run is made once (nothing was deleted)" >&2
  exit 2
fi
if [ -z "${BLIND_SPLITS:-}" ] || [ ! -d "$BLIND_SPLITS" ]; then
  echo "BLIND_SPLITS is unset, empty or not a folder: set it to the folder that holds the logs" \
       "(there is no default)" >&2
  exit 2
fi
W=${2:-16}
FW=${3:-8}
TH=${4:-2}
MEM=${5:-8}
for a in "W=$W" "FW=$FW" "TH=$TH" "MEM=$MEM"; do    # whole numbers; W, FW and TH at least 1 (MEM 0: no budget)
  case ${a#*=} in
    ''|*[!0-9]*) echo "${a%%=*} must be a whole number" >&2
                 exit 2 ;;
  esac
  if [ "${a%%=*}" != MEM ] && [ "${a#*=}" -lt 1 ]; then
    echo "${a%%=*} must be at least 1" >&2
    exit 2
  fi
done
KD=9          # decoy draws (bscan.py). Fixed: the twin lags and shadow shifts of all draws come from one random stream
              # per log (seeded by brun.py), so another KD would give every draw other numbers, not only add draws
# KS: sign-flip draws of each flip (bfit.py; bpass.py's KS): signflip, one sign per log; signflip2, one sign per
# player. Both, with the decoys, calibrate S
PY="python -X utf8 -B"
KS=$($PY bledger.py ks) || exit 2     # the rule under Draws, above; bledger.py says why it fails
case $KS in
  ''|*[!0-9]*) echo "bledger.py ks gave no number" >&2
               exit 2 ;;
esac
export OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-1} OMP_NUM_THREADS=${OMP_NUM_THREADS:-1} MKL_NUM_THREADS=${MKL_NUM_THREADS:-1}
ARGS=("W=$W" "FW=$FW" "TH=$TH" "MEM=$MEM" "KD=$KD" "KS=$KS")
STAGE=start
DONE=0
SIG=
BLIND_RUN_ID=$($PY bledger.py start "$SET" pipeline "${ARGS[@]}")
export BLIND_RUN_ID
finish() {    # the EXIT trap: unless the end line is written, record the stage the run stopped in, and how
  local rc=$1 how
  [ "$DONE" = 1 ] && return 0
  if [ -n "$SIG" ]; then how="aborted by SIG$SIG rc=$rc"
  elif [ "$rc" -gt 128 ]; then how="aborted by signal $((rc - 128)) rc=$rc"
  else how="failed rc=$rc"; fi
  $PY bledger.py end "$SET" "$STAGE" "$how" "${ARGS[@]}" || true
}
trap 'finish $?' EXIT
trap 'SIG=HUP; exit 129' HUP
trap 'SIG=INT; exit 130' INT
trap 'SIG=TERM; exit 143' TERM
frozen() {    # on the confirm set: stop (exit 1) unless the code and versions are frozen.json's
  [ "$SET" != confirm ] || $PY bledger.py check "$SET" quiet
}
run() {       # run <stage> <command ...>: the freeze check (confirm), the stage, then its ledger line
  STAGE="freeze check before $1"
  frozen
  STAGE=$1
  shift
  "$@"
  $PY bledger.py stage "$SET" "$STAGE"
}
STAGE="freeze check"
$PY bledger.py check "$SET"
$PY bledger.py stage "$SET" "$STAGE"
run "clean bytecode" rm -rf __pycache__ frozen/__pycache__ ../__pycache__/watch.*.pyc
run manifest $PY bmanifest.py check "$SET"
run "clean names" rm -rf "names_$SET"
run names $PY bnames.py "$SET" "names_$SET" "$W"
for rd in name id; do
  F=${SET}_$rd
  run "clean $rd" rm -rf "$F" "${F}_fs" "${F}_fv"
  run "scan $rd" $PY brun.py "$SET" "$F" "$rd" "names=names_$SET" "decoys=$KD" "$W"
  run "gather $rd" $PY bdata.py "$F"
  run "bundle $rd" $PY bbundle.py "$F"
  # the real fit; it also writes the flips' bases (_fit/real_resid_loo_*.npy), which the flips below read
  run "fit $rd real" $PY bfit.py "$F" real "$FW" "$TH" "$MEM"
  for ((k = 0; k < KD; k++)); do run "fit $rd decoys:$k" $PY bfit.py "$F" "decoys:$k" "$FW" "$TH" "$MEM"; done
  # the log flip: one sign per log
  for ((k = 0; k < KS; k++)); do run "fit $rd signflip:$k" $PY bfit.py "$F" "signflip:$k" "$FW" "$TH" "$MEM"; done
  # the player flip: one sign per player
  for ((k = 0; k < KS; k++)); do run "fit $rd signflip2:$k" $PY bfit.py "$F" "signflip2:$k" "$FW" "$TH" "$MEM"; done
done
run pass $PY bpass.py "${SET}_name" "${SET}_id"
for rd in name id; do
  F=${SET}_$rd
  run "follow state $rd" $PY bfollow.py state "$F" "pass_${SET}_name_${SET}_id.json"
  run "scan state $rd" $PY brun.py "$SET" "${F}_fs" "$rd" "names=names_$SET" "follow=$F/_follow_state.json" "$W"
  run "gather state $rd" $PY bstate.py state "$F" "${F}_fs"
done
run job $PY bjob.py "${SET}_name" "${SET}_id" workers="$FW" threads="$TH" mem="$MEM"
for rd in name id; do
  F=${SET}_$rd
  run "follow value $rd" $PY bfollow.py value "$F" "pass_${SET}_name_${SET}_id.json" "job_${SET}_name_${SET}_id.json"
  run "scan value $rd" $PY brun.py "$SET" "${F}_fv" "$rd" "names=names_$SET" "follow=$F/_follow_value.json" "$W"
  run "gather value $rd" $PY bstate.py value "$F" "${F}_fv"
done
run value $PY bvalue.py "${SET}_name" "${SET}_id"
run result $PY bresult.py "$SET"
STAGE="freeze check before the end line"
frozen
STAGE="end line"
$PY bledger.py end "$SET" pipeline ok "result=result_$SET.json" "${ARGS[@]}"
DONE=1
# Release steps (issue #344), in this order, each after the last has finished:
#   1. freeze: python -X utf8 -B bledger.py freeze confirm, after every final edit. It copies the paper's watch.py
#      and out/effects.csv into frozen/, writes frozen.json and prints its SHA-256.
#   2. a dev run of the frozen code: bpipe.sh dev [W] [FW] [TH] [MEM] (its TH is the confirm run's: step 4), with
#      BLIND_SPLITS set. Every ledger line of that run must show nothing differing from frozen.json ("differ" []
#      under "frozen"), so the dev figures posted come from the frozen code. (A dev run checks every file and
#      version against frozen.json, whatever set it was made for, and reports any difference without stopping.)
#   3. post frozen.json's SHA-256 on the issue, with the pre-registration.
#   4. the confirm run: bpipe.sh confirm W FW TH MEM, TH the dev run's (step 2's ledger args), with BLIND_SPLITS
#      set; the pre-registration post states all four. It runs once: it stops unless every file and version
#      matches frozen.json, at the start and before every stage, and it does not start while result_confirm.json
#      exists. A confirm run that stopped before writing its result may be started again; if a
#      result_confirm.json is ever removed, that is posted on the issue. Memory: MEM bounds the fits' and refits'
#      estimates (bipm.design_bytes); each worker's own data and what a job builds before its fit come on top,
#      more at a larger FW and a larger set. On a stand-in 9 times dev's id reading (its pairs repeated), at FW 8
#      and MEM 8, the run's processes held at most 10.4 GiB in the heaviest decoy fits (draw 3) and 9.1 GiB in the
#      first 37 minutes of the same-job test (a restart cut it short); the held-out set is about 11 times dev by
#      bytes. Run it on an otherwise idle machine that will not sleep or restart for updates, watch the commit
#      charge, and if memory runs short, stop the run and start it again at a lower FW or MEM (neither changes a
#      number; allowed while result_confirm.json does not exist, and the ledger keeps both start lines).
#   5. post result_confirm.json's SHA-256 (the run's last line) on the issue.
#   6. python -X utf8 -B bcompare.py confirm <that SHA-256>, from this folder, with PYTHONPYCACHEPREFIX unset. It
#      refuses unless result_confirm.json has that hash and the files match the result's provenance; it writes
#      compare_confirm.json and its own ledger lines.
