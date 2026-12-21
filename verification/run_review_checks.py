"""Record repeatable checks and source identities without overwriting evidence."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PIN = "800896cae5aa3bf899396167a0ff21a5599f688b"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("refusing to overwrite evidence")
    commands = {
        "pytest": ["-m", "pytest", "-p", "no:cacheprovider", "-q", "tests"],
        "ruff": ["-m", "ruff", "check", "--no-cache", "src", "tests", "scripts",
                 "verification/run_review_checks.py", "verification/probe_geometry_followup.py"],
        "pip_check": ["-m", "pip", "check"],
        "cli_help": ["-m", "hamlo", "--help"],
        "quality_probes": ["verification/probe_quality.py"],
        "installed_package": ["-c", "import sys, hamlo; print(sys.executable); print(hamlo.__file__)"],
    }
    payload_before = sha(ROOT / "codelidar")
    checks = {}
    for name, command in commands.items():
        argv = [sys.executable, "-X", "utf8", "-B", "-I", *command]
        run = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=180)
        checks[name] = dict(command=argv, returncode=run.returncode, stdout=run.stdout, stderr=run.stderr)
        print(f"{name}: exit={run.returncode}", flush=True)
        if run.returncode:
            print(run.stdout + run.stderr, flush=True)
    blob = subprocess.check_output(["git", "show", f"{PIN}:codelidar"], cwd=ROOT)
    paths = [p for folder in ("src", "tests", "scripts", "verification")
             for p in (ROOT / folder).rglob("*.py")]
    paths += [ROOT / name for name in ("pyproject.toml", "requirements-windows.lock")]
    result = dict(
        observed_at=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        base_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        worktree_dirty=bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
        upstream_commit=PIN, python=sys.version, executable=sys.executable,
        source_files={p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)},
        upstream_payload_sha256=hashlib.sha256(blob).hexdigest(),
        preserved_payload_sha256=sha(ROOT / "codelidar"),
        checks=checks,
        limitation="Synthetic/functional checks and parity are not field accuracy or temporal deformation validation.",
    )
    result["payload_byte_identical_to_git_blob"] = (
        result["upstream_payload_sha256"] == result["preserved_payload_sha256"])
    result["payload_unchanged_during_checks"] = payload_before == result["preserved_payload_sha256"]
    result["payload_matches_upstream_normalized_newlines"] = (
        blob.replace(b"\r\n", b"\n") == (ROOT / "codelidar").read_bytes().replace(b"\r\n", b"\n"))
    result["payload_newline_note"] = "Git blob uses LF; Windows checkout uses CRLF. Both raw hashes are retained."
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")
    return 0 if all(c["returncode"] == 0 for c in checks.values()) and result["payload_unchanged_during_checks"] and result["payload_matches_upstream_normalized_newlines"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
