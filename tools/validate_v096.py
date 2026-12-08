"""Run regression and public-source diagnostics locally; no orders or secrets."""
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

def run(args):
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=600)
    return {"exit_code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}

def main():
    sha = run(["git", "rev-parse", "HEAD"])
    dirty = run(["git", "status", "--porcelain"])
    report = {"utc": datetime.now(timezone.utc).isoformat(),
              "commit": sha["stdout"].strip(), "working_tree_clean": dirty["exit_code"] == 0 and not dirty["stdout"].strip(),
              "python": sys.version, "checks": {}}
    for name, args in (
        ("compile", ["-m", "compileall", "-q", "fxdashboard", "dashboard.py"]),
        ("regression", ["-m", "pytest", "-q"]),
        ("public_source_diagnostics", ["-m", "tools.probe_international_v096"]),
    ):
        try:
            report["checks"][name] = run([sys.executable, *args])
        except subprocess.TimeoutExpired:
            report["checks"][name] = {"exit_code": 124, "stderr": "Timed out"}
    print(json.dumps(report, indent=2))
    return int(sha["exit_code"] != 0 or not report["working_tree_clean"] or any(
        c["exit_code"] != 0 for c in report["checks"].values()))
if __name__ == "__main__":
    sys.exit(main())
