"""Model metadata inspection for XMILE and Vensim MDL files."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pysd

from .schemas import (
    DashboardConfig,
    InputControl,
    ModelFormat,
    ModelSummary,
    Project,
    RunControls,
    VariableKind,
    VariableSummary,
    utc_now,
)
from .storage import get_project, project_path, save_project


class ModelInspectionError(ValueError):
    pass


DEFAULT_GRAPH_LIMIT = 6
DEFAULT_CONTROL_LIMIT = 12


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value.strip())
    except ValueError:
        return None


def _is_numeric_expression(value: str | None) -> bool:
    if value is None:
        return False
    return _parse_float(value) is not None


def _parse_integ_initial(expression: str) -> float | None:
    match = re.match(r"^INTEG\s*\((.*)\)\s*$", expression, re.IGNORECASE)
    if not match:
        return None

    parts = [part.strip() for part in match.group(1).split(",")]
    if len(parts) < 2:
        return None
    return _parse_float(parts[-1])


def _variable_preference(variable: VariableSummary) -> tuple[int, int, int]:
    overridable_score = 1 if variable.can_override else 0
    numeric_score = 1 if isinstance(variable.default_value, (int, float)) else 0
    kind_score = {
        VariableKind.PARAMETER: 4,
        VariableKind.STOCK: 3 if numeric_score else 1,
        VariableKind.AUXILIARY: 2,
        VariableKind.FLOW: 1,
    }.get(variable.kind, 0)
    return (overridable_score, numeric_score, kind_score)


def _dedupe_variables(variables: list[VariableSummary]) -> list[VariableSummary]:
    deduped: dict[str, VariableSummary] = {}
    for variable in variables:
        existing = deduped.get(variable.name)
        if existing is None:
            deduped[variable.name] = variable
            continue
        if _variable_preference(variable) > _variable_preference(existing):
            deduped[variable.name] = variable
    return list(deduped.values())


def _dashboard_config_from_summary(summary: ModelSummary) -> DashboardConfig:
    graph_variables = [variable.name for variable in summary.variables][:DEFAULT_GRAPH_LIMIT]
    input_controls = [
        InputControl(
            variable=variable.name,
            label=variable.name,
            default_value=variable.default_value,
            current_value=variable.default_value,
        )
        for variable in summary.variables
        if variable.can_override and isinstance(variable.default_value, (int, float))
    ][:DEFAULT_CONTROL_LIMIT]
    return DashboardConfig(
        initialized=True,
        graph_variables=graph_variables,
        input_controls=input_controls,
        run_controls=summary.run_controls,
    )


def _child_text(element: ET.Element, child_name: str) -> str | None:
    for child in element:
        if _local_name(child.tag) == child_name:
            return (child.text or "").strip() or None
    return None


def _xmile_variable_elements(root: ET.Element) -> list[ET.Element]:
    elements: list[ET.Element] = []
    for container in root.iter():
        if _local_name(container.tag) != "variables":
            continue
        for child in container:
            if _local_name(child.tag) in {"stock", "flow", "aux"}:
                elements.append(child)
    return elements


def _inspect_xmile(path: Path) -> ModelSummary:
    root = ET.fromstring(path.read_text(errors="replace"))
    variables: list[VariableSummary] = []
    run_controls = RunControls()
    warnings: list[str] = []
    model_name: str | None = None

    for element in root.iter():
        name = _local_name(element.tag)
        if name == "model" and model_name is None:
            model_name = element.attrib.get("name")
        elif name in {"start", "initial_time"}:
            run_controls.initial_time = _parse_float(element.text)
        elif name in {"stop", "final_time"}:
            run_controls.final_time = _parse_float(element.text)
        elif name in {"dt", "time_step"}:
            run_controls.time_step = _parse_float(element.text)
        elif name == "saveper":
            run_controls.saveper = _parse_float(element.text)
        elif name in {"method", "integration"}:
            text = (element.text or "").lower()
            if "rk4" in text or "runge" in text:
                warnings.append("Source model references non-Euler integration metadata.")

    for element in _xmile_variable_elements(root):
        name = _local_name(element.tag)
        variable_name = element.attrib.get("name")
        if not variable_name:
            continue
        equation = _child_text(element, "eqn")
        units = _child_text(element, "units")
        documentation = _child_text(element, "doc")
        kind = {
            "stock": VariableKind.STOCK,
            "flow": VariableKind.FLOW,
            "aux": (
                VariableKind.PARAMETER
                if _is_numeric_expression(equation)
                else VariableKind.AUXILIARY
            ),
        }[name]
        default_value = _parse_float(equation)
        variables.append(
            VariableSummary(
                name=variable_name,
                kind=kind,
                equation=equation,
                units=units,
                documentation=documentation,
                default_value=default_value,
                can_override=kind == VariableKind.PARAMETER
                or (kind == VariableKind.STOCK and default_value is not None),
            )
        )

    source_text = path.read_text(errors="replace").lower()
    if "rk4" in source_text or "runge-kutta" in source_text:
        warnings.append("Source model references RK4 or Runge-Kutta metadata.")

    return ModelSummary(
        name=model_name,
        format=ModelFormat.XMILE,
        variables=_dedupe_variables(variables),
        run_controls=run_controls,
        warnings=sorted(set(warnings)),
    )


def _mdl_lines(path: Path) -> list[str]:
    text = path.read_text(errors="replace")
    return [
        line.strip()
        for line in text.replace("\\\n", " ").splitlines()
        if line.strip() and not line.strip().startswith("\\")
    ]


def _inspect_mdl(path: Path) -> ModelSummary:
    variables: list[VariableSummary] = []
    run_controls = RunControls()
    warnings: list[str] = []

    for line in _mdl_lines(path):
        equation_part = line.split("~", 1)[0].strip()
        if "=" not in equation_part:
            continue
        raw_name, raw_expression = equation_part.split("=", 1)
        name = raw_name.strip()
        expression = raw_expression.strip()
        normalized = name.upper()

        if normalized in {"INITIAL TIME", "INITIAL_TIME"}:
            run_controls.initial_time = _parse_float(expression)
            continue
        if normalized in {"FINAL TIME", "FINAL_TIME"}:
            run_controls.final_time = _parse_float(expression)
            continue
        if normalized in {"TIME STEP", "TIME_STEP"}:
            run_controls.time_step = _parse_float(expression)
            continue
        if normalized in {"SAVEPER", "SAVE PER"}:
            run_controls.saveper = _parse_float(expression)
            continue

        is_stock = re.match(r"^INTEG\s*\(", expression, re.IGNORECASE) is not None
        kind = (
            VariableKind.STOCK
            if is_stock
            else VariableKind.PARAMETER
            if _is_numeric_expression(expression)
            else VariableKind.AUXILIARY
        )
        default_value = (
            _parse_integ_initial(expression) if is_stock else _parse_float(expression)
        )
        variables.append(
            VariableSummary(
                name=name,
                kind=kind,
                equation=expression,
                default_value=default_value,
                can_override=kind == VariableKind.PARAMETER
                or (kind == VariableKind.STOCK and default_value is not None),
            )
        )

    text = path.read_text(errors="replace").lower()
    if "rk4" in text or "runge-kutta" in text or "runge kutta" in text:
        warnings.append("Source model references RK4 or Runge-Kutta metadata.")

    return ModelSummary(
        name=path.stem,
        format=ModelFormat.MDL,
        variables=_dedupe_variables(variables),
        run_controls=run_controls,
        warnings=warnings,
    )


def _attempt_pysd_import(path: Path, model_format: ModelFormat) -> tuple[str, str | None]:
    try:
        if model_format == ModelFormat.XMILE:
            pysd.read_xmile(str(path))
        else:
            pysd.read_vensim(str(path))
    except Exception as exc:  # PySD raises several parser/import exception types.
        return "failed", str(exc)
    return "success", None


def inspect_model(project_id: str) -> Project:
    project = get_project(project_id)
    if project.model_file is None or project.model_format is None:
        raise ModelInspectionError("Project does not have an uploaded model.")

    model_path = project_path(project_id) / project.model_file
    if not model_path.exists():
        raise ModelInspectionError("Uploaded model file is missing.")

    try:
        summary = (
            _inspect_xmile(model_path)
            if project.model_format == ModelFormat.XMILE
            else _inspect_mdl(model_path)
        )
    except ET.ParseError as exc:
        raise ModelInspectionError(f"Could not parse model source: {exc}") from exc

    import_status, import_error = _attempt_pysd_import(model_path, project.model_format)
    summary.import_status = import_status  # type: ignore[assignment]
    summary.import_error = import_error
    if import_error:
        summary.warnings.append("PySD could not import this model.")

    updated_project = project.model_copy(
        update={
            "model_summary": summary,
            "dashboard_config": _dashboard_config_from_summary(summary),
            "updated_at": utc_now(),
        }
    )
    save_project(updated_project)
    return updated_project
