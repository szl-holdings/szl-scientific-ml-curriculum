# szl-scientific-ml-curriculum

Governed evidence-notebook curriculum for scientific and physics-informed ML,
absorbed from the study of ktgster/physics-informed-ml (DEC19) under the
estate evidence mandate.

## Scope and data boundary

The repository covers scientific and physics-informed ML evidence notebooks and deterministic governed scripts. Whether it is non-clinical is UNKNOWN; policies for patient data, PHI, and synthetic-only use are unstated.

## Doctrine

- **Notebooks are governed evidence, never gates.** A notebook in this repo is
  admissible only in the *governed evidence-notebook* class: executed outputs
  committed, pinned environment, receipt attached, nbval/nbqa checks in CI.
- **Deterministic scripts are the audit rail.** Every method taught by a
  notebook has a pure-stdlib, deterministic (fixed-seed, no wall-clock)
  governed script in `rail/` whose receipt is the citable evidence.
- **PASS / FAIL / ABSTAIN / ERROR** verdicts with preregistered fail-closed
  gates. Low-information data yields ABSTAIN, never a wrong equation
  (the Kalman "knows what it does not know" lesson).

## Layout

- `notebooks/` — absorbed notebooks, MIT-licensed, unmodified from upstream
  ktgster/physics-informed-ml @ 0d4af39 (see NOTICE, PROVENANCE.md):
  03 SINDy, 04 neural ODE, 06/07 PINN forward/inverse, 10 Kalman/EKF.
- `rail/` — deterministic governed scripts + their receipts:
  - `governed_sindy.py` (szl.governed-sindy/v1) — governed sparse equation
    discovery on Lorenz; SNR abstention; ghost forecast gate.
  - `governed_duffing.py` (szl.governed-duffing/v1) — governed discovery for
    the forced Duffing oscillator (landed in acoustic-validation via PR #29).
  - `governed_ekf.py` (szl.governed-ekf/v1) — filter-theoretic abstention:
    NIS + posterior-covariance gates.
- `docs/` — doctrine documents.

## Status

v0.2 production rail. CI (this repository) runs the full governed rail
selfchecks and the test suite on every push, and continuously cross-verifies
the published physics-bench-micro discovered-equation tasks. The deterministic
rail scripts regenerate their receipts byte-identically on every run
(determinism is checked by construction). Notebooks remain at upstream-output
state (outputs as committed by ktgster/physics-informed-ml @ 0d4af39); they do
NOT carry governed-evidence status until the estate re-execution milestone
(pinned lock + nbval), which is queued and respects the shared-GPU estate
discipline. See notebooks/ENVIRONMENT.md.

## What this is NOT

- Notebooks are never gates; citable evidence comes from receipts for deterministic governed scripts in `rail/`.
- The absorbed notebooks are not currently governed evidence: they remain at upstream-output state and await estate re-execution with a pinned lock and nbval.
- A notebook is not admissible as governed evidence without committed executed outputs, a pinned environment, an attached receipt, and nbval/nbqa checks in CI.
- The rail does not convert low-information data into a wrong equation; preregistered fail-closed gates yield ABSTAIN.
