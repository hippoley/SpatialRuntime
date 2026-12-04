"""Run three isolated SPP 0.1 mutants using the pinned official comparator."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil
import importlib.metadata

TOOLKIT = "6bf6a3b2126e9796a7848fb4d22dd3e9d3e2acfc"
UPSTREAM = "4eb3aa9687211ba59921940d4a2ea097b6ff92b6"
MUTANTS = {
    "M01": ('for space in policy_chain(policy, request["space"]):',
            'for space in reversed(policy_chain(policy, request["space"])):'),
    "M02": ('"obligations": rule.get("obligations", []),', '"obligations": [],'),
    "M03": ('"decision": "deny",\n            "matched_space": None,',
            '"decision": "permit",\n            "matched_space": None,'),
}

def run(*args, allowed=(0,)):
    p = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if p.returncode not in allowed:
        raise RuntimeError(f"{args}: {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p

def main():
    p = argparse.ArgumentParser()
    p.add_argument("toolkit", type=Path)
    p.add_argument("upstream", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    t, u, out = (x.resolve() for x in (a.toolkit, a.upstream, a.output))
    for root, expected in [(t, TOOLKIT), (u, UPSTREAM)]:
        if run("git", "-C", str(root), "rev-parse", "HEAD").stdout.strip() != expected:
            raise RuntimeError(f"incorrect revision: {root}")
        if run("git", "-C", str(root), "status", "--porcelain").stdout.strip():
            raise RuntimeError(f"dirty checkout: {root}")
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="spp-mutations-") as tmp:
        isolated = Path(tmp) / "upstream"
        shutil.copytree(u, isolated, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        experiment(t, isolated, out)


def experiment(t, u, out):
    source = u / "reference/policy-server/src/spp/evaluator.py"
    original = source.read_bytes()
    report = {"toolkit": TOOLKIT, "upstream": UPSTREAM, "python": sys.version,
              "dependencies": {n: importlib.metadata.version(n) for n in ("PyYAML", "jsonschema", "referencing")},
              "status": "incomplete", "runs": {}}
    inputs = out / "inputs.json"
    run(sys.executable, str(t/"toolkit.py"), "export", str(inputs))
    try:
        for name, mutation in [("baseline", None), *MUTANTS.items()]:
            data = original
            if mutation:
                old, new = (s.encode() for s in mutation)
                if data.count(old) != 1:
                    raise RuntimeError(f"{name}: mutation anchor not unique")
                data = data.replace(old, new, 1)
            source.write_bytes(data)
            # Remove stale bytecode even when timestamp/size happen to match.
            for cache in source.parent.glob("__pycache__/evaluator.*.pyc"):
                cache.unlink()
            results, summary = out/f"{name}.results.json", out/f"{name}.report.json"
            run(sys.executable, "-B", str(t/"adapters/reference.py"), str(u), str(inputs), str(results))
            check = run(sys.executable, str(t/"toolkit.py"), "check", str(results),
                        "--implementation", name, "--report", str(summary), allowed=(0,1))
            r = json.loads(summary.read_text())
            if r["total"] != 18 or check.returncode != int(r["failed"] != 0):
                raise RuntimeError("unexpected comparator result")
            report["runs"][name] = {"source_sha256": hashlib.sha256(data).hexdigest(),
                "passed": r["passed"], "failed": r["failed"],
                "detecting_fixtures": [x["id"] for x in r["results"] if x["status"] == "fail"]}
            if name == "baseline" and r["failed"]:
                raise RuntimeError("baseline failed; mutation experiment invalid")
        report["status"] = "complete"
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        source.write_bytes(original)
        for cache in source.parent.glob("__pycache__/evaluator.*.pyc"):
            cache.unlink()
        (out/"summary.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
