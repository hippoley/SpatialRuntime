"""Run upstream S2 on one actual SQLite SDK adapter, then read persisted rows.
Use a checkout of the pinned ARIB source; does not rewrite upstream code.
"""
import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from storage_observer import observe

SOURCE = "c7b9ba15c3cde310a25b9d4249fcc8e3ff0d63d9"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arib-root", type=Path, required=True)
    p.add_argument("--sdk-version", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    root = args.arib_root.resolve(strict=True)
    sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip()
    if sha != SOURCE or dirty:
        p.exit(2, "UNRESOLVED: upstream checkout not clean and pinned\n")
    version = importlib.metadata.version("openai-agents")
    if version != args.sdk_version:
        p.exit(2, "UNRESOLVED: SDK version mismatch\n")
    sys.path.insert(0, str(root))
    from bench.adapters import SQLiteSessionAdapter
    from bench.s2_replay import _replay
    with tempfile.TemporaryDirectory(prefix="arib-storage-") as tmp:
        finding = asyncio.run(_replay(SQLiteSessionAdapter, tmp)).to_dict()
        raw = json.dumps(finding, sort_keys=True, separators=(",", ":")).encode()
        result = observe(Path(tmp) / "sync.db", finding["evidence"]["visible_occurrences"])
        receipt = {"arib_source_commit": sha, "sdk_version": version,
                   "adapter": "sqlite", "upstream_finding": finding,
                   "finding_sha256": hashlib.sha256(raw).hexdigest(),
                   "storage_observation": result,
                   "independent_organization_execution": False}
    args.out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    # A measured FAIL is valid evidence. Only reject an unresolved or mismatched
    # observation as an acceptance-gate failure; preserve the receipt.
    return 0 if result["verdict"] in ("PASS", "FAIL") and result["report_alignment"] == "MATCH" else 2


if __name__ == "__main__":
    sys.exit(main())
