# Blind-pass artifacts

These are the public artifacts for the preregistered blind test described in version 0.5 of the paper.

- `pass_confirm.json` records the calibration and pass output.
- `result_confirm.json` records every finding, ranked within the preregistered kinds.
- `compare_confirm.json` records the comparison with the paper's frozen effect list.
- `dev_ledger.jsonl` contains the development-set ledger entries.
- `frozen.json` records the frozen script and input-manifest hashes.
- `scripts/` contains the blind-pass code; `SHA256SUMS.txt` records the published files' hashes.

The original encounter logs, manifest, and private name maps are not published. The result, comparison, and pass files contain effect-level findings and aggregate counts, not player identities or individual player keys. The scripts cannot reproduce the confirm run without the private inputs.
