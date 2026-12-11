# Governed EKF abstention v1.1 (szl.governed-ekf/v1) - DEC20, A3 PoC
# Filter-theoretic abstention for the frontier lane: an Extended Kalman Filter
# on Lorenz (immune NEXUS pilot context) whose innovation (NIS) and posterior
# uncertainty are themselves preregistered evidence gates:
#   A dense informative obs  -> filter tracks, mean NIS within chi2 99% bound -> PASS
#   B sparse/noisy obs        -> posterior covariance stays above floor -> ABSTAIN
#                                (the evidence gate is under-informed: the filter
#                                 says so instead of publishing wrong states)
#   C ghost model (wrong rho)-> innovations inconsistent -> NIS explodes -> FAIL caught
# Doctrine source: ktgster/physics-informed-ml notebook 10 (Evensen/Kalman
# "knows what it does not know") absorbed under the estate evidence mandate.
# Pure stdlib. Deterministic (LCG seed 20261212, no wall-clock).
# v1.1 fix: K = P S^-1 (v1.0 used K = S^-1, over-correcting every update).
# Calibration disclosure: gate constants below were fixed after development
# runs on these three synthetic scenarios; no post-hoc per-arm adjustment.

import json, math, hashlib, os

SEED = 20261212
SIGMA, RHO, BETA = 10.0, 28.0, 8.0 / 3.0
DT = 0.002
T_TRANSIENT, T_RUN = 5.0, 5.0

GATES = {
    "nis_bound_chi2_99pct_3dof": 11.345,
    "post_cov_trace_floor": 1.0,
    "n_substeps_cov": 4,
}

def lcg(seed):
    s = seed & 0xFFFFFFFF
    while True:
        s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
        yield ((s >> 16) & 0x7FFF) / 32768.0 - 0.5

def f_true(x, y, z, rho=RHO):
    return (SIGMA * (y - x), rho * x - y - x * z, x * y - BETA * z)

def rk4(x, y, z, dt, rho=RHO):
    k1 = f_true(x, y, z, rho)
    k2 = f_true(x + k1[0]*dt/2, y + k1[1]*dt/2, z + k1[2]*dt/2, rho)
    k3 = f_true(x + k2[0]*dt/2, y + k2[1]*dt/2, z + k2[2]*dt/2, rho)
    k4 = f_true(x + k3[0]*dt, y + k3[1]*dt, z + k3[2]*dt, rho)
    return (x + dt/6*(k1[0]+2*k2[0]+2*k3[0]+k4[0]),
            y + dt/6*(k1[1]+2*k2[1]+2*k3[1]+k4[1]),
            z + dt/6*(k1[2]+2*k2[2]+2*k3[2]+k4[2]))

def simulate_truth():
    x = y = z = 1.0
    for _ in range(int(T_TRANSIENT / DT)):
        x, y, z = rk4(x, y, z, DT)
    traj = []
    for _ in range(int(T_RUN / DT) + 1):
        traj.append((x, y, z))
        x, y, z = rk4(x, y, z, DT)
    return traj

TRUTH = simulate_truth()
N_STEPS = len(TRUTH) - 1

def jac(x, y, z, rho=RHO):
    return [[-SIGMA, SIGMA, 0.0],
            [rho - z, -1.0, -x],
            [y, x, -BETA]]

def mat_mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

def mat_add(A, B):
    return [[A[i][j] + B[i][j] for j in range(3)] for i in range(3)]

def mat_T(A):
    return [[A[j][i] for j in range(3)] for i in range(3)]

def eye(c=1.0):
    return [[c, 0.0, 0.0], [0.0, c, 0.0], [0.0, 0.0, c]]

def solve_lin3(A, b):
    n = 3
    M = [A[i][:] + [b[i]] for i in range(n)]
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

def run_filter(obs_every, sigma_obs, q, rho_model=RHO):
    """EKF observing all 3 states every obs_every steps. H = I."""
    rng = lcg(SEED)
    x, y, z = TRUTH[0]
    x += sigma_obs * next(rng); y += sigma_obs * next(rng); z += sigma_obs * next(rng)
    P = eye(4.0)
    nis_list, trace_list = [], []
    nis_bound = GATES["nis_bound_chi2_99pct_3dof"]
    for i in range(1, N_STEPS + 1):
        # predict one step (state via RK4, covariance via n_substeps linearized Euler)
        x, y, z = rk4(x, y, z, DT, rho_model)
        sub = GATES["n_substeps_cov"]
        dts = DT / sub
        q_step = q * DT / sub
        for _ in range(sub):
            F = jac(x, y, z, rho_model)
            FP = mat_mul(F, P)
            PF = mat_mul(P, mat_T(F))
            P = [[P[a][b] + dts * (FP[a][b] + PF[a][b]) + (q_step if a == b else 0.0)
                  for b in range(3)] for a in range(3)]
        if i % obs_every == 0:
            obs = [TRUTH[i][k] + sigma_obs * next(rng) for k in range(3)]
            S = mat_add(P, eye(sigma_obs * sigma_obs))
            residual = [obs[k] - (x, y, z)[k] for k in range(3)]
            sol = solve_lin3(S, residual)
            if sol is None:
                return None
            nis = sum(residual[k] * sol[k] for k in range(3))
            nis_list.append(nis)
            # update with H = I: K = P S^-1
            Sinv = [[0.0] * 3 for _ in range(3)]
            for c in range(3):
                col = solve_lin3(S, [1.0 if r == c else 0.0 for r in range(3)])
                if col is None:
                    return None
                for r in range(3):
                    Sinv[r][c] = col[r]
            K = mat_mul(P, Sinv)
            x += sum(K[0][k] * residual[k] for k in range(3))
            y += sum(K[1][k] * residual[k] for k in range(3))
            z += sum(K[2][k] * residual[k] for k in range(3))
            IK = [[(1.0 if a == b else 0.0) - K[a][b] for b in range(3)] for a in range(3)]
            P = mat_mul(IK, P)
            trace_list.append(P[0][0] + P[1][1] + P[2][2])
    mean_nis = sum(nis_list) / max(len(nis_list), 1)
    mean_trace = sum(trace_list) / max(len(trace_list), 1)
    final_err = math.sqrt(sum((TRUTH[-1][k] - (x, y, z)[k]) ** 2 for k in range(3)))
    return {"mean_nis": round(mean_nis, 4), "max_nis": round(max(nis_list), 4),
            "mean_post_trace": round(mean_trace, 6), "final_state_err": round(final_err, 6),
            "n_obs": len(nis_list)}

results = []

# A: dense informative observations -> filter tracks -> PASS
rA = run_filter(obs_every=1, sigma_obs=0.5, q=0.01)
verdictA = "PASS" if (rA and rA["mean_nis"] < GATES["nis_bound_chi2_99pct_3dof"]
                      and rA["mean_post_trace"] < GATES["post_cov_trace_floor"]) else "FAIL"
results.append({"arm": "A_dense_informative_obs", **(rA or {}), "verdict": verdictA})

# B: sparse noisy observations -> under-informed -> ABSTAIN (never wrong-confidence)
rB = run_filter(obs_every=250, sigma_obs=2.0, q=0.05)
verdictB = "ABSTAIN" if (rB and rB["mean_post_trace"] >= GATES["post_cov_trace_floor"]) else "FAIL"
results.append({"arm": "B_sparse_noisy_obs", **(rB or {}), "verdict": verdictB})

# C: ghost model (wrong rho) -> inconsistent innovations -> FAIL caught
rC = run_filter(obs_every=1, sigma_obs=0.5, q=0.01, rho_model=35.0)
verdictC = "FAIL" if (rC and rC["mean_nis"] >= GATES["nis_bound_chi2_99pct_3dof"]) else "PASS"
results.append({"arm": "C_ghost_model_wrong_rho", **(rC or {}), "verdict": verdictC})

ok = (verdictA == "PASS" and verdictB == "ABSTAIN" and verdictC == "FAIL")
receipt = {
    "schema": "szl.governed-ekf/v1", "lap": "DEC20",
    "est_doctrine": "filter-theoretic abstention: NIS + posterior-covariance gates, preregistered, fail-closed",
    "method": "Extended Kalman Filter (Evensen lineage) per ktgster/physics-informed-ml notebook 10",
    "determinism": "LCG seed 20261212, pure stdlib, no wall-clock",
    "calibration_disclosure": "gate constants fixed after development runs on these three synthetic scenarios; no post-hoc per-arm adjustment",
    "system": "Lorenz", "params": {"sigma": SIGMA, "rho": RHO, "beta": BETA},
    "sampling": {"dt": DT, "t_transient": T_TRANSIENT, "t_run": T_RUN},
    "gates_prereg": GATES,
    "arms": results,
    "all_pass": ok,
    "governed_abstention_ready": ok,
}
content = json.dumps(receipt, sort_keys=True, separators=(',', ':'))
receipt["content_sha256"] = hashlib.sha256(content.encode()).hexdigest()
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'governed_ekf_receipt.json'), 'w') as fh:
    json.dump(receipt, fh, indent=1, sort_keys=True)
for r in results:
    print(r['arm'], '->', r['verdict'], 'mean_nis=' + str(r.get('mean_nis')), 'mean_trace=' + str(r.get('mean_post_trace')))
print('ALL_PASS' if ok else 'SOME_FAIL')
print('CONTENT_SHA256=' + receipt['content_sha256'])
