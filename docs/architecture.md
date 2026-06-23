# Architecture

Sim Interface Starter is a local-first React + FastAPI app. The frontend owns
the dashboard and chat UI. The backend owns local project files, PySD
simulation, OpenAI API calls, tool execution, and persistence.

## Frontend Boundary

The frontend calls `/api/...` endpoints only. It never receives the OpenAI API
key and never calls OpenAI directly.

Current frontend responsibilities:

- API-key setup flow through the backend safe config endpoints.
- Project/model upload and dashboard initialization.
- Graph, input-control, and run-control UI.
- Baseline and manual scenario runs.
- AI chat rendering, PDF attachment upload chips, tool-call summaries, and
  refresh behavior after assistant tools change dashboard state or run history.

## Backend Boundary

The backend stores all local project state under `SIM_INTERFACE_PROJECTS_DIR`
and exposes typed FastAPI endpoints for projects, model upload/inspection,
simulation, analysis, chat, and attachments.

Backend responsibilities:

- Keep the OpenAI API key server-side.
- Stage source model files without allowing AI tools to edit them.
- Inspect supported XMILE/MDL models with PySD-oriented metadata extraction.
- Run PySD baselines, scenarios, comparisons, and one-variable sensitivity
  sweeps.
- Persist runs, scenarios, comparisons, sensitivities, chat turns, tool-call
  records, and PDF attachment metadata.
- Execute assistant tool calls through explicit backend handlers only.

## OpenAI Boundary

The chat orchestrator uses the OpenAI Responses API with `model="gpt-5.5"`,
medium reasoning, strict function tools, `previous_response_id`, and parallel
tool-call support.

The backend owns the agentic loop:

1. Persist the user's chat turn.
2. Emit an immediate streamed `assistant_started` status explaining the intended
   work.
3. Send the user message to the Responses API with the strict tool list.
4. Execute any returned function calls through backend handlers.
5. Stream tool-started and tool-finished progress events to the UI.
6. Return each tool result as a `function_call_output`.
7. Continue until the model returns a final assistant message or a generous loop
   limit is reached.
8. Persist the assistant turn and tool-call records.
9. Stream the final assistant answer and completion payload.

The app does not use the OpenAI Agents SDK.

## Trust Boundaries

AI tools may change dashboard configuration, run simulations, create
comparisons, create sensitivity sweeps, ask clarification questions, and record
feature requests. AI tools may not delete projects, edit source model files, or
change model equations/structure.

PDF uploads are stored locally as chat-scoped attachments. The current
orchestrator sends attachment metadata with the chat turn; it does not extract
PDF text or upload PDF bytes to OpenAI.
