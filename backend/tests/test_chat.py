from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.chat import (
    ChatError,
    _USAGE_BY_PROJECT,
    clear_all_chat_histories,
    clear_chat_history,
    get_ai_usage,
    list_chat_turns,
    public_chat_error_message,
    run_chat_turn,
    stream_chat_turn,
)
from backend.app.main import app
from backend.app.model_files import stage_model_file
from backend.app.model_inspection import inspect_model
from backend.app.schemas import ChatRequest
from backend.app.storage import create_project, get_project


client = TestClient(app)


@pytest.fixture
def projects_dir(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "projects"
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(root))
    return root


class FakeResponsesClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create_response(self, **kwargs):
        self.calls.append(kwargs)
        if self.responses:
            return self.responses.pop(0)
        return final_response("resp-extra", "Done")


class EndlessToolClient:
    def __init__(self):
        self.calls = []

    def create_response(self, **kwargs):
        self.calls.append(kwargs)
        return tool_response(
            f"resp-{len(self.calls)}",
            "ask_user_question",
            '{"question":"Which variable?"}',
        )


class FailsAfterToolClient:
    def __init__(self):
        self.calls = []

    def create_response(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) == 1:
            return tool_response("resp-tool", "get_project_context", "{}")
        raise RuntimeError("final response failed")


def final_response(response_id: str, text: str, usage=None):
    return SimpleNamespace(id=response_id, output_text=text, output=[], usage=usage)


def tool_response(response_id: str, name: str, arguments: str, usage=None):
    return SimpleNamespace(
        id=response_id,
        output_text="",
        usage=usage,
        output=[
            SimpleNamespace(
                id=f"fc-{response_id}",
                call_id=f"call-{response_id}",
                type="function_call",
                name=name,
                arguments=arguments,
            )
        ],
    )


def stock_model() -> bytes:
    return b"""FINAL TIME = 3 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = flow_rate ~ unit/Month ~ |
flow_rate = 1 ~ unit/Month ~ |
"""


def create_inspected_project() -> str:
    project = create_project("Chat Project")
    stage_model_file(project.id, "model.mdl", stock_model())
    inspect_model(project.id)
    return project.id


def test_chat_requires_openai_key_without_injected_client(projects_dir, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    project = create_project("No Key")

    with pytest.raises(ChatError, match="OpenAI API key is not configured"):
        run_chat_turn(project.id, ChatRequest(message="Hello"))


def test_public_chat_error_message_maps_openai_quota():
    message = public_chat_error_message(
        RuntimeError("Error code: 429 - {'error': {'code': 'insufficient_quota'}}")
    )

    assert message == (
        "OpenAI quota exceeded. Check the API key account plan and billing, "
        "then try again."
    )


def test_chat_persists_mocked_final_response(projects_dir):
    project = create_project("Final Chat")
    fake_client = FakeResponsesClient([final_response("resp-final", "Hello from AI")])

    response = run_chat_turn(
        project.id,
        ChatRequest(message="Summarize the project"),
        client=fake_client,
    )

    assert response.assistant_turn.content == "Hello from AI"
    assert response.project.active_response_id is None
    assert [turn.role for turn in response.turns] == ["user", "assistant"]
    assert fake_client.calls[0]["previous_response_id"] is None


def test_chat_can_opt_in_to_cross_turn_response_chaining(projects_dir, monkeypatch):
    monkeypatch.setenv("OPENAI_ASSISTANT_CHAIN_RESPONSES", "true")
    project = create_project("Chained Chat")
    fake_client = FakeResponsesClient([final_response("resp-final", "Hello from AI")])

    response = run_chat_turn(
        project.id,
        ChatRequest(message="Summarize the project"),
        client=fake_client,
    )

    assert response.project.active_response_id == "resp-final"


def test_clear_chat_history_removes_turns_and_resets_response(projects_dir):
    project = create_project("Clear Chat")
    fake_client = FakeResponsesClient([final_response("resp-final", "Hello from AI")])
    run_chat_turn(project.id, ChatRequest(message="Hello"), client=fake_client)

    clear_chat_history(project.id)

    assert list_chat_turns(project.id) == []
    assert get_project(project.id).active_response_id is None


def test_clear_chat_endpoint_removes_turns(projects_dir):
    project = client.post("/api/projects", json={"name": "Clear Chat API"}).json()

    response = client.delete(f"/api/projects/{project['id']}/chat")

    assert response.status_code == 204
    assert client.get(f"/api/projects/{project['id']}/chat").json() == []


def test_clear_all_chat_histories_removes_turns_without_touching_recency(projects_dir):
    first = create_project("Startup Clear One")
    second = create_project("Startup Clear Two")
    fake_client = FakeResponsesClient(
        [
            final_response("resp-first", "First response"),
            final_response("resp-second", "Second response"),
        ]
    )
    run_chat_turn(first.id, ChatRequest(message="Hello"), client=fake_client)
    run_chat_turn(second.id, ChatRequest(message="Hello"), client=fake_client)
    first_updated_at = get_project(first.id).updated_at

    cleared_count = clear_all_chat_histories()

    assert cleared_count == 2
    assert list_chat_turns(first.id) == []
    assert list_chat_turns(second.id) == []
    assert get_project(first.id).active_response_id is None
    assert get_project(first.id).updated_at == first_updated_at


def test_chat_executes_tool_call_and_sends_function_output(projects_dir):
    project_id = create_inspected_project()
    fake_client = FakeResponsesClient(
        [
            tool_response(
                "resp-tool",
                "get_project_context",
                "{}",
                {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12},
            ),
            final_response(
                "resp-final",
                "The model has one stock.",
                {"input_tokens": 12, "output_tokens": 4, "total_tokens": 16},
            ),
        ]
    )

    response = run_chat_turn(
        project_id,
        ChatRequest(message="What is in this model?"),
        client=fake_client,
    )

    assert response.assistant_turn.content == "The model has one stock."
    assert response.assistant_turn.tool_calls[0].name == "get_project_context"
    assert response.assistant_turn.tool_calls[0].status == "complete"
    assert fake_client.calls[1]["previous_response_id"] == "resp-tool"
    assert fake_client.calls[1]["input_items"][0]["type"] == "function_call_output"


def test_chat_returns_tool_fallback_when_final_model_response_fails(projects_dir):
    project_id = create_inspected_project()
    fake_client = FailsAfterToolClient()

    response = run_chat_turn(
        project_id,
        ChatRequest(message="Inspect the model"),
        client=fake_client,
    )

    assert "completed the tool work" in response.assistant_turn.content
    assert response.assistant_turn.tool_calls[0].name == "get_project_context"
    assert response.assistant_turn.tool_calls[0].status == "complete"


def test_stream_chat_turn_emits_start_tool_and_done_events(projects_dir):
    project_id = create_inspected_project()
    fake_client = FakeResponsesClient(
        [
            tool_response(
                "resp-tool",
                "get_project_context",
                "{}",
                {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12},
            ),
            final_response(
                "resp-final",
                "The model has one stock.",
                {"input_tokens": 12, "output_tokens": 4, "total_tokens": 16},
            ),
        ]
    )

    events = list(
        stream_chat_turn(
            project_id,
            ChatRequest(message="What is in this model?"),
            client=fake_client,
        )
    )

    event_types = [event["type"] for event in events]
    assert event_types[0] == "user_turn_created"
    assert event_types.index("usage_updated") < event_types.index("tool_started")
    assert "tool_finished" in event_types
    assert event_types[-2:] == ["assistant_delta", "assistant_done"]
    assert event_types.count("usage_updated") == 2
    assert events[-1]["usage"]["input_tokens"] == 22
    assert events[-1]["usage"]["output_tokens"] == 6
    assert events[-1]["usage"]["total_tokens"] == 28
    assert events[-1]["turn"]["content"] == "The model has one stock."
    assert events[-1]["ui_updates"] == []


def test_ai_usage_persists_and_resets(projects_dir):
    project_id = create_inspected_project()
    fake_client = FakeResponsesClient(
        [
            final_response(
                "resp-final",
                "Done",
                {"input_tokens": 7, "output_tokens": 3, "total_tokens": 10},
            ),
        ]
    )

    run_chat_turn(
        project_id,
        ChatRequest(message="Summarize"),
        client=fake_client,
    )

    assert get_ai_usage(project_id).total_tokens == 10
    _USAGE_BY_PROJECT.clear()
    assert get_ai_usage(project_id).input_tokens == 7

    response = client.delete(f"/api/projects/{project_id}/ai-usage")

    assert response.status_code == 200
    assert response.json()["total_tokens"] == 0
    assert get_ai_usage(project_id).total_tokens == 0


def test_stream_chat_returns_tool_fallback_when_final_model_response_fails(projects_dir):
    project_id = create_inspected_project()
    fake_client = FailsAfterToolClient()

    events = list(
        stream_chat_turn(
            project_id,
            ChatRequest(message="Inspect the model"),
            client=fake_client,
        )
    )

    event_types = [event["type"] for event in events]
    assert "tool_finished" in event_types
    assert event_types[-2:] == ["assistant_delta", "assistant_done"]
    assert "completed the tool work" in events[-1]["turn"]["content"]


def test_chat_records_feature_request_tool_update(projects_dir):
    project = create_project("Feature Chat")
    fake_client = FakeResponsesClient(
        [
            tool_response(
                "resp-tool",
                "record_feature_request",
                '{"title":"Export workbook","description":"The user wants Excel export."}',
            ),
            final_response("resp-final", "I recorded that request."),
        ]
    )

    response = run_chat_turn(
        project.id,
        ChatRequest(message="Can you export this to Excel?"),
        client=fake_client,
    )

    assert response.ui_updates == ["feature_request"]
    assert response.assistant_turn.tool_calls[0].result["ui_updates"] == [
        "feature_request"
    ]


def test_chat_loop_limit_stops_unfinished_agent(projects_dir):
    project = create_project("Loop Limit")
    fake_client = EndlessToolClient()

    with pytest.raises(ChatError, match="loop limit"):
        run_chat_turn(
            project.id,
            ChatRequest(message="Keep asking"),
            client=fake_client,
        )

    assert len(fake_client.calls) == 4


def test_chat_endpoint_reports_missing_key_without_live_openai(projects_dir, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    project = client.post("/api/projects", json={"name": "Chat API"}).json()

    response = client.post(
        f"/api/projects/{project['id']}/chat",
        json={"message": "Hello"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "OpenAI API key is not configured."


def test_attachment_endpoints_accept_only_pdf(projects_dir):
    project = client.post("/api/projects", json={"name": "Attachment API"}).json()

    accepted = client.post(
        f"/api/projects/{project['id']}/chat/attachments",
        files={"file": ("notes.pdf", b"%PDF-1.7\nbody", "application/pdf")},
    )
    rejected = client.post(
        f"/api/projects/{project['id']}/chat/attachments",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    listed = client.get(f"/api/projects/{project['id']}/chat/attachments")

    assert accepted.status_code == 200
    assert accepted.json()["filename"] == "notes.pdf"
    assert accepted.json()["size_bytes"] == len(b"%PDF-1.7\nbody")
    assert rejected.status_code == 400
    assert listed.status_code == 200
    assert [attachment["id"] for attachment in listed.json()] == [
        accepted.json()["id"]
    ]


def test_chat_rejects_unknown_attachment(projects_dir):
    project = create_project("Missing Attachment")
    fake_client = FakeResponsesClient([final_response("resp-final", "Never used")])

    with pytest.raises(ChatError, match="Unknown attachment"):
        run_chat_turn(
            project.id,
            ChatRequest(message="Use this", attachment_ids=["missing"]),
            client=fake_client,
        )

    assert get_project(project.id).active_response_id is None
