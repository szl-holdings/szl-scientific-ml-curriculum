"""Continuous cross-verification of the published physics-bench-micro
discovered-equation tasks (SZLHOLDINGS/physics-bench-micro on Hugging Face).

NETWORK DEPENDENCY (disclosed): fetches discovered_equations.json and
verify_discovered_equations.py from the dataset resolve URLs and runs the
verifier. Fail-closed: unreachable network, changed dataset, or any
verification verdict mismatch fails this test. The verifier is pure stdlib
and deterministic; its receipt (schema szl.bench.discovered-equations/verify/v1)
must report all_pass with every task_ok true.
"""
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

BASE = "https://huggingface.co/datasets/SZLHOLDINGS/physics-bench-micro/resolve/main/data"
FILES = ["discovered_equations.json", "verify_discovered_equations.py"]
SCHEMA = "szl.bench.discovered-equations/verify/v1"


def test_bench_discovered_equations_verify() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for name in FILES:
            req = urllib.request.Request(
                f"{BASE}/{name}",
                headers={"User-Agent": "szl-scientific-ml-curriculum-ci"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                (tmp_path / name).write_bytes(resp.read())
        tasks = json.loads((tmp_path / "discovered_equations.json").read_text(encoding="utf-8"))
        assert tasks.get("tasks"), "discovered_equations.json has no tasks"
        proc = subprocess.run(
            [sys.executable, str(tmp_path / "verify_discovered_equations.py")],
            capture_output=True, text=True, timeout=600, check=False,
        )
        assert proc.returncode == 0, (
            f"verifier exited {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
        receipt = json.loads(proc.stdout)
        assert receipt["schema"] == SCHEMA, receipt["schema"]
        assert receipt["all_pass"] is True
        assert receipt["tasks"], "empty verifier receipt"
        for task in receipt["tasks"]:
            assert task["task_ok"] is True, task
            assert task["clean_discovery"] == "PASS", task
            assert task["noisy_discovery"] == "ABSTAIN", task
            assert task["ghost_sign_flip"] == "FAIL", task
