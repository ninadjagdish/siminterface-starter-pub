"""Compact AI-facing context and tool-output helpers."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .schemas import (
    AIChatSettings,
    ComparisonResponse,
    Project,
    Run,
    RunResultResponse,
    SensitivityResponse,
    VariableSummary,
)
from .simulation import list_comparisons, list_runs, list_scenarios, list_sensitivities
from .storage import get_project


def _dump(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_dump(item) for item in value]
    if isinstance(value, dict):
        return {key: _dump(item) for key, item in value.items()}
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def compact_variable(variable: VariableSummary, settings: AIChatSettings) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": variable.name,
        "kind": variable.kind,
        "units": variable.units,
        "default_value": variable.default_value,
        "can_override": variable.can_override,
    }
    if settings.include_equations:
        payload["equation"] = variable.equation
    if settings.include_documentation:
        payload["documentation"] = variable.documentation
    return payload


def compact_run(run: Run) -> dict[str, Any]:
    return {
        "id": run.id,
        "name": run.name,
        "type": run.type,
        "created_at": run.created_at,
        "scenario_id": run.scenario_id,
        "parameters": run.parameters,
        "initial_condition": run.initial_condition,
        "run_controls": run.run_controls,
        "initiated_by": run.initiated_by,
        "summary": run.summary,
    }


def sample_rows(
    rows: list[dict[str, Any]],
    variables: list[str],
    max_points: int,
) -> list[dict[str, Any]]:
    if not rows or max_points <= 0:
        return []
    selected_variables = [variable for variable in variables if variable in rows[0]]
    if not selected_variables:
        return []
    if len(rows) <= max_points:
        indices = list(range(len(rows)))
    elif max_points == 1:
        indices = [0]
    else:
        indices = sorted(
            {
                round(index * (len(rows) - 1) / (max_points - 1))
                for index in range(max_points)
            }
        )
    sampled: list[dict[str, Any]] = []
    for index in indices:
        row = rows[index]
        sampled.append(
            {
                "time": row.get("time"),
                **{variable: row.get(variable) for variable in selected_variables},
            }
        )
    return sampled


def graph_samples_for_run(
    project: Project,
    run_result: RunResultResponse,
    settings: AIChatSettings,
    variables: list[str] | None = None,
) -> dict[str, Any]:
    if not settings.include_visible_graph_samples:
        return {}
    sample_variables = variables or project.dashboard_config.graph_variables
    points = sample_rows(
        run_result.data,
        sample_variables,
        settings.graph_sample_points_per_series,
    )
    if not points:
        return {}
    return {
        "variables": [variable for variable in sample_variables if variable in run_result.run.summary.column_names],
        "max_points_per_series": settings.graph_sample_points_per_series,
        "points": points,
    }


def compact_run_result(
    project_id: str,
    run_result: RunResultResponse,
    settings: AIChatSettings,
    variables: list[str] | None = None,
) -> dict[str, Any]:
    project = get_project(project_id)
    payload: dict[str, Any] = {
        "run": compact_run(run_result.run),
        "data_omitted": not settings.include_full_time_series,
        "ui_can_fetch_full_result_by_run_id": True,
    }
    if settings.include_full_time_series:
        payload["data"] = run_result.data
    else:
        samples = graph_samples_for_run(project, run_result, settings, variables)
        if samples:
            payload["graph_samples"] = samples
    return _dump(payload)


def compact_comparison_response(
    response: ComparisonResponse,
    settings: AIChatSettings,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "comparison": response.comparison,
        "data_omitted": not settings.include_full_time_series,
        "ui_can_fetch_full_comparison_by_id": True,
    }
    if settings.include_full_time_series:
        payload["data"] = response.data
    return _dump(payload)


def compact_sensitivity_response(
    project_id: str,
    response: SensitivityResponse,
    settings: AIChatSettings,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "sensitivity": response.sensitivity,
        "runs": [
            compact_run_result(project_id, run_result, settings)
            for run_result in response.runs
        ],
        "member_run_data_omitted": not settings.include_full_time_series,
    }
    return _dump(payload)


def build_ai_context(project_id: str, settings: AIChatSettings) -> dict[str, Any]:
    project = get_project(project_id)
    context: dict[str, Any] = {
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
        "context_settings": settings.model_dump(mode="json"),
    }
    if settings.include_project_counts:
        context["counts"] = {
            "runs": len(list_runs(project_id)),
            "scenarios": len(list_scenarios(project_id)),
            "comparisons": len(list_comparisons(project_id)),
            "sensitivities": len(list_sensitivities(project_id)),
        }
    if settings.include_model_variables:
        context["model_variables"] = [
            compact_variable(variable, settings)
            for variable in project.model_summary.variables
        ]
        context["model_run_controls"] = project.model_summary.run_controls
    if settings.include_dashboard_state:
        context["dashboard_state"] = project.dashboard_config
    if settings.include_recent_run_summaries and settings.recent_run_limit:
        context["recent_runs"] = [
            compact_run(run)
            for run in list_runs(project_id)[: settings.recent_run_limit]
        ]
    return _dump(context)
