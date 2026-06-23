"""FastAPI application entrypoint."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Response, UploadFile
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .chat import (
    ChatError,
    clear_all_chat_histories,
    clear_chat_history,
    create_chat_attachment,
    list_attachments,
    list_chat_turns,
    get_ai_usage,
    public_chat_error_message,
    reset_ai_usage,
    run_chat_turn,
    stream_chat_turn,
)
from .config import load_ai_chat_settings, load_config, save_ai_chat_settings, save_openai_api_key
from .model_files import ModelUploadError, stage_model_file
from .model_inspection import ModelInspectionError, inspect_model
from .schemas import AIChatSettings, AIUsageSnapshot, Attachment, ChatRequest, ChatResponse, ChatTurn, DashboardConfig, Project, utc_now
from .schemas import (
    CompareRunsRequest,
    Comparison,
    ComparisonResponse,
    Run,
    RunRequest,
    RunResultResponse,
    Scenario,
    ScenarioRunRequest,
    SensitivityResponse,
    SensitivityRunRequest,
    SensitivityTest,
)
from .simulation import (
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
from .storage import (
    ProjectNotFoundError,
    clear_projects,
    create_project,
    delete_project,
    get_project,
    list_projects,
    save_project,
    touch_project,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    clear_all_chat_histories()
    yield


app = FastAPI(title="Sim Interface Starter API", lifespan=lifespan)


class CreateProjectRequest(BaseModel):
    name: str = Field(min_length=1)


class SaveOpenAiKeyRequest(BaseModel):
    api_key: str = Field(min_length=1)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config")
def safe_config() -> dict[str, bool | str]:
    config = load_config()
    return {
        "hasOpenAiApiKey": config.has_openai_api_key,
        "projectsDir": config.projects_dir,
    }


@app.post("/api/config/openai-key")
def save_openai_key_endpoint(request: SaveOpenAiKeyRequest) -> dict[str, bool | str]:
    try:
        config = save_openai_api_key(request.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "hasOpenAiApiKey": config.has_openai_api_key,
        "projectsDir": config.projects_dir,
    }


@app.get("/api/ai-settings", response_model=AIChatSettings)
def get_ai_settings_endpoint() -> AIChatSettings:
    return load_ai_chat_settings()


@app.put("/api/ai-settings", response_model=AIChatSettings)
def update_ai_settings_endpoint(settings: AIChatSettings) -> AIChatSettings:
    return save_ai_chat_settings(settings)


@app.get("/api/projects/{project_id}/ai-usage", response_model=AIUsageSnapshot)
def get_project_ai_usage_endpoint(project_id: str) -> AIUsageSnapshot:
    try:
        return get_ai_usage(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.delete("/api/projects/{project_id}/ai-usage", response_model=AIUsageSnapshot)
def reset_project_ai_usage_endpoint(project_id: str) -> AIUsageSnapshot:
    try:
        return reset_ai_usage(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/api/projects", response_model=Project)
def create_project_endpoint(request: CreateProjectRequest) -> Project:
    return create_project(request.name)


@app.get("/api/projects", response_model=list[Project])
def list_projects_endpoint() -> list[Project]:
    return list_projects()


@app.get("/api/projects/{project_id}", response_model=Project)
def get_project_endpoint(project_id: str) -> Project:
    try:
        return touch_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.delete("/api/projects")
def clear_projects_endpoint() -> Response:
    clear_projects()
    return Response(status_code=204)


@app.delete("/api/projects/{project_id}")
def delete_project_endpoint(project_id: str) -> Response:
    try:
        delete_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    return Response(status_code=204)


@app.put("/api/projects/{project_id}/dashboard-config", response_model=Project)
def update_dashboard_config_endpoint(
    project_id: str,
    dashboard_config: DashboardConfig,
) -> Project:
    try:
        project = get_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc

    updated_project = project.model_copy(
        update={
            "dashboard_config": dashboard_config.model_copy(
                update={"initialized": True}
            ),
            "updated_at": utc_now(),
        }
    )
    save_project(updated_project)
    return updated_project


@app.post("/api/projects/{project_id}/model", response_model=Project)
async def upload_model_endpoint(
    project_id: str,
    file: UploadFile = File(...),
) -> Project:
    try:
        content = await file.read()
        return stage_model_file(project_id, file.filename or "source_model", content)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except ModelUploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/model/inspect", response_model=Project)
def inspect_model_endpoint(project_id: str) -> Project:
    try:
        return inspect_model(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except ModelInspectionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/runs/baseline", response_model=RunResultResponse)
def run_baseline_endpoint(
    project_id: str,
    request: RunRequest | None = None,
) -> RunResultResponse:
    try:
        return run_baseline(project_id, request)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except SimulationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/runs/{run_id}", response_model=RunResultResponse)
def get_run_endpoint(project_id: str, run_id: str) -> RunResultResponse:
    try:
        return get_run_result(project_id, run_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except SimulationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/runs", response_model=list[Run])
def list_runs_endpoint(project_id: str) -> list[Run]:
    try:
        return list_runs(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/api/projects/{project_id}/runs/scenario", response_model=RunResultResponse)
def run_scenario_endpoint(
    project_id: str,
    request: ScenarioRunRequest,
) -> RunResultResponse:
    try:
        return run_scenario(project_id, request)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except SimulationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/scenarios", response_model=list[Scenario])
def list_scenarios_endpoint(project_id: str) -> list[Scenario]:
    try:
        return list_scenarios(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post(
    "/api/projects/{project_id}/runs/compare",
    response_model=ComparisonResponse,
)
def compare_runs_endpoint(
    project_id: str,
    request: CompareRunsRequest,
) -> ComparisonResponse:
    try:
        return compare_runs(project_id, request)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except SimulationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/comparisons", response_model=list[Comparison])
def list_comparisons_endpoint(project_id: str) -> list[Comparison]:
    try:
        return list_comparisons(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/api/projects/{project_id}/sensitivity", response_model=SensitivityResponse)
def run_sensitivity_endpoint(
    project_id: str,
    request: SensitivityRunRequest,
) -> SensitivityResponse:
    try:
        return run_sensitivity(project_id, request)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except SimulationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/sensitivities", response_model=list[SensitivityTest])
def list_sensitivities_endpoint(project_id: str) -> list[SensitivityTest]:
    try:
        return list_sensitivities(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.get("/api/projects/{project_id}/chat", response_model=list[ChatTurn])
def list_chat_endpoint(project_id: str) -> list[ChatTurn]:
    try:
        return list_chat_turns(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.delete("/api/projects/{project_id}/chat")
def clear_chat_endpoint(project_id: str) -> Response:
    try:
        clear_chat_history(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    return Response(status_code=204)


@app.post("/api/projects/{project_id}/chat", response_model=ChatResponse)
def chat_endpoint(project_id: str, request: ChatRequest) -> ChatResponse:
    try:
        return run_chat_turn(project_id, request)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except ChatError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=public_chat_error_message(exc)) from exc


def _sse_event(event: dict) -> str:
    event_type = event.get("type", "message")
    return f"event: {event_type}\ndata: {json.dumps(event)}\n\n"


@app.post("/api/projects/{project_id}/chat/stream")
def chat_stream_endpoint(project_id: str, request: ChatRequest) -> StreamingResponse:
    def generate():
        try:
            for event in stream_chat_turn(project_id, request):
                yield _sse_event(event)
        except (ProjectNotFoundError, ChatError) as exc:
            yield _sse_event({"type": "error", "message": str(exc)})
        except Exception as exc:
            yield _sse_event(
                {
                    "type": "error",
                    "message": public_chat_error_message(exc),
                    "details": str(exc),
                }
            )

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/api/projects/{project_id}/chat/attachments", response_model=list[Attachment])
def list_chat_attachments_endpoint(project_id: str) -> list[Attachment]:
    try:
        return list_attachments(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/api/projects/{project_id}/chat/attachments", response_model=Attachment)
async def create_chat_attachment_endpoint(
    project_id: str,
    file: UploadFile = File(...),
) -> Attachment:
    try:
        content = await file.read()
        return create_chat_attachment(
            project_id,
            file.filename or "attachment.pdf",
            file.content_type or "application/octet-stream",
            content,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except ChatError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
