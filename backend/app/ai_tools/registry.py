"""Strict tool definitions exposed to the assistant loop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Type

from pydantic import BaseModel

from .schemas import (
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
)


def _openai_strict_schema(schema: dict) -> dict:
    """Normalize Pydantic JSON schema for OpenAI strict function tools."""

    if schema.get("type") == "object":
        properties = schema.get("properties", {})
        schema["required"] = list(properties.keys())
        schema["additionalProperties"] = False

    for value in schema.values():
        if isinstance(value, dict):
            _openai_strict_schema(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    _openai_strict_schema(item)

    return schema


@dataclass(frozen=True)
class AIToolDefinition:
    name: str
    description: str
    args_model: Type[BaseModel]
    read_only: bool = False

    def as_openai_tool(self) -> dict:
        parameters = _openai_strict_schema(self.args_model.model_json_schema())
        return {
            "type": "function",
            "name": self.name,
            "description": self.description,
            "parameters": parameters,
            "strict": True,
        }


TOOL_DEFINITIONS: tuple[AIToolDefinition, ...] = (
    AIToolDefinition(
        name="get_project_context",
        description="Read the current project, inspected model summary, dashboard state, and high-level history counts.",
        args_model=EmptyToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="list_runs",
        description="List saved simulation runs with parameters, run controls, and summaries.",
        args_model=EmptyToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="get_run_result",
        description="Read one saved run as a compact AI-facing summary. Full time-series rows are omitted unless enabled in AI settings.",
        args_model=GetRunResultToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="get_run_summary",
        description="Read compact metadata, inputs, run controls, and summary statistics for one saved run.",
        args_model=GetRunSummaryToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="get_run_series_sample",
        description="Read an evenly sampled time/value slice for selected variables from one run.",
        args_model=GetRunSeriesSampleToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="get_variable_details",
        description="Read details for selected model variables, respecting AI settings for equations and documentation.",
        args_model=GetVariableDetailsToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="get_comparison_summary",
        description="Create a compact comparison summary for selected runs and variables without returning full time-series data.",
        args_model=GetComparisonSummaryToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="list_scenarios",
        description="List saved scenarios and their input parameters.",
        args_model=EmptyToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="list_comparisons",
        description="List saved run comparisons and their summary metrics.",
        args_model=EmptyToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="list_sensitivities",
        description="List saved sensitivity tests and their member run summaries.",
        args_model=EmptyToolArgs,
        read_only=True,
    ),
    AIToolDefinition(
        name="set_graph_variables",
        description="Replace the visible dashboard graph variables.",
        args_model=SetGraphVariablesToolArgs,
    ),
    AIToolDefinition(
        name="add_graph_variables",
        description="Add model variables to the visible dashboard graphs.",
        args_model=AddGraphVariablesToolArgs,
    ),
    AIToolDefinition(
        name="remove_graph_variables",
        description="Remove model variables from the visible dashboard graphs.",
        args_model=RemoveGraphVariablesToolArgs,
    ),
    AIToolDefinition(
        name="clear_graphs",
        description="Clear plotted graph data and comparison run traces without changing selected graph variables.",
        args_model=EmptyToolArgs,
    ),
    AIToolDefinition(
        name="set_input_controls",
        description="Replace which model parameters are visible as dashboard input controls.",
        args_model=SetInputControlsToolArgs,
    ),
    AIToolDefinition(
        name="set_control_value",
        description=(
            "Persistently set the current value for a dashboard input control. "
            "Use this only when the user wants the visible/manual-run dashboard controls changed; "
            "for exploratory comparisons, pass temporary overrides to run_scenario instead."
        ),
        args_model=SetControlValueToolArgs,
    ),
    AIToolDefinition(
        name="reset_controls",
        description="Reset visible input controls and run controls to inspected model defaults.",
        args_model=EmptyToolArgs,
    ),
    AIToolDefinition(
        name="set_run_controls",
        description="Set dashboard run controls such as final time, time step, saveper, and return columns.",
        args_model=SetRunControlsToolArgs,
    ),
    AIToolDefinition(
        name="run_baseline",
        description="Run the current model using optional parameters, initial conditions, and run controls.",
        args_model=RunBaselineToolArgs,
    ),
    AIToolDefinition(
        name="run_scenario",
        description=(
            "Create and run a scenario with temporary parameter overrides, initial conditions, "
            "and run controls without changing the visible dashboard input controls."
        ),
        args_model=RunScenarioToolArgs,
    ),
    AIToolDefinition(
        name="compare_runs",
        description="Compare two or more saved runs for selected output columns.",
        args_model=CompareRunsToolArgs,
    ),
    AIToolDefinition(
        name="run_sensitivity",
        description="Run a one-variable sensitivity sweep and persist the member runs.",
        args_model=RunSensitivityToolArgs,
    ),
    AIToolDefinition(
        name="ask_user_question",
        description="Return a focused clarification question when the assistant needs user input before proceeding.",
        args_model=AskUserQuestionToolArgs,
    ),
    AIToolDefinition(
        name="record_feature_request",
        description="Record an unsupported capability request without pretending the app can perform it.",
        args_model=RecordFeatureRequestToolArgs,
    ),
)


_TOOLS_BY_NAME = {tool.name: tool for tool in TOOL_DEFINITIONS}


def list_tool_definitions() -> list[dict]:
    return [tool.as_openai_tool() for tool in TOOL_DEFINITIONS]


def get_tool_definition(name: str) -> AIToolDefinition:
    return _TOOLS_BY_NAME[name]
