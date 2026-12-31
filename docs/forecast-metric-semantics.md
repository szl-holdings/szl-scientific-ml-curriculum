# Forecast error semantics: historical SINDy and Duffing rails

Scope: clarification of the existing synthetic reference experiments at
`431ab7c8a17f486a3591c8a42bf04b1345757c75`. This is not a change to a
threshold, a physical validation claim, or production qualification.

## Historical field interpretation

The historical `forecast_rmse_rel` fields of
`rail/governed_sindy.py` and `rail/governed_duffing.py` contain, for each
state coordinate, the **peak absolute forecast error** divided by the maximum
absolute reference value across training plus holdout. They do not compute
a mean over forecast samples. Duffing includes the starting point in the
comparison, while SINDy compares the forecast points after the starting
state. The reference scale includes holdout observations and is not
train-only normalization.

The historical `forecast_rmse_rel_max` gate retains its existing strict
less-than 0.25 threshold and peak-error semantics. Historical field names,
receipt bytes, content hash and verdicts are unchanged.

## Why the distinction matters

For the normalized error sequence [0, 0, 0, 0.4], peak error is 0.4 and
root mean square is 0.2. At the historical 0.25 threshold these metrics
produce opposite forecast decisions.

An owner-local, read-only replay executed both pinned sources in standard
and optimized Python. The SINDy historical receipt content matched the
checked-in receipt exactly. The original Duffing selfcheck was unchanged
under measurement-only instrumentation.

For the synthetic Duffing sign-flipped comparison, coordinate two peak error
was 0.864536, versus RMS 0.221551. The existing peak predicate fails, while
an RMS predicate at the same cutoff passes. The historical full arm verdict
remains FAIL; this is a counterfactual forecast-predicate comparison, not
a changed qualification or a proposed threshold change.

For the four evaluated SINDy forecast arms, the joint predicate at 0.25
agreed between peak and RMS, although the numeric values differed; the
noisy-data abstention remains outside forecast evaluation.

## Versioning

A future schema may introduce an explicit per-coordinate peak-error field.
Any future RMS field must define its sample set and normalization, and
must be independently evaluated with a separately justified threshold
before it is used for admission. Do not silently re-label historical
receipts, substitute metrics in existing gates, or describe these
synthetic experiments as physical model validation.

