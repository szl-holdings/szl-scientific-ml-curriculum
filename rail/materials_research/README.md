# Reproducible refractive-index baseline (review only)

This deterministic CPU experiment uses the public original Petousis et al. data
from the Dryad mirror on Zenodo: https://zenodo.org/records/4987552,
DOI 10.5061/dryad.ph81h, declared CC0 1.0. Cite the associated article
https://doi.org/10.1038/sdata.2016.134. These are 1,056 computed DFPT refractive
indices, not direct measurements, not Matbench, and not production qualified.
The published data-file MD5 is 8b2b888dd864740eaa24a5237e665f6c; downloaded
SHA-256 is 6745137b965dfa9692fad0cd8fd623985054cdec8ca1a6c59e09ae2e629aaeb6.
Download from the authoritative record yourself; data bytes are not vendored.

Holdout protocol: deterministic reduced-composition groups assigned to five folds
by SHA-256 modulo five. No group straddles training and test. Public labels
are not sealed. Within each fold, compare the training-only global median,
a space-group-conditioned training median with >=5 samples (otherwise
global median), and one fixed train-only permuted-label control. Reject
target-derived features, duplicate data identities and cross-fold groups.
Willay calculates paired absolute errors, compared against separate exact
Decimal arithmetic. Targets are Reported computed values; predictions are
Synthetic derived values, never measured. Report complete coverage and
per-fold error; no calibrated uncertainty or physical prediction claims.

Requires the exact reviewed Willay pure_core.py source, SHA-256
1f0566289d3e0dbbf6d1816ebccaf3d76e79f3c98d66c2117f6abc56bc0e2b3f
(from draft https://github.com/szl-holdings/willay/pull/24). Use an isolated
source checkout and an empty output directory. No model download or GPU.
Invoke script with --dataset, --output-dir, and --willay-core-dir using
Python -I -B and again with -O. Each run verifies data and source hashes,
writes/validates a frozen plan, and prints a receipt. Compare stdout.
The first parser preflight rejected 60 parenthesized formulas before
scores were computed; V2 extends only the group parser, preserves the
frozen split algorithm/metrics, and requires whole-dataset coverage.

Observed review fixture: all 1,056 IDs, 964 composition groups; pooled MAE
0.6698958 global median, 0.6211269 symmetry median, 0.6849384 shuffled
control; 3,168 Willay/reference comparisons per mode, identical stdout.
This is a descriptive comparison, not a statistically established
improvement, an official Matbench score, or a trained model release.
Matbench methodology reference: https://doi.org/10.1038/s41524-020-00406-3.
