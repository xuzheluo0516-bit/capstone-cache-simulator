from __future__ import annotations

import csv
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from cache_simulator.cli import POLICY_REGISTRY, main
from cache_simulator.output import OUTPUT_FIELDS, render_events

REPO_ROOT = Path(__file__).resolve().parents[1]
REFERENCE_DIR = REPO_ROOT / "data" / "reference"
RESOURCES = REFERENCE_DIR / "resources.csv"
REQUESTS = REFERENCE_DIR / "requests_reference.csv"


def run_cli(*extra: str) -> tuple[int, str, str]:
    argv = [
        "--resources",
        str(RESOURCES),
        "--requests",
        str(REQUESTS),
        *extra,
    ]
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CommandLineTests(unittest.TestCase):
    def test_every_registered_policy_runs_on_reference_trace(self) -> None:
        for name in POLICY_REGISTRY:
            code, out, err = run_cli("--policy", name)
            self.assertEqual(code, 0, f"policy {name} failed: {err}")
            # One header row plus one row per reference request.
            self.assertEqual(len(out.strip().splitlines()), 16)

    def test_events_remain_the_default_output(self) -> None:
        _, default_out, _ = run_cli("--policy", "LRU")
        _, explicit_out, _ = run_cli("--policy", "LRU", "--mode", "events")
        self.assertEqual(default_out, explicit_out)
        self.assertTrue(default_out.startswith("step,resource_id,client_id,result,"))

    def test_summary_mode_prints_the_course_metrics_as_json(self) -> None:
        code, out, err = run_cli(
            "--policy", "LRU", "--capacity", "102400", "--mode", "summary", "--format", "json"
        )
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual((data["requests"], data["hits"], data["misses"]), (15, 3, 12))
        self.assertEqual(data["hits"] + data["misses"], data["requests"])
        for field in ("request_hit_rate", "byte_hit_rate", "average_response_ms", "origin_bytes",
                      "evictions", "oversized_requests", "average_cache_utilization"):
            self.assertIn(field, data)
        self.assertEqual(sum(c["requests"] for c in data["per_client"]), 15)
        # The events table and the summary describe the same run.
        _, events, _ = run_cli("--policy", "LRU", "--capacity", "102400")
        rows = list(csv.DictReader(io.StringIO(events)))
        self.assertEqual(sum(r["result"] == "HIT" for r in rows), data["hits"])
        self.assertEqual(sum(r["evicted"] != "-" for r in rows) > 0, data["evictions"] > 0)
        self.assertEqual(
            sum(len(r["evicted"].split(",")) for r in rows if r["evicted"] != "-"),
            data["evictions"],
        )

    def test_summary_mode_text_lists_every_required_metric(self) -> None:
        code, out, err = run_cli("--mode", "summary")
        self.assertEqual(code, 0, err)
        for label in ("Cache-hit ratio", "Byte-hit ratio", "Average response time",
                      "Origin-server traffic", "Cache evictions", "Oversized requests",
                      "Avg cache utilization", "Per-client performance"):
            self.assertIn(label, out)

    def test_default_arguments_run_successfully(self) -> None:
        code, out, err = run_cli()
        self.assertEqual(code, 0, err)
        self.assertEqual(len(out.strip().splitlines()), 16)

    def test_custom_capacity_and_hit_latency_are_accepted(self) -> None:
        code, out, err = run_cli(
            "--capacity", "102400", "--hit-latency", "7.5"
        )
        self.assertEqual(code, 0, err)
        self.assertIn("7.5", out)

    def test_missing_resources_file_returns_nonzero(self) -> None:
        argv = [
            "--resources",
            "does-not-exist.csv",
            "--requests",
            str(REQUESTS),
        ]
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as context:
                main(argv)
        self.assertNotEqual(context.exception.code, 0)

    def test_invalid_policy_returns_nonzero(self) -> None:
        argv = [
            "--resources",
            str(RESOURCES),
            "--requests",
            str(REQUESTS),
            "--policy",
            "NOPE",
        ]
        err = io.StringIO()
        with redirect_stderr(err):
            with self.assertRaises(SystemExit) as context:
                main(argv)
        self.assertNotEqual(context.exception.code, 0)
        self.assertIn("invalid choice", err.getvalue())

    def test_render_events_uses_documented_columns(self) -> None:
        text = render_events([], [])
        self.assertEqual(
            next(csv.reader(io.StringIO(text, newline=""))),
            list(OUTPUT_FIELDS),
        )

    def test_repeated_calls_are_independent_and_identical(self) -> None:
        first_code, first_out, _ = run_cli("--policy", "LFU")
        second_code, second_out, _ = run_cli("--policy", "LFU")

        self.assertEqual(first_code, 0)
        self.assertEqual(second_code, 0)
        self.assertEqual(first_out, second_out)

    def test_negative_capacity_returns_nonzero(self) -> None:
        argv = [
            "--resources",
            str(RESOURCES),
            "--requests",
            str(REQUESTS),
            "--capacity",
            "-1",
        ]
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as context:
                main(argv)
        self.assertNotEqual(context.exception.code, 0)

    def test_negative_hit_latency_returns_nonzero(self) -> None:
        argv = [
            "--resources",
            str(RESOURCES),
            "--requests",
            str(REQUESTS),
            "--hit-latency",
            "-0.5",
        ]
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as context:
                main(argv)
        self.assertNotEqual(context.exception.code, 0)

    def test_non_finite_hit_latency_returns_nonzero(self) -> None:
        for bad in ("nan", "inf"):
            argv = [
                "--resources",
                str(RESOURCES),
                "--requests",
                str(REQUESTS),
                "--hit-latency",
                bad,
            ]
            with redirect_stderr(io.StringIO()):
                code = main(argv)
            self.assertNotEqual(code, 0, f"latency {bad} must be rejected")


if __name__ == "__main__":
    unittest.main()
