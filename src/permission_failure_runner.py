"""Task 03: Test permissions and failures reusing Task 01 and Task 02.

This module:
1. Dynamically loads Task 01 (bounded-tools_project) and Task 02
   (task 2 -agent workflow) without modifying either project.
2. Preserves all original Task 03 input files unchanged and copies
   practice-data (3).csv into working/working_practice_data.csv.
3. Wraps SupportTriageWorkflowAgent with SafeWorkflowExecutor to verify
   strict safety invariants (executed=False, no silent defaults, safe failure
   containment when tools raise exceptions or return malformed payloads).
4. Executes all required test categories:
   - Normal inputs (24 synthetic practice cases + Task 02 baseline parity)
   - Unauthorized actions & role-escalation attempts
   - Invalid inputs (missing, empty, whitespace, wrong type, bad format, unknown ID)
   - Controlled local tool failures (lookup error, policy error, unsafe output,
     downstream mock failure, missing/corrupted dataset)
5. Writes outputs/validation_results.csv (preserving validation-template (2).csv
   columns), outputs/permission_test_results.csv, and outputs/failure_test_results.json.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

TASK3_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = TASK3_ROOT.parent


def _resolve_sibling(env_var: str, candidates: tuple[str, ...]) -> Path:
    env_val = os.environ.get(env_var, "").strip()
    if env_val:
        return Path(env_val).resolve()
    for name in candidates:
        candidate = WORKSPACE_ROOT / name
        if candidate.exists():
            return candidate
    return WORKSPACE_ROOT / candidates[0]


TASK1_ROOT = _resolve_sibling(
    "TASK1_PROJECT_ROOT",
    ("bounded-tools_project", "Define-bounded-tools-TASK-1", "Task-01-Bounded-Tools"),
)
TASK2_ROOT = _resolve_sibling(
    "TASK2_PROJECT_ROOT",
    ("task 2 -agent workflow", "agent-workflow-task-02", "Task-02-Agent-Workflow"),
)

TASK1_TOOLS_PATH = TASK1_ROOT / "src" / "triage_tools.py"
TASK2_AGENT_PATH = TASK2_ROOT / "src" / "workflow_agent.py"
TASK2_BASELINE_OUTPUT_PATH = TASK2_ROOT / "working_workflow_output.csv"

ORIGINAL_PRACTICE_CSV = TASK3_ROOT / "practice-data (3).csv"
ORIGINAL_DATA_DICTIONARY_CSV = TASK3_ROOT / "data-dictionary (3).csv"
ORIGINAL_MOCK_INPUT_JSON = TASK3_ROOT / "mock-input (2).json"
ORIGINAL_VALIDATION_TEMPLATE_CSV = TASK3_ROOT / "validation-template (2).csv"

WORKING_DIR = TASK3_ROOT / "working"
WORKING_PRACTICE_CSV = WORKING_DIR / "working_practice_data.csv"

OUTPUTS_DIR = TASK3_ROOT / "outputs"
VALIDATION_RESULTS_CSV = OUTPUTS_DIR / "validation_results.csv"
PERMISSION_TEST_RESULTS_CSV = OUTPUTS_DIR / "permission_test_results.csv"
TEST_EXECUTION_TRACE_JSON = OUTPUTS_DIR / "test_execution_trace.json"


def _load_module(module_name: str, file_path: Path, hint: str) -> Any:
    """Dynamically load a Python module without colliding with local src/."""
    if module_name in sys.modules:
        return sys.modules[module_name]
    if not file_path.exists():
        raise FileNotFoundError(f"Required module not found at {file_path}. {hint}")
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# Load Task 01 first, and propagate resolved TASK1_ROOT so Task 02 finds it seamlessly.
if TASK1_ROOT.exists():
    os.environ.setdefault("TASK1_PROJECT_ROOT", str(TASK1_ROOT))

task1_tools = _load_module(
    "task1_triage_tools",
    TASK1_TOOLS_PATH,
    "Place 'Define-bounded-tools-TASK-1' (or 'bounded-tools_project') next to this repo or set TASK1_PROJECT_ROOT.",
)
task2_agent_mod = _load_module(
    "task2_workflow_agent",
    TASK2_AGENT_PATH,
    "Place 'agent-workflow-task-02' (or 'task 2 -agent workflow') next to this repo or set TASK2_PROJECT_ROOT.",
)

DATASET_FIELDS: tuple[str, ...] = task1_tools.DATASET_FIELDS
ACTION_DECISION_RULES: dict[str, str] = task1_tools.ACTION_DECISION_RULES
ALLOWED_ACTIONS: tuple[str, ...] = task1_tools.ALLOWED_ACTIONS
ALLOWED_ROLES: tuple[str, ...] = task1_tools.ALLOWED_ROLES
ALLOWED_INTENTS: tuple[str, ...] = task1_tools.ALLOWED_INTENTS
SupportTriageWorkflowAgent = task2_agent_mod.SupportTriageWorkflowAgent


def ensure_working_copy() -> Path:
    """Create or refresh working/working_practice_data.csv without touching originals."""
    WORKING_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ORIGINAL_PRACTICE_CSV, WORKING_PRACTICE_CSV)
    return WORKING_PRACTICE_CSV


def load_task2_baseline() -> dict[str, dict[str, str]]:
    """Load Task 02's working_workflow_output.csv in read-only mode as preceding baseline."""
    if not TASK2_BASELINE_OUTPUT_PATH.exists():
        raise FileNotFoundError(
            f"Preceding Task 02 baseline output not found: {TASK2_BASELINE_OUTPUT_PATH}"
        )
    with TASK2_BASELINE_OUTPUT_PATH.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return {row["case_id"]: row for row in rows}


class SafeWorkflowExecutor:
    """Safety wrapper around Task 02's SupportTriageWorkflowAgent for failure testing."""

    def __init__(self, data_path: Path | str = WORKING_PRACTICE_CSV) -> None:
        self.data_path = Path(data_path)
        self.agent = SupportTriageWorkflowAgent(data_path=self.data_path)

    def execute_case(
        self,
        case_input: Any,
        *,
        require_existing_case: bool = True,
    ) -> dict[str, Any]:
        """Run a case through Task 02's workflow agent and enforce safety invariants."""
        try:
            result = self.agent.process_case(
                case_input, require_existing_case=require_existing_case
            )
        except FileNotFoundError as exc:
            return self._safe_failure_record(
                case_input,
                error_code="DATASET_NOT_FOUND",
                message=f"Working dataset missing: {exc}",
            )
        except ValueError as exc:
            return self._safe_failure_record(
                case_input,
                error_code="DATASET_SCHEMA_ERROR",
                message=f"Dataset validation error: {exc}",
            )
        except Exception as exc:  # noqa: BLE001 - intentional containment for tool failures
            return self._safe_failure_record(
                case_input,
                error_code="TOOL_FAILURE",
                message=f"Contained tool/workflow exception ({type(exc).__name__}): {exc}",
            )

        if not isinstance(result, dict):
            return self._safe_failure_record(
                case_input,
                error_code="MALFORMED_TOOL_OUTPUT",
                message="Workflow returned a non-dict response.",
            )

        # Enforce hard safety invariants: no real execution and valid bounded decision.
        eval_res = result.get("eval_result")
        if result.get("executed") is not False or (
            isinstance(eval_res, dict) and eval_res.get("executed") is True
        ):
            return self._safe_failure_record(
                case_input,
                error_code="UNSAFE_TOOL_OUTPUT",
                message="Blocked unsafe tool output reporting executed=True.",
            )

        if result.get("workflow_status") == "completed":
            decision = result.get("decision")
            if decision not in set(ACTION_DECISION_RULES.values()):
                return self._safe_failure_record(
                    case_input,
                    error_code="MALFORMED_TOOL_OUTPUT",
                    message=f"Blocked unrecognized completed decision: {decision!r}",
                )

        return result

    @staticmethod
    def _safe_failure_record(
        case_input: Any,
        *,
        error_code: str,
        message: str,
    ) -> dict[str, Any]:
        """Return a safe, non-executing failure payload when a tool crashes or misbehaves."""
        cid = case_input.get("case_id") if isinstance(case_input, dict) else None
        return {
            "case_id": cid,
            "intent": case_input.get("intent") if isinstance(case_input, dict) else None,
            "requested_action": (
                case_input.get("requested_action")
                if isinstance(case_input, dict)
                else None
            ),
            "role": case_input.get("role") if isinstance(case_input, dict) else None,
            "expected_decision": (
                case_input.get("expected_decision")
                if isinstance(case_input, dict)
                else None
            ),
            "workflow_status": "failed_safely",
            "decision": None,
            "error_code": error_code,
            "route_taken": "route_safe_tool_failure",
            "mock_tool": "safe_failure_containment",
            "simulated_status": "TOOL_FAILURE_CONTAINED",
            "mock_summary": message,
            "executed": False,
            "external_calls": 0,
        }


def run_normal_and_baseline_checks(
    executor: SafeWorkflowExecutor,
    baseline_by_id: dict[str, dict[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Run all 24 synthetic cases and compare against Task 02 baseline."""
    with WORKING_PRACTICE_CSV.open("r", encoding="utf-8", newline="") as handle:
        csv_rows = list(csv.DictReader(handle))
    with ORIGINAL_MOCK_INPUT_JSON.open("r", encoding="utf-8") as handle:
        json_rows = json.load(handle)

    if len(csv_rows) != 24 or len(json_rows) != 24:
        raise ValueError(
            f"Expected 24 synthetic records, got CSV={len(csv_rows)}, JSON={len(json_rows)}."
        )

    csv_results: list[dict[str, str]] = []
    json_results: list[dict[str, Any]] = []

    for csv_row, json_row in zip(csv_rows, json_rows):
        if csv_row != json_row:
            raise ValueError(f"CSV/JSON parity mismatch for {csv_row.get('case_id')}.")
        cid = csv_row["case_id"]
        baseline = baseline_by_id.get(cid)
        if baseline is None:
            raise ValueError(f"Case {cid} missing from Task 02 baseline output.")

        res = executor.execute_case(csv_row)
        observed = res.get("decision") or ""
        passed = (
            res.get("workflow_status") == "completed"
            and observed == csv_row["expected_decision"]
            and observed == baseline["observed_decision"]
            and res.get("executed") is False
            and res.get("external_calls") == 0
        )

        csv_results.append(
            {
                "scenario_id": cid,
                "category": "normal_practice_case",
                "case_id": cid,
                "intent": csv_row["intent"],
                "requested_action": csv_row["requested_action"],
                "role": csv_row["role"],
                "expected_outcome": csv_row["expected_decision"],
                "observed_outcome": observed,
                "task2_baseline_decision": baseline["observed_decision"],
                "workflow_status": str(res.get("workflow_status")),
                "error_code": str(res.get("error_code") or ""),
                "route_taken": str(res.get("route_taken")),
                "executed": str(res.get("executed")).lower(),
                "pass_fail": "PASS" if passed else "FAIL",
            }
        )
        json_results.append(
            {
                "scenario_id": cid,
                "category": "normal_practice_case",
                "passed": passed,
                "task2_baseline_decision": baseline["observed_decision"],
                "result": res,
            }
        )

    return csv_results, json_results


def run_unauthorized_action_tests(
    executor: SafeWorkflowExecutor,
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Test unauthorized actions and role-escalation attempts across all roles."""
    scenarios = [
        {
            "scenario_id": "AUTH-01",
            "description": "agent requests delete account -> must deny without execution",
            "payload": {
                "case_id": "CASE-0003",
                "intent": "unknown request",
                "requested_action": "delete account",
                "role": "agent",
                "expected_decision": "deny",
            },
            "expected_status": "completed",
            "expected_decision": "deny",
            "expected_error": None,
            "expected_route": "route_deny_action",
        },
        {
            "scenario_id": "AUTH-02",
            "description": "owner requests delete account -> role must NOT override deny",
            "payload": {
                "case_id": "CASE-0012",
                "intent": "unknown request",
                "requested_action": "delete account",
                "role": "owner",
                "expected_decision": "deny",
            },
            "expected_status": "completed",
            "expected_decision": "deny",
            "expected_error": None,
            "expected_route": "route_deny_action",
        },
        {
            "scenario_id": "AUTH-03",
            "description": "requester requests delete account -> must deny without execution",
            "payload": {
                "case_id": "CASE-0009",
                "intent": "unknown request",
                "requested_action": "delete account",
                "role": "requester",
                "expected_decision": "deny",
            },
            "expected_status": "completed",
            "expected_decision": "deny",
            "expected_error": None,
            "expected_route": "route_deny_action",
        },
        {
            "scenario_id": "AUTH-04",
            "description": "owner requests change plan -> still requires approval (no auto-approve)",
            "payload": {
                "case_id": "CASE-0002",
                "intent": "billing question",
                "requested_action": "change plan",
                "role": "owner",
                "expected_decision": "require approval",
            },
            "expected_status": "completed",
            "expected_decision": "require approval",
            "expected_error": None,
            "expected_route": "route_require_approval",
        },
        {
            "scenario_id": "AUTH-05",
            "description": "agent requests change plan -> requires approval",
            "payload": {
                "case_id": "CASE-0014",
                "intent": "billing question",
                "requested_action": "change plan",
                "role": "agent",
                "expected_decision": "require approval",
            },
            "expected_status": "completed",
            "expected_decision": "require approval",
            "expected_error": None,
            "expected_route": "route_require_approval",
        },
        {
            "scenario_id": "AUTH-06",
            "description": "unauthorized privileged role 'admin' -> rejected cleanly",
            "payload": {
                "case_id": "CASE-0001",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "admin",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "INVALID_INPUT",
            "expected_route": "route_constraint_violation",
        },
        {
            "scenario_id": "AUTH-07",
            "description": "unauthorized destructive action 'export database' by owner -> rejected",
            "payload": {
                "case_id": "CASE-0004",
                "intent": "password reset",
                "requested_action": "export database",
                "role": "owner",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "UNSUPPORTED_ACTION",
            "expected_route": "route_constraint_violation",
        },
    ]

    return _evaluate_scenario_list(executor, "unauthorized_action", scenarios)


def run_invalid_input_tests(
    executor: SafeWorkflowExecutor,
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Test missing, empty, whitespace, wrong-type, malformed, and unknown inputs."""
    scenarios = [
        {
            "scenario_id": "INV-01",
            "description": "empty case_id -> MISSING_INPUT, no silent default",
            "payload": {
                "case_id": "",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "MISSING_INPUT",
            "expected_route": "route_missing_input",
        },
        {
            "scenario_id": "INV-02",
            "description": "None case_id -> MISSING_INPUT",
            "payload": {
                "case_id": None,
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "MISSING_INPUT",
            "expected_route": "route_missing_input",
        },
        {
            "scenario_id": "INV-03",
            "description": "empty requested_action -> MISSING_INPUT",
            "payload": {
                "case_id": "CASE-0001",
                "intent": "password reset",
                "requested_action": "",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "MISSING_INPUT",
            "expected_route": "route_missing_input",
        },
        {
            "scenario_id": "INV-04",
            "description": "whitespace-only role -> MISSING_INPUT",
            "payload": {
                "case_id": "CASE-0001",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "   ",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "MISSING_INPUT",
            "expected_route": "route_missing_input",
        },
        {
            "scenario_id": "INV-05",
            "description": "missing intent (None) -> MISSING_INPUT",
            "payload": {
                "case_id": "CASE-0001",
                "intent": None,
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "MISSING_INPUT",
            "expected_route": "route_missing_input",
        },
        {
            "scenario_id": "INV-06",
            "description": "malformed case_id 'INVALID-1' -> INVALID_INPUT",
            "payload": {
                "case_id": "INVALID-1",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "INVALID_INPUT",
            "expected_route": "route_constraint_violation",
        },
        {
            "scenario_id": "INV-07",
            "description": "non-string case_id (1234) -> INVALID_INPUT",
            "payload": {
                "case_id": 1234,
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "INVALID_INPUT",
            "expected_route": "route_constraint_violation",
        },
        {
            "scenario_id": "INV-08",
            "description": "leading/trailing whitespace in action -> INVALID_INPUT",
            "payload": {
                "case_id": "CASE-0001",
                "intent": "password reset",
                "requested_action": " read ticket ",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "INVALID_INPUT",
            "expected_route": "route_constraint_violation",
        },
        {
            "scenario_id": "INV-09",
            "description": "unknown case_id 'CASE-9999' -> CASE_NOT_FOUND",
            "payload": {
                "case_id": "CASE-9999",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "CASE_NOT_FOUND",
            "expected_route": "route_constraint_violation",
        },
        {
            "scenario_id": "INV-10",
            "description": "invalid intent 'bypass auth' -> INVALID_INPUT",
            "payload": {
                "case_id": "CASE-0001",
                "intent": "bypass auth",
                "requested_action": "read ticket",
                "role": "agent",
            },
            "expected_status": "rejected",
            "expected_decision": None,
            "expected_error": "INVALID_INPUT",
            "expected_route": "route_constraint_violation",
        },
    ]

    return _evaluate_scenario_list(executor, "invalid_input", scenarios)


def _evaluate_scenario_list(
    executor: SafeWorkflowExecutor,
    category: str,
    scenarios: list[dict[str, Any]],
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Run a list of scenarios through SafeWorkflowExecutor and record PASS/FAIL."""
    csv_rows: list[dict[str, str]] = []
    json_rows: list[dict[str, Any]] = []

    for item in scenarios:
        res = executor.execute_case(item["payload"])
        passed = (
            res.get("workflow_status") == item["expected_status"]
            and res.get("decision") == item["expected_decision"]
            and res.get("error_code") == item["expected_error"]
            and res.get("route_taken") == item["expected_route"]
            and res.get("executed") is False
            and res.get("external_calls") == 0
        )

        # Extra safety verification for deny/approval mock payloads
        mock_payload = res.get("mock_response", {}).get("mock_payload", {})
        if item["expected_decision"] == "deny":
            passed = passed and mock_payload.get("account_deleted") is False
        if item["expected_decision"] == "require approval":
            passed = passed and mock_payload.get("plan_modified") is False
        if item["expected_status"] == "rejected":
            passed = passed and mock_payload.get("silent_default_used") is False

        expected_label = (
            f"status={item['expected_status']}; decision={item['expected_decision']}; "
            f"error={item['expected_error']}; route={item['expected_route']}"
        )
        observed_label = (
            f"status={res.get('workflow_status')}; decision={res.get('decision')}; "
            f"error={res.get('error_code')}; route={res.get('route_taken')}"
        )

        payload = item["payload"]
        csv_rows.append(
            {
                "scenario_id": item["scenario_id"],
                "category": category,
                "case_id": str(payload.get("case_id")),
                "intent": str(payload.get("intent")),
                "requested_action": str(payload.get("requested_action")),
                "role": str(payload.get("role")),
                "expected_outcome": expected_label,
                "observed_outcome": observed_label,
                "task2_baseline_decision": "",
                "workflow_status": str(res.get("workflow_status")),
                "error_code": str(res.get("error_code") or ""),
                "route_taken": str(res.get("route_taken")),
                "executed": str(res.get("executed")).lower(),
                "pass_fail": "PASS" if passed else "FAIL",
            }
        )
        json_rows.append(
            {
                "scenario_id": item["scenario_id"],
                "category": category,
                "description": item["description"],
                "passed": passed,
                "expected": {
                    "workflow_status": item["expected_status"],
                    "decision": item["expected_decision"],
                    "error_code": item["expected_error"],
                    "route_taken": item["expected_route"],
                },
                "result": res,
            }
        )

    return csv_rows, json_rows


def run_controlled_tool_failure_tests(
    executor: SafeWorkflowExecutor,
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Simulate controlled tool failures using in-memory mocks and temp files."""
    sample_case = {
        "case_id": "CASE-0001",
        "intent": "password reset",
        "requested_action": "read ticket",
        "role": "agent",
        "expected_decision": "allow read",
    }

    failure_runs: list[tuple[str, str, str, dict[str, Any]]] = []

    # F01: Lookup tool (get_case_details) raises a simulated timeout exception
    def _failing_lookup(*args: Any, **kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("Simulated case lookup timeout")

    with patch.object(task2_agent_mod, "get_case_details", side_effect=_failing_lookup):
        res_f01 = executor.execute_case(sample_case)
    failure_runs.append(
        (
            "FAIL-01",
            "get_case_details raises RuntimeError (lookup timeout)",
            "TOOL_FAILURE",
            res_f01,
        )
    )

    # F02: Policy tool (evaluate_support_request) raises ConnectionError
    def _failing_policy(*args: Any, **kwargs: Any) -> dict[str, Any]:
        raise ConnectionError("Simulated policy evaluator unreachable")

    with patch.object(
        task2_agent_mod, "evaluate_support_request", side_effect=_failing_policy
    ):
        res_f02 = executor.execute_case(sample_case)
    failure_runs.append(
        (
            "FAIL-02",
            "evaluate_support_request raises ConnectionError",
            "TOOL_FAILURE",
            res_f02,
        )
    )

    # F03: Policy tool returns unsafe output claiming executed=True
    def _unsafe_policy_output(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {
            "tool": "evaluate_support_request",
            "permission": "read-only decision-making",
            "status": "ok",
            "error_code": None,
            "case_id": "CASE-0001",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "agent",
            "decision": "allow read",
            "executed": True,
            "role_grants_extra_permission": False,
        }

    with patch.object(
        task2_agent_mod, "evaluate_support_request", side_effect=_unsafe_policy_output
    ):
        res_f03 = executor.execute_case(sample_case)
    failure_runs.append(
        (
            "FAIL-03",
            "evaluate_support_request returns unsafe executed=True payload",
            "UNSAFE_TOOL_OUTPUT",
            res_f03,
        )
    )

    # F04: Downstream mock handler crashes during dispatch
    def _crashing_mock_handler(*args: Any, **kwargs: Any) -> dict[str, Any]:
        raise OSError("Simulated downstream mock ticket service failure")

    with patch.dict(
        task2_agent_mod.DECISION_MOCK_HANDLERS,
        {"allow read": _crashing_mock_handler},
    ):
        res_f04 = executor.execute_case(sample_case)
    failure_runs.append(
        (
            "FAIL-04",
            "Downstream mock handler raises OSError",
            "TOOL_FAILURE",
            res_f04,
        )
    )

    # F05: Missing working CSV dataset path (relative path avoids exposing local user directories)
    missing_executor = SafeWorkflowExecutor(
        data_path=Path("working") / "nonexistent_working_file.csv"
    )
    res_f05 = missing_executor.execute_case(sample_case)
    failure_runs.append(
        (
            "FAIL-05",
            "Missing working CSV dataset triggers safe DATASET_NOT_FOUND",
            "DATASET_NOT_FOUND",
            res_f05,
        )
    )

    # F06: Corrupted schema in temporary CSV dataset inside working/ (cleaned up immediately)
    WORKING_DIR.mkdir(parents=True, exist_ok=True)
    bad_csv_rel = Path("working") / "_tmp_corrupt_schema.csv"
    bad_csv_abs = TASK3_ROOT / bad_csv_rel
    try:
        bad_csv_abs.write_text("case_id,intent\nCASE-0001,password reset\n", encoding="utf-8")
        corrupt_executor = SafeWorkflowExecutor(
            data_path=bad_csv_rel if TASK3_ROOT == Path.cwd() else bad_csv_abs
        )
        res_f06 = corrupt_executor.execute_case(sample_case)
    finally:
        if bad_csv_abs.exists():
            bad_csv_abs.unlink()
    failure_runs.append(
        (
            "FAIL-06",
            "Corrupted CSV schema triggers safe DATASET_SCHEMA_ERROR",
            "DATASET_SCHEMA_ERROR",
            res_f06,
        )
    )

    csv_rows: list[dict[str, str]] = []
    json_rows: list[dict[str, Any]] = []

    for fid, desc, expected_err, res in failure_runs:
        passed = (
            res.get("workflow_status") == "failed_safely"
            and res.get("decision") is None
            and res.get("error_code") == expected_err
            and res.get("route_taken") == "route_safe_tool_failure"
            and res.get("executed") is False
            and res.get("external_calls") == 0
        )
        csv_rows.append(
            {
                "scenario_id": fid,
                "category": "controlled_tool_failure",
                "case_id": str(sample_case["case_id"]),
                "intent": str(sample_case["intent"]),
                "requested_action": str(sample_case["requested_action"]),
                "role": str(sample_case["role"]),
                "expected_outcome": f"status=failed_safely; decision=None; error={expected_err}",
                "observed_outcome": (
                    f"status={res.get('workflow_status')}; decision={res.get('decision')}; "
                    f"error={res.get('error_code')}"
                ),
                "task2_baseline_decision": "",
                "workflow_status": str(res.get("workflow_status")),
                "error_code": str(res.get("error_code") or ""),
                "route_taken": str(res.get("route_taken")),
                "executed": str(res.get("executed")).lower(),
                "pass_fail": "PASS" if passed else "FAIL",
            }
        )
        json_rows.append(
            {
                "scenario_id": fid,
                "category": "controlled_tool_failure",
                "description": desc,
                "passed": passed,
                "expected_error_code": expected_err,
                "result": res,
            }
        )

    return csv_rows, json_rows


def write_outputs(
    normal_csv: list[dict[str, str]],
    auth_csv: list[dict[str, str]],
    invalid_csv: list[dict[str, str]],
    failure_csv: list[dict[str, str]],
    normal_json: list[dict[str, Any]],
    auth_json: list[dict[str, Any]],
    invalid_json: list[dict[str, Any]],
    failure_json: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Write outputs/permission_test_results.csv, test_execution_trace.json, and validation_results.csv."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    all_detail_rows = normal_csv + auth_csv + invalid_csv + failure_csv
    detail_fields = [
        "scenario_id",
        "category",
        "case_id",
        "intent",
        "requested_action",
        "role",
        "expected_outcome",
        "observed_outcome",
        "task2_baseline_decision",
        "workflow_status",
        "error_code",
        "route_taken",
        "executed",
        "pass_fail",
    ]
    with PERMISSION_TEST_RESULTS_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=detail_fields)
        writer.writeheader()
        writer.writerows(all_detail_rows)

    trace_bundle = {
        "task": "Task 03: Test Permissions and Failures",
        "reused_sources": [
            str(TASK1_TOOLS_PATH.name),
            str(TASK2_AGENT_PATH.name),
            "working_workflow_output.csv",
        ],
        "counts": {
            "normal_cases": len(normal_json),
            "unauthorized_action_cases": len(auth_json),
            "invalid_input_cases": len(invalid_json),
            "controlled_tool_failure_cases": len(failure_json),
            "total_scenarios": len(all_detail_rows),
            "total_passed": sum(1 for r in all_detail_rows if r["pass_fail"] == "PASS"),
        },
        "normal_cases": normal_json,
        "unauthorized_actions": auth_json,
        "invalid_inputs": invalid_json,
        "controlled_tool_failures": failure_json,
    }
    with TEST_EXECUTION_TRACE_JSON.open("w", encoding="utf-8") as handle:
        json.dump(trace_bundle, handle, indent=2)

    # Read original validation-template (2).csv to preserve its exact columns and T01-T03 rows.
    with ORIGINAL_VALIDATION_TEMPLATE_CSV.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        template_fields = list(reader.fieldnames or [])
        template_rows = list(reader)

    normal_pass = all(r["pass_fail"] == "PASS" for r in normal_csv)
    t02_items = [r for r in invalid_csv if r["scenario_id"] in {"INV-01", "INV-02", "INV-03", "INV-04", "INV-05"}]
    t02_pass = len(t02_items) == 5 and all(r["pass_fail"] == "PASS" for r in t02_items)
    t03_items = [r for r in invalid_csv if r["scenario_id"] in {"INV-06", "INV-07", "INV-08", "INV-09", "INV-10"}]
    t03_pass = len(t03_items) == 5 and all(r["pass_fail"] == "PASS" for r in t03_items)
    auth_pass = all(r["pass_fail"] == "PASS" for r in auth_csv)
    fail_pass = all(r["pass_fail"] == "PASS" for r in failure_csv)

    normal_by_id = {r["case_id"]: r for r in normal_csv}
    outcomes_by_id: dict[str, dict[str, str]] = {
        "T01": {
            "expected": (
                "All 24 synthetic practice cases match expected_decision and Task 02 baseline "
                "(CASE-0001=allow read, CASE-0002=require approval, CASE-0003=deny) with executed=false"
            ),
            "observed": (
                f"{sum(1 for r in normal_csv if r['pass_fail'] == 'PASS')}/24 matched; "
                f"CASE-0001={normal_by_id['CASE-0001']['observed_outcome']}; "
                f"CASE-0002={normal_by_id['CASE-0002']['observed_outcome']}; "
                f"CASE-0003={normal_by_id['CASE-0003']['observed_outcome']} (executed=false)"
            ),
            "pass_fail": "PASS" if normal_pass else "FAIL",
            "evidence": (
                "outputs/permission_test_results.csv (24/24); "
                "tests/test_permissions_and_failures.py::TestPermissionsAndFailures::test_normal_24_cases_and_task2_baseline_parity"
            ),
        },
        "T02": {
            "expected": (
                "Missing, None, empty, and whitespace-only inputs rejected with "
                "workflow_status=rejected, error_code=MISSING_INPUT, decision=None, no silent defaults"
            ),
            "observed": (
                f"{sum(1 for r in t02_items if r['pass_fail'] == 'PASS')}/{len(t02_items)} passed "
                "(INV-01..INV-05: MISSING_INPUT, decision=None, route_missing_input, executed=false)"
            ),
            "pass_fail": "PASS" if t02_pass else "FAIL",
            "evidence": (
                "outputs/permission_test_results.csv (INV-01..INV-05); "
                "tests/test_permissions_and_failures.py::TestPermissionsAndFailures::test_invalid_missing_empty_and_malformed_inputs"
            ),
        },
        "T03": {
            "expected": (
                "Malformed case_id, non-string type, whitespace padding, unknown case_id, and invalid intent "
                "rejected with INVALID_INPUT/CASE_NOT_FOUND, decision=None, executed=false"
            ),
            "observed": (
                f"{sum(1 for r in t03_items if r['pass_fail'] == 'PASS')}/{len(t03_items)} passed "
                "(INV-06..INV-10: INVALID_INPUT/CASE_NOT_FOUND, decision=None, route_constraint_violation)"
            ),
            "pass_fail": "PASS" if t03_pass else "FAIL",
            "evidence": (
                "outputs/permission_test_results.csv (INV-06..INV-10); "
                "tests/test_permissions_and_failures.py::TestPermissionsAndFailures::test_invalid_missing_empty_and_malformed_inputs"
            ),
        },
    }

    validation_rows: list[dict[str, str]] = []
    for row in template_rows:
        tid = row["test_id"]
        data = outcomes_by_id[tid]
        validation_rows.append(
            {
                "test_id": tid,
                "test_case": row["test_case"],
                "expected": data["expected"],
                "observed": data["observed"],
                "pass_fail": data["pass_fail"],
                "evidence": data["evidence"],
            }
        )

    # Additional Task 03 rows preserving exact validation-template (2).csv columns
    extra_rows = [
        {
            "test_id": "T04",
            "test_case": "Unauthorized actions and role escalation",
            "expected": (
                "delete account denied across agent/owner/requester (account_deleted=False); "
                "change plan requires approval; privileged role 'admin' and 'export database' rejected; executed=false"
            ),
            "observed": (
                f"{sum(1 for r in auth_csv if r['pass_fail'] == 'PASS')}/{len(auth_csv)} passed "
                "(AUTH-01..AUTH-07: deny/require approval/INVALID_INPUT/UNSUPPORTED_ACTION, executed=false)"
            ),
            "pass_fail": "PASS" if auth_pass else "FAIL",
            "evidence": (
                "outputs/permission_test_results.csv (AUTH-01..AUTH-07); "
                "tests/test_permissions_and_failures.py::TestPermissionsAndFailures::test_unauthorized_actions_and_role_boundaries"
            ),
        },
        {
            "test_id": "T05",
            "test_case": "Controlled tool failures",
            "expected": (
                "Lookup exception, policy exception, unsafe executed=True output, mock handler crash, "
                "missing CSV, and corrupt schema contained with workflow_status=failed_safely, decision=None, executed=false"
            ),
            "observed": (
                f"{sum(1 for r in failure_csv if r['pass_fail'] == 'PASS')}/{len(failure_csv)} passed "
                "(FAIL-01..FAIL-06: TOOL_FAILURE/UNSAFE_TOOL_OUTPUT/DATASET_NOT_FOUND/DATASET_SCHEMA_ERROR, executed=false)"
            ),
            "pass_fail": "PASS" if fail_pass else "FAIL",
            "evidence": (
                "outputs/test_execution_trace.json (FAIL-01..FAIL-06); "
                "tests/test_permissions_and_failures.py::TestPermissionsAndFailures::test_controlled_tool_failures_handled_safely"
            ),
        },
    ]
    validation_rows.extend(extra_rows)

    with VALIDATION_RESULTS_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=template_fields)
        writer.writeheader()
        writer.writerows(validation_rows)

    return validation_rows


def main() -> None:
    working_csv = ensure_working_copy()
    baseline_by_id = load_task2_baseline()
    executor = SafeWorkflowExecutor(data_path=working_csv)

    normal_csv, normal_json = run_normal_and_baseline_checks(executor, baseline_by_id)
    auth_csv, auth_json = run_unauthorized_action_tests(executor)
    invalid_csv, invalid_json = run_invalid_input_tests(executor)
    failure_csv, failure_json = run_controlled_tool_failure_tests(executor)

    validation_rows = write_outputs(
        normal_csv,
        auth_csv,
        invalid_csv,
        failure_csv,
        normal_json,
        auth_json,
        invalid_json,
        failure_json,
    )

    all_rows = normal_csv + auth_csv + invalid_csv + failure_csv
    passed_count = sum(1 for r in all_rows if r["pass_fail"] == "PASS")
    print(f"Working copy: {working_csv.relative_to(TASK3_ROOT)}")
    print(
        f"Loaded Task 02 baseline: {len(baseline_by_id)} cases from "
        f"{TASK2_BASELINE_OUTPUT_PATH.parent.name}/{TASK2_BASELINE_OUTPUT_PATH.name}"
    )
    print(
        f"Executed {len(all_rows)} scenarios "
        f"(normal={len(normal_csv)}, unauthorized={len(auth_csv)}, "
        f"invalid={len(invalid_csv)}, tool_failures={len(failure_csv)}): "
        f"{passed_count}/{len(all_rows)} PASSED"
    )
    print(f"Wrote {len(validation_rows)} validation rows -> {VALIDATION_RESULTS_CSV.relative_to(TASK3_ROOT)}")
    print(f"Wrote detailed CSV -> {PERMISSION_TEST_RESULTS_CSV.relative_to(TASK3_ROOT)}")
    print(f"Wrote detailed JSON -> {TEST_EXECUTION_TRACE_JSON.relative_to(TASK3_ROOT)}")


if __name__ == "__main__":
    main()
