"""Execute B's frozen manual and independent course CLI audits in existing CI."""
import importlib.util
import tempfile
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
