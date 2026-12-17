"""Verify the original upstream files used by the local fixture."""
from pathlib import Path
import hashlib
import sys

root = Path(sys.argv[1]) / "agentegrity" / "core"
for name, expected in {
    "action_security.py": "d757bb1ed0c4976bd2bd21e0f3662ca3aab1442e",
    "trust_boundaries.py": "5384488040f0f83847b3aea3c830906d5d7c9a91",
}.items():
    data = (root / name).read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != expected:
        raise SystemExit(f"{name}: unexpected Git blob {actual}")
    print(f"{name}: {actual}")
