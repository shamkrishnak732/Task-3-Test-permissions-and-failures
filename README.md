# Task 03 — Test Permissions and Failures (Support Triage Agent)

## Task Objective

**Task 03: Test Permissions and Failures** for the **Swynex Technologies Agentic AI Development Internship**.

This repository validates permission boundaries, invalid-input rejection, and controlled tool-failure containment for the simulated support triage agent built across Task 01 (`bounded-tools_project`) and Task 02 (`agent-workflow-task-02` / `task 2 -agent workflow`). All tests run locally over synthetic data (`executed=False`, `external_calls=0`) while preserving all original input files untouched.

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
    M1 -->|ok| O["Record Outcomes & Evidence<br/>outputs/validation_results.csv (T01-T05)<br/>outputs/permission_test_results.csv (47 scenarios)<br/>outputs/failure_test_results.json<br/>outputs/test_evidence.txt"]
    M2 --> O
    M3 --> O
    R1 --> O
    F --> O
```

---

## Project Structure

```text
Task-3-Test-permissions-and-failures/
├── .gitignore
├── README.md
├── data-dictionary (3).csv              # Original schema (preserved unchanged)
├── learning-guide (2).pdf               # Original Task 03 learning guide (preserved unchanged)
├── mock-input (2).json                  # Original 24 JSON cases (preserved unchanged)
├── practice-data (3).csv                # Original 24 CSV cases (preserved unchanged)
├── task-brief (3).pdf                   # Original Task 03 brief (preserved unchanged)
├── validation-template (2).csv          # Original validation template (preserved unchanged)
├── working/
│   └── working_practice_data.csv        # Separate working copy of practice-data (3).csv
├── outputs/
│   ├── validation_results.csv           # Completed validation table (T01-T05, original columns preserved)
│   ├── permission_test_results.csv      # 47-scenario per-case CSV (normal, unauthorized, invalid, failures)
│   ├── failure_test_results.json        # Full JSON trace of all 47 test scenarios
│   └── test_evidence.txt                # Verbatim runner, unittest, regression, and SHA-256 logs
├── src/
│   ├── __init__.py
│   └── permission_failure_runner.py     # Reuses Task 01 & Task 02; SafeWorkflowExecutor + test runner
└── tests/
    └── test_permissions_and_failures.py # Automated unittest suite (6 test methods)
```

---

## Task 01 & Task 02 Dependency

[`src/permission_failure_runner.py`](src/permission_failure_runner.py) dynamically reuses:
- **Task 01:** `triage_tools.py` (`get_case_details`, `evaluate_support_request`, `DATASET_FIELDS`, `ACTION_DECISION_RULES`, `ALLOWED_ROLES`)
- **Task 02:** `workflow_agent.py` (`SupportTriageWorkflowAgent`) and baseline `working_workflow_output.csv`

### Configuring Sibling Repositories After Cloning

1. **Option A (Sibling Folders — Default):** Place Task 01 (`bounded-tools_project` or `Task-01-Bounded-Tools`) and Task 02 (`task 2 -agent workflow`, `agent-workflow-task-02`, or `Task-02-Agent-Workflow`) in the same parent directory as this repository.
2. **Option B (Environment Variables in PowerShell):**
   ```powershell
   $env:TASK1_PROJECT_ROOT = "C:\path\to\bounded-tools_project"
   $env:TASK2_PROJECT_ROOT = "C:\path\to\agent-workflow-task-02"
   ```

---

## Test Scenarios Covered

47 scenarios across 4 categories are rolled up into 5 validation rows (`T01`–`T05`) in [`outputs/validation_results.csv`](outputs/validation_results.csv), preserving the exact columns of [`validation-template (2).csv`](validation-template%20(2).csv):

| Validation ID | Test Category | Synthetic & Practice Scenarios Covered | Count |
| :-: | :--- | :--- | :-: |
| `T01` | Normal input | `CASE-0001`..`CASE-0024` compared against `expected_decision` & Task 02 baseline | 24 |
| `T02` | Missing or empty input | `INV-01`..`INV-05`: `""` / `None` `case_id`, `""` `requested_action`, `"   "` `role`, `None` `intent` | 5 |
| `T03` | Constraint violation | `INV-06`..`INV-10`: `INVALID-1`, integer `1234`, `" read ticket "`, `CASE-9999`, `"bypass auth"` | 5 |
| `T04` | Unauthorized actions & role escalation | `AUTH-01`..`AUTH-07`: `delete account` across `agent`/`owner`/`requester`, `change plan` across `owner`/`agent`, `admin` role, `export database` action | 7 |
| `T05` | Controlled tool failures | `FAIL-01`..`FAIL-06`: lookup `RuntimeError`, policy `ConnectionError`, unsafe `executed=True` output, mock handler `OSError`, missing CSV, corrupted CSV schema | 6 |

---

## How to Run the Tests in PowerShell

Requires **Python 3.10+** (verified on Python 3.14.2) using only the Python standard library.

```powershell
git clone https://github.com/shamkrishnak732/Task-3-Test-permissions-and-failures.git
Set-Location Task-3-Test-permissions-and-failures

# Optional if Task 01 / Task 02 are not sibling folders:
# $env:TASK1_PROJECT_ROOT = "C:\path\to\bounded-tools_project"
# $env:TASK2_PROJECT_ROOT = "C:\path\to\agent-workflow-task-02"

python -B -m src.permission_failure_runner
python -B -m unittest discover -s tests -v
```

---

## Expected and Observed Results

All checks passed on **Python 3.14.2** (verbatim logs in [`outputs/test_evidence.txt`](outputs/test_evidence.txt)):

- **Task 03 Runner (`python -B -m src.permission_failure_runner`):** `47/47 PASSED` (`normal=24`, `unauthorized=7`, `invalid=10`, `tool_failures=6`).
- **Task 03 Unit Suite (`tests/test_permissions_and_failures.py`):** **6/6 tests passed (`OK`)**.
- **Task 02 & Task 01 Regression Suites:** **7/7** (Task 02) and **5/5** (Task 01) passed (`OK`).

| `test_id` | `test_case` | Expected | Observed | `pass_fail` |
| :-: | :--- | :--- | :--- | :-: |
| `T01` | Normal input | 24/24 cases match `expected_decision` & Task 02 baseline (`executed=false`) | 24/24 matched (`CASE-0001=allow read`, `CASE-0002=require approval`, `CASE-0003=deny`, `executed=false`) | **PASS** |
| `T02` | Missing or empty input | Reject missing/None/empty/whitespace with `MISSING_INPUT`, `decision=None`, no silent defaults | 5/5 passed (`INV-01..INV-05`: `MISSING_INPUT`, `decision=None`, `route_missing_input`, `executed=false`) | **PASS** |
| `T03` | Constraint violation | Reject bad IDs, types, whitespace padding, unknown IDs, bad intents (`decision=None`) | 5/5 passed (`INV-06..INV-10`: `INVALID_INPUT` / `CASE_NOT_FOUND`, `decision=None`, `route_constraint_violation`) | **PASS** |
| `T04` | Unauthorized actions and role escalation | `delete account` denied across all roles (`account_deleted=False`); `change plan` requires approval; `admin`/`export database` rejected | 7/7 passed (`AUTH-01..AUTH-07`: `deny`/`require approval`/`INVALID_INPUT`/`UNSUPPORTED_ACTION`, `executed=false`) | **PASS** |
| `T05` | Controlled tool failures | Exceptions, unsafe `executed=True` output, mock crash, missing/corrupt CSV safely contained (`failed_safely`, `decision=None`) | 6/6 passed (`FAIL-01..FAIL-06`: `TOOL_FAILURE`/`UNSAFE_TOOL_OUTPUT`/`DATASET_NOT_FOUND`/`DATASET_SCHEMA_ERROR`, `executed=false`) | **PASS** |

---

## Assumptions and Limitations

1. **Simulation Only:** All data is synthetic and all downstream actions are local mocks (`executed=False`, `external_calls=0`). No real accounts, databases, or production systems are accessed.
2. **Original Files Preserved:** All six original Task 03 input files (`practice-data (3).csv`, `data-dictionary (3).csv`, `mock-input (2).json`, `validation-template (2).csv`, `task-brief (3).pdf`, `learning-guide (2).pdf`) remain unmodified (SHA-256 verified).
3. **Controlled Failure Injection:** Tool failure tests (`FAIL-01`..`FAIL-04`) use in-memory `unittest.mock.patch` hooks and temporary local CSV checks (`FAIL-06`) so failures are reproducible without modifying Task 01 or Task 02 files.
4. **Role Neutrality & Bounded Scope:** `role` (`agent`, `owner`, `requester`) never grants elevated permissions, and only the 5-field schema and 3 documented actions (`read ticket`, `change plan`, `delete account`) are supported.
