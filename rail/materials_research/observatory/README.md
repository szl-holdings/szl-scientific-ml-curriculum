# Materials evidence observatory (review-only)

Read-only companion to the grouped dielectric benchmark in [PR #2](https://github.com/szl-holdings/szl-scientific-ml-curriculum/pull/2). This is not an A11oy deployment or a replacement for the benchmark producer. The packaged `RECEIPT.json` is the original public-data-derived aggregate receipt from the initial benchmark run; its `script_sha256` identifies the original experiment, not the later portable source candidate. No underlying dataset rows are redistributed. The SHA-256 content pin rejects any altered receipt but is not an authentication signature.

From this directory, with Python 3 (standard library only):

```sh
python -B smoke.py RECEIPT.json
python -O -B smoke.py RECEIPT.json
python -B observatory.py --receipt RECEIPT.json --output preview
python -B observatory.py --receipt RECEIPT.json --serve
```

The latter prints an ephemeral loopback address; stop it with Ctrl+C. It serves the same aggregate results at `/` and `/api/v1/materials/evidence`. The output mode instead generates a self-contained HTML file plus adjacent JSON. No external service, model API, writes to the receipt, authentication bypass, or training. The page labels historical DFPT targets, research-only status, independent review pending, evidence hashes, held-out fold numbers, and negative controls; no physical validation, signed verification or production authority is claimed. The diagram presents recorded lineage, not a holographic reconstruction or proof of material properties.

Local smoke tests exercised both HTTP routes, coverage and content checks, modified receipt rejection, unknown-route rejection and offline-link generation. Normal and optimized executions gave the same 12 checks and exact output hashes. Existing hosted CI does not directly rerun these optional checks. Independent benchmark reproduction, source review, browser visual/accessibility testing, and an approved A11oy integration remain separate gates.
