"""Rail selfcheck tests: every governed rail script must exit 0 and
regenerate its receipt with exactly the preregistered verdicts.

Fail-closed: any exit-code deviation, schema drift, or verdict mismatch
fails the suite. Receipts regenerate deterministically (fixed LCG seeds, no
wall clock), so CI additionally verifies byte-identical regeneration via
'git diff --exit-code rail/' after the selfcheck step.
"""
import json
import subprocess
import sys
from pathlib import Path

RAIL = Path(__file__).resolve().parent.parent / "rail"

RECEIPT_RAILS = {
    "governed_sindy.py": {
        "receipt": "governed_sindy_receipt.json",
        "schema": "szl.governed-sindy/v1",
        "verdicts": {
            "A_clean_exact_derivs": "PASS",
            "B_clean_central_diff": "PASS",
            "C_noisy_abstain": "ABSTAIN",
            "D_overprune_injection": "FAIL",
            "E_ghost_sign_flip": "FAIL",
        },
    },
    "governed_ekf.py": {
        "receipt": "governed_ekf_receipt.json",
        "schema": "szl.governed-ekf/v1",
        "verdicts": {
            "A_dense_informative_obs": "PASS",
            "B_sparse_noisy_obs": "ABSTAIN",
            "C_ghost_model_wrong_rho": "FAIL",
        },
    },
}

STDOUT_RAILS = {
    "governed_duffing.py": {
        "schema": "szl.governed-duffing/v1",
        "verdicts": {
            "A_clean_discovery": "PASS",
            "B_noisy_abstain": "ABSTAIN",
            "C_ghost_sign_flip": "FAIL",
            "D_overprune_injection": "FAIL",
        },
    },
}


def run_rail(script: str) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [sys.executable, str(RAIL / script)],
        capture_output=True, text=True, timeout=300, check=False,
    )
    assert proc.returncode == 0, (
        f"{script} exited {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    return proc


def test_receipt_rails() -> None:
    for script, spec in RECEIPT_RAILS.items():
        run_rail(script)
        receipt = json.loads((RAIL / spec["receipt"]).read_text(encoding="utf-8"))
        assert receipt["schema"] == spec["schema"], receipt["schema"]
        assert receipt["all_pass"] is True
        verdicts = {a["arm"]: a["verdict"] for a in receipt["arms"]}
        assert verdicts == spec["verdicts"], f"{script}: {verdicts}"


def test_stdout_rails() -> None:
    for script, spec in STDOUT_RAILS.items():
        proc = run_rail(script)
        receipt = json.loads(proc.stdout)
        assert receipt["schema"] == spec["schema"], receipt["schema"]
        assert receipt["all_pass"] is True
        verdicts = {a["arm"]: a["verdict"] for a in receipt["arms"]}
        assert verdicts == spec["verdicts"], f"{script}: {verdicts}"
