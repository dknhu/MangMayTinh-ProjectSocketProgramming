"""Collect report evidence without editing application source or existing docs."""

from datetime import datetime
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(__file__).resolve().parent / "evidence"


def manifest():
    paths = [ROOT / "lanchat.py", ROOT / "requirements.txt", *ROOT.glob("run_*.bat"),
             *ROOT.glob("*.md"), *ROOT.glob("src/*.py"), *ROOT.glob("tests/*.py"),
             *ROOT.glob("docs/*.md"), *ROOT.glob("docs/images/*")]
    return {str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths) if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-log", type=Path, help="Import the completed CMD test log without rerunning tests")
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    before = manifest()
    inventory = {}
    for path in sorted((ROOT / "src").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        entries = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                entries.append({"kind": type(node).__name__, "name": node.name,
                                "line": node.lineno, "end_line": node.end_lineno})
        inventory[str(path.relative_to(ROOT)).replace("\\", "/")] = entries
    (DEST / "source_inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    command = [sys.executable, "-B", "-X", "utf8", "-m", "unittest", "discover", "-s", "tests", "-v"]
    if args.test_log:
        raw = args.test_log.read_bytes()
        output = raw.decode("utf-16") if raw.startswith(b"\xff\xfe") else raw.decode("utf-8-sig")
        if not re.search(r"Ran \d+ tests in [0-9.]+s", output) or not re.search(r"^OK\s*$", output, re.M):
            parser.error("The imported log must contain a completed successful unittest run")
        exit_code = 0
    else:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=180)
        output, exit_code = result.stdout, result.returncode
    current = datetime.now()
    log_name = f"tests_{current:%Y%m%d}.log"
    (DEST / log_name).write_text(output, encoding="utf-8")
    count = re.search(r"Ran (\d+) tests in ([0-9.]+)s", output)
    timing = re.search(r"UDP intervals=(\[[^\]]+\]); offline=([0-9.]+)s", output)
    after = manifest()
    changed = [p for p in before.keys() | after.keys() if before.get(p) != after.get(p)]
    data = {"date": current.date().isoformat(), "collected_at_host": current.isoformat(timespec="seconds"),
            "platform": platform.platform(), "python": sys.version, "python_executable": sys.executable,
            "command": command, "exit_code": exit_code, "log": log_name,
            "collection_mode": "imported_test_log" if args.test_log else "executed_tests",
            "tests": int(count[1]) if count else None, "elapsed_seconds": float(count[2]) if count else None,
            "udp_intervals": json.loads(timing[1]) if timing else None,
            "offline_seconds": float(timing[2]) if timing else None,
            "source_files_checked": len(before), "changed_files": changed if not args.test_log else None,
            "manifest_phase": "after_tests" if args.test_log else "before_and_after_tests"}
    (DEST / "source_manifest.json").write_text(json.dumps(before, ensure_ascii=False, indent=2), encoding="utf-8")
    (DEST / "test_results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if changed:
        raise RuntimeError(f"Application/source evidence changed during collection: {changed}")
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
