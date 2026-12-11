# Governed evidence-notebook doctrine (DEC19 Jupyter verdict, DEC21 execution)

The estate adopts Jupyter, but only as a governed class. The estate has
zero pre-existing Jupyter repos; this class is new (DEC19 audit).

## Admission requirements for a governed evidence-notebook

1. **Executed outputs committed.** The notebook is stored with its outputs;
   a notebook without outputs is a proposal, not evidence.
2. **Pinned environment.** An environment lock (exact versions of every
   dependency) is committed alongside the notebook and referenced in its
   header cell.
3. **Receipt attached.** Every notebook run that is cited as evidence has a
   receipt (content sha256, verdict schema, gates) published to the estate
   wave-logs before any ledger claim.
4. **CI checked.** nbval (output regression) and nbqa (lint) run in CI.
5. **Never a gate.** Notebook evidence cannot fire, merge, spend, or abstain
   on its own. Deterministic scripts in `rail/` are the audit rail; they
   produce the PASS/FAIL/ABSTAIN receipts. Notebooks teach and demonstrate;
   scripts decide.

## Scoring semantics carried from the governed scripts

- PASS requires preregistered gates (structure, coefficients, held-out
  forecast) to pass fail-closed.
- ABSTAIN is issued when the evidence is under-informed (e.g., derivative
  SNR below the preregistered floor). ABSTAIN is a first-class verdict,
  not an error.
- FAIL is proven by failure injection (over-pruning, ghost models) caught
  by the gates.
