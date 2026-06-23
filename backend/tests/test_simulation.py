from pathlib import Path

import pytest

from backend.app.model_files import stage_model_file
from backend.app.model_inspection import inspect_model
from backend.app.schemas import (
    CompareRunsRequest,
    RunRequest,
    RunType,
    ScenarioRunRequest,
    SensitivityRunRequest,
)
from backend.app.simulation import (
    SimulationError,
    compare_runs,
    get_run_result,
    list_comparisons,
    list_runs,
    list_scenarios,
    list_sensitivities,
    run_baseline,
    run_scenario,
    run_sensitivity,
)
from backend.app.storage import create_project


@pytest.fixture
def projects_dir(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "projects"
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(root))
    return root


def stock_model() -> bytes:
    return b"""FINAL TIME = 10 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = flow_rate ~ unit/Month ~ |
flow_rate = 1 ~ unit/Month ~ |
"""


def test_run_baseline_writes_run_files_and_chart_data(projects_dir):
    project = create_project("Run Project")
    stage_model_file(project.id, "model.mdl", stock_model())

    result = run_baseline(
        project.id,
        RunRequest(run_controls={"return_columns": ["stock", "flow"]}),
    )

    assert result.run.type == RunType.BASELINE
    assert result.run.results_path.endswith("results.csv")
    assert result.run.summary.row_count == 11
    assert result.run.summary.final_values["stock"] == 11
    assert result.data[0]["time"] == 0
    assert result.data[-1]["stock"] == 11
    assert (projects_dir / project.id / result.run.results_path).exists()
    assert (projects_dir / project.id / result.run.summary_path).exists()


def test_get_run_result_reads_saved_csv(projects_dir):
    project = create_project("Read Run Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    created = run_baseline(project.id)

    loaded = get_run_result(project.id, created.run.id)

    assert loaded.run.id == created.run.id
    assert loaded.data[-1]["stock"] == 11


def test_run_baseline_requires_uploaded_model(projects_dir):
    project = create_project("No Model Run")

    with pytest.raises(SimulationError):
        run_baseline(project.id)


def test_run_scenario_writes_scenario_and_changes_output(projects_dir):
    project = create_project("Scenario Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)

    result = run_scenario(
        project.id,
        ScenarioRunRequest(
            name="High flow",
            params={"flow_rate": 2},
            run_controls={"return_columns": ["stock"]},
        ),
    )

    assert result.run.type == RunType.SCENARIO
    assert result.run.scenario_id is not None
    assert result.run.summary.final_values["stock"] == 21
    assert (
        projects_dir
        / project.id
        / "scenarios"
        / f"{result.run.scenario_id}.json"
    ).exists()


def test_run_scenario_uses_stock_initial_conditions(projects_dir):
    project = create_project("Initial Condition Scenario Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)

    result = run_scenario(
        project.id,
        ScenarioRunRequest(
            name="Higher initial stock",
            params={"flow_rate": 2},
            initial_condition={"stock": 5},
            run_controls={"return_columns": ["stock"]},
        ),
    )

    assert result.run.type == RunType.SCENARIO
    assert result.run.initial_condition == {"stock": 5}
    assert result.run.summary.final_values["stock"] == 25
    assert result.data[0]["stock"] == 5
    assert result.data[-1]["stock"] == 25


def test_run_scenario_rejects_unknown_override_after_inspection(projects_dir):
    project = create_project("Bad Scenario Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)

    with pytest.raises(SimulationError):
        run_scenario(
            project.id,
            ScenarioRunRequest(name="Bad", params={"missing": 2}),
        )


def test_run_scenario_rejects_non_stock_initial_condition(projects_dir):
    project = create_project("Bad Initial Condition Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)

    with pytest.raises(SimulationError):
        run_scenario(
            project.id,
            ScenarioRunRequest(
                name="Bad Initial",
                initial_condition={"flow_rate": 2},
            ),
        )


def test_list_runs_and_scenarios_read_persisted_metadata(projects_dir):
    project = create_project("History Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)

    baseline = run_baseline(project.id)
    scenario = run_scenario(
        project.id,
        ScenarioRunRequest(name="High flow", params={"flow_rate": 2}),
    )

    runs = list_runs(project.id)
    scenarios = list_scenarios(project.id)

    assert {run.id for run in runs} == {baseline.run.id, scenario.run.id}
    assert scenarios[0].name == "High flow"
    assert scenarios[0].parameters == {"flow_rate": 2}


def test_compare_runs_persists_metrics(projects_dir):
    project = create_project("Compare Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)
    baseline = run_baseline(
        project.id,
        RunRequest(run_controls={"return_columns": ["stock"]}),
    )
    scenario = run_scenario(
        project.id,
        ScenarioRunRequest(
            name="High flow",
            params={"flow_rate": 2},
            run_controls={"return_columns": ["stock"]},
        ),
    )

    response = compare_runs(
        project.id,
        CompareRunsRequest(
            run_ids=[baseline.run.id, scenario.run.id],
            columns=["stock"],
        ),
    )

    assert response.comparison.run_ids == [baseline.run.id, scenario.run.id]
    assert response.comparison.columns == ["stock"]
    assert (
        response.comparison.summary["columns"]["stock"][baseline.run.id]["final"]
        == 11
    )
    assert (
        response.comparison.summary["columns"]["stock"][scenario.run.id]["final"]
        == 21
    )
    assert response.data[-1]["run_1:stock"] == 11
    assert response.data[-1]["run_2:stock"] == 21
    assert list_comparisons(project.id)[0].id == response.comparison.id


def test_compare_runs_rejects_unknown_column(projects_dir):
    project = create_project("Bad Compare Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    baseline = run_baseline(project.id)
    scenario = run_scenario(project.id, ScenarioRunRequest(name="Scenario"))

    with pytest.raises(SimulationError):
        compare_runs(
            project.id,
            CompareRunsRequest(
                run_ids=[baseline.run.id, scenario.run.id],
                columns=["missing"],
            ),
        )


def test_run_sensitivity_creates_member_runs(projects_dir):
    project = create_project("Sensitivity Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)

    response = run_sensitivity(
        project.id,
        SensitivityRunRequest(
            name="Flow sweep",
            input_variable="flow_rate",
            values=[1, 2, 3],
            output_variables=["stock"],
        ),
    )

    assert response.sensitivity.input_variable == "flow_rate"
    assert len(response.sensitivity.run_ids) == 3
    assert [run.run.type for run in response.runs] == [
        RunType.SENSITIVITY_MEMBER,
        RunType.SENSITIVITY_MEMBER,
        RunType.SENSITIVITY_MEMBER,
    ]
    assert response.runs[-1].run.summary.final_values["stock"] == 31
    assert list_sensitivities(project.id)[0].id == response.sensitivity.id
