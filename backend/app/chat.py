"""Chat persistence and backend-owned assistant orchestration."""

from __future__ import annotations

import json
import logging
import secrets
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterator

from .ai_tools import AIToolError, execute_tool
from .ai_context import build_ai_context
from .config import load_ai_chat_settings, load_config
from .openai_responses import OpenAIResponsesClient
from .schemas import (
    AIChatSettings,
    AIUsageSnapshot,
    Attachment,
    ChatRequest,
    ChatResponse,
    ChatTurn,
    ToolCallRecord,
    ToolCallStatus,
    utc_now,
)
from .storage import get_project, list_projects, project_path, save_project


MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
logger = logging.getLogger(__name__)
_USAGE_BY_PROJECT: dict[str, AIUsageSnapshot] = {}

SYSTEM_PROMPT = """You are an AI assistant embedded in a local System Dynamics simulation app.
Use tools to inspect project state, adjust dashboard controls, run scenarios, compare runs,
and ask focused user questions when the request is underspecified. You can discuss results
using saved run inputs, model structure, and time-series summaries. Do not claim to edit
source model files, delete projects, or perform unsupported capabilities. Prefer doing the
work through tools over explaining how the user could do it manually."""


class ChatError(RuntimeError):
    pass


def public_chat_error_message(exc: Exception) -> str:
    text = str(exc)
    if "insufficient_quota" in text or "exceeded your current quota" in text:
        return "OpenAI quota exceeded. Check the API key account plan and billing, then try again."
    if "rate_limit" in text or "429" in text:
        return "OpenAI rate limit reached. Wait briefly, then try again."
    if "invalid_function_parameters" in text:
        return "OpenAI rejected one of the assistant tool schemas. Restart the backend and try again."
    return "The assistant could not complete that request."


def _chat_path(project_id: str) -> Path:
    return project_path(project_id) / "chat" / "turns.json"


def _usage_path(project_id: str) -> Path:
    return project_path(project_id) / "chat" / "usage.json"


def _attachment_index_path(project_id: str) -> Path:
    return project_path(project_id) / "attachments" / "attachments.json"


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(payload, "model_dump_json"):
        data = json.loads(payload.model_dump_json())
    else:
        data = payload
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def list_chat_turns(project_id: str) -> list[ChatTurn]:
    get_project(project_id)
    path = _chat_path(project_id)
    if not path.exists():
        return []
    return [ChatTurn.model_validate(item) for item in json.loads(path.read_text())]


def clear_chat_history(project_id: str, *, update_timestamp: bool = True) -> None:
    project = get_project(project_id)
    path = _chat_path(project_id)
    if path.exists():
        path.unlink()
    updates: dict[str, Any] = {"active_response_id": None}
    if update_timestamp:
        updates["updated_at"] = utc_now()
    save_project(
        project.model_copy(update=updates)
    )


def clear_all_chat_histories() -> int:
    cleared_count = 0
    for project in list_projects():
        path = _chat_path(project.id)
        if path.exists() or project.active_response_id is not None:
            clear_chat_history(project.id, update_timestamp=False)
            cleared_count += 1
    return cleared_count


def append_chat_turn(project_id: str, turn: ChatTurn) -> None:
    turns = list_chat_turns(project_id)
    turns.append(turn)
    _write_json(_chat_path(project_id), [json.loads(item.model_dump_json()) for item in turns])


def list_attachments(project_id: str) -> list[Attachment]:
    get_project(project_id)
    path = _attachment_index_path(project_id)
    if not path.exists():
        return []
    return [Attachment.model_validate(item) for item in json.loads(path.read_text())]


def _save_attachments(project_id: str, attachments: list[Attachment]) -> None:
    _write_json(
        _attachment_index_path(project_id),
        [json.loads(attachment.model_dump_json()) for attachment in attachments],
    )


def create_chat_attachment(
    project_id: str,
    filename: str,
    content_type: str,
    content: bytes,
) -> Attachment:
    get_project(project_id)
    if not content:
        raise ChatError("Attachment is empty.")
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise ChatError("Attachment exceeds the 10 MB limit.")
    if content_type != "application/pdf" and not filename.lower().endswith(".pdf"):
        raise ChatError("Only PDF chat attachments are supported.")

    attachment_id = f"attachment-{secrets.token_hex(6)}"
    safe_filename = Path(filename or "attachment.pdf").name
    storage_path = f"attachments/{attachment_id}.pdf"
    target = project_path(project_id) / storage_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)

    attachment = Attachment(
        id=attachment_id,
        filename=safe_filename,
        content_type="application/pdf",
        path=storage_path,
        size_bytes=len(content),
        created_at=utc_now(),
    )
    attachments = list_attachments(project_id)
    attachments.append(attachment)
    _save_attachments(project_id, attachments)
    return attachment


def _attachment_lookup(project_id: str, attachment_ids: list[str]) -> list[Attachment]:
    attachments = {attachment.id: attachment for attachment in list_attachments(project_id)}
    missing = sorted(set(attachment_ids) - set(attachments))
    if missing:
        raise ChatError(f"Unknown attachment: {', '.join(missing)}")
    return [attachments[attachment_id] for attachment_id in attachment_ids]


def _response_id(response: Any) -> str | None:
    return getattr(response, "id", None)


def _response_output(response: Any) -> list[Any]:
    return list(getattr(response, "output", []) or [])


def _response_text(response: Any) -> str:
    output_text = getattr(response, "output_text", None)
    if output_text:
        return str(output_text)

    parts: list[str] = []
    for item in _response_output(response):
        if getattr(item, "type", None) != "message":
            continue
        for content in getattr(item, "content", []) or []:
            text = getattr(content, "text", None)
            if text:
                parts.append(str(text))
    return "\n".join(parts).strip()


def _function_calls(response: Any) -> list[Any]:
    return [
        item
        for item in _response_output(response)
        if getattr(item, "type", None) == "function_call"
    ]


def _tool_call_record(
    call_id: str,
    name: str,
    arguments: dict[str, Any],
    result: dict[str, Any] | None,
    status: ToolCallStatus,
    error: str | None = None,
) -> ToolCallRecord:
    return ToolCallRecord(
        id=call_id,
        name=name,
        arguments=arguments,
        result=result,
        status=status,
        error=error,
        created_at=utc_now(),
    )


def _format_final_values(final_values: dict[str, Any]) -> str:
    if not final_values:
        return ""
    parts = [
        f"{key}={value}"
        for key, value in list(final_values.items())[:5]
    ]
    return "; final values: " + ", ".join(parts)


def _fallback_tool_message(tool_records: list[ToolCallRecord]) -> str:
    completed = [
        record for record in tool_records if record.status == ToolCallStatus.COMPLETE
    ]
    if not completed:
        return "I could not complete that request."

    lines = [
        "I completed the tool work, but could not generate the final model-written response.",
        "",
        "Completed:",
    ]
    for record in completed:
        label = record.name.replace("_", " ")
        detail = ""
        run_result = (record.result or {}).get("result", {}).get("run_result")
        if isinstance(run_result, dict):
            run = run_result.get("run", {})
            summary = run.get("summary", {})
            run_name = run.get("name") or run.get("id")
            detail = f" for {run_name}" if run_name else ""
            detail += _format_final_values(summary.get("final_values", {}))
        lines.append(f"- {label}{detail}")
    return "\n".join(lines)


def _fallback_chat_response(
    project_id: str,
    user_turn: ChatTurn,
    tool_records: list[ToolCallRecord],
    ui_updates: list[str],
    response_id: str | None = None,
) -> ChatResponse:
    assistant_turn = ChatTurn(
        id=f"turn-{secrets.token_hex(6)}",
        role="assistant",
        content=_fallback_tool_message(tool_records),
        response_id=response_id,
        previous_response_id=user_turn.previous_response_id,
        tool_calls=tool_records,
    )
    append_chat_turn(project_id, assistant_turn)
    return ChatResponse(
        turns=list_chat_turns(project_id),
        assistant_turn=assistant_turn,
        project=get_project(project_id),
        ui_updates=ui_updates,
    )


def _capped_tool_payload(payload: dict[str, Any], settings: AIChatSettings) -> dict[str, Any]:
    serialized = json.dumps(payload)
    if len(serialized) <= settings.max_tool_output_chars:
        return payload
    return {
        "ok": False,
        "error": (
            "Tool output exceeded the configured AI context limit. "
            "Request a smaller summary or sampled slice, or ask the user before loading more data."
        ),
        "truncated": True,
        "max_tool_output_chars": settings.max_tool_output_chars,
        "actual_chars": len(serialized),
    }


def _execute_one_tool(
    project_id: str,
    tool_call: Any,
    settings: AIChatSettings,
) -> tuple[ToolCallRecord, dict[str, str], list[str]]:
    call_id = str(getattr(tool_call, "call_id", "") or getattr(tool_call, "id", ""))
    name = str(getattr(tool_call, "name", ""))
    try:
        arguments = json.loads(getattr(tool_call, "arguments", "{}") or "{}")
    except json.JSONDecodeError as exc:
        result = {"ok": False, "error": f"Invalid JSON tool arguments: {exc}"}
        return (
            _tool_call_record(call_id, name, {}, result, ToolCallStatus.ERROR, result["error"]),
            {"type": "function_call_output", "call_id": call_id, "output": json.dumps(result)},
            [],
        )

    try:
        tool_result = execute_tool(project_id, name, arguments, settings=settings)
        result = _capped_tool_payload(json.loads(tool_result.model_dump_json()), settings)
        return (
            _tool_call_record(call_id, name, arguments, result, ToolCallStatus.COMPLETE),
            {"type": "function_call_output", "call_id": call_id, "output": json.dumps(result)},
            tool_result.ui_updates,
        )
    except AIToolError as exc:
        result = {"ok": False, "tool": name, "error": str(exc)}
        return (
            _tool_call_record(call_id, name, arguments, result, ToolCallStatus.ERROR, str(exc)),
            {"type": "function_call_output", "call_id": call_id, "output": json.dumps(result)},
            [],
        )


def _event(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"type": event_type, **payload}


def _execute_tool_calls_streaming(
    project_id: str,
    tool_calls: list[Any],
    settings: AIChatSettings,
) -> Iterator[dict[str, Any]]:
    records: list[ToolCallRecord] = []
    outputs: list[dict[str, str]] = []
    ui_updates: list[str] = []

    for tool_call in tool_calls:
        call_id = str(getattr(tool_call, "call_id", "") or getattr(tool_call, "id", ""))
        name = str(getattr(tool_call, "name", ""))
        yield _event(
            "tool_started",
            {
                "call_id": call_id,
                "name": name,
                "message": f"Running {name.replace('_', ' ')}...",
            },
        )
        record, output, updates = _execute_one_tool(project_id, tool_call, settings)
        records.append(record)
        outputs.append(output)
        for update in updates:
            if update not in ui_updates:
                ui_updates.append(update)
        yield _event(
            "tool_finished",
            {
                "call": json.loads(record.model_dump_json()),
                "ui_updates": updates,
            },
        )

    yield _event(
        "tool_batch_finished",
        {
            "records": [json.loads(record.model_dump_json()) for record in records],
            "outputs": outputs,
            "ui_updates": ui_updates,
        },
    )


def _execute_tool_calls(
    project_id: str,
    tool_calls: list[Any],
    *,
    max_workers: int,
    settings: AIChatSettings,
) -> tuple[list[ToolCallRecord], list[dict[str, str]], list[str]]:
    workers = min(len(tool_calls), max_workers)
    records_by_index: dict[int, ToolCallRecord] = {}
    outputs_by_index: dict[int, dict[str, str]] = {}
    ui_updates: list[str] = []

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_execute_one_tool, project_id, tool_call, settings): index
            for index, tool_call in enumerate(tool_calls)
        }
        for future in as_completed(futures):
            index = futures[future]
            record, output, updates = future.result()
            records_by_index[index] = record
            outputs_by_index[index] = output
            for update in updates:
                if update not in ui_updates:
                    ui_updates.append(update)

    return (
        [records_by_index[index] for index in sorted(records_by_index)],
        [outputs_by_index[index] for index in sorted(outputs_by_index)],
        ui_updates,
    )


def _mark_active_response(project_id: str, response_id: str | None) -> None:
    project = get_project(project_id)
    save_project(project.model_copy(update={"active_response_id": response_id, "updated_at": utc_now()}))


def _response_usage(response: Any) -> dict[str, Any] | None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None
    if hasattr(usage, "model_dump"):
        return usage.model_dump()
    if isinstance(usage, dict):
        return usage
    return {
        key: getattr(usage, key)
        for key in ("input_tokens", "output_tokens", "total_tokens")
        if hasattr(usage, key)
    }


def _usage_int(usage: dict[str, Any], *keys: str) -> int:
    for key in keys:
        value = usage.get(key)
        if isinstance(value, int):
            return value
    return 0


def _record_usage(project_id: str, response: Any) -> AIUsageSnapshot:
    current = get_ai_usage(project_id)
    usage = _response_usage(response) or {}
    next_snapshot = current.model_copy(
        update={
            "openai_call_count": current.openai_call_count + 1,
            "input_tokens": current.input_tokens
            + _usage_int(usage, "input_tokens", "prompt_tokens"),
            "output_tokens": current.output_tokens
            + _usage_int(usage, "output_tokens", "completion_tokens"),
            "total_tokens": current.total_tokens
            + _usage_int(usage, "total_tokens"),
        }
    )
    _USAGE_BY_PROJECT[project_id] = next_snapshot
    _write_json(_usage_path(project_id), next_snapshot)
    return next_snapshot


def get_ai_usage(project_id: str) -> AIUsageSnapshot:
    get_project(project_id)
    if project_id in _USAGE_BY_PROJECT:
        return _USAGE_BY_PROJECT[project_id]
    path = _usage_path(project_id)
    if path.exists():
        snapshot = AIUsageSnapshot.model_validate_json(path.read_text())
        _USAGE_BY_PROJECT[project_id] = snapshot
        return snapshot
    return AIUsageSnapshot(project_id=project_id)


def reset_ai_usage(project_id: str) -> AIUsageSnapshot:
    get_project(project_id)
    snapshot = AIUsageSnapshot(project_id=project_id)
    _USAGE_BY_PROJECT[project_id] = snapshot
    path = _usage_path(project_id)
    if path.exists():
        path.unlink()
    return snapshot


def _log_openai_call(
    *,
    project_id: str,
    loop_index: int,
    response: Any,
    function_call_count: int,
    tool_call_count: int,
) -> None:
    logger.info(
        "ai_chat_openai_call project_id=%s loop=%s response_id=%s function_calls=%s total_tool_calls=%s usage=%s",
        project_id,
        loop_index + 1,
        _response_id(response),
        function_call_count,
        tool_call_count,
        _response_usage(response),
    )


def run_chat_turn(
    project_id: str,
    request: ChatRequest,
    *,
    client: Any | None = None,
) -> ChatResponse:
    project = get_project(project_id)
    attachments = _attachment_lookup(project_id, request.attachment_ids)
    config = load_config()
    settings = load_ai_chat_settings()
    if client is None:
        if not config.has_openai_api_key or config.openai_api_key is None:
            raise ChatError("OpenAI API key is not configured.")
        client = OpenAIResponsesClient(config.openai_api_key, config=config, settings=settings)

    starting_response_id = project.active_response_id if settings.allow_cross_turn_response_chaining else None

    user_turn = ChatTurn(
        id=f"turn-{secrets.token_hex(6)}",
        role="user",
        content=request.message,
        attachments=attachments,
        previous_response_id=starting_response_id,
    )
    append_chat_turn(project_id, user_turn)
    if not settings.allow_cross_turn_response_chaining:
        _mark_active_response(project_id, None)

    input_items: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": "Current app context for this turn:\n"
            + json.dumps(build_ai_context(project_id, settings)),
        },
        {"role": "user", "content": request.message},
    ]
    if attachments:
        input_items.append(
            {
                "role": "user",
                "content": "Attached PDFs for this turn: "
                + ", ".join(f"{attachment.filename} ({attachment.id})" for attachment in attachments),
            }
        )

    previous_response_id = starting_response_id
    tool_records: list[ToolCallRecord] = []
    ui_updates: list[str] = []
    tool_call_count = 0

    for loop_index in range(settings.max_agent_loops):
        try:
            response = client.create_response(
                input_items=input_items,
                instructions=SYSTEM_PROMPT,
                previous_response_id=previous_response_id,
            )
        except Exception:
            if tool_records:
                if not settings.allow_cross_turn_response_chaining:
                    _mark_active_response(project_id, None)
                return _fallback_chat_response(
                    project_id,
                    user_turn,
                    tool_records,
                    ui_updates,
                    previous_response_id,
                )
            raise
        response_id = _response_id(response)
        calls = _function_calls(response)
        _record_usage(project_id, response)
        _log_openai_call(
            project_id=project_id,
            loop_index=loop_index,
            response=response,
            function_call_count=len(calls),
            tool_call_count=tool_call_count,
        )
        if not calls:
            content = _response_text(response) or "I could not produce a response."
            assistant_turn = ChatTurn(
                id=f"turn-{secrets.token_hex(6)}",
                role="assistant",
                content=content,
                response_id=response_id,
                previous_response_id=user_turn.previous_response_id,
                tool_calls=tool_records,
            )
            append_chat_turn(project_id, assistant_turn)
            _mark_active_response(
                project_id,
                response_id if settings.allow_cross_turn_response_chaining else None,
            )
            return ChatResponse(
                turns=list_chat_turns(project_id),
                assistant_turn=assistant_turn,
                project=get_project(project_id),
                ui_updates=ui_updates,
            )

        if len(calls) > settings.max_tool_calls_per_turn:
            calls = calls[: settings.max_tool_calls_per_turn]

        tool_call_count += len(calls)
        if tool_call_count > settings.max_tool_calls_per_turn:
            raise ChatError("Assistant tool-call limit exceeded for this turn.")

        records, outputs, updates = _execute_tool_calls(
            project_id,
            calls,
            max_workers=min(settings.max_tool_calls_per_turn, config.assistant_max_parallel_tool_calls_per_loop),
            settings=settings,
        )
        tool_records.extend(records)
        for update in updates:
            if update not in ui_updates:
                ui_updates.append(update)
        input_items = outputs
        previous_response_id = response_id

    raise ChatError("Assistant loop limit reached before a final answer.")


def stream_chat_turn(
    project_id: str,
    request: ChatRequest,
    *,
    client: Any | None = None,
) -> Iterator[dict[str, Any]]:
    project = get_project(project_id)
    attachments = _attachment_lookup(project_id, request.attachment_ids)
    config = load_config()
    settings = load_ai_chat_settings()
    if client is None:
        if not config.has_openai_api_key or config.openai_api_key is None:
            raise ChatError("OpenAI API key is not configured.")
        client = OpenAIResponsesClient(config.openai_api_key, config=config, settings=settings)

    starting_response_id = project.active_response_id if settings.allow_cross_turn_response_chaining else None

    user_turn = ChatTurn(
        id=f"turn-{secrets.token_hex(6)}",
        role="user",
        content=request.message,
        attachments=attachments,
        previous_response_id=starting_response_id,
    )
    append_chat_turn(project_id, user_turn)
    if not settings.allow_cross_turn_response_chaining:
        _mark_active_response(project_id, None)
    yield _event("user_turn_created", {"turn": json.loads(user_turn.model_dump_json())})

    input_items: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": "Current app context for this turn:\n"
            + json.dumps(build_ai_context(project_id, settings)),
        },
        {"role": "user", "content": request.message},
    ]
    if attachments:
        input_items.append(
            {
                "role": "user",
                "content": "Attached PDFs for this turn: "
                + ", ".join(f"{attachment.filename} ({attachment.id})" for attachment in attachments),
            }
        )

    previous_response_id = starting_response_id
    tool_records: list[ToolCallRecord] = []
    ui_updates: list[str] = []
    tool_call_count = 0

    for loop_index in range(settings.max_agent_loops):
        try:
            response = client.create_response(
                input_items=input_items,
                instructions=SYSTEM_PROMPT,
                previous_response_id=previous_response_id,
            )
        except Exception:
            if not tool_records:
                raise
            fallback = _fallback_chat_response(
                project_id,
                user_turn,
                tool_records,
                ui_updates,
                previous_response_id,
            )
            if not settings.allow_cross_turn_response_chaining:
                _mark_active_response(project_id, None)
            yield _event("assistant_delta", {"delta": fallback.assistant_turn.content})
            yield _event(
                "assistant_done",
                {
                    "turn": json.loads(fallback.assistant_turn.model_dump_json()),
                    "turns": [
                        json.loads(turn.model_dump_json())
                        for turn in fallback.turns
                    ],
                    "project": json.loads(fallback.project.model_dump_json()),
                    "ui_updates": fallback.ui_updates,
                    "usage": json.loads(get_ai_usage(project_id).model_dump_json()),
                },
            )
            return
        response_id = _response_id(response)
        calls = _function_calls(response)
        usage_snapshot = _record_usage(project_id, response)
        yield _event(
            "usage_updated",
            {"usage": json.loads(usage_snapshot.model_dump_json())},
        )
        _log_openai_call(
            project_id=project_id,
            loop_index=loop_index,
            response=response,
            function_call_count=len(calls),
            tool_call_count=tool_call_count,
        )
        if not calls:
            content = _response_text(response) or "I could not produce a response."
            assistant_turn = ChatTurn(
                id=f"turn-{secrets.token_hex(6)}",
                role="assistant",
                content=content,
                response_id=response_id,
                previous_response_id=user_turn.previous_response_id,
                tool_calls=tool_records,
            )
            append_chat_turn(project_id, assistant_turn)
            _mark_active_response(
                project_id,
                response_id if settings.allow_cross_turn_response_chaining else None,
            )
            yield _event("assistant_delta", {"delta": content})
            yield _event(
                "assistant_done",
                {
                    "turn": json.loads(assistant_turn.model_dump_json()),
                    "turns": [
                        json.loads(turn.model_dump_json())
                        for turn in list_chat_turns(project_id)
                    ],
                    "project": json.loads(get_project(project_id).model_dump_json()),
                    "ui_updates": ui_updates,
                    "usage": json.loads(get_ai_usage(project_id).model_dump_json()),
                },
            )
            return

        if len(calls) > settings.max_tool_calls_per_turn:
            calls = calls[: settings.max_tool_calls_per_turn]

        tool_call_count += len(calls)
        if tool_call_count > settings.max_tool_calls_per_turn:
            raise ChatError("Assistant tool-call limit exceeded for this turn.")

        batch_records: list[ToolCallRecord] = []
        outputs: list[dict[str, str]] = []
        batch_updates: list[str] = []
        for event in _execute_tool_calls_streaming(project_id, calls, settings):
            if event["type"] == "tool_batch_finished":
                batch_records = [
                    ToolCallRecord.model_validate(record)
                    for record in event["records"]
                ]
                outputs = event["outputs"]
                batch_updates = event["ui_updates"]
            else:
                yield event

        tool_records.extend(batch_records)
        for update in batch_updates:
            if update not in ui_updates:
                ui_updates.append(update)
        input_items = outputs
        previous_response_id = response_id

    raise ChatError("Assistant loop limit reached before a final answer.")
