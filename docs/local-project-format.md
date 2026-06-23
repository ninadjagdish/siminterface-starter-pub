# Local Project Format

Projects are stored under `SIM_INTERFACE_PROJECTS_DIR`, defaulting to
`projects/`. Each project is a folder named with a slug plus random suffix.

## Folder Layout

```text
projects/
  project-id/
    project.json
    model/
      source_model.mdl
    runs/
      run-id/
        run.json
        results.csv
        summary.json
    scenarios/
      scenario-id.json
    comparisons/
      comparison-id.json
    sensitivities/
      sensitivity-id.json
    attachments/
      attachments.json
      attachment-id.pdf
    chat/
      turns.json
```

## Project Metadata

`project.json` stores project name, timestamps, model file path, model format,
inspected model summary, dashboard configuration, and the latest OpenAI
`active_response_id`.

All persisted paths in project metadata are relative and validated to stay
inside the project folder.

## Runs And Analysis

Each run stores:

- run id, name, type, and creation timestamp
- scenario id when applicable
- input parameters
- initial condition overrides
- run controls
- relative paths to `results.csv` and `summary.json`
- summary statistics and final values
- whether the run was initiated by the user, a tool, or the system

Comparisons and sensitivities are persisted as JSON metadata. Sensitivity tests
also create one saved member run per tested value.

## Chat And Attachments

`chat/turns.json` stores user and assistant turns. Assistant turns can include
tool-call records with arguments, status, results, and errors.

PDF attachments are stored under `attachments/` with metadata in
`attachments.json`. Attachments are chat-scoped local files. Current chat
orchestration records attachment metadata but does not extract PDF text or
upload PDF bytes to OpenAI.
