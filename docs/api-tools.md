# AI Tool API

AI tools are defined in `backend/app/ai_tools/registry.py` and executed by
`backend/app/ai_tools/handlers.py`. The OpenAI-facing definition for each tool
uses `type: "function"`, `strict: true`, and a Pydantic-generated JSON schema
with extra fields forbidden.

## Read-Only Tools

- `get_project_context`: reads project metadata, inspected model summary,
  dashboard config, and history counts.
- `list_runs`: lists saved run metadata, including input parameters and run
  controls.
- `get_run_result`: reads one saved run plus chart-ready time-series rows.
- `list_scenarios`: lists saved scenario metadata.
- `list_comparisons`: lists saved comparison summaries.
- `list_sensitivities`: lists saved sensitivity-test summaries.

## Dashboard Tools

- `set_graph_variables`: replaces visible graph variables.
- `add_graph_variables`: adds graph variables.
- `remove_graph_variables`: removes graph variables.
- `clear_graphs`: clears plotted graph data and comparison run traces without
  changing selected graph variables.
- `set_input_controls`: replaces visible input controls.
- `set_control_value`: sets an input control's current value.
- `reset_controls`: resets visible input values and run controls to inspected
  defaults.
- `set_run_controls`: sets or merges final time, time step, saveper, initial
  time, and return columns.

Dashboard tools validate variable names against inspected model metadata when
metadata is available. Input-control tools require overridable variables.

## Simulation And Analysis Tools

- `run_baseline`: runs the current model with optional parameters, initial
  conditions, and run controls.
- `run_scenario`: creates and runs a scenario with parameter overrides, initial
  conditions, and run controls.
- `compare_runs`: creates a persisted comparison for two or more saved runs.
- `run_sensitivity`: creates a one-variable sensitivity sweep and member runs.

These tools reuse the same backend simulation services as the regular UI. Run
records store the input parameters, initial conditions, run controls, and
summaries needed for later analysis.

## Conversation Tools

- `ask_user_question`: returns a focused clarification question for the UI.
- `record_feature_request`: records an unsupported capability request in the
  assistant response/tool log.

## Streaming Events

`POST /api/projects/{project_id}/chat/stream` emits server-sent events:

- `user_turn_created`
- `assistant_started`
- `tool_started`
- `tool_finished`
- `assistant_delta`
- `assistant_done`
- `error`

The older `POST /api/projects/{project_id}/chat` endpoint remains available for
non-streaming compatibility.

## Runtime Cost Controls

The assistant loop is bounded by backend configuration. Defaults are deliberately
conservative for local testing:

- `OPENAI_ASSISTANT_REASONING_EFFORT=low`
- `OPENAI_ASSISTANT_MAX_TOOL_LOOPS=6`
- `OPENAI_ASSISTANT_MAX_TOOL_CALLS_PER_TURN=15`
- `OPENAI_ASSISTANT_MAX_PARALLEL_TOOL_CALLS_PER_LOOP=4`
- `OPENAI_ASSISTANT_CHAIN_RESPONSES=false`

When response chaining is disabled, each new user message starts without a
persisted OpenAI `previous_response_id`. The loop still uses response ids within
the same turn so function-call outputs can be returned correctly.

## Exclusions

No v1 tool may edit source model structure, equations, stocks, flows,
auxiliaries, lookup shapes, or source model files. Project deletion is also not
exposed to the AI tool surface.
