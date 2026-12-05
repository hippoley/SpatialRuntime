"""Offline regression for source-to-executed-job binding."""
import base64
import unittest
from unittest.mock import patch
import verify_external_adoption as verifier

SHA = "a"*40
REF = "b"*40
PATH = ".github/workflows/test.yml"
REPO = "external/project"
STEP = "Verify conformance"
ACTION = f"hippoley/SpatialRuntime/interop/conformance@{REF}"

def source(cross=False):
    action = f"      - name: {STEP}\n        uses: {ACTION}\n"
    if not cross:
        return "jobs:\n  actual:\n    runs-on: ubuntu-latest\n    steps:\n"+action
    return ("jobs:\n  actual:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - run: echo unrelated\n        name: Verify conformance\n"
            "  other:\n    if: false\n    runs-on: ubuntu-latest\n    steps:\n"+action)

def check(cross=False, skipped=False):
    consumer = dict(project_owned_evidence=True, repository=REPO,
        workflow_run_id=1, workflow_job_id=2, action_step_name=STEP,
        workflow_path=PATH, workflow_commit=SHA, spatialruntime_commit=REF,
        workflow_run_url=f"https://github.com/{REPO}/actions/runs/1")
    run = dict(id=1, run_attempt=1, conclusion="success", head_sha=SHA, event="push",
               repository={"full_name":REPO}, path=PATH)
    blob = dict(encoding="base64", type="file",
                content=base64.b64encode(source(cross).encode()).decode())
    job = dict(id=2, name="actual", run_id=1, conclusion="success",
               status="completed", head_sha=SHA,
               steps=[dict(name=STEP, status="completed",
                           conclusion="skipped" if skipped else "success")])
    with patch.object(verifier, "_fetch_json", side_effect=[run,blob,dict(total_count=1,jobs=[job])]):
        return verifier.check(consumer)[0]

class JobBindingTests(unittest.TestCase):
    def test_positive(self):
        self.assertTrue(check())
    def test_cross_job(self):
        self.assertFalse(check(cross=True))
    def test_skipped(self):
        self.assertFalse(check(skipped=True))

if __name__ == "__main__":
    unittest.main()
