"""PySD simulation execution and run persistence."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any

import pandas as pd
import pysd

from .schemas import (
    ModelFormat,
    CompareRunsRequest,
    Comparison,
    ComparisonResponse,
    Run,
    RunRequest,
    RunResultResponse,
    RunSummary,
    RunType,
    Scenario,
    ScenarioRunRequest,
    SensitivityResponse,
    SensitivityRunRequest,
    SensitivityTest,
    utc_now,
)
from .storage import get_project, project_path, save_project


class SimulationError(RuntimeError):
    pass


def _read_model(model_path: Path, model_format: ModelFormat):
    if model_format == ModelFormat.XMILE:
        return pysd.read_xmile(str(model_path))
    return pysd.read_vensim(str(model_path))


def _initial_condition_start_time(request: RunRequest, project_initial_time: float | None) -> float:
    if request.run_controls.initial_time is not None:
        return request.run_controls.initial_time
    if project_initial_time is not None:
        return project_initial_time
    return 0


def _run_kwargs(request: RunRequest, project_initial_time: float | None = None) -> dict[str, Any]:
    kwargs: dict[str, Any] = {}
    if request.parameters:
        kwargs["params"] = request.parameters
    if request.initial_condition is not None:
        if isinstance(request.initial_condition, dict):
            kwargs["initial_condition"] = (
                _initial_condition_start_time(request, project_initial_time),
                request.initial_condition,
            )
        else:
            kwargs["initial_condition"] = request.initial_condition
    if request.run_controls.final_time is not None:
        kwargs["final_time"] = request.run_controls.final_time
    if request.run_controls.time_step is not None:
        kwargs["time_step"] = request.run_controls.time_step
    if request.run_controls.saveper is not None:
        kwargs["saveper"] = request.run_controls.saveper
    if (
        request.run_controls.initial_time is not None
        and request.run_controls.final_time is not None
    ):
        interval = request.run_controls.saveper or request.run_controls.time_step
        if interval is not None and interval > 0:
            timestamps = []
            current = request.run_controls.initial_time
            final_time = request.run_controls.final_time
            while current <= final_time + (interval / 1_000_000):
                timestamps.append(round(current, 12))
                current += interval
            kwargs["return_timestamps"] = timestamps
    if request.run_controls.return_columns:
        kwargs["return_columns"] = request.run_controls.return_columns
    return kwargs


def _json_safe(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def _summarize_results(results: pd.DataFrame) -> RunSummary:
    numeric = results.select_dtypes(include="number")
    return RunSummary(
        row_count=len(results),
        column_names=list(results.columns),
        time_start=_json_safe(results.index.min()) if len(results.index) else None,
        time_end=_json_safe(results.index.max()) if len(results.index) else None,
        final_values={
            column: _json_safe(results[column].iloc[-1])
            for column in results.columns
            if len(results[column])
        },
        min_values={
            column: _json_safe(numeric[column].min()) for column in numeric.columns
        },
        max_values={
            column: _json_safe(numeric[column].max()) for column in numeric.columns
        },
    )


def _records_from_results(results: pd.DataFrame) -> list[dict[str, Any]]:
    frame = results.reset_index(names="time")
    return [
        {key: _json_safe(value) for key, value in record.items()}
        for record in frame.to_dict(orient="records")
    ]


def _write_json(path: Path, payload: Any) -> None:
    if hasattr(payload, "model_dump_json"):
        data = json.loads(payload.model_dump_json())
    else:
        data = payload
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def _write_scenario(project_id: str, scenario: Scenario) -> None:
    path = project_path(project_id) / "scenarios" / f"{scenario.id}.json"
    _write_json(path, scenario)


def _write_comparison(project_id: str, comparison: Comparison) -> None:
    path = project_path(project_id) / "comparisons" / f"{comparison.id}.json"
    _write_json(path, comparison)


def _write_sensitivity(project_id: str, sensitivity: SensitivityTest) -> None:
    path = project_path(project_id) / "sensitivities" / f"{sensitivity.id}.json"
    _write_json(path, sensitivity)


def _validate_overrides(project_id: str, params: dict[str, Any]) -> None:
    if not params:
        return

    project = get_project(project_id)
    variables = project.model_summary.variables
    if not variables:
        return

    allowed = {variable.name for variable in variables if variable.can_override}
    unknown = sorted(set(params) - allowed)
    if unknown:
        raise SimulationError(
            f"Unknown or non-overridable scenario variable: {', '.join(unknown)}"
        )


def _validate_initial_condition(project_id: str, initial_condition: Any) -> None:
    if not isinstance(initial_condition, dict) or not initial_condition:
        return

    project = get_project(project_id)
    stocks = {
        variable.name
        for variable in project.model_summary.variables
        if variable.kind == "stock"
    }
    unknown = sorted(set(initial_condition) - stocks)
    if unknown:
        raise SimulationError(
            f"Unknown or non-stock initial condition variable: {', '.join(unknown)}"
        )


def _validate_output_variables(project_id: str, output_variables: list[str]) -> None:
    if not output_variables:
        return
    project = get_project(project_id)
    variables = {variable.name for variable in project.model_summary.variables}
    if not variables:
        return
    unknown = sorted(set(output_variables) - variables)
    if unknown:
        raise SimulationError(f"Unknown output variable: {', '.join(unknown)}")


def run_model(
    project_id: str,
    request: RunRequest | None = None,
    *,
    run_type: RunType = RunType.BASELINE,
    scenario_id: str | None = None,
) -> Run:
    request = request or RunRequest()
    project = get_project(project_id)
    if project.model_file is None or project.model_format is None:
        raise SimulationError("Project does not have an uploaded model.")

    model_path = project_path(project_id) / project.model_file
    if not model_path.exists():
        raise SimulationError("Uploaded model file is missing.")

    try:
        model = _read_model(model_path, project.model_format)
        results = model.run(
            **_run_kwargs(request, project.model_summary.run_controls.initial_time)
        )
    except Exception as exc:
        raise SimulationError(f"PySD run failed: {exc}") from exc

    if not isinstance(results, pd.DataFrame) or results.empty:
        raise SimulationError("PySD returned no usable simulation results.")

    run_id = f"run-{secrets.token_hex(6)}"
    run_dir = project_path(project_id) / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    results_path = f"runs/{run_id}/results.csv"
    summary_path = f"runs/{run_id}/summary.json"
    run_path = f"runs/{run_id}/run.json"
    summary = _summarize_results(results)

    run = Run(
        id=run_id,
        name=request.name,
        type=run_type,
        created_at=utc_now(),
        scenario_id=scenario_id,
        parameters=request.parameters,
        initial_condition=request.initial_condition,
        run_controls=request.run_controls,
        results_path=results_path,
        summary_path=summary_path,
        summary=summary,
        initiated_by=request.initiated_by,
    )

    results.to_csv(project_path(project_id) / results_path, index_label="time")
    _write_json(project_path(project_id) / summary_path, summary)
    _write_json(project_path(project_id) / run_path, run)
    save_project(project.model_copy(update={"updated_at": utc_now()}))
    return run


def get_run_result(project_id: str, run_id: str) -> RunResultResponse:
    run_dir = project_path(project_id) / "runs" / run_id
    run_path = run_dir / "run.json"
    results_path = run_dir / "results.csv"
    if not run_path.exists() or not results_path.exists():
        raise SimulationError("Run not found.")

    run = Run.model_validate_json(run_path.read_text())
    results = pd.read_csv(results_path)
    return RunResultResponse(run=run, data=_records_from_results(results.set_index("time")))


def list_runs(project_id: str) -> list[Run]:
    runs_dir = project_path(project_id) / "runs"
    if not runs_dir.exists():
        get_project(project_id)
        return []

    runs: list[Run] = []
    for run_path in sorted(runs_dir.glob("*/run.json")):
        runs.append(Run.model_validate_json(run_path.read_text()))
    return sorted(runs, key=lambda run: run.created_at, reverse=True)


def list_scenarios(project_id: str) -> list[Scenario]:
    scenarios_dir = project_path(project_id) / "scenarios"
    if not scenarios_dir.exists():
        get_project(project_id)
        return []

    scenarios = [
        Scenario.model_validate_json(path.read_text())
        for path in sorted(scenarios_dir.glob("*.json"))
    ]
    return sorted(scenarios, key=lambda scenario: scenario.created_at, reverse=True)


def list_comparisons(project_id: str) -> list[Comparison]:
    comparisons_dir = project_path(project_id) / "comparisons"
    if not comparisons_dir.exists():
        get_project(project_id)
        return []

    comparisons = [
        Comparison.model_validate_json(path.read_text())
        for path in sorted(comparisons_dir.glob("*.json"))
    ]
    return sorted(comparisons, key=lambda comparison: comparison.created_at, reverse=True)


def list_sensitivities(project_id: str) -> list[SensitivityTest]:
    sensitivities_dir = project_path(project_id) / "sensitivities"
    if not sensitivities_dir.exists():
        get_project(project_id)
        return []

    sensitivities = [
        SensitivityTest.model_validate_json(path.read_text())
        for path in sorted(sensitivities_dir.glob("*.json"))
    ]
    return sorted(
        sensitivities,
        key=lambda sensitivity: sensitivity.created_at,
        reverse=True,
    )


def run_baseline(project_id: str, request: RunRequest | None = None) -> RunResultResponse:
    run = run_model(project_id, request)
    return get_run_result(project_id, run.id)


def run_scenario(project_id: str, request: ScenarioRunRequest) -> RunResultResponse:
    _validate_overrides(project_id, request.params)
    _validate_initial_condition(project_id, request.initial_condition)
    scenario = Scenario(
        id=f"scenario-{secrets.token_hex(6)}",
        name=request.name,
        description=request.description,
        parameters=request.params,
        initial_condition=request.initial_condition,
        run_controls=request.run_controls,
        created_at=utc_now(),
    )
    _write_scenario(project_id, scenario)

    run_request = RunRequest(
        name=request.name,
        parameters=request.params,
        initial_condition=request.initial_condition,
        run_controls=request.run_controls,
        initiated_by=request.initiated_by,
    )
    run = run_model(
        project_id,
        run_request,
        run_type=RunType.SCENARIO,
        scenario_id=scenario.id,
    )
    return get_run_result(project_id, run.id)


def _column_metrics(results: pd.DataFrame, column: str) -> dict[str, Any]:
    series = results[column]
    numeric = pd.to_numeric(series, errors="coerce")
    max_index = numeric.idxmax() if numeric.notna().any() else None
    min_index = numeric.idxmin() if numeric.notna().any() else None
    return {
        "first": _json_safe(series.iloc[0]) if len(series) else None,
        "final": _json_safe(series.iloc[-1]) if len(series) else None,
        "min": _json_safe(numeric.min()) if numeric.notna().any() else None,
        "max": _json_safe(numeric.max()) if numeric.notna().any() else None,
        "min_time": _json_safe(min_index) if min_index is not None else None,
        "max_time": _json_safe(max_index) if max_index is not None else None,
    }


def compare_runs(project_id: str, request: CompareRunsRequest) -> ComparisonResponse:
    run_results = [get_run_result(project_id, run_id) for run_id in request.run_ids]
    available_columns = set(run_results[0].run.summary.column_names)
    for result in run_results[1:]:
        available_columns &= set(result.run.summary.column_names)

    selected_columns = request.columns or sorted(available_columns)
    missing_columns = sorted(set(selected_columns) - available_columns)
    if missing_columns:
        raise SimulationError(f"Unknown comparison column: {', '.join(missing_columns)}")

    merged: dict[str, dict[str, Any]] = {}
    summary: dict[str, Any] = {"runs": {}, "columns": {}}
    for result_index, result in enumerate(run_results):
        label = f"run_{result_index + 1}"
        summary["runs"][result.run.id] = {
            "name": result.run.name,
            "type": result.run.type,
            "parameters": result.run.parameters,
            "initial_condition": result.run.initial_condition,
            "run_controls": json.loads(result.run.run_controls.model_dump_json()),
        }
        frame = pd.DataFrame(result.data)
        if "time" not in frame.columns:
            continue
        indexed = frame.set_index("time")
        for column in selected_columns:
            summary["columns"].setdefault(column, {})[result.run.id] = _column_metrics(
                indexed,
                column,
            )
        for row in result.data:
            time_value = row.get("time")
            if time_value is None:
                continue
            key = str(time_value)
            merged_row = merged.setdefault(key, {"time": time_value})
            for column in selected_columns:
                merged_row[f"{label}:{column}"] = row.get(column)

    comparison_id = f"comparison-{secrets.token_hex(6)}"
    comparison = Comparison(
        id=comparison_id,
        run_ids=request.run_ids,
        columns=selected_columns,
        created_at=utc_now(),
        summary=summary,
        comparison_path=f"comparisons/{comparison_id}.json",
    )
    _write_comparison(project_id, comparison)

    data = sorted(
        merged.values(),
        key=lambda row: float(row["time"]) if isinstance(row["time"], (int, float)) else str(row["time"]),
    )
    return ComparisonResponse(comparison=comparison, data=data)


def run_sensitivity(
    project_id: str,
    request: SensitivityRunRequest,
) -> SensitivityResponse:
    _validate_overrides(project_id, {request.input_variable: request.values[0]})
    _validate_overrides(project_id, request.base_params)
    _validate_initial_condition(project_id, request.initial_condition)
    _validate_output_variables(project_id, request.output_variables)

    run_results: list[RunResultResponse] = []
    run_ids: list[str] = []
    final_values: dict[str, dict[str, Any]] = {}

    for value in request.values:
        params = {**request.base_params, request.input_variable: value}
        run_request = RunRequest(
            name=f"{request.name}: {request.input_variable}={value:g}",
            parameters=params,
            initial_condition=request.initial_condition,
            run_controls=request.run_controls.model_copy(
                update={"return_columns": request.output_variables}
            )
            if request.output_variables
            else request.run_controls,
            initiated_by=request.initiated_by,
        )
        run = run_model(
            project_id,
            run_request,
            run_type=RunType.SENSITIVITY_MEMBER,
        )
        result = get_run_result(project_id, run.id)
        run_results.append(result)
        run_ids.append(run.id)
        final_values[str(value)] = result.run.summary.final_values

    sensitivity_id = f"sensitivity-{secrets.token_hex(6)}"
    sensitivity = SensitivityTest(
        id=sensitivity_id,
        name=request.name,
        input_variable=request.input_variable,
        values=request.values,
        output_variables=request.output_variables,
        run_ids=run_ids,
        base_params=request.base_params,
        initial_condition=request.initial_condition,
        run_controls=request.run_controls,
        created_at=utc_now(),
        summary={"final_values": final_values},
    )
    _write_sensitivity(project_id, sensitivity)
    return SensitivityResponse(sensitivity=sensitivity, runs=run_results)
