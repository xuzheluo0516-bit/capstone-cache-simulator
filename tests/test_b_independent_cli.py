"""Execute B's frozen manual and independent course CLI audits in existing CI."""
import importlib.util
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("b_verify", ROOT / "tools/b_verify.py")
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


class BIndependentCLIAudit(unittest.TestCase):
    def test_frozen_manual_traces(self):
        with tempfile.TemporaryDirectory(prefix="b-manual-") as directory:
            AUDIT.manual_audit(Path(directory))

    def test_course_15_default_event_replays(self):
        with tempfile.TemporaryDirectory(prefix="b-course-") as directory:
            AUDIT.course_audit(Path(directory))

    def test_generated_workload_replay(self):
        # Run the existing B audit unchanged against a freshly generated batch.
        with tempfile.TemporaryDirectory(prefix="b-generated-") as directory:
            for args in (
                ["d_experiments/run_main.py", "--output-dir", directory, "--half-life", "20"],
                ["tools/b_verify.py", "--generated", directory],
            ):
                print("B_GENERATED_COMMAND:", "python", *args, flush=True)
                result = subprocess.run([sys.executable, *args], cwd=ROOT,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, check=False)
                print("B_GENERATED_OUTPUT_BEGIN", flush=True)
                print(result.stdout, end="", flush=True)
                print("B_GENERATED_OUTPUT_END", flush=True)
                print("B_GENERATED_EXIT:", result.returncode, flush=True)
                self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
