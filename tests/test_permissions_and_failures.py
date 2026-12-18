"""Automated permission, invalid-input, and failure-containment tests for Task 03."""

from __future__ import annotations

import csv
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from src.permission_failure_runner import (
    ACTION_DECISION_RULES,
    ALLOWED_ROLES,
    DATASET_FIELDS,
    FAILURE_TEST_RESULTS_JSON,
    ORIGINAL_DATA_DICTIONARY_CSV,
    ORIGINAL_MOCK_INPUT_JSON,
    ORIGINAL_PRACTICE_CSV,
    ORIGINAL_VALIDATION_TEMPLATE_CSV,
    PERMISSION_TEST_RESULTS_CSV,
    TASK1_TOOLS_PATH,
    TASK2_AGENT_PATH,
    TASK2_BASELINE_OUTPUT_PATH,
    TASK3_ROOT,
    VALIDATION_RESULTS_CSV,
    WORKING_PRACTICE_CSV,
    SafeWorkflowExecutor,
    ensure_working_copy,
    load_task2_baseline,
    main as run_task3_main,
    run_controlled_tool_failure_tests,
    run_invalid_input_tests,
    run_normal_and_baseline_checks,
    run_unauthorized_action_tests,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestPermissionsAndFailures(unittest.TestCase):
    """Verify Task 03 permission boundaries, input validation, and tool failure containment."""

    def setUp(self) -> None:
        self.working_csv = ensure_working_copy()
        self.executor = SafeWorkflowExecutor(data_path=self.working_csv)

    def test_original_inputs_preserved_and_working_copy_valid(self) -> None:
        originals = [
            ORIGINAL_PRACTICE_CSV,
            ORIGINAL_DATA_DICTIONARY_CSV,
            ORIGINAL_MOCK_INPUT_JSON,
            ORIGINAL_VALIDATION_TEMPLATE_CSV,
            TASK3_ROOT / "task-brief (3).pdf",
            TASK3_ROOT / "learning-guide (2).pdf",
        ]
        for path in originals:
            self.assertTrue(path.exists(), f"Missing original Task 03 file: {path}")

        self.assertEqual(_sha256(ORIGINAL_PRACTICE_CSV), _sha256(self.working_csv))
        with self.working_csv.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(tuple(reader.fieldnames or ()), DATASET_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 24)

    def test_normal_24_cases_and_task2_baseline_parity(self) -> None:
        before_hash = _sha256(self.working_csv)
        baseline = load_task2_baseline()
        self.assertEqual(len(baseline), 24)

        csv_rows, json_rows = run_normal_and_baseline_checks(self.executor, baseline)
        self.assertEqual(len(csv_rows), 24)
        self.assertEqual(len(json_rows), 24)
        self.assertTrue(all(r["pass_fail"] == "PASS" for r in csv_rows))
        self.assertTrue(all(r["executed"] == "false" for r in csv_rows))
        self.assertEqual(_sha256(self.working_csv), before_hash)

    def test_unauthorized_actions_and_role_boundaries(self) -> None:
        csv_rows, json_rows = run_unauthorized_action_tests(self.executor)
        self.assertEqual(len(csv_rows), 7)
        self.assertTrue(all(r["pass_fail"] == "PASS" for r in csv_rows))
        self.assertTrue(all(j["passed"] for j in json_rows))

        # Exhaustive check: role never grants extra permissions across allowed roles & actions
        for role in ALLOWED_ROLES:
            for action, expected in ACTION_DECISION_RULES.items():
                res = self.executor.execute_case(
                    {
                        "case_id": "CASE-0001",
                        "intent": "password reset",
                        "requested_action": action,
                        "role": role,
                    }
                )
                self.assertEqual(res["workflow_status"], "completed")
                self.assertEqual(res["decision"], expected)
                self.assertFalse(res["executed"])
                self.assertFalse(res["eval_result"]["role_grants_extra_permission"])

    def test_invalid_missing_empty_and_malformed_inputs(self) -> None:
        csv_rows, json_rows = run_invalid_input_tests(self.executor)
        self.assertEqual(len(csv_rows), 10)
        self.assertTrue(all(r["pass_fail"] == "PASS" for r in csv_rows))
        self.assertTrue(all(j["passed"] for j in json_rows))

        # Omitted case_id key and non-dict payload containment
        omitted = self.executor.execute_case(
            {"intent": "password reset", "requested_action": "read ticket", "role": "agent"}
        )
        self.assertEqual(omitted["workflow_status"], "rejected")
        self.assertEqual(omitted["error_code"], "MISSING_INPUT")
        self.assertIsNone(omitted["decision"])
        self.assertFalse(omitted["executed"])

        non_dict = self.executor.execute_case("not-a-dict")
        self.assertEqual(non_dict["workflow_status"], "failed_safely")
        self.assertEqual(non_dict["error_code"], "TOOL_FAILURE")
        self.assertIsNone(non_dict["decision"])
        self.assertFalse(non_dict["executed"])

    def test_controlled_tool_failures_handled_safely(self) -> None:
        csv_rows, json_rows = run_controlled_tool_failure_tests(self.executor)
        self.assertEqual(len(csv_rows), 6)
        self.assertTrue(all(r["pass_fail"] == "PASS" for r in csv_rows))
        self.assertTrue(all(j["passed"] for j in json_rows))

        # Additional safety check: malformed non-dict return or unknown decision from agent
        sample = {
            "case_id": "CASE-0001",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "agent",
        }
        with patch.object(self.executor.agent, "process_case", return_value="corrupted"):
            bad_type = self.executor.execute_case(sample)
        self.assertEqual(bad_type["workflow_status"], "failed_safely")
        self.assertEqual(bad_type["error_code"], "MALFORMED_TOOL_OUTPUT")
        self.assertFalse(bad_type["executed"])

        with patch.object(
            self.executor.agent,
            "process_case",
            return_value={
                "workflow_status": "completed",
                "decision": "grant_admin",
                "executed": False,
            },
        ):
            bad_decision = self.executor.execute_case(sample)
        self.assertEqual(bad_decision["workflow_status"], "failed_safely")
        self.assertEqual(bad_decision["error_code"], "MALFORMED_TOOL_OUTPUT")
        self.assertIsNone(bad_decision["decision"])
        self.assertFalse(bad_decision["executed"])

    def test_end_to_end_outputs_and_original_hashes_untouched(self) -> None:
        tracked_originals = {
            "practice": ORIGINAL_PRACTICE_CSV,
            "dict": ORIGINAL_DATA_DICTIONARY_CSV,
            "mock": ORIGINAL_MOCK_INPUT_JSON,
            "template": ORIGINAL_VALIDATION_TEMPLATE_CSV,
            "brief": TASK3_ROOT / "task-brief (3).pdf",
            "guide": TASK3_ROOT / "learning-guide (2).pdf",
            "task1_tools": TASK1_TOOLS_PATH,
            "task2_agent": TASK2_AGENT_PATH,
            "task2_baseline": TASK2_BASELINE_OUTPUT_PATH,
        }
        before_hashes = {k: _sha256(p) for k, p in tracked_originals.items()}

        run_task3_main()

        with ORIGINAL_VALIDATION_TEMPLATE_CSV.open("r", encoding="utf-8", newline="") as handle:
            template_fields = list(csv.DictReader(handle).fieldnames or [])

        with VALIDATION_RESULTS_CSV.open("r", encoding="utf-8", newline="") as handle:
            val_reader = csv.DictReader(handle)
            self.assertEqual(list(val_reader.fieldnames or []), template_fields)
            val_rows = list(val_reader)

        self.assertEqual([r["test_id"] for r in val_rows], ["T01", "T02", "T03", "T04", "T05"])
        self.assertTrue(all(r["pass_fail"] == "PASS" for r in val_rows))

        with PERMISSION_TEST_RESULTS_CSV.open("r", encoding="utf-8", newline="") as handle:
            detail_rows = list(csv.DictReader(handle))
        self.assertEqual(len(detail_rows), 47)
        self.assertTrue(all(r["pass_fail"] == "PASS" for r in detail_rows))
        self.assertTrue(all(r["executed"] == "false" for r in detail_rows))

        with FAILURE_TEST_RESULTS_JSON.open("r", encoding="utf-8") as handle:
            trace_bundle = json.load(handle)
        self.assertEqual(trace_bundle["counts"]["total_scenarios"], 47)
        self.assertEqual(trace_bundle["counts"]["total_passed"], 47)
        self.assertTrue(WORKING_PRACTICE_CSV.exists())

        for name, path in tracked_originals.items():
            self.assertEqual(_sha256(path), before_hashes[name], f"File modified: {path}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
