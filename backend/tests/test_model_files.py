from pathlib import Path

import pytest

from backend.app.model_files import (
    ModelUploadError,
    sanitize_filename,
    stage_model_file,
)
from backend.app.schemas import ModelFormat
from backend.app.storage import create_project, get_project


@pytest.fixture
def projects_dir(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "projects"
    monkeypatch.setenv("SIM_INTERFACE_PROJECTS_DIR", str(root))
    return root


def test_stage_model_file_saves_xmile_without_modifying_bytes(projects_dir):
    project = create_project("Model Project")
    content = b"<xmile><model /></xmile>"

    updated = stage_model_file(project.id, "../source model.xmile", content)

    model_path = projects_dir / project.id / "model" / "source_model.xmile"
    assert model_path.read_bytes() == content
    assert updated.model_file == "model/source_model.xmile"
    assert updated.model_format == ModelFormat.XMILE
    assert get_project(project.id).model_file == "model/source_model.xmile"


def test_stage_model_file_saves_mdl(projects_dir):
    project = create_project("MDL Project")

    updated = stage_model_file(project.id, "model.mdl", b"test = 1 ~~|")

    assert updated.model_file == "model/source_model.mdl"
    assert updated.model_format == ModelFormat.MDL


def test_stage_model_file_rejects_empty_or_unsupported_files(projects_dir):
    project = create_project("Bad Model Project")

    with pytest.raises(ModelUploadError):
        stage_model_file(project.id, "empty.xmile", b"")

    with pytest.raises(ModelUploadError):
        stage_model_file(project.id, "notes.txt", b"not a model")


def test_sanitize_filename_removes_path_and_unsafe_characters():
    assert sanitize_filename("../My Model!.xmile") == "My_Model_.xmile"
