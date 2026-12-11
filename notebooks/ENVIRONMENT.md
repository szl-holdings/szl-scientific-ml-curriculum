# Notebook environment (honest state disclosure)

## Current state: upstream-output

The notebooks in this directory are the exact outputs committed by the
upstream source (ktgster/physics-informed-ml @ 0d4af39, MIT license; see
UPSTREAM_LICENSE_MIT and ../PROVENANCE.md). They have NOT been re-executed by
the estate. They do not carry governed-evidence status.

The governed evidence in this repository lives in `../rail/`: pure-stdlib,
deterministic selfchecks (SINDy equation discovery, Duffing discovery, EKF
uncertainty abstention) with PASS/FAIL/ABSTAIN receipts, run and verified by
CI on every push.

## Upstream dependency stack (UNPINNED — disclosure)

The upstream repo's requirements.txt is unpinned. Re-executing the notebooks
requires, per upstream: torch, numpy, scipy, matplotlib, scikit-learn,
sympy, jupyterlab, plus pysindy, cvxpy, deepxde, nvidia-physicsnemo,
neuraloperator, torch_geometric, torchdiffeq, botorch, filterpy, gplearn,
and pysr (which pulls a Julia toolchain). This is a heavy, GPU-adjacent
stack.

## Re-execution milestone (queued, not done)

Notebooks become governed evidence-notebooks only after: (1) an exact
hash-pinned environment lock (pip --require-hashes style, mirroring the
CI discipline in ../.github/), (2) full re-execution with outputs, (3)
nbval/nbQA in CI, and (4) receipts attached. This milestone is deliberately
queued behind the estate's shared-GPU discipline (zero-stomp against the
sibling seats that own the GPU lane). Until then, notebooks remain
reference material, and the deterministic rail remains the daily
governed audit surface.
