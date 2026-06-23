"""Model upload and staging helpers."""

from __future__ import annotations

import re
from pathlib import Path

from .schemas import ModelFormat, Project, utc_now
from .storage import get_project, project_path, save_project


SUPPORTED_MODEL_EXTENSIONS = {
    ".xmile": ModelFormat.XMILE,
    ".mdl": ModelFormat.MDL,
}


class ModelUploadError(ValueError):
    pass


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    sanitized = re.sub(r"[^a-zA-Z0-9._-]+", "_", name).strip("._")
    return sanitized or "source_model"


def stage_model_file(project_id: str, filename: str, content: bytes) -> Project:
    if not content:
        raise ModelUploadError("Uploaded model file is empty.")

    sanitized = sanitize_filename(filename)
    extension = Path(sanitized).suffix.lower()
    model_format = SUPPORTED_MODEL_EXTENSIONS.get(extension)
    if model_format is None:
        raise ModelUploadError("Only .xmile and .mdl model files are supported.")

    project = get_project(project_id)
    staged_filename = f"source_model{extension}"
    relative_path = f"model/{staged_filename}"
    destination = project_path(project_id) / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)

    updated_project = project.model_copy(
        update={
            "model_file": relative_path,
            "model_format": model_format,
            "updated_at": utc_now(),
        }
    )
    save_project(updated_project)
    return updated_project
