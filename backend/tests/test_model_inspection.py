from pathlib import Path

import pytest

from backend.app.model_files import stage_model_file
from backend.app.model_inspection import ModelInspectionError, inspect_model
from backend.app.schemas import ModelFormat, VariableKind
from backend.app.storage import create_project, get_project


@pytest.fixture
def projects_dir(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "projects"
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(root))
    return root


def test_inspect_xmile_extracts_variables_and_persists_summary(projects_dir):
    project = create_project("XMILE Inspect")
    stage_model_file(
        project.id,
        "model.xmile",
        b"""<?xml version="1.0"?>
<xmile>
  <model name="Tiny XMILE">
    <variables>
      <stock name="Population"><eqn>100</eqn><units>people</units></stock>
      <flow name="births"><eqn>birth_rate * Population</eqn></flow>
      <aux name="birth_rate"><eqn>0.1</eqn></aux>
    </variables>
    <sim_specs method="RK4"><start>2</start><stop>10</stop><dt>1</dt><saveper>1</saveper></sim_specs>
  </model>
</xmile>""",
    )

    inspected = inspect_model(project.id)

    summary = inspected.model_summary
    assert summary.name == "Tiny XMILE"
    assert summary.format == ModelFormat.XMILE
    assert summary.run_controls.final_time == 10
    assert summary.run_controls.initial_time == 2
    assert summary.run_controls.time_step == 1
    assert summary.run_controls.saveper == 1
    assert {variable.name for variable in summary.variables} == {
        "Population",
        "births",
        "birth_rate",
    }
    birth_rate = next(variable for variable in summary.variables if variable.name == "birth_rate")
    assert birth_rate.kind == VariableKind.PARAMETER
    assert birth_rate.can_override is True
    assert inspected.dashboard_config.graph_variables == [
        "Population",
        "births",
        "birth_rate",
    ]
    assert [
        control.variable for control in inspected.dashboard_config.input_controls
    ] == ["Population", "birth_rate"]
    assert summary.import_status in {"success", "failed"}
    assert any("RK4" in warning or "non-Euler" in warning for warning in summary.warnings)
    assert get_project(project.id).model_summary.variables


def test_inspect_xmile_ignores_duplicate_view_elements(projects_dir):
    project = create_project("XMILE View Duplicates")
    stage_model_file(
        project.id,
        "sir.xmile",
        b"""<?xml version="1.0"?>
<xmile>
  <model name="SIR">
    <variables>
      <stock name="susceptible"><eqn>total_population</eqn></stock>
      <flow name="recovering"><eqn>infectious/duration</eqn></flow>
      <aux name="total_population"><eqn>1000</eqn><units>people</units></aux>
      <aux name="duration"><eqn>5</eqn><units>days</units></aux>
      <aux name="contact_infectivity"><eqn>0.3</eqn></aux>
    </variables>
    <views>
      <view>
        <aux name="total_population" />
        <aux name="duration" />
        <aux name="contact_infectivity" />
      </view>
    </views>
    <sim_specs><start>0</start><stop>10</stop><dt>1</dt><saveper>1</saveper></sim_specs>
  </model>
</xmile>""",
    )

    inspected = inspect_model(project.id)
    variables = inspected.model_summary.variables
    names = [variable.name for variable in variables]

    assert names.count("duration") == 1
    assert names.count("total_population") == 1
    assert names.count("contact_infectivity") == 1
    duration = next(variable for variable in variables if variable.name == "duration")
    assert duration.kind == VariableKind.PARAMETER
    assert duration.default_value == 5
    assert duration.can_override is True
    assert "duration" in [
        control.variable for control in inspected.dashboard_config.input_controls
    ]


def test_inspect_mdl_extracts_variables_and_run_controls(projects_dir):
    project = create_project("MDL Inspect")
    stage_model_file(
        project.id,
        "model.mdl",
        b"""Population = INTEG ( births, 100 ) ~ people ~ |
births = birth_rate * Population ~ people/year ~ |
birth_rate = 0.1 ~ 1/year ~ |
INITIAL TIME = 0 ~ year ~ |
FINAL TIME = 20 ~ year ~ |
TIME STEP = 0.5 ~ year ~ |
SAVEPER = 1 ~ year ~ |
""",
    )

    inspected = inspect_model(project.id)
    summary = inspected.model_summary

    assert summary.format == ModelFormat.MDL
    assert summary.run_controls.final_time == 20
    assert summary.run_controls.initial_time == 0
    assert summary.run_controls.time_step == 0.5
    assert summary.run_controls.saveper == 1
    population = next(variable for variable in summary.variables if variable.name == "Population")
    assert population.kind == VariableKind.STOCK
    assert population.default_value == 100
    assert population.can_override is True
    assert next(variable for variable in summary.variables if variable.name == "birth_rate").kind == VariableKind.PARAMETER


def test_inspect_mdl_deduplicates_variables(projects_dir):
    project = create_project("MDL Duplicate Inspect")
    stage_model_file(
        project.id,
        "model.mdl",
        b"""infectious = INTEG ( new_infections, 5 ) ~ people ~ |
infectious = INTEG ( new_infections, 5 ) ~ people ~ |
new_infections = 1 ~ people/day ~ |
""",
    )

    inspected = inspect_model(project.id)
    names = [variable.name for variable in inspected.model_summary.variables]

    assert names.count("infectious") == 1
    infectious = next(
        variable for variable in inspected.model_summary.variables if variable.name == "infectious"
    )
    assert infectious.default_value == 5


def test_inspect_requires_uploaded_model(projects_dir):
    project = create_project("Missing Model")

    with pytest.raises(ModelInspectionError):
        inspect_model(project.id)
