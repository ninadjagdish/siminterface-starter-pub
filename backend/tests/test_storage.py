from pathlib import Path

import pytest

from backend.app.schemas import Project
from backend.app.storage import (
    PROJECT_DIRS,
    ProjectNotFoundError,
    clear_projects,
    create_project,
    delete_project,
    get_project,
    list_projects,
    project_path,
    save_project,
    touch_project,
)


@pytest.fixture
def projects_dir(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "projects"
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(root))
    return root


def test_create_project_writes_metadata_and_directories(projects_dir):
    project = create_project("Test Project")

    assert project.id.startswith("test-project-")
    assert (projects_dir / project.id / "project.json").exists()
    for directory in PROJECT_DIRS:
        assert (projects_dir / project.id / directory).is_dir()


def test_list_get_and_save_project(projects_dir):
    project = create_project("Saved Project")
    loaded = get_project(project.id)

    assert loaded == project

    updated = loaded.model_copy(update={"name": "Updated Project"})
    save_project(updated)

    assert get_project(project.id).name == "Updated Project"
    assert [project.id for project in list_projects()] == [project.id]


def test_touch_project_updates_recency_and_list_order(projects_dir):
    first = create_project("First Project")
    second = create_project("Second Project")

    touched = touch_project(first.id)

    assert touched.updated_at > first.updated_at
    assert [project.id for project in list_projects()] == [first.id, second.id]


def test_delete_and_clear_projects(projects_dir):
    first = create_project("Delete Me")
    second = create_project("Clear Me")

    delete_project(first.id)

    assert not (projects_dir / first.id).exists()
    with pytest.raises(ProjectNotFoundError):
        get_project(first.id)

    clear_projects()

    assert not (projects_dir / second.id).exists()
    assert list_projects() == []


def test_missing_project_raises(projects_dir):
    with pytest.raises(ProjectNotFoundError):
        get_project("missing")


def test_project_path_uses_configured_root(projects_dir):
    assert project_path("abc") == projects_dir / "abc"


def test_project_json_validates_as_project(projects_dir):
    project = create_project("Round Trip")
    metadata = (projects_dir / project.id / "project.json").read_text()

    restored = Project.model_validate_json(metadata)

    assert restored.id == project.id
    assert restored.name == "Round Trip"
