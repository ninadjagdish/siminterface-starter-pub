import pytest
from pydantic import ValidationError

from backend.app.schemas import (
    Attachment,
    DashboardConfig,
    InputControl,
    ModelFormat,
    Project,
    Run,
    RunControls,
    RunType,
    Scenario,
    VariableKind,
    VariableSummary,
)


def test_project_round_trips_with_nested_dashboard_and_model_summary():
    project = Project(
        id="demo-project",
        name="Demo Project",
        model_file="model/source_model.xmile",
        model_format=ModelFormat.XMILE,
        dashboard_config=DashboardConfig(
            graph_variables=["infectious", "recovered"],
            input_controls=[
                InputControl(
                    variable="contact_infectivity",
                    label="Contact infectivity",
                    default_value=0.3,
                    current_value=0.5,
                )
            ],
            run_controls=RunControls(final_time=100, saveper=1),
        ),
    )
    project.model_summary.variables.append(
        VariableSummary(
            name="infectious",
            kind=VariableKind.STOCK,
            units="people",
        )
    )

    payload = project.model_dump_json()
    restored = Project.model_validate_json(payload)

    assert restored == project
    assert restored.model_file == "model/source_model.xmile"
    assert restored.dashboard_config.graph_variables == ["infectious", "recovered"]
    assert restored.model_summary.variables[0].kind == VariableKind.STOCK


def test_relative_paths_reject_absolute_or_parent_paths():
    with pytest.raises(ValidationError):
        Project(id="bad", name="Bad", model_file="/tmp/model.xmile")

    with pytest.raises(ValidationError):
        Run(
            id="bad-run",
            name="Bad run",
            type=RunType.BASELINE,
            results_path="../outside/results.csv",
        )

    with pytest.raises(ValidationError):
        Attachment(id="bad-pdf", filename="bad.pdf", path="../bad.pdf")


def test_extra_fields_are_rejected():
    with pytest.raises(ValidationError):
        Scenario(
            id="scenario",
            name="Scenario",
            parameters={},
            unsupported_field=True,
        )
