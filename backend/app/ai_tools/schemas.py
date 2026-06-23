"""Schemas for backend-owned AI assistant tools."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from ..schemas import (
    InputControl,
    JsonObject,
    RunControls,
    StrictBaseModel,
)


class EmptyToolArgs(StrictBaseModel):
    pass


class GetRunResultToolArgs(StrictBaseModel):
    run_id: str = Field(min_length=1)


class GetRunSummaryToolArgs(StrictBaseModel):
    run_id: str = Field(min_length=1)


class GetRunSeriesSampleToolArgs(StrictBaseModel):
    run_id: str = Field(min_length=1)
    variables: list[str] = Field(min_length=1)
    max_points: int = Field(default=12, ge=1, le=200)


class GetVariableDetailsToolArgs(StrictBaseModel):
    variables: list[str] = Field(min_length=1)


class GetComparisonSummaryToolArgs(StrictBaseModel):
    run_ids: list[str] = Field(min_length=2)
    variables: list[str] = Field(default_factory=list)


class VariableValue(StrictBaseModel):
    variable: str = Field(min_length=1)
    value: float | str | bool | None = None


class SetGraphVariablesToolArgs(StrictBaseModel):
    variables: list[str] = Field(default_factory=list)


class AddGraphVariablesToolArgs(StrictBaseModel):
    variables: list[str] = Field(min_length=1)


class RemoveGraphVariablesToolArgs(StrictBaseModel):
    variables: list[str] = Field(min_length=1)


class SetInputControlsToolArgs(StrictBaseModel):
    variables: list[str] = Field(default_factory=list)


class SetControlValueToolArgs(StrictBaseModel):
    variable: str = Field(min_length=1)
    value: float | str | bool | None = None


class SetRunControlsToolArgs(StrictBaseModel):
    run_controls: RunControls = Field(default_factory=RunControls)
    merge: bool = True


class RunBaselineToolArgs(StrictBaseModel):
    name: str = "Baseline"
    parameters: list[VariableValue] = Field(default_factory=list)
    initial_conditions: list[VariableValue] = Field(default_factory=list)
    run_controls: RunControls = Field(default_factory=RunControls)


class RunScenarioToolArgs(StrictBaseModel):
    name: str = "Scenario"
    description: str | None = None
    params: list[VariableValue] = Field(default_factory=list)
    initial_conditions: list[VariableValue] = Field(default_factory=list)
    run_controls: RunControls = Field(default_factory=RunControls)


class CompareRunsToolArgs(StrictBaseModel):
    run_ids: list[str] = Field(min_length=2)
    columns: list[str] = Field(default_factory=list)


class RunSensitivityToolArgs(StrictBaseModel):
    name: str = "Sensitivity Test"
    input_variable: str
    values: list[float] = Field(min_length=1)
    output_variables: list[str] = Field(default_factory=list)
    base_params: list[VariableValue] = Field(default_factory=list)
    initial_conditions: list[VariableValue] = Field(default_factory=list)
    run_controls: RunControls = Field(default_factory=RunControls)


class AskUserQuestionToolArgs(StrictBaseModel):
    question: str = Field(min_length=1)
    choices: list[str] = Field(default_factory=list)
    context: str | None = None


class RecordFeatureRequestToolArgs(StrictBaseModel):
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    requested_capability: str | None = None


class AIToolResult(StrictBaseModel):
    ok: bool = True
    tool: str
    result: JsonObject = Field(default_factory=dict)
    ui_updates: list[
        Literal[
            "project",
            "dashboard_config",
            "runs",
            "scenarios",
            "comparisons",
            "sensitivities",
            "run_result",
            "graph_data",
            "user_question",
            "feature_request",
        ]
    ] = Field(default_factory=list)


ToolArgs = (
    EmptyToolArgs
    | GetRunResultToolArgs
    | GetRunSummaryToolArgs
    | GetRunSeriesSampleToolArgs
    | GetVariableDetailsToolArgs
    | GetComparisonSummaryToolArgs
    | SetGraphVariablesToolArgs
    | AddGraphVariablesToolArgs
    | RemoveGraphVariablesToolArgs
    | SetInputControlsToolArgs
    | SetControlValueToolArgs
    | SetRunControlsToolArgs
    | RunBaselineToolArgs
    | RunScenarioToolArgs
    | CompareRunsToolArgs
    | RunSensitivityToolArgs
    | AskUserQuestionToolArgs
    | RecordFeatureRequestToolArgs
)


ToolHandler = Any
