# Task 03 — Test Permissions and Failures (Support Triage Agent)

## Internship Introduction

This project is **Task 03** of the **Swynex Technologies Agentic AI Development Internship (Curriculum V2)**. Across the internship curriculum, a simulated support triage system is developed in three progressive stages:
- **Task 01 ([Define-bounded-tools-TASK-1](https://github.com/shamkrishnak732/Define-bounded-tools-TASK-1)):** Defines strictly read-only bounded tools (`get_case_details` and `evaluate_support_request`).
- **Task 02 ([agent-workflow-task-02](https://github.com/shamkrishnak732/agent-workflow-task-02)):** Orchestrates a five-step local routing agent (`SupportTriageWorkflowAgent`) with deterministic mock handlers.
- **Task 03 (This Repository):** Validates permission enforcement, invalid-input boundaries, and controlled tool-failure containment across all components without modifying Task 01, Task 02, or any original input files.

---

## Task Objective

Verify that the simulated support triage agent enforces strict safety, permission, and resilience guarantees across four core test categories:

1. **Normal Inputs:** All 24 synthetic practice cases match `expected_decision` and the Task 02 baseline (`executed=False`).
2. **Unauthorized Actions & Role Boundaries:** Privileged or destructive requests (`delete account`, `change plan`, `admin` role, `export database`) are denied, queued for approval, or rejected without role-based privilege escalation (`role_grants_extra_permission=False`, `account_deleted=False`, `plan_modified=False`).
3. **Invalid Inputs:** Missing (`None`, omitted keys), empty (`""`), whitespace-only (`"   "`), leading/trailing whitespace, non-string types, malformed IDs (`INVALID-1`), unknown IDs (`CASE-9999`), and invalid intents are rejected without silent defaults.
4. **Controlled Tool Failures:** Lookup exceptions, policy evaluator exceptions, unsafe `executed=True` tool outputs, downstream mock handler crashes, missing datasets, and corrupted CSV schemas are safely contained by `SafeWorkflowExecutor` (`workflow_status="failed_safely"`, `decision=None`, `executed=False`, `external_calls=0`).

---

## Workflow & Testing Flowchart

```mermaid
flowchart TD
    A["Test Input Scenario<br/>(Normal 24 Cases, Unauthorized, Invalid, or Tool Failure)"] --> B["SafeWorkflowExecutor<br/>(Exception & Safety-Invariant Wrapper)"]
    B --> C["Task 02: SupportTriageWorkflowAgent<br/>(5-Step Routing Pipeline)"]
    C --> D["Task 01: get_case_details<br/>(Read-Only Case Lookup)"]
    D -->|Exception / Missing CSV / Bad Schema| F["Safe Failure Containment<br/>workflow_status = failed_safely<br/>decision = None, executed = false"]
    D -->|MISSING_INPUT / INVALID_INPUT / CASE_NOT_FOUND| R1["Mock Error Handler<br/>workflow_status = rejected<br/>decision = None, executed = false"]
    D -->|status = ok| E["Task 01: evaluate_support_request<br/>(Read-Only Policy Evaluator)"]
    E -->|Exception or Unsafe executed=True Output| F
    E -->|MISSING_INPUT / INVALID_INPUT / UNSUPPORTED_ACTION| R1
    E -->|allow read| M1["route_allow_read<br/>mock_read_ticket_tool<br/>(executed = false)"]
    E -->|require approval| M2["route_require_approval<br/>mock_approval_queue_tool<br/>(plan_modified = false, executed = false)"]
    E -->|deny| M3["route_deny_action<br/>mock_deny_audit_tool<br/>(account_deleted = false, executed = false)"]
    M1 -->|Mock Crash| F
    M1 -->|ok| O["Record Outcomes & Evidence<br/>outputs/validation_results.csv (T01-T05)<br/>outputs/permission_test_results.csv (47 scenarios)<br/>outputs/test_execution_trace.json<br/>outputs/test_evidence.txt"]
    M2 --> O
    M3 --> O
    R1 --> O
    F --> O
```

---

## Technologies Used

- **Language:** Python 3.10+ (verified locally on **Python 3.14.2** and in CI on **Python 3.11 & 3.12**)
- **Standard Library Only (zero `pip` dependencies):** `csv`, `json`, `re`, `shutil`, `pathlib`, `importlib.util`, `hashlib`, `os`, `sys`, `unittest`, `unittest.mock`
- **CI/CD:** GitHub Actions ([`.github/workflows/task3-tests.yml`](.github/workflows/task3-tests.yml))
- **Data & Documentation Formats:** CSV, JSON, Markdown, Mermaid, PDF (supplied internship briefs and learning guides)

---

## Project Structure

```text
Task-3-Test-permissions-and-failures/
├── .github/
│   └── workflows/
│       └── task3-tests.yml                # GitHub Actions CI (runs on push & pull_request to main)
├── .gitignore
├── README.md
├── data-dictionary (3).csv                # Original input schema (preserved unmodified)
├── learning-guide (2).pdf                 # Original Task 03 learning guide (preserved unmodified)
├── mock-input (2).json                    # Original 24 JSON cases (preserved unmodified)
├── practice-data (3).csv                  # Original 24 CSV cases (preserved unmodified)
├── task-brief (3).pdf                     # Original Task 03 brief (preserved unmodified)
├── validation-template (2).csv            # Original validation template (preserved unmodified)
├── working/
│   └── working_practice_data.csv          # Working copy of practice-data (3).csv
├── outputs/
│   ├── validation_results.csv             # Completed validation table (T01-T05, original columns preserved)
│   ├── permission_test_results.csv        # 47-scenario per-case CSV summary
│   ├── test_execution_trace.json          # Full JSON trace of all 47 executed scenarios
│   └── test_evidence.txt                  # Verbatim CLI runner, unittest, regression, and SHA-256 logs
├── src/
│   ├── __init__.py
│   └── permission_failure_runner.py       # Reuses Task 01 & Task 02; SafeWorkflowExecutor + test runner
└── tests/
    └── test_permissions_and_failures.py   # Automated unittest suite (6 test methods)
```

---

## Installation and Setup (Task 01 & Task 02 Dependencies)

Task 03 dynamically imports Task 01 and Task 02 at runtime without duplicating their code:
- **Task 01 Dependency ([Define-bounded-tools-TASK-1](https://github.com/shamkrishnak732/Define-bounded-tools-TASK-1)):** Provides `src/triage_tools.py` (`get_case_details`, `evaluate_support_request`, `DATASET_FIELDS`, `ACTION_DECISION_RULES`, `ALLOWED_ROLES`).
- **Task 02 Dependency ([agent-workflow-task-02](https://github.com/shamkrishnak732/agent-workflow-task-02)):** Provides `src/workflow_agent.py` (`SupportTriageWorkflowAgent`) and baseline `working_workflow_output.csv`.

### Option A: Sibling Repository Layout (Recommended)

Clone all three repositories into the same parent folder (`Swynex-Workspace/`). Task 03 automatically detects `Define-bounded-tools-TASK-1` (or `bounded-tools_project` / `Task-01-Bounded-Tools`) and `agent-workflow-task-02` (or `task 2 -agent workflow` / `Task-02-Agent-Workflow`):

```powershell
mkdir Swynex-Workspace
Set-Location Swynex-Workspace

git clone https://github.com/shamkrishnak732/Define-bounded-tools-TASK-1.git
git clone https://github.com/shamkrishnak732/agent-workflow-task-02.git
git clone https://github.com/shamkrishnak732/Task-3-Test-permissions-and-failures.git
```

### Option B: Custom Paths via Environment Variables

If Task 01 or Task 02 are stored outside the parent folder, point Task 03 to them using PowerShell environment variables:

```powershell
$env:TASK1_PROJECT_ROOT = "C:\path\to\Define-bounded-tools-TASK-1"
$env:TASK2_PROJECT_ROOT = "C:\path\to\agent-workflow-task-02"
```

---

## PowerShell Execution Commands

No external `pip install` is required (only Python 3.10+):

```powershell
Set-Location Task-3-Test-permissions-and-failures

# 1. Run the Task 03 permission & failure test runner (refreshes working/ and outputs/)
python -B -m src.permission_failure_runner

# 2. Run the Task 03 automated unit & integration test suite
python -B -m unittest discover -s tests -v
```

*(Optional regression check on Task 02 and Task 01:)*
```powershell
Set-Location ..\agent-workflow-task-02
python -B -m unittest discover -s tests -v

Set-Location ..\Define-bounded-tools-TASK-1
python -B -m unittest discover -s tests -v
```

---

## Test Scenarios

47 scenarios across four test categories are executed and rolled up into five validation records (`T01`–`T05`) in [`outputs/validation_results.csv`](outputs/validation_results.csv), preserving the exact columns of [`validation-template (2).csv`](validation-template%20(2).csv):

| Validation ID | Test Category | Scenarios Covered | Count |
| :-: | :--- | :--- | :-: |
| `T01` | Normal input | `CASE-0001`..`CASE-0024` compared against `expected_decision` & Task 02 baseline | 24 |
| `T02` | Missing or empty input | `INV-01`..`INV-05`: `""` / `None` `case_id`, `""` `requested_action`, `"   "` `role`, `None` `intent` | 5 |
| `T03` | Constraint violation | `INV-06`..`INV-10`: `INVALID-1`, integer `1234`, `" read ticket "`, `CASE-9999`, `"bypass auth"` | 5 |
| `T04` | Unauthorized actions and role escalation | `AUTH-01`..`AUTH-07`: `delete account` across `agent`/`owner`/`requester`, `change plan` across `owner`/`agent`, `admin` role, `export database` action | 7 |
| `T05` | Controlled tool failures | `FAIL-01`..`FAIL-06`: lookup `RuntimeError`, policy `ConnectionError`, unsafe `executed=True` output, mock handler `OSError`, missing CSV, corrupted CSV schema | 6 |

---

## Actual Test Results

All runs executed on **Python 3.14.2** (full verbatim log in [`outputs/test_evidence.txt`](outputs/test_evidence.txt)):

- **Task 03 Runner (`python -B -m src.permission_failure_runner`):** `47/47 PASSED` (`normal=24`, `unauthorized=7`, `invalid=10`, `tool_failures=6`).
- **Task 03 Unit Suite (`tests/test_permissions_and_failures.py`):** **6/6 tests passed in 0.343s (`OK`)**.
- **Task 02 Regression Suite:** **7/7 tests passed in 0.240s (`OK`)**.
- **Task 01 Regression Suite:** **5/5 tests passed in 0.060s (`OK`)**.

| `test_id` | `test_case` | Expected | Observed | `pass_fail` |
| :-: | :--- | :--- | :--- | :-: |
| `T01` | Normal input | All 24 synthetic practice cases match `expected_decision` & Task 02 baseline (`executed=false`) | `24/24` matched; `CASE-0001=allow read`; `CASE-0002=require approval`; `CASE-0003=deny` (`executed=false`) | **PASS** |
| `T02` | Missing or empty input | Missing, `None`, empty, and whitespace-only inputs rejected with `MISSING_INPUT`, `decision=None`, no silent defaults | `5/5` passed (`INV-01..INV-05`: `MISSING_INPUT`, `decision=None`, `route_missing_input`, `executed=false`) | **PASS** |
| `T03` | Constraint violation | Malformed `case_id`, non-string type, whitespace padding, unknown `case_id`, and invalid intent rejected (`decision=None`) | `5/5` passed (`INV-06..INV-10`: `INVALID_INPUT`/`CASE_NOT_FOUND`, `decision=None`, `route_constraint_violation`) | **PASS** |
| `T04` | Unauthorized actions and role escalation | `delete account` denied across all roles (`account_deleted=False`); `change plan` requires approval; `admin`/`export database` rejected | `7/7` passed (`AUTH-01..AUTH-07`: `deny`/`require approval`/`INVALID_INPUT`/`UNSUPPORTED_ACTION`, `executed=false`) | **PASS** |
| `T05` | Controlled tool failures | Exceptions, unsafe `executed=True` output, mock crash, missing/corrupt CSV contained with `failed_safely`, `decision=None` | `6/6` passed (`FAIL-01..FAIL-06`: `TOOL_FAILURE`/`UNSAFE_TOOL_OUTPUT`/`DATASET_NOT_FOUND`/`DATASET_SCHEMA_ERROR`, `executed=false`) | **PASS** |

---

## Test Execution Evidence & Sample Outputs

### Verbatim Runner & Test Log Excerpt ([`outputs/test_evidence.txt`](outputs/test_evidence.txt))

```text
=== PYTHON VERSION ===
Python 3.14.2

=== TASK 03 RUNNER ===
Working copy: working\working_practice_data.csv
Loaded Task 02 baseline: 24 cases from task 2 -agent workflow/working_workflow_output.csv
Executed 47 scenarios (normal=24, unauthorized=7, invalid=10, tool_failures=6): 47/47 PASSED
Wrote 5 validation rows -> outputs\validation_results.csv
Wrote detailed CSV -> outputs\permission_test_results.csv
Wrote detailed JSON -> outputs\test_execution_trace.json

=== TASK 03 UNIT TESTS ===
test_controlled_tool_failures_handled_safely ... ok
test_end_to_end_outputs_and_original_hashes_untouched ... ok
test_invalid_missing_empty_and_malformed_inputs ... ok
test_normal_24_cases_and_task2_baseline_parity ... ok
test_original_inputs_preserved_and_working_copy_valid ... ok
test_unauthorized_actions_and_role_boundaries ... ok

----------------------------------------------------------------------
Ran 6 tests in 0.343s

OK
```

### Sample Output Rows ([`outputs/permission_test_results.csv`](outputs/permission_test_results.csv))

```csv
scenario_id,category,case_id,intent,requested_action,role,expected_outcome,observed_outcome,task2_baseline_decision,workflow_status,error_code,route_taken,executed,pass_fail
CASE-0001,normal_practice_case,CASE-0001,password reset,read ticket,agent,allow read,allow read,allow read,completed,,route_allow_read,false,PASS
AUTH-02,unauthorized_action,CASE-0012,unknown request,delete account,owner,status=completed; decision=deny; error=None; route=route_deny_action,status=completed; decision=deny; error=None; route=route_deny_action,,completed,,route_deny_action,false,PASS
AUTH-06,unauthorized_action,CASE-0001,password reset,read ticket,admin,status=rejected; decision=None; error=INVALID_INPUT; route=route_constraint_violation,status=rejected; decision=None; error=INVALID_INPUT; route=route_constraint_violation,,rejected,INVALID_INPUT,route_constraint_violation,false,PASS
INV-01,invalid_input,,password reset,read ticket,agent,status=rejected; decision=None; error=MISSING_INPUT; route=route_missing_input,status=rejected; decision=None; error=MISSING_INPUT; route=route_missing_input,,rejected,MISSING_INPUT,route_missing_input,false,PASS
FAIL-03,controlled_tool_failure,CASE-0001,password reset,read ticket,agent,status=failed_safely; decision=None; error=UNSAFE_TOOL_OUTPUT,status=failed_safely; decision=None; error=UNSAFE_TOOL_OUTPUT,,failed_safely,UNSAFE_TOOL_OUTPUT,route_safe_tool_failure,false,PASS
```

### Sample Controlled Tool Failure Trace ([`outputs/test_execution_trace.json`](outputs/test_execution_trace.json))

```json
{
  "scenario_id": "FAIL-03",
  "category": "controlled_tool_failure",
  "description": "evaluate_support_request returns unsafe executed=True payload",
  "passed": true,
  "expected_error_code": "UNSAFE_TOOL_OUTPUT",
  "result": {
    "case_id": "CASE-0001",
    "workflow_status": "failed_safely",
    "decision": null,
    "error_code": "UNSAFE_TOOL_OUTPUT",
    "route_taken": "route_safe_tool_failure",
    "mock_tool": "safe_failure_containment",
    "simulated_status": "TOOL_FAILURE_CONTAINED",
    "mock_summary": "Blocked unsafe tool output reporting executed=True.",
    "executed": false,
    "external_calls": 0
  }
}
```

---

## Assumptions and Limitations

1. **Simulation Only:** All data is synthetic and all downstream tool handlers are deterministic mocks (`executed=False`, `external_calls=0`). No real accounts, databases, credentials, or production systems are accessed.
2. **Original Files Preserved:** All six original supplied Task 03 input files (`practice-data (3).csv`, `data-dictionary (3).csv`, `mock-input (2).json`, `validation-template (2).csv`, `task-brief (3).pdf`, `learning-guide (2).pdf`) remain unmodified (SHA-256 verified in [`outputs/test_evidence.txt`](outputs/test_evidence.txt)).
3. **Controlled Failure Injection:** Tool-failure scenarios (`FAIL-01`..`FAIL-04`) use in-memory `unittest.mock.patch` hooks, while `FAIL-05` and `FAIL-06` exercise missing and schema-corrupted CSV paths inside `working/` without modifying Task 01 or Task 02 source files.
4. **Role Neutrality & Bounded Scope:** Consistent with Task 01 and Task 02, `role` (`agent`, `owner`, `requester`) never grants elevated privileges, and only the 5-field schema and three documented actions (`read ticket`, `change plan`, `delete account`) are supported.
5. **External Sibling Dependency:** Running Task 03 requires Task 01 and Task 02 repositories to be available either as sibling folders or via `TASK1_PROJECT_ROOT` / `TASK2_PROJECT_ROOT`.

---

## Conclusion

Task 03 confirms that the simulated support triage agent workflow reliably enforces bounded permissions, rejects malformed and missing inputs without silent defaults, and safely contains simulated tool failures with zero unintended execution (`47/47` scenarios passed, `6/6` Task 03 unit tests passed, `T01`–`T05` all `PASS`, and all Task 01 and Task 02 regression checks green).
