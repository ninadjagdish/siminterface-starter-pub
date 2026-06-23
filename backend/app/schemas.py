"""Domain schemas for local projects, runs, dashboard state, and chat."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import PurePath
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


JsonObject = dict[str, Any]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _is_relative_path(value: str) -> bool:
    path = PurePath(value)
    return not path.is_absolute() and ".." not in path.parts


class StrictBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class StringEnum(str, Enum):
    """String-valued enum compatible with Python 3.10."""


class VariableKind(StringEnum):
    STOCK = "stock"
    FLOW = "flow"
    AUXILIARY = "auxiliary"
    PARAMETER = "parameter"
    RUN_CONTROL = "run_control"
    UNKNOWN = "unknown"


class ModelFormat(StringEnum):
    XMILE = "xmile"
    MDL = "mdl"


class RunType(StringEnum):
    BASELINE = "baseline"
    SCENARIO = "scenario"
    SENSITIVITY_MEMBER = "sensitivity_member"


class ToolCallStatus(StringEnum):
    PENDING = "pending"
    COMPLETE = "complete"
    ERROR = "error"


class RunControls(StrictBaseModel):
    initial_time: float | None = None
    final_time: float | None = None
    time_step: float | None = None
    saveper: float | None = None
    return_columns: list[str] = Field(default_factory=list)


class InputControl(StrictBaseModel):
    variable: str
    label: str
    control_type: Literal["number", "slider", "stepper", "select"] = "number"
    default_value: float | str | bool | None = None
    current_value: float | str | bool | None = None
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    options: list[str] = Field(default_factory=list)


class DashboardConfig(StrictBaseModel):
    initialized: bool = False
    graph_variables: list[str] = Field(default_factory=list)
    input_controls: list[InputControl] = Field(default_factory=list)
    run_controls: RunControls = Field(default_factory=RunControls)


class VariableSummary(StrictBaseModel):
    name: str
    kind: VariableKind = VariableKind.UNKNOWN
    equation: str | None = None
    units: str | None = None
    documentation: str | None = None
    default_value: float | str | bool | None = None
    can_override: bool = False


class ModelSummary(StrictBaseModel):
    name: str | None = None
    format: ModelFormat | None = None
    variables: list[VariableSummary] = Field(default_factory=list)
    run_controls: RunControls = Field(default_factory=RunControls)
    import_status: Literal["not_attempted", "success", "failed"] = "not_attempted"
    import_error: str | None = None
    warnings: list[str] = Field(default_factory=list)
    source_metadata: JsonObject = Field(default_factory=dict)


class RunSummary(StrictBaseModel):
    row_count: int = 0
    column_names: list[str] = Field(default_factory=list)
    time_start: float | None = None
    time_end: float | None = None
    final_values: dict[str, float | int | str | None] = Field(default_factory=dict)
    min_values: dict[str, float | int | None] = Field(default_factory=dict)
    max_values: dict[str, float | int | None] = Field(default_factory=dict)


class Scenario(StrictBaseModel):
    id: str
    name: str
    description: str | None = None
    parameters: JsonObject = Field(default_factory=dict)
    initial_condition: JsonObject | str | None = None
    run_controls: RunControls = Field(default_factory=RunControls)
    created_at: datetime = Field(default_factory=utc_now)


class ScenarioRunRequest(StrictBaseModel):
    name: str = "Scenario"
    description: str | None = None
    params: JsonObject = Field(default_factory=dict)
    initial_condition: JsonObject | str | None = None
    run_controls: RunControls = Field(default_factory=RunControls)
    initiated_by: Literal["user", "tool", "system"] = "user"


class Run(StrictBaseModel):
    id: str
    name: str
    type: RunType
    created_at: datetime = Field(default_factory=utc_now)
    scenario_id: str | None = None
    parameters: JsonObject = Field(default_factory=dict)
    initial_condition: JsonObject | str | None = None
    run_controls: RunControls = Field(default_factory=RunControls)
    results_path: str
    summary_path: str | None = None
    summary: RunSummary = Field(default_factory=RunSummary)
    initiated_by: Literal["user", "tool", "system"] = "user"

    @field_validator("results_path", "summary_path")
    @classmethod
    def validate_relative_paths(cls, value: str | None) -> str | None:
        if value is not None and not _is_relative_path(value):
            raise ValueError("path must be relative and stay within the project")
        return value


class RunRequest(StrictBaseModel):
    name: str = "Baseline"
    parameters: JsonObject = Field(default_factory=dict)
    initial_condition: JsonObject | str | None = None
    run_controls: RunControls = Field(default_factory=RunControls)
    initiated_by: Literal["user", "tool", "system"] = "user"


class RunResultResponse(StrictBaseModel):
    run: Run
    data: list[JsonObject] = Field(default_factory=list)


class Comparison(StrictBaseModel):
    id: str
    run_ids: list[str]
    columns: list[str]
    created_at: datetime = Field(default_factory=utc_now)
    summary: JsonObject = Field(default_factory=dict)
    comparison_path: str | None = None

    @field_validator("comparison_path")
    @classmethod
    def validate_comparison_path(cls, value: str | None) -> str | None:
        if value is not None and not _is_relative_path(value):
            raise ValueError("path must be relative and stay within the project")
        return value


class CompareRunsRequest(StrictBaseModel):
    run_ids: list[str] = Field(min_length=2)
    columns: list[str] = Field(default_factory=list)


class ComparisonResponse(StrictBaseModel):
    comparison: Comparison
    data: list[JsonObject] = Field(default_factory=list)


class SensitivityTest(StrictBaseModel):
    id: str
    name: str
    input_variable: str
    values: list[float]
    output_variables: list[str]
    run_ids: list[str] = Field(default_factory=list)
    base_params: JsonObject = Field(default_factory=dict)
    initial_condition: JsonObject | str | None = None
    run_controls: RunControls = Field(default_factory=RunControls)
    created_at: datetime = Field(default_factory=utc_now)
    summary: JsonObject = Field(default_factory=dict)


class SensitivityRunRequest(StrictBaseModel):
    name: str = "Sensitivity Test"
    input_variable: str
    values: list[float] = Field(min_length=1)
    output_variables: list[str] = Field(default_factory=list)
    base_params: JsonObject = Field(default_factory=dict)
    initial_condition: JsonObject | str | None = None
    run_controls: RunControls = Field(default_factory=RunControls)
    initiated_by: Literal["user", "tool", "system"] = "user"


class SensitivityResponse(StrictBaseModel):
    sensitivity: SensitivityTest
    runs: list[RunResultResponse] = Field(default_factory=list)


class ToolCallRecord(StrictBaseModel):
    id: str
    name: str
    arguments: JsonObject = Field(default_factory=dict)
    result: JsonObject | None = None
    status: ToolCallStatus = ToolCallStatus.PENDING
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class Attachment(StrictBaseModel):
    id: str
    filename: str
    content_type: str = "application/pdf"
    path: str
    created_at: datetime = Field(default_factory=utc_now)
    size_bytes: int | None = None

    @field_validator("path")
    @classmethod
    def validate_attachment_path(cls, value: str) -> str:
        if not _is_relative_path(value):
            raise ValueError("path must be relative and stay within the project")
        return value


class ChatTurn(StrictBaseModel):
    id: str
    role: Literal["user", "assistant", "tool", "system"]
    content: str
    created_at: datetime = Field(default_factory=utc_now)
    response_id: str | None = None
    previous_response_id: str | None = None
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    attachments: list[Attachment] = Field(default_factory=list)


class ChatRequest(StrictBaseModel):
    message: str = Field(min_length=1)
    attachment_ids: list[str] = Field(default_factory=list)


class ChatResponse(StrictBaseModel):
    turns: list[ChatTurn] = Field(default_factory=list)
    assistant_turn: ChatTurn
    project: "Project"
    ui_updates: list[str] = Field(default_factory=list)


class AIChatSettings(StrictBaseModel):
    include_model_variables: bool = True
    include_equations: bool = False
    include_documentation: bool = False
    include_dashboard_state: bool = True
    include_project_counts: bool = True
    include_recent_run_summaries: bool = True
    recent_run_limit: int = Field(default=3, ge=0, le=50)
    include_visible_graph_samples: bool = True
    graph_sample_points_per_series: int = Field(default=12, ge=0, le=200)
    include_full_time_series: bool = False
    max_tool_output_chars: int = Field(default=20000, ge=1000, le=500000)
    max_agent_loops: int = Field(default=4, ge=1, le=20)
    max_tool_calls_per_turn: int = Field(default=10, ge=1, le=60)
    allow_cross_turn_response_chaining: bool = False
    reasoning_effort: Literal["minimal", "low", "medium", "high"] = "low"


class AIUsageSnapshot(StrictBaseModel):
    project_id: str
    openai_call_count: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class Project(StrictBaseModel):
    id: str
    name: str
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    model_file: str | None = None
    model_format: ModelFormat | None = None
    model_summary: ModelSummary = Field(default_factory=ModelSummary)
    dashboard_config: DashboardConfig = Field(default_factory=DashboardConfig)
    active_response_id: str | None = None

    @field_validator("model_file")
    @classmethod
    def validate_model_file(cls, value: str | None) -> str | None:
        if value is not None and not _is_relative_path(value):
            raise ValueError("path must be relative and stay within the project")
        return value


class ErrorDetail(StrictBaseModel):
    code: str
    message: str
    details: str | JsonObject | None = None


class ErrorResponse(StrictBaseModel):
    error: ErrorDetail
