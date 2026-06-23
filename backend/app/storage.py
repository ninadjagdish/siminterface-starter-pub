"""Local JSON-file project storage."""

from __future__ import annotations

import json
import re
import secrets
import shutil
from pathlib import Path

from .config import load_config
from .schemas import Project, utc_now


PROJECT_DIRS = (
    "model",
    "runs",
    "scenarios",
    "sensitivities",
    "comparisons",
    "attachments",
    "chat",
)


class ProjectNotFoundError(FileNotFoundError):
    pass


def projects_root() -> Path:
    return Path(load_config().projects_dir)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "project"


def project_path(project_id: str) -> Path:
    return projects_root() / project_id


def _project_file(project_id: str) -> Path:
    return project_path(project_id) / "project.json"


def _ensure_project_dirs(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for directory in PROJECT_DIRS:
        (path / directory).mkdir(exist_ok=True)


def create_project(name: str) -> Project:
    project_id = f"{_slugify(name)}-{secrets.token_hex(4)}"
    path = project_path(project_id)
    _ensure_project_dirs(path)

    now = utc_now()
    project = Project(
        id=project_id,
        name=name.strip() or "Untitled Project",
        created_at=now,
        updated_at=now,
    )
    save_project(project)
    return project


def list_projects() -> list[Project]:
    root = projects_root()
    if not root.exists():
        return []

    projects: list[Project] = []
    for metadata_path in sorted(root.glob("*/project.json")):
        projects.append(Project.model_validate_json(metadata_path.read_text()))
    return sorted(projects, key=lambda project: project.updated_at, reverse=True)


def get_project(project_id: str) -> Project:
    metadata_path = _project_file(project_id)
    if not metadata_path.exists():
        raise ProjectNotFoundError(project_id)
    return Project.model_validate_json(metadata_path.read_text())


def touch_project(project_id: str) -> Project:
    project = get_project(project_id)
    updated_project = project.model_copy(update={"updated_at": utc_now()})
    save_project(updated_project)
    return updated_project


def delete_project(project_id: str) -> None:
    path = project_path(project_id)
    if not path.exists():
        raise ProjectNotFoundError(project_id)
    shutil.rmtree(path)


def clear_projects() -> None:
    root = projects_root()
    if not root.exists():
        return
    for path in root.iterdir():
        if path.is_dir():
            shutil.rmtree(path)


def save_project(project: Project) -> None:
    path = project_path(project.id)
    _ensure_project_dirs(path)
    metadata = json.loads(project.model_dump_json())
    (path / "project.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n"
    )
