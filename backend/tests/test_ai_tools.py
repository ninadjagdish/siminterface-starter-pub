import json
from pathlib import Path

import pytest

from backend.app.ai_tools import AIToolError, execute_tool, list_tool_definitions
from backend.app.model_files import stage_model_file
from backend.app.model_inspection import inspect_model
from backend.app.schemas import VariableKind, VariableSummary
from backend.app.storage import create_project, get_project, save_project


@pytest.fixture
def projects_dir(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "projects"
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(root))
    return root


def stock_model() -> bytes:
    return b"""FINAL TIME = 4 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = flow_rate ~ unit/Month ~ |
flow_rate = 1 ~ unit/Month ~ |
"""


def create_inspected_project() -> str:
    project = create_project("AI Tools Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)
    return project.id


def test_tool_definitions_are_strict_openai_function_tools(projects_dir):
    definitions = list_tool_definitions()
    names = {definition["name"] for definition in definitions}

    assert "get_project_context" in names
    assert "run_scenario" in names
    assert "record_feature_request" in names
    assert all(definition["type"] == "function" for definition in definitions)
    assert all(definition["strict"] is True for definition in definitions)
    assert all(
        definition["parameters"].get("additionalProperties") is False
        for definition in definitions
    )
    for definition in definitions:
        properties = definition["parameters"].get("properties", {})
        assert set(definition["parameters"].get("required", [])) == set(properties)


def test_project_context_returns_model_dashboard_and_history_counts(projects_dir):
    project_id = create_inspected_project()
    execute_tool(project_id, "run_baseline", {"run_controls": {"return_columns": ["stock"]}})

    result = execute_tool(project_id, "get_project_context")

    assert result.tool == "get_project_context"
    assert result.result["project"]["id"] == project_id
    assert result.result["project"]["model_summary"]["import_status"] == "success"
    assert result.result["run_count"] == 1


def test_dashboard_tools_validate_variables_and_persist_updates(projects_dir):
    project_id = create_inspected_project()

    graph_result = execute_tool(
        project_id,
        "set_graph_variables",
        {"variables": ["stock", "flow"]},
    )
    clear_graphs_result = execute_tool(project_id, "clear_graphs")
    control_result = execute_tool(
        project_id,
        "set_control_value",
        {"variable": "flow_rate", "value": 3},
    )
    run_control_result = execute_tool(
        project_id,
        "set_run_controls",
        {"run_controls": {"final_time": 8, "return_columns": ["stock"]}},
    )

    project = get_project(project_id)
    control_values = {
        control["variable"]: control["current_value"]
        for control in control_result.result["dashboard_config"]["input_controls"]
    }
    assert graph_result.ui_updates == ["project", "dashboard_config"]
    assert clear_graphs_result.ui_updates == ["graph_data"]
    assert clear_graphs_result.result == {"cleared": "graph_data"}
    assert project.dashboard_config.graph_variables == ["stock", "flow"]
    assert control_values["flow_rate"] == 3
    assert {
        control.variable: control.current_value
        for control in project.dashboard_config.input_controls
    }["flow_rate"] == 3
    assert run_control_result.result["dashboard_config"]["run_controls"]["final_time"] == 8
    assert project.dashboard_config.run_controls.return_columns == ["stock"]


def test_dashboard_tools_reject_unknown_or_non_overridable_variables(projects_dir):
    project_id = create_inspected_project()

    with pytest.raises(AIToolError, match="Unknown model variable"):
        execute_tool(project_id, "set_graph_variables", {"variables": ["missing"]})

    with pytest.raises(AIToolError, match="Non-overridable input control variable"):
        execute_tool(project_id, "set_input_controls", {"variables": ["flow"]})


def test_dashboard_tools_prefer_overridable_duplicate_variable_metadata(projects_dir):
    project_id = create_inspected_project()
    project = get_project(project_id)
    duplicate_variables = [
        VariableSummary(
            name="duration",
            kind=VariableKind.PARAMETER,
            equation="5",
            default_value=5,
            can_override=True,
        ),
        VariableSummary(
            name="duration",
            kind=VariableKind.AUXILIARY,
            equation=None,
            default_value=None,
            can_override=False,
        ),
    ]
    save_project(
        project.model_copy(
            update={
                "model_summary": project.model_summary.model_copy(
                    update={"variables": duplicate_variables}
                )
            }
        )
    )

    result = execute_tool(
        project_id,
        "set_control_value",
        {"variable": "duration", "value": 4},
    )

    controls = {
        control["variable"]: control["current_value"]
        for control in result.result["dashboard_config"]["input_controls"]
    }
    assert controls["duration"] == 4


def test_dashboard_tools_still_reject_non_overridable_only_variable(projects_dir):
    project_id = create_inspected_project()
    project = get_project(project_id)
    save_project(
        project.model_copy(
            update={
                "model_summary": project.model_summary.model_copy(
                    update={
                        "variables": [
                            VariableSummary(
                                name="duration",
                                kind=VariableKind.AUXILIARY,
                                equation=None,
                                default_value=None,
                                can_override=False,
                            )
                        ]
                    }
                )
            }
        )
    )

    with pytest.raises(AIToolError, match="Non-overridable input control variable"):
        execute_tool(
            project_id,
            "set_control_value",
            {"variable": "duration", "value": 4},
        )


def test_run_and_analysis_tools_use_existing_simulation_services(projects_dir):
    project_id = create_inspected_project()

    baseline = execute_tool(
        project_id,
        "run_baseline",
        {"name": "Baseline", "run_controls": {"return_columns": ["stock"]}},
    )
    scenario = execute_tool(
        project_id,
        "run_scenario",
        {
            "name": "High flow",
            "params": [{"variable": "flow_rate", "value": 2}],
            "run_controls": {"return_columns": ["stock"]},
        },
    )
    comparison = execute_tool(
        project_id,
        "compare_runs",
        {
            "run_ids": [
                baseline.result["run_result"]["run"]["id"],
                scenario.result["run_result"]["run"]["id"],
            ],
            "columns": ["stock"],
        },
    )
    sensitivity = execute_tool(
        project_id,
        "run_sensitivity",
        {
            "name": "Flow sweep",
            "input_variable": "flow_rate",
            "values": [1, 2],
            "output_variables": ["stock"],
            "base_params": [],
        },
    )

    assert baseline.result["run_result"]["run"]["initiated_by"] == "tool"
    assert "data" not in baseline.result["run_result"]
    assert baseline.result["run_result"]["data_omitted"] is True
    assert scenario.result["run_result"]["run"]["summary"]["final_values"]["stock"] == 9
    assert "data" not in scenario.result["run_result"]
    assert comparison.result["comparison"]["comparison"]["columns"] == ["stock"]
    assert "data" not in comparison.result["comparison"]
    assert len(sensitivity.result["sensitivity"]["runs"]) == 2
    assert all("data" not in run for run in sensitivity.result["sensitivity"]["runs"])
    assert "runs" in sensitivity.ui_updates
    assert len(json.dumps(scenario.result)) < 20_000


def test_narrow_context_tools_return_samples_and_variable_details(projects_dir):
    project_id = create_inspected_project()
    run = execute_tool(
        project_id,
        "run_baseline",
        {"name": "Sampled", "run_controls": {"return_columns": ["stock", "flow"]}},
    )
    run_id = run.result["run_result"]["run"]["id"]

    sample = execute_tool(
        project_id,
        "get_run_series_sample",
        {"run_id": run_id, "variables": ["stock"], "max_points": 3},
    )
    details = execute_tool(
        project_id,
        "get_variable_details",
        {"variables": ["stock", "flow_rate"]},
    )
    summary = execute_tool(project_id, "get_run_summary", {"run_id": run_id})

    assert len(sample.result["points"]) == 3
    assert set(sample.result["points"][0]) == {"time", "stock"}
    assert details.result["variables"][0]["name"] == "stock"
    assert summary.result["run"]["id"] == run_id


def test_clarification_and_feature_request_tools_return_structured_results(projects_dir):
    project_id = create_inspected_project()

    question = execute_tool(
        project_id,
        "ask_user_question",
        {
            "question": "Which output should I compare?",
            "choices": ["stock", "flow"],
            "context": "Multiple variables are available.",
        },
    )
    feature = execute_tool(
        project_id,
        "record_feature_request",
        {
            "title": "Export workbook",
            "description": "The user wants Excel export for sensitivity runs.",
        },
    )

    assert question.ui_updates == ["user_question"]
    assert question.result["question"] == "Which output should I compare?"
    assert feature.ui_updates == ["feature_request"]
    assert feature.result["recorded"] is True
