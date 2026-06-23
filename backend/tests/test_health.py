from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_config_returns_only_safe_values(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-secret")
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", "local-projects")

    response = client.get("/api/config")

    assert response.status_code == 200
    assert response.json() == {
        "hasOpenAiApiKey": True,
        "projectsDir": "local-projects",
    }
    assert "test-openai-secret" not in response.text


def test_config_defaults_without_api_key(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.delenv("SIM_INTERFACE_PROJECTS_DIR", raising=False)

    response = client.get("/api/config")

    assert response.status_code == 200
    assert response.json() == {
        "hasOpenAiApiKey": False,
        "projectsDir": "projects",
    }


def test_config_openai_key_endpoint_persists_env_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    response = client.post(
        "/api/config/openai-key",
        json={"api_key": "test-dashboard-key"},
    )

    assert response.status_code == 200
    assert response.json()["hasOpenAiApiKey"] is True
    assert (tmp_path / ".env").read_text() == "OPENAI_API_KEY=test-dashboard-key\n"
    assert "test-dashboard-key" not in response.text


def test_ai_settings_defaults_are_cheap(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SIM_INTERFACE_AI_SETTINGS_PATH", raising=False)

    response = client.get("/api/ai-settings")

    assert response.status_code == 200
    payload = response.json()
    assert payload["include_full_time_series"] is False
    assert payload["allow_cross_turn_response_chaining"] is False
    assert payload["recent_run_limit"] == 3
    assert payload["graph_sample_points_per_series"] == 12
    assert payload["max_tool_output_chars"] == 20000
    assert payload["max_agent_loops"] == 4
    assert payload["max_tool_calls_per_turn"] == 10
    assert payload["reasoning_effort"] == "low"


def test_ai_settings_endpoint_persists_local_config(tmp_path, monkeypatch):
    settings_path = tmp_path / "ai-settings.json"
    monkeypatch.setenv("SIM_INTERFACE_AI_SETTINGS_PATH", str(settings_path))

    response = client.put(
        "/api/ai-settings",
        json={
            "include_model_variables": True,
            "include_equations": True,
            "include_documentation": False,
            "include_dashboard_state": True,
            "include_project_counts": True,
            "include_recent_run_summaries": True,
            "recent_run_limit": 2,
            "include_visible_graph_samples": True,
            "graph_sample_points_per_series": 8,
            "include_full_time_series": False,
            "max_tool_output_chars": 12000,
            "max_agent_loops": 3,
            "max_tool_calls_per_turn": 5,
            "allow_cross_turn_response_chaining": False,
            "reasoning_effort": "low",
        },
    )

    assert response.status_code == 200
    assert settings_path.exists()
    assert client.get("/api/ai-settings").json()["recent_run_limit"] == 2


def test_ai_settings_rejects_invalid_numbers(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_AI_SETTINGS_PATH", str(tmp_path / "settings.json"))

    response = client.put(
        "/api/ai-settings",
        json={
            "recent_run_limit": 999,
            "graph_sample_points_per_series": 12,
            "max_tool_output_chars": 20000,
            "max_agent_loops": 4,
            "max_tool_calls_per_turn": 10,
        },
    )

    assert response.status_code == 422


def test_project_endpoints_create_list_and_get(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))

    create_response = client.post("/api/projects", json={"name": "API Project"})

    assert create_response.status_code == 200
    created = create_response.json()
    assert created["id"].startswith("api-project-")
    assert created["name"] == "API Project"

    list_response = client.get("/api/projects")
    assert list_response.status_code == 200
    assert [project["id"] for project in list_response.json()] == [created["id"]]

    get_response = client.get(f"/api/projects/{created['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == created["id"]


def test_project_delete_endpoints_remove_local_projects(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))

    first = client.post("/api/projects", json={"name": "First"}).json()
    second = client.post("/api/projects", json={"name": "Second"}).json()

    delete_response = client.delete(f"/api/projects/{first['id']}")
    assert delete_response.status_code == 204
    assert client.get(f"/api/projects/{first['id']}").status_code == 404

    clear_response = client.delete("/api/projects")
    assert clear_response.status_code == 204
    assert client.get(f"/api/projects/{second['id']}").status_code == 404
    assert client.get("/api/projects").json() == []


def test_dashboard_config_endpoint_updates_project(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    created = client.post("/api/projects", json={"name": "Dashboard"}).json()

    response = client.put(
        f"/api/projects/{created['id']}/dashboard-config",
        json={
            "initialized": True,
            "graph_variables": ["stock", "flow"],
            "input_controls": [
                {
                    "variable": "flow_rate",
                    "label": "flow_rate",
                    "default_value": 1,
                    "current_value": 1,
                }
            ],
            "run_controls": {},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["dashboard_config"]["initialized"] is True
    assert payload["dashboard_config"]["graph_variables"] == ["stock", "flow"]
    assert payload["dashboard_config"]["input_controls"][0]["variable"] == "flow_rate"


def test_missing_project_endpoint_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))

    response = client.get("/api/projects/missing")

    assert response.status_code == 404


def test_model_upload_endpoint_updates_project(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Upload Project"})
    project_id = create_response.json()["id"]

    response = client.post(
        f"/api/projects/{project_id}/model",
        files={"file": ("model.xmile", b"<xmile />", "application/xml")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_file"] == "model/source_model.xmile"
    assert payload["model_format"] == "xmile"
    assert (
        tmp_path / "projects" / project_id / "model" / "source_model.xmile"
    ).read_bytes() == b"<xmile />"


def test_model_upload_endpoint_rejects_bad_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Upload Project"})
    project_id = create_response.json()["id"]

    unsupported = client.post(
        f"/api/projects/{project_id}/model",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    empty = client.post(
        f"/api/projects/{project_id}/model",
        files={"file": ("model.mdl", b"", "text/plain")},
    )

    assert unsupported.status_code == 400
    assert empty.status_code == 400


def test_model_inspect_endpoint_persists_summary(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Inspect Project"})
    project_id = create_response.json()["id"]
    client.post(
        f"/api/projects/{project_id}/model",
        files={
            "file": (
                "model.mdl",
                b"stock = INTEG ( flow, 1 ) ~ units ~ |\nflow = 1 ~ units ~ |",
                "text/plain",
            )
        },
    )

    response = client.post(f"/api/projects/{project_id}/model/inspect")

    assert response.status_code == 200
    summary = response.json()["model_summary"]
    assert summary["format"] == "mdl"
    assert any(variable["name"] == "stock" for variable in summary["variables"])


def test_model_inspect_endpoint_rejects_project_without_model(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "No Model"})
    project_id = create_response.json()["id"]

    response = client.post(f"/api/projects/{project_id}/model/inspect")

    assert response.status_code == 400


def test_baseline_run_endpoint_returns_chart_ready_data(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Run API"})
    project_id = create_response.json()["id"]
    client.post(
        f"/api/projects/{project_id}/model",
        files={
            "file": (
                "model.mdl",
                b"""FINAL TIME = 3 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = 1 ~ unit/Month ~ |
""",
                "text/plain",
            )
        },
    )

    response = client.post(
        f"/api/projects/{project_id}/runs/baseline",
        json={"run_controls": {"return_columns": ["stock"]}},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["run"]["type"] == "baseline"
    assert payload["run"]["summary"]["final_values"]["stock"] == 4
    assert payload["data"][-1]["stock"] == 4

    get_response = client.get(
        f"/api/projects/{project_id}/runs/{payload['run']['id']}"
    )
    assert get_response.status_code == 200
    assert get_response.json()["run"]["id"] == payload["run"]["id"]


def test_scenario_run_endpoint_writes_scenario(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Scenario API"})
    project_id = create_response.json()["id"]
    client.post(
        f"/api/projects/{project_id}/model",
        files={
            "file": (
                "model.mdl",
                b"""FINAL TIME = 2 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = flow_rate ~ unit/Month ~ |
flow_rate = 1 ~ unit/Month ~ |
""",
                "text/plain",
            )
        },
    )
    client.post(f"/api/projects/{project_id}/model/inspect")

    response = client.post(
        f"/api/projects/{project_id}/runs/scenario",
        json={
            "name": "High flow",
            "params": {"flow_rate": 2},
            "run_controls": {"return_columns": ["stock"]},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["run"]["type"] == "scenario"
    assert payload["run"]["summary"]["final_values"]["stock"] == 5
    assert payload["run"]["scenario_id"] is not None


def test_scenario_run_endpoint_rejects_invalid_override(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Bad Scenario API"})
    project_id = create_response.json()["id"]
    client.post(
        f"/api/projects/{project_id}/model",
        files={
            "file": (
                "model.mdl",
                b"""FINAL TIME = 2 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = 1 ~ unit/Month ~ |
""",
                "text/plain",
            )
        },
    )
    client.post(f"/api/projects/{project_id}/model/inspect")

    response = client.post(
        f"/api/projects/{project_id}/runs/scenario",
        json={"name": "Bad", "params": {"missing": 2}},
    )

    assert response.status_code == 400


def test_run_history_compare_and_sensitivity_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(tmp_path / "projects"))
    create_response = client.post("/api/projects", json={"name": "Analysis API"})
    project_id = create_response.json()["id"]
    client.post(
        f"/api/projects/{project_id}/model",
        files={
            "file": (
                "model.mdl",
                b"""FINAL TIME = 2 ~ Month ~ |
INITIAL TIME = 0 ~ Month ~ |
SAVEPER = TIME STEP ~ Month ~ |
TIME STEP = 1 ~ Month ~ |
stock = INTEG ( flow, 1 ) ~ unit ~ |
flow = flow_rate ~ unit/Month ~ |
flow_rate = 1 ~ unit/Month ~ |
""",
                "text/plain",
            )
        },
    )
    client.post(f"/api/projects/{project_id}/model/inspect")
    baseline = client.post(
        f"/api/projects/{project_id}/runs/baseline",
        json={"run_controls": {"return_columns": ["stock"]}},
    ).json()
    scenario = client.post(
        f"/api/projects/{project_id}/runs/scenario",
        json={
            "name": "High flow",
            "params": {"flow_rate": 2},
            "run_controls": {"return_columns": ["stock"]},
        },
    ).json()

    runs_response = client.get(f"/api/projects/{project_id}/runs")
    scenarios_response = client.get(f"/api/projects/{project_id}/scenarios")
    compare_response = client.post(
        f"/api/projects/{project_id}/runs/compare",
        json={
            "run_ids": [baseline["run"]["id"], scenario["run"]["id"]],
            "columns": ["stock"],
        },
    )
    sensitivity_response = client.post(
        f"/api/projects/{project_id}/sensitivity",
        json={
            "name": "Flow sweep",
            "input_variable": "flow_rate",
            "values": [1, 2],
            "output_variables": ["stock"],
        },
    )

    assert runs_response.status_code == 200
    assert len(runs_response.json()) == 2
    assert scenarios_response.status_code == 200
    assert scenarios_response.json()[0]["name"] == "High flow"
    assert compare_response.status_code == 200
    assert compare_response.json()["comparison"]["columns"] == ["stock"]
    assert client.get(f"/api/projects/{project_id}/comparisons").json()[0]["id"]
    assert sensitivity_response.status_code == 200
    assert len(sensitivity_response.json()["runs"]) == 2
    assert client.get(f"/api/projects/{project_id}/sensitivities").json()[0]["id"]
