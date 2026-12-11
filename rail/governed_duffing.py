#!/usr/bin/env python3
"""Governed Duffing equation discovery (szl.governed-duffing/v1).

Upgrade of the plain least-squares coefficient recovery in duffing.py under
the estate evidence-mandate doctrine (PASS / FAIL / ABSTAIN / ERROR receipts
with preregistered, fail-closed gates). Differences from duffing.py:

- Structure is DISCOVERED, not assumed: sequential-thresholded least squares
  (STLSQ, Brunton/Proctor/Kutz 2016) over a full polynomial + forcing library
  [1, x, x^2, x^3, v, v^2, x*v, cos(w t)] must prune to the true support
  {x, x^3, v, cos(w t)} on its own.
- Noisy data ABSTAINS instead of producing a wrong equation: a preregistered
  derivative signal-to-noise floor gates discovery (the Kalman lesson from
  ktgster/physics-informed-ml notebook 10: know what you do not know).
- Ghost models are rejected by a held-out FORECAST gate, not only by one-step
  residuals.
- Failure injection: an over-pruning regression (lambda far above all true
  coefficients) must be caught as FAIL, proving the gate can go red.

Pure standard library. Deterministic: fixed LCG seed, no wall clock, no
random device I/O. Receipt JSON is printed on selfcheck.

This is a standalone implementation referencing SZL source equations.
It does not validate physical claims about any device.
"""
from __future__ import annotations
import json
import math
import sys
from typing import Any

from duffing import simulate_duffing

SCHEMA = "szl.governed-duffing/v1"
SEED = 20261212
GATES: dict[str, float] = {
    "coeff_rel_err_max": 0.05,
    "forecast_rmse_rel_max": 0.25,
    "deriv_snr_floor": 2.0,
    "stlsq_lambda_default": 0.2,
    "stlsq_lambda_overprune": 100.0,
    "noise_sigma": 0.02,
}
# True support indices into FEATURES for x'' = -alpha*x - beta*x^3 - delta*v + gamma*cos(w t)
TRUE_SUPPORT = [1, 3, 4, 7]
TRUE_COEFFS = {1: 1.0, 3: -1.0, 4: -0.3, 7: 0.5}  # (-alpha, -beta, -delta, gamma) house defaults


def features(x: float, v: float, t: float) -> list[float]:
    return [1.0, x, x * x, x ** 3, v, v * v, x * v, math.cos(1.2 * t)]


def lcg(seed: int):
    s = seed & 0xFFFFFFFF
    while True:
        s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
        yield ((s >> 16) & 0x7FFF) / 32768.0 - 0.5


def solve_lin(A: list[list[float]], b: list[float]) -> list[float] | None:
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-13:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))
        x[r] = s / M[r][r]
    return x


def lstsq(Amat: list[list[float]], bvec: list[float]) -> list[float] | None:
    """Column-normalized least squares via normal equations."""
    m, cols = len(Amat), len(Amat[0])
    norms = [math.sqrt(sum(Amat[r][j] ** 2 for r in range(m))) or 1.0 for j in range(cols)]
    T = [[Amat[r][j] / norms[j] for j in range(cols)] for r in range(m)]
    AtA = [[sum(T[r][i] * T[r][j] for r in range(m)) for j in range(cols)] for i in range(cols)]
    Atb = [sum(T[r][i] * bvec[r] for r in range(m)) for i in range(cols)]
    sol = solve_lin(AtA, Atb)
    if sol is None:
        return None
    return [sol[j] / norms[j] for j in range(cols)]


def stlsq(Theta: list[list[float]], b: list[float], lam: float) -> list[float]:
    """Sequential thresholded LS; an empty keep set yields the zero model."""
    m, p = len(Theta), len(Theta[0])
    active = list(range(p))
    for _ in range(20):
        sub = [[Theta[r][j] for j in active] for r in range(m)]
        xi = lstsq(sub, b)
        if xi is None:
            return [0.0] * p
        keep = [idx for pos, idx in enumerate(active) if abs(xi[pos]) >= lam]
        if keep == active:
            break
        if not keep:
            return [0.0] * p  # over-pruned: zero dynamics, discovery fails honestly
        active = keep
    row = [0.0] * p
    sub = [[Theta[r][j] for j in active] for r in range(m)]
    sol = lstsq(sub, b)
    if sol:
        for pos, j in enumerate(active):
            row[j] = sol[pos]
    return row


def central_accel(traj: list[tuple[float, float]], dt: float) -> list[float]:
    return [(traj[i + 1][1] - traj[i - 1][1]) / (2 * dt) for i in range(1, len(traj) - 1)]


def build_regression(traj: list[tuple[float, float]], dt: float) -> tuple[list[list[float]], list[float], list[float]]:
    """Return (Theta, accel, times) for interior points."""
    accel = central_accel(traj, dt)
    Theta, times = [], []
    for i in range(1, len(traj) - 1):
        x, v = traj[i]
        t = i * dt
        Theta.append(features(x, v, t))
        times.append(t)
    return Theta, accel, times


def deriv_snr(traj: list[tuple[float, float]], noisy: list[tuple[float, float]], dt: float) -> float:
    """RMS(noisy derivative estimates) / RMS(derivative estimation error)."""
    a_true = central_accel(traj, dt)
    a_est = central_accel(noisy, dt)
    if not a_true or len(a_true) != len(a_est):
        return 0.0
    rms_est = math.sqrt(sum(a * a for a in a_est) / len(a_est))
    rms_err = math.sqrt(sum((a_est[i] - a_true[i]) ** 2 for i in range(len(a_est))) / len(a_est))
    if rms_err <= 0.0:
        return float("inf")
    return rms_est / rms_err


def simulate_model(coeffs: list[float], x0: float, v0: float, t0: float,
                   dt: float, n: int) -> list[tuple[float, float]]:
    """RK4 rollout of the discovered acceleration field with forcing feature."""
    x, v = x0, v0
    out = [(x, v)]
    for i in range(n):
        t = t0 + i * dt

        def acc(xx, vv, tt):
            f = features(xx, vv, tt)
            return sum(coeffs[j] * f[j] for j in range(len(coeffs)))

        k1x, k1v = v, acc(x, v, t)
        k2x, k2v = v + 0.5 * dt * k1v, acc(x + 0.5 * dt * k1x, v + 0.5 * dt * k1v, t + 0.5 * dt)
        k3x, k3v = v + 0.5 * dt * k2v, acc(x + 0.5 * dt * k2x, v + 0.5 * dt * k2v, t + 0.5 * dt)
        k4x, k4v = v + dt * k3v, acc(x + dt * k3x, v + dt * k3v, t + dt)
        x += dt / 6 * (k1x + 2 * k2x + 2 * k3x + k4x)
        v += dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        out.append((x, v))
    return out


def forecast_rel_rmse(coeffs: list[float], train: list[tuple[float, float]],
                      holdout: list[tuple[float, float]], dt: float) -> list[float]:
    """Max-relative RMSE of the discovered model over the holdout horizon."""
    n = len(holdout) - 1
    t0 = (len(train) - 1) * dt
    pred = simulate_model(coeffs, train[-1][0], train[-1][1], t0, dt, n)
    scale = [max(abs(p[k]) for p in train + holdout) for k in (0, 1)]
    errs = []
    for k in (0, 1):
        sq = max((pred[i][k] - holdout[i][k]) ** 2 for i in range(len(pred)))
        errs.append(math.sqrt(sq) / scale[k])
    return errs


def judge_discovery(coeffs: list[float], train: list[tuple[float, float]],
                    holdout: list[tuple[float, float]], dt: float) -> dict[str, Any]:
    support = sorted(j for j in range(len(coeffs)) if abs(coeffs[j]) >= GATES["stlsq_lambda_default"])
    struct_ok = support == TRUE_SUPPORT
    cerr = 0.0
    for j, c in TRUE_COEFFS.items():
        cerr = max(cerr, abs(coeffs[j] - c) / max(abs(c), 1.0))
    frms = forecast_rel_rmse(coeffs, train, holdout, dt)
    forecast_ok = all(f < GATES["forecast_rmse_rel_max"] for f in frms)
    verdict = "PASS" if (struct_ok and cerr < GATES["coeff_rel_err_max"] and forecast_ok) else "FAIL"
    return {"verdict": verdict, "structure_ok": struct_ok,
            "discovered_support": support, "coeff_rel_err": round(cerr, 6),
            "forecast_rmse_rel": [round(f, 6) for f in frms], "forecast_ok": forecast_ok}


def governed_selfcheck(dt: float = 0.01, n_train: int = 800, n_hold: int = 200) -> dict[str, Any]:
    traj = simulate_duffing(n=n_train + n_hold)
    train, holdout = traj[: n_train + 1], traj[n_train:]
    Theta, accel, _ = build_regression(train, dt)

    # A: clean discovery
    disc = stlsq(Theta, accel, GATES["stlsq_lambda_default"])
    arm_a = judge_discovery(disc, train, holdout, dt)
    arm_a["arm"] = "A_clean_discovery"

    # B: noisy states must ABSTAIN via the preregistered derivative-SNR floor
    rng = lcg(SEED)
    sigma = GATES["noise_sigma"]
    noisy = [(x + sigma * next(rng), v + sigma * next(rng)) for x, v in train]
    snr = deriv_snr(train, noisy, dt)
    if snr < GATES["deriv_snr_floor"]:
        arm_b = {"arm": "B_noisy_abstain", "verdict": "ABSTAIN",
                 "reason": "derivative_SNR_below_prereg_floor", "snr": round(snr, 4)}
    else:
        ThetaN, accelN, _ = build_regression(noisy, dt)
        arm_b = judge_discovery(stlsq(ThetaN, accelN, GATES["stlsq_lambda_default"]), train, holdout, dt)
        arm_b["arm"] = "B_noisy_attempt"

    # C: ghost (sign-flipped cubic stiffness) must fail the forecast gate
    ghost = disc[:]
    ghost[3] = -ghost[3]
    arm_c = judge_discovery(ghost, train, holdout, dt)
    arm_c["arm"] = "C_ghost_sign_flip"

    # D: over-prune failure injection must be caught as FAIL
    overp = stlsq(Theta, accel, GATES["stlsq_lambda_overprune"])
    arm_d = judge_discovery(overp, train, holdout, dt)
    arm_d["arm"] = "D_overprune_injection"

    arms = [arm_a, arm_b, arm_c, arm_d]
    ok = (arm_a["verdict"] == "PASS" and arm_b["verdict"] == "ABSTAIN"
          and arm_c["verdict"] == "FAIL" and arm_d["verdict"] == "FAIL")
    return {
        "schema": SCHEMA,
        "gates_prereg": GATES,
        "true_support": TRUE_SUPPORT,
        "arms": arms,
        "all_pass": ok,
        "selfcheck_pass": ok,
        "determinism": "LCG seed 20261212, pure stdlib, no wall clock",
        "truth_label": "MEASURED_SOFTWARE_SIMULATION",
    }


def main() -> int:
    result = governed_selfcheck()
    print(json.dumps(result, indent=2))
    return 0 if result["selfcheck_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
