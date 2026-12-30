# Chemical-system holdout and evidence comparison (review only)

Uses the same original CC0 Petousis et al. computed-property dataset as PR #2, https://zenodo.org/records/4987552 (DOI 10.5061/dryad.ph81h). No raw dataset is included. The published MD5 and exact SHA are validated; the portable runner requires the pinned Willay core from `szl-holdings/willay` PR #24 (`59bef9b27f317404cf10cae95852f287a5cd52e5`, `experiments/pure_core/pure_core.py`, SHA256 `1f0566289d3e0dbbf6d1816ebccaf3d76e79f3c98d66c2117f6abc56bc0e2b3f`).

The frozen `PROTOCOL.json` groups by complete chemical-element set, independent of stoichiometric ratios, with 5 deterministic hash folds. Within each fold train-only global median, space-group median, crystal-system median, and shuffled-label space-group median are compared on matched rows. Support threshold is five and fallback is exactly the train-only global median. Crystal-system partition reference: https://journals.iucr.org/j/issues/2026/01/00/yr5160/yr5160.pdf. Public labels are not sealed; this is a stricter split, not unseen-element generalization or an official Matbench score. Both splits consume the same 1056 computed targets and are not independent statistical replications.

```sh
python -I -B chemical_holdout.py --dataset /path/to/dataset.json --willay-core-dir /path/to/exact/pure_core --protocol PROTOCOL.json
python -I -O -B chemical_holdout.py --dataset /path/to/dataset.json --willay-core-dir /path/to/exact/pure_core --protocol PROTOCOL.json
```

Observed 886 chemical systems, 1056 held-out observations, MAE global 0.6702367, space group 0.6296307, coarse crystal system 0.6675663, shuffled space group 0.6794981. Space group improves pooled MAE descriptively by 6.06%; 932 supported, 124 fallback. Shuffle beats the unshuffled candidate in fold 1; report this negative caveat. All 4224 Willay error comparisons agree with the separate arithmetic reference per Python mode; 1056 leave-space-group-out fallback checks establish parity by construction, not a claim of improved unseen-symmetry transfer. Both normal and optimized portable source outputs match after accounting for source identity only. The aggregate receipt retains original and portable source identities. Independent reproduction and technical review remain pending.

## Read-only 3D evidence projection

Use the exact historical receipt from PR #3 (`rail/materials_research/observatory/RECEIPT.json`, SHA256 `369132ff306eacd9b84a1603679fc1511d0abb5a609431e83fc8af73d03e7837`) and this directory's `RECEIPT.json`. Preserve the original historical receipt; do not substitute the newer replay receipt or accept it as authority. This is an adjacent, non-overlapping review lane; no automatic runtime/publishing changes.

```sh
python -B test_comparison.py /path/to/historical/RECEIPT.json RECEIPT.json
python -O -B test_comparison.py /path/to/historical/RECEIPT.json RECEIPT.json
python -I -B compare_receipts.py --historical /path/to/historical/RECEIPT.json --chemical RECEIPT.json --output preview
```

Open `preview/index.html` or serve the two static output files from an authorized local development host. Both receipt hashes are checked before projection. 13 evidence nodes, 12 typed edges, ten fold rows and an interactive perspective projection of illustrative 3D coordinates with keyboard rotation and reset. The graph is recorded dataset/protocol/fold membership, not physical geometry. Eight comparison checks pass per Python mode; exact final desktop Edge preview verified the node/edge counts, table rows, keyboard rotation and reset. Narrow viewport structure checked on previous visual revision, full mobile screenshot unavailable; accessibility and deployment acceptance remain pending. No A11oy public route is changed, no model calls, no new inference deployment, no data writes. The existing CI pytest entry point now discovers `tests/test_materials_comparison_contract.py`: six test groups covering exact chemical receipt projection, fold/graph shape and malformed controls. These tests passed locally in normal and optimized modes; the opt-in dataset benchmark and browser tests remain separate and are not implied by a green CI badge.
