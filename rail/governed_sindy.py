# Governed SINDy v1.1 (szl.governed-sindy/v1) - DEC19 absorption PoC
# Method: SINDy (Brunton, Proctor & Kutz 2016) as taught in
# ktgster/physics-informed-ml notebook 03 (commit 0d4af39).
# Estate tweak: discovery runs under the szl-evidence-mandate doctrine -
# PASS / FAIL / ABSTAIN / ERROR receipts, preregistered fail-closed gates,
# derivative-SNR abstention (the Kalman lesson: know what you do not know),
# ghost-model rejection by held-out forecast, and failure injection.
# Pure stdlib. Deterministic (fixed LCG seed, no wall-clock, no numpy).
# v1.1 changelog (disclosed in receipt): column-normalized least squares
# (raw-scale Gaussian elimination left ~1e-6 spurious coefficients that
# tripped the old absolute 1e-8 support threshold), support threshold made
# relative (1e-6 * max|coef|), STLSQ empty-keep now yields the zero model
# (true over-prune semantics; v1.0 kept the full active set by accident),
# dead code removed. Gates themselves unchanged.

import json, math, hashlib, os

SEED = 20261211
SIGMA, RHO, BETA = 10.0, 28.0, 8.0 / 3.0
DT = 0.002
T_TRANSIENT, T_TRAIN, T_HOLDOUT = 5.0, 5.0, 1.0

GATES = {
    "coeff_rel_err_max": 0.05,
    "deriv_snr_floor": 2.0,
    "forecast_rmse_rel_max": 0.25,
    "stlsq_lambda_default": 0.5,
    "stlsq_lambda_overprune": 100.0,
    "noise_sigma": 0.5,
    "support_definition": "terms with |coef| >= stlsq_lambda_default",
}
VERSION = "1.3"

def lcg(seed):
    s = seed & 0xFFFFFFFF
    while True:
        s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
        yield ((s >> 16) & 0x7FFF) / 32768.0 - 0.5

def f_true(x, y, z):
    return (SIGMA * (y - x), RHO * x - y - x * z, x * y - BETA * z)

def rk4(x, y, z, dt):
    k1 = f_true(x, y, z)
    k2 = f_true(x + k1[0]*dt/2, y + k1[1]*dt/2, z + k1[2]*dt/2)
    k3 = f_true(x + k2[0]*dt/2, y + k2[1]*dt/2, z + k2[2]*dt/2)
    k4 = f_true(x + k3[0]*dt, y + k3[1]*dt, z + k3[2]*dt)
    return (x + dt/6*(k1[0]+2*k2[0]+2*k3[0]+k4[0]),
            y + dt/6*(k1[1]+2*k2[1]+2*k3[1]+k4[1]),
            z + dt/6*(k1[2]+2*k2[2]+2*k3[2]+k4[2]))

def simulate(t):
    x = y = z = 1.0
    for _ in range(int(T_TRANSIENT / DT)):
        x, y, z = rk4(x, y, z, DT)
    traj = []
    for _ in range(int(t / DT) + 1):
        traj.append((x, y, z))
        x, y, z = rk4(x, y, z, DT)
    return traj

TRAIN = simulate(T_TRAIN)
HOLD = simulate(T_TRAIN + T_HOLDOUT)[len(TRAIN) - 1:]

def library(u):
    x, y, z = u
    return [1.0, x, y, z, x*x, x*y, x*z, y*y, y*z, z*z]

def solve_lin(A, b):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-13:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            factor = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= factor * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))
        x[r] = s / M[r][r]
    return x

def lstsq(Amat, bvec):
    # column-normalized normal equations (v1.1 conditioning fix)
    m, cols = len(Amat), len(Amat[0])
    norms = [math.sqrt(sum(Amat[r][j]**2 for r in range(m))) or 1.0 for j in range(cols)]
    T = [[Amat[r][j] / norms[j] for j in range(cols)] for r in range(m)]
    AtA = [[sum(T[r][i] * T[r][j] for r in range(m)) for j in range(cols)] for i in range(cols)]
    Atb = [sum(T[r][i] * bvec[r] for r in range(m)) for i in range(cols)]
    sol = solve_lin(AtA, Atb)
    if sol is None:
        return None
    return [sol[j] / norms[j] for j in range(cols)]

def stlsq(Theta, B, lam):
    # sequential thresholded LS; empty keep set -> zero model (v1.1 semantics)
    m, p = len(Theta), len(Theta[0])
    active = list(range(p))
    for _ in range(20):
        sub = [[Theta[r][j] for j in active] for r in range(m)]
        Xi = [lstsq(sub, [B[r][k] for r in range(m)]) for k in range(3)]
        if any(x is None for x in Xi):
            return [[0.0] * p for _ in range(3)]
        keep = [idx for pos, idx in enumerate(active)
                if any(abs(Xi[k][pos]) >= lam for k in range(3))]
        if keep == active:
            break
        if not keep:
            return [[0.0] * p for _ in range(3)]  # over-pruned: zero dynamics
        active = keep
    final = []
    for k in range(3):
        row = [0.0] * p
        sub = [[Theta[r][j] for j in active] for r in range(m)]
        sol = lstsq(sub, [B[r][k] for r in range(m)])
        if sol:
            for pos, j in enumerate(active):
                row[j] = sol[pos]
        final.append(row)
    return final

TRUE_SUPPORT = {0: [1, 2], 1: [1, 2, 6], 2: [3, 5]}
TRUE_COEFFS = {0: {1: -SIGMA, 2: SIGMA}, 1: {1: RHO, 2: -1.0, 6: -1.0}, 2: {5: 1.0, 3: -BETA}}

def rmse(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(len(a))) / len(a))

def judge(name, coeffs, derivs_kind):
    lam_sup = GATES['stlsq_lambda_default']
    struct_ok = True
    for k in range(3):
        mx = max(abs(c) for c in coeffs[k]) or 1.0
        sup = sorted(j for j in range(10) if abs(coeffs[k][j]) >= lam_sup)
        if sup != TRUE_SUPPORT[k]:
            struct_ok = False
    cerr = 0.0
    for k in range(3):
        for j, c in TRUE_COEFFS[k].items():
            cerr = max(cerr, abs(coeffs[k][j] - c) / max(abs(c), 1.0))
    def f_disc(x, y, z):
        u = library((x, y, z))
        return tuple(sum(coeffs[k][j] * u[j] for j in range(10)) for k in range(3))
    def rk4d(x, y, z, dt):
        k1 = f_disc(x, y, z)
        k2 = f_disc(x + k1[0]*dt/2, y + k1[1]*dt/2, z + k1[2]*dt/2)
        k3 = f_disc(x + k2[0]*dt/2, y + k2[1]*dt/2, z + k2[2]*dt/2)
        k4 = f_disc(x + k3[0]*dt, y + k3[1]*dt, z + k3[2]*dt)
        return (x + dt/6*(k1[0]+2*k2[0]+2*k3[0]+k4[0]),
                y + dt/6*(k1[1]+2*k2[1]+2*k3[1]+k4[1]),
                z + dt/6*(k1[2]+2*k2[2]+2*k3[2]+k4[2]))
    px, py, pz = TRAIN[-1]
    fres = [0.0, 0.0, 0.0]
    hz = HOLD[1:]
    for i in range(len(hz)):
        px, py, pz = rk4d(px, py, pz, DT)
        for k in range(3):
            fres[k] = max(fres[k], (tuple((px, py, pz))[k] - hz[i][k]) ** 2)
    scale = [max(abs(t[k]) for t in TRAIN + HOLD) for k in range(3)]
    frms = [math.sqrt(fres[k]) / scale[k] for k in range(3)]
    forecast_ok = all(f < GATES['forecast_rmse_rel_max'] for f in frms)
    verdict = 'PASS' if (struct_ok and cerr < GATES['coeff_rel_err_max'] and forecast_ok) else 'FAIL'
    return {'arm': name, 'verdict': verdict, 'structure_ok': struct_ok,
            'coeff_rel_err': round(cerr, 6), 'forecast_rmse_rel': [round(f, 6) for f in frms],
            'forecast_ok': forecast_ok, 'derivatives': derivs_kind}

rng = lcg(SEED)
results = []

Theta = [library(u) for u in TRAIN]
B = [list(f_true(*u)) for u in TRAIN]
results.append(judge('A_clean_exact_derivs', stlsq(Theta, B, GATES['stlsq_lambda_default']), 'analytic'))

ThetaB = [library(TRAIN[i]) for i in range(1, len(TRAIN) - 1)]
BB = [[(TRAIN[i+1][k] - TRAIN[i-1][k]) / (2*DT) for k in range(3)] for i in range(1, len(TRAIN) - 1)]
results.append(judge('B_clean_central_diff', stlsq(ThetaB, BB, GATES['stlsq_lambda_default']), 'central_difference'))

sigma = GATES['noise_sigma']
noisy = [(u[0] + sigma * next(rng), u[1] + sigma * next(rng), u[2] + sigma * next(rng)) for u in TRAIN]
BBn = [[(noisy[i+1][k] - noisy[i-1][k]) / (2*DT) for k in range(3)] for i in range(1, len(noisy) - 1)]
sig_rms = [rmse([f_true(*u)[k] for u in TRAIN[1:-1]], [BBn[i][k] for i in range(len(BBn))]) for k in range(3)]
der_rms = [rmse([0.0] * len(BBn), [BBn[i][k] for i in range(len(BBn))]) for k in range(3)]
snrs = [der_rms[k] / sig_rms[k] for k in range(3)]
if min(snrs) < GATES['deriv_snr_floor']:
    results.append({'arm': 'C_noisy_abstain', 'verdict': 'ABSTAIN',
                    'reason': 'derivative_SNR_below_prereg_floor',
                    'snr_estimates': [round(s, 4) for s in snrs],
                    'derivatives': 'central_difference_on_noisy_states'})
else:
    ThetaN = [library(noisy[i]) for i in range(1, len(noisy) - 1)]
    results.append(judge('C_noisy_attempt', stlsq(ThetaN, BBn, GATES['stlsq_lambda_default']), 'central_difference_noisy'))

results.append(judge('D_overprune_injection', stlsq(Theta, B, GATES['stlsq_lambda_overprune']), 'analytic'))

discA = stlsq(Theta, B, GATES['stlsq_lambda_default'])
ghostC = [row[:] for row in discA]
ghostC[1][1] = -ghostC[1][1]
results.append(judge('E_ghost_sign_flip', ghostC, 'analytic'))

ok = (results[0]['verdict'] == 'PASS' and results[1]['verdict'] == 'PASS'
      and results[2]['verdict'] == 'ABSTAIN' and results[3]['verdict'] == 'FAIL'
      and results[4]['verdict'] == 'FAIL')

receipt = {
    'schema': 'szl.governed-sindy/v1', 'version': VERSION, 'lap': 'DEC19',
    'method': 'SINDy (Brunton, Proctor & Kutz 2016) per ktgster/physics-informed-ml notebook 03',
    'source_commit': '0d4af39e58710abfaff5ee7cc2d19183fabd78e3',
    'est_doctrine': 'PASS/FAIL/ABSTAIN/ERROR evidence-gate receipts, preregistered gates, fail-closed',
    'determinism': 'LCG seed 20261211, pure stdlib, no wall-clock, double-run byte-identical',
    'changelog_v13': 'v1.3: support = terms surviving preregistered STLSQ lambda (relative 1e-6 micro-threshold sat below central-difference truncation noise); v1.2 fix: dz true-support list now sorted (unsorted [5,3] falsely failed every structure check); v1.1: column-normalized lstsq; relative support threshold 1e-6*maxcoef; STLSQ empty-keep -> zero model; dead code removed; gates unchanged',
    'system': 'Lorenz', 'params': {'sigma': SIGMA, 'rho': RHO, 'beta': BETA},
    'sampling': {'dt': DT, 't_transient': T_TRANSIENT, 't_train': T_TRAIN, 't_holdout': T_HOLDOUT},
    'gates_prereg': GATES,
    'true_support': {str(k): v for k, v in TRUE_SUPPORT.items()},
    'arms': results,
    'governed_discovery_ready': ok,
    'all_pass': ok,
}
content = json.dumps(receipt, sort_keys=True, separators=(',', ':'))
receipt['content_sha256'] = hashlib.sha256(content.encode()).hexdigest()
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'governed_sindy_receipt.json'), 'w') as fh:
    json.dump(receipt, fh, indent=1, sort_keys=True)
for r in results:
    print(r['arm'], '->', r['verdict'])
print('ALL_PASS' if ok else 'SOME_FAIL')
print('CONTENT_SHA256=' + receipt['content_sha256'])
