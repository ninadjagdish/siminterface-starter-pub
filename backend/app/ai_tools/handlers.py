"""Handlers for AI assistant tool calls."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from ..ai_context import (
    compact_comparison_response,
    compact_run,
    compact_run_result,
    compact_sensitivity_response,
    compact_variable,
    sample_rows,
)
from ..config import load_ai_chat_settings
from ..schemas import (
    AIChatSettings,
    CompareRunsRequest,
    DashboardConfig,
    InputControl,
    JsonObject,
    RunRequest,
    RunControls,
    ScenarioRunRequest,
    SensitivityRunRequest,
    VariableKind,
    VariableSummary,
    utc_now,
)
from ..simulation import (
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
from ..storage import get_project, save_project
from .registry import get_tool_definition
from .schemas import (
    AIToolResult,
    AddGraphVariablesToolArgs,
    AskUserQuestionToolArgs,
    CompareRunsToolArgs,
    EmptyToolArgs,
    GetComparisonSummaryToolArgs,
    GetRunResultToolArgs,
    GetRunSeriesSampleToolArgs,
    GetRunSummaryToolArgs,
    GetVariableDetailsToolArgs,
    RecordFeatureRequestToolArgs,
    RemoveGraphVariablesToolArgs,
    RunBaselineToolArgs,
    RunScenarioToolArgs,
    RunSensitivityToolArgs,
    SetControlValueToolArgs,
    SetGraphVariablesToolArgs,
    SetInputControlsToolArgs,
    SetRunControlsToolArgs,
    VariableValue,
)


class AIToolError(RuntimeError):
    pass


def _json_safe(value: Any) -> Any:
    if hasattr(value, "model_dump_json"):
        return json.loads(value.model_dump_json())
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    return value


def _tool_result(
    tool_name: str,
    result: JsonObject,
    ui_updates: list[str] | None = None,
) -> AIToolResult:
    return AIToolResult(
        tool=tool_name,
        result=_json_safe(result),
        ui_updates=ui_updates or [],
    )


def _variable_preference(variable: VariableSummary) -> tuple[int, int, int]:
    overridable_score = 1 if variable.can_override else 0
    numeric_score = 1 if isinstance(variable.default_value, (int, float)) else 0
    kind_score = {
        VariableKind.PARAMETER: 4,
        VariableKind.STOCK: 3 if numeric_score else 1,
        VariableKind.AUXILIARY: 2,
        VariableKind.FLOW: 1,
    }.get(variable.kind, 0)
    return (overridable_score, numeric_score, kind_score)


def _model_variables(project_id: str) -> dict[str, VariableSummary]:
    project = get_project(project_id)
    variables: dict[str, VariableSummary] = {}
    for variable in project.model_summary.variables:
        existing = variables.get(variable.name)
        if existing is None or _variable_preference(variable) > _variable_preference(existing):
            variables[variable.name] = variable
    return variables


def _validate_model_variables(project_id: str, variables: list[str]) -> None:
    if not variables:
        return
    known = set(_model_variables(project_id))
    if not known:
        return
    unknown = sorted(set(variables) - known)
    if unknown:
        raise AIToolError(f"Unknown model variable: {', '.join(unknown)}")


def _validate_overridable_variables(project_id: str, variables: list[str]) -> None:
    if not variables:
        return
    model_variables = _model_variables(project_id)
    if not model_variables:
        return
    unknown = [variable for variable in variables if variable not in model_variables]
    blocked = [
        variable
        for variable in variables
        if variable in model_variables and not model_variables[variable].can_override
    ]
    if unknown:
        raise AIToolError(f"Unknown input control variable: {', '.join(sorted(unknown))}")
    if blocked:
        raise AIToolError(
            f"Non-overridable input control variable: {', '.join(sorted(blocked))}"
        )


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _values_to_object(values: list[VariableValue]) -> dict[str, Any]:
    return {item.variable: item.value for item in values}


def _initial_conditions(values: list[VariableValue]) -> dict[str, Any] | None:
    payload = _values_to_object(values)
    return payload or None


def _control_from_variable(project_id: str, variable_name: str) -> InputControl:
    variable = _model_variables(project_id).get(variable_name)
    default_value = variable.default_value if variable else None
    return InputControl(
        variable=variable_name,
        label=variable_name,
        default_value=default_value,
        current_value=default_value,
    )


def _save_dashboard(project_id: str, dashboard_config: DashboardConfig) -> JsonObject:
    project = get_project(project_id)
    updated_project = project.model_copy(
        update={
            "dashboard_config": dashboard_config.model_copy(
                update={"initialized": True}
            ),
            "updated_at": utc_now(),
        }
    )
    save_project(updated_project)
    return {"project": updated_project, "dashboard_config": updated_project.dashboard_config}


def _find_run(project_id: str, run_id: str):
    for run in list_runs(project_id):
        if run.id == run_id:
            return run
    raise AIToolError(f"Run not found: {run_id}")


def _compact_project(project_id: str, settings: AIChatSettings) -> JsonObject:
    project = get_project(project_id)
    payload: dict[str, Any] = {
        "project": {
            "id": project.id,
            "name": project.name,
            "model_format": project.model_format,
            "model_summary": {
                "name": project.model_summary.name,
                "format": project.model_summary.format,
                "import_status": project.model_summary.import_status,
                "import_error": project.model_summary.import_error,
                "warnings": project.model_summary.warnings,
            },
        },
    }
    if settings.include_model_variables:
        payload["model_variables"] = [
            compact_variable(variable, settings)
            for variable in project.model_summary.variables
        ]
        payload["model_run_controls"] = project.model_summary.run_controls
    if settings.include_dashboard_state:
        payload["dashboard_config"] = project.dashboard_config
    return payload


def _comparison_summary(
    project_id: str,
    run_ids: list[str],
    variables: list[str],
    settings: AIChatSettings,
) -> JsonObject:
    run_results = [get_run_result(project_id, run_id) for run_id in run_ids]
    available = set(run_results[0].run.summary.column_names)
    for result in run_results[1:]:
        available &= set(result.run.summary.column_names)
    selected = variables or sorted(available)
    missing = sorted(set(selected) - available)
    if missing:
        raise AIToolError(f"Unknown comparison variable: {', '.join(missing)}")
    return {
        "runs": [compact_run(result.run) for result in run_results],
        "variables": selected,
        "samples": {
            result.run.id: sample_rows(
                result.data,
                selected,
                settings.graph_sample_points_per_series,
            )
            for result in run_results
        },
    }


def _set_graph_variables(
    project_id: str,
    variables: list[str],
    *,
    tool_name: str,
) -> AIToolResult:
    _validate_model_variables(project_id, variables)
    project = get_project(project_id)
    dashboard = project.dashboard_config.model_copy(
        update={"graph_variables": _unique(variables)}
    )
    return _tool_result(
        tool_name,
        _save_dashboard(project_id, dashboard),
        ["project", "dashboard_config"],
    )


def _set_input_controls(
    project_id: str,
    variables: list[str],
    *,
    tool_name: str,
) -> AIToolResult:
    _validate_overridable_variables(project_id, variables)
    project = get_project(project_id)
    existing_controls = {
        control.variable: control for control in project.dashboard_config.input_controls
    }
    controls = [
        existing_controls.get(variable) or _control_from_variable(project_id, variable)
        for variable in _unique(variables)
    ]
    dashboard = project.dashboard_config.model_copy(update={"input_controls": controls})
    return _tool_result(
        tool_name,
        _save_dashboard(project_id, dashboard),
        ["project", "dashboard_config"],
    )


def execute_tool(
    project_id: str,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    settings: AIChatSettings | None = None,
) -> AIToolResult:
    arguments = arguments or {}
    settings = settings or load_ai_chat_settings()
    try:
        definition = get_tool_definition(tool_name)
    except KeyError as exc:
        raise AIToolError(f"Unknown AI tool: {tool_name}") from exc

    try:
        args = definition.args_model.model_validate(arguments)
    except ValidationError as exc:
        raise AIToolError(f"Invalid arguments for {tool_name}: {exc}") from exc

    try:
        if isinstance(args, EmptyToolArgs) and tool_name == "get_project_context":
            result = {
                **_compact_project(project_id, settings),
            }
            if settings.include_project_counts:
                run_count = len(list_runs(project_id))
                scenario_count = len(list_scenarios(project_id))
                comparison_count = len(list_comparisons(project_id))
                sensitivity_count = len(list_sensitivities(project_id))
                result["counts"] = {
                    "runs": run_count,
                    "scenarios": scenario_count,
                    "comparisons": comparison_count,
                    "sensitivities": sensitivity_count,
                }
                result["run_count"] = run_count
                result["scenario_count"] = scenario_count
                result["comparison_count"] = comparison_count
                result["sensitivity_count"] = sensitivity_count
            if settings.include_recent_run_summaries and settings.recent_run_limit:
                result["recent_runs"] = [
                    compact_run(run)
                    for run in list_runs(project_id)[: settings.recent_run_limit]
                ]
            return _tool_result(tool_name, result)

        if isinstance(args, EmptyToolArgs) and tool_name == "list_runs":
            runs = list_runs(project_id)
            if settings.include_recent_run_summaries:
                runs = runs[: settings.recent_run_limit]
            return _tool_result(
                tool_name,
                {
                    "runs": [compact_run(run) for run in runs],
                    "total_run_count": len(list_runs(project_id)),
                    "limited": settings.include_recent_run_summaries,
                },
            )

        if isinstance(args, GetRunResultToolArgs):
            return _tool_result(
                tool_name,
                {
                    "run_result": compact_run_result(
                        project_id,
                        get_run_result(project_id, args.run_id),
                        settings,
                    )
                },
            )

        if isinstance(args, GetRunSummaryToolArgs):
            return _tool_result(
                tool_name,
                {"run": compact_run(_find_run(project_id, args.run_id))},
            )

        if isinstance(args, GetRunSeriesSampleToolArgs):
            result = get_run_result(project_id, args.run_id)
            return _tool_result(
                tool_name,
                {
                    "run": compact_run(result.run),
                    "variables": args.variables,
                    "max_points": args.max_points,
                    "points": sample_rows(result.data, args.variables, args.max_points),
                },
            )

        if isinstance(args, GetVariableDetailsToolArgs):
            model_variables = _model_variables(project_id)
            unknown = sorted(set(args.variables) - set(model_variables))
            if unknown:
                raise AIToolError(f"Unknown model variable: {', '.join(unknown)}")
            return _tool_result(
                tool_name,
                {
                    "variables": [
                        compact_variable(model_variables[variable], settings)
                        for variable in args.variables
                    ]
                },
            )

        if isinstance(args, GetComparisonSummaryToolArgs):
            return _tool_result(
                tool_name,
                {
                    "comparison_summary": _comparison_summary(
                        project_id,
                        args.run_ids,
                        args.variables,
                        settings,
                    )
                },
            )

        if isinstance(args, EmptyToolArgs) and tool_name == "list_scenarios":
            return _tool_result(tool_name, {"scenarios": list_scenarios(project_id)})

        if isinstance(args, EmptyToolArgs) and tool_name == "list_comparisons":
            return _tool_result(
                tool_name,
                {"comparisons": list_comparisons(project_id)},
            )

        if isinstance(args, EmptyToolArgs) and tool_name == "list_sensitivities":
            return _tool_result(
                tool_name,
                {"sensitivities": list_sensitivities(project_id)},
            )

        if isinstance(args, SetGraphVariablesToolArgs):
            return _set_graph_variables(project_id, args.variables, tool_name=tool_name)

        if isinstance(args, AddGraphVariablesToolArgs):
            project = get_project(project_id)
            return _set_graph_variables(
                project_id,
                project.dashboard_config.graph_variables + args.variables,
                tool_name=tool_name,
            )

        if isinstance(args, RemoveGraphVariablesToolArgs):
            project = get_project(project_id)
            removals = set(args.variables)
            return _set_graph_variables(
                project_id,
                [
                    variable
                    for variable in project.dashboard_config.graph_variables
                    if variable not in removals
                ],
                tool_name=tool_name,
            )

        if isinstance(args, EmptyToolArgs) and tool_name == "clear_graphs":
            return _tool_result(
                tool_name,
                {"cleared": "graph_data"},
                ["graph_data"],
            )

        if isinstance(args, SetInputControlsToolArgs):
            return _set_input_controls(project_id, args.variables, tool_name=tool_name)

        if isinstance(args, SetControlValueToolArgs):
            _validate_overridable_variables(project_id, [args.variable])
            project = get_project(project_id)
            controls = [
                control.model_copy(update={"current_value": args.value})
                if control.variable == args.variable
                else control
                for control in project.dashboard_config.input_controls
            ]
            if not any(control.variable == args.variable for control in controls):
                controls.append(
                    _control_from_variable(project_id, args.variable).model_copy(
                        update={"current_value": args.value}
                    )
                )
            dashboard = project.dashboard_config.model_copy(
                update={"input_controls": controls}
            )
            return _tool_result(
                tool_name,
                _save_dashboard(project_id, dashboard),
                ["project", "dashboard_config"],
            )

        if isinstance(args, EmptyToolArgs) and tool_name == "reset_controls":
            project = get_project(project_id)
            controls = [
                control.model_copy(update={"current_value": control.default_value})
                for control in project.dashboard_config.input_controls
            ]
            dashboard = project.dashboard_config.model_copy(
                update={
                    "input_controls": controls,
                    "run_controls": project.model_summary.run_controls,
                }
            )
            return _tool_result(
                tool_name,
                _save_dashboard(project_id, dashboard),
                ["project", "dashboard_config"],
            )

        if isinstance(args, SetRunControlsToolArgs):
            _validate_model_variables(project_id, args.run_controls.return_columns)
            project = get_project(project_id)
            run_controls = args.run_controls
            if args.merge:
                run_controls = project.dashboard_config.run_controls.model_copy(
                    update=args.run_controls.model_dump(exclude_unset=True)
                )
            dashboard = project.dashboard_config.model_copy(
                update={"run_controls": run_controls}
            )
            return _tool_result(
                tool_name,
                _save_dashboard(project_id, dashboard),
                ["project", "dashboard_config"],
            )

        if isinstance(args, RunBaselineToolArgs):
            request = RunRequest(
                name=args.name,
                parameters=_values_to_object(args.parameters),
                initial_condition=_initial_conditions(args.initial_conditions),
                run_controls=args.run_controls,
                initiated_by="tool",
            )
            response = run_baseline(
                project_id,
                request,
            )
            return _tool_result(
                tool_name,
                {"run_result": compact_run_result(project_id, response, settings)},
                ["runs", "run_result"],
            )

        if isinstance(args, RunScenarioToolArgs):
            request = ScenarioRunRequest(
                name=args.name,
                description=args.description,
                params=_values_to_object(args.params),
                initial_condition=_initial_conditions(args.initial_conditions),
                run_controls=args.run_controls,
                initiated_by="tool",
            )
            response = run_scenario(
                project_id,
                request,
            )
            return _tool_result(
                tool_name,
                {"run_result": compact_run_result(project_id, response, settings)},
                ["runs", "scenarios", "run_result"],
            )

        if isinstance(args, CompareRunsToolArgs):
            response = compare_runs(
                project_id,
                CompareRunsRequest(run_ids=args.run_ids, columns=args.columns),
            )
            return _tool_result(
                tool_name,
                {"comparison": compact_comparison_response(response, settings)},
                ["comparisons"],
            )

        if isinstance(args, RunSensitivityToolArgs):
            request = SensitivityRunRequest(
                name=args.name,
                input_variable=args.input_variable,
                values=args.values,
                output_variables=args.output_variables,
                base_params=_values_to_object(args.base_params),
                initial_condition=_initial_conditions(args.initial_conditions),
                run_controls=args.run_controls,
                initiated_by="tool",
            )
            response = run_sensitivity(
                project_id,
                request,
            )
            return _tool_result(
                tool_name,
                {"sensitivity": compact_sensitivity_response(project_id, response, settings)},
                ["runs", "sensitivities"],
            )

        if isinstance(args, AskUserQuestionToolArgs):
            return _tool_result(
                tool_name,
                {
                    "question": args.question,
                    "choices": args.choices,
                    "context": args.context,
                },
                ["user_question"],
            )

        if isinstance(args, RecordFeatureRequestToolArgs):
            return _tool_result(
                tool_name,
                {
                    "title": args.title,
                    "description": args.description,
                    "requested_capability": args.requested_capability,
                    "recorded": True,
                },
                ["feature_request"],
            )
    except SimulationError as exc:
        raise AIToolError(str(exc)) from exc

    raise AIToolError(f"Unhandled AI tool: {tool_name}")
