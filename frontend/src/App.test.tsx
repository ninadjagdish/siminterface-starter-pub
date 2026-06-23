import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import App, { formatChartValue } from "./App";

const originalFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = originalFetch;
});

function jsonResponse(payload: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function noContentResponse() {
  return Promise.resolve(new Response(null, { status: 204 }));
}

function sseResponse(events: unknown[]) {
  const body = events
    .map((event) => `event: ${(event as { type: string }).type}\ndata: ${JSON.stringify(event)}\n\n`)
    .join("");
  return Promise.resolve(
    new Response(body, {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    }),
  );
}

function emptyProject(overrides: Record<string, unknown> = {}) {
  return {
    id: "demo-project",
    name: "Demo Project",
    created_at: "2026-06-20T00:00:00Z",
    updated_at: "2026-06-22T00:00:00Z",
    model_file: null,
    model_format: null,
    model_summary: {
      name: null,
      format: null,
      variables: [],
      warnings: [],
      import_status: "not_attempted",
      import_error: null,
    },
    dashboard_config: {
      initialized: true,
      graph_variables: [],
      input_controls: [],
      run_controls: {},
    },
    active_response_id: null,
    ...overrides,
  };
}

function inspectedProject(overrides: Record<string, unknown> = {}) {
  return emptyProject({
    model_file: "model/source_model.mdl",
    model_format: "mdl",
    model_summary: {
      name: "Tiny Model",
      format: "mdl",
      variables: [
        {
          name: "stock",
          kind: "stock",
          units: null,
          default_value: null,
          can_override: true,
        },
        {
          name: "flow_rate",
          kind: "parameter",
          units: null,
          default_value: 1,
          can_override: true,
        },
      ],
      warnings: [],
      import_status: "success",
      import_error: null,
    },
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock", "flow_rate"],
      input_controls: [
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 1,
          options: [],
        },
      ],
      run_controls: {},
    },
    ...overrides,
  });
}

function baselineResult() {
  return {
    run: {
      id: "run-1",
      name: "Baseline",
      type: "baseline",
      results_path: "runs/run-1/results.csv",
      summary: {
        row_count: 2,
        column_names: ["stock", "flow_rate"],
        time_start: 0,
        time_end: 1,
        final_values: { stock: 2, flow_rate: 1 },
        min_values: { stock: 1, flow_rate: 1 },
        max_values: { stock: 2, flow_rate: 1 },
      },
    },
    data: [
      { time: 0, stock: 1, flow_rate: 1 },
      { time: 1, stock: 2, flow_rate: 1 },
    ],
  };
}

function scenarioResult(id: string, multiplier = 1) {
  return {
    run: {
      id,
      name: id,
      type: "scenario",
      results_path: `runs/${id}/results.csv`,
      summary: {
        row_count: 2,
        column_names: ["stock", "flow_rate"],
        time_start: 0,
        time_end: 1,
        final_values: { stock: 2 * multiplier, flow_rate: multiplier },
        min_values: { stock: 1 * multiplier, flow_rate: multiplier },
        max_values: { stock: 2 * multiplier, flow_rate: multiplier },
      },
    },
    data: [
      { time: 0, stock: 1 * multiplier, flow_rate: multiplier },
      { time: 1, stock: 2 * multiplier, flow_rate: multiplier },
    ],
  };
}

function defaultAISettings() {
  return {
    include_model_variables: true,
    include_equations: false,
    include_documentation: false,
    include_dashboard_state: true,
    include_project_counts: true,
    include_recent_run_summaries: true,
    recent_run_limit: 3,
    include_visible_graph_samples: true,
    graph_sample_points_per_series: 12,
    include_full_time_series: false,
    max_tool_output_chars: 20000,
    max_agent_loops: 4,
    max_tool_calls_per_turn: 10,
    allow_cross_turn_response_chaining: false,
    reasoning_effort: "low",
  };
}

function dragDataTransfer() {
  const data = new Map<string, string>();
  return {
    dropEffect: "move",
    effectAllowed: "move",
    getData: vi.fn((type: string) => data.get(type) ?? ""),
    setData: vi.fn((type: string, value: string) => data.set(type, value)),
    setDragImage: vi.fn(),
  } as unknown as DataTransfer;
}

test("formats chart values for compact graph callouts", () => {
  expect(formatChartValue(12.3456)).toBe("12.35");
  expect(formatChartValue(12)).toBe("12");
  expect(formatChartValue(0.1234)).toBe("0.12");
  expect(formatChartValue(0.00123456)).toBe("0.001235");
  expect(formatChartValue(0.0000001234)).toBe("1.23e-7");
  expect(formatChartValue(12_345)).toBe("12.35K");
  expect(formatChartValue(1_234_567)).toBe("1.23M");
});

test("prompts for an OpenAI key and stores it through the backend", async () => {
  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config") && !init) {
      return jsonResponse({ hasOpenAiApiKey: false, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/config/openai-key")) {
      expect(init?.method).toBe("POST");
      expect(JSON.parse(String(init?.body))).toEqual({
        api_key: "test-dashboard-key",
      });
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Connect your OpenAI key" })).toBeInTheDocument();
  });

  fireEvent.change(screen.getByLabelText("OpenAI API key"), {
    target: { value: "test-dashboard-key" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Drop an XMILE or MDL file" })).toBeInTheDocument();
  });
});

test("shows only the drop area when the key is configured and there are no projects", async () => {
  globalThis.fetch = vi.fn((url: string | URL | Request) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Drop an XMILE or MDL file" })).toBeInTheDocument();
  });
  expect(screen.queryByRole("heading", { name: "Load a project" })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Choose model file" })).toBeEnabled();
});

test("loads projects and can delete or clear them", async () => {
  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/demo-project") && init?.method === "DELETE") {
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    if (path.endsWith("/api/projects") && init?.method === "DELETE") {
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([emptyProject()]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Demo Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole("button", { name: "Delete Demo Project" }));
  await waitFor(() => {
    expect(screen.queryByText("Demo Project")).not.toBeInTheDocument();
  });
});

test("creates a project from a selected model and opens the dashboard", async () => {
  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects") && init?.method === "POST") {
      expect(JSON.parse(String(init.body))).toEqual({ name: "supply chain" });
      return jsonResponse(emptyProject({ id: "supply-chain", name: "supply chain" }));
    }
    if (path.endsWith("/api/projects/supply-chain/model")) {
      expect(init?.method).toBe("POST");
      expect(init?.body).toBeInstanceOf(FormData);
      return jsonResponse(
        emptyProject({
          id: "supply-chain",
          name: "supply chain",
          model_file: "model/source_model.xmile",
          model_format: "xmile",
        }),
      );
    }
    if (path.endsWith("/api/projects/supply-chain/model/inspect")) {
      return jsonResponse(
        inspectedProject({
          id: "supply-chain",
          name: "supply chain",
          model_format: "xmile",
        }),
      );
    }
    if (path.endsWith("/api/projects/supply-chain/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Drop an XMILE or MDL file" })).toBeInTheDocument();
  });

  const fileInput = screen.getByLabelText("Model file");
  const file = new File(["<xmile />"], "supply-chain.xmile", {
    type: "application/xml",
  });
  fireEvent.change(fileInput, { target: { files: [file] } });

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "supply chain" })).toBeInTheDocument();
    expect(screen.getByText("Comparative outputs")).toBeInTheDocument();
    expect(screen.getByText("Inputs")).toBeInTheDocument();
    expect(screen.getByDisplayValue("1")).toBeInTheDocument();
    expect(screen.getByText("AI chat")).toBeInTheDocument();
  });
});

test("resizes the chat panel from the dashboard split handle", async () => {
  const project = inspectedProject({
    id: "resize-project",
    name: "Resize Project",
  });

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/resize-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/resize-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/resize-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/resize-project/chat/attachments") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/resize-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: /Resize Project/ })[0]).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Resize Project/ })[0]);

  const workspace = await screen.findByLabelText("Dashboard workspace");
  workspace.getBoundingClientRect = () =>
    ({
      bottom: 800,
      height: 700,
      left: 0,
      right: 1200,
      top: 100,
      width: 1200,
      x: 0,
      y: 100,
      toJSON: () => undefined,
    }) as DOMRect;

  fireEvent.pointerDown(screen.getByRole("button", { name: "Resize chat panel" }), {
    clientX: 760,
    pointerId: 1,
  });

  expect(workspace).toHaveStyle({ "--chat-panel-width": "440px" });
});

test("initializes default dashboard config for existing projects once", async () => {
  const legacyProject = inspectedProject({
    id: "legacy-project",
    name: "Legacy Project",
    dashboard_config: {
      initialized: false,
      graph_variables: [],
      input_controls: [],
      run_controls: {},
    },
  });

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/legacy-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/legacy-project/dashboard-config")) {
      expect(init?.method).toBe("PUT");
      const body = JSON.parse(String(init?.body));
      expect(body.initialized).toBe(true);
      expect(body.graph_variables).toEqual(["stock", "flow_rate"]);
      expect(body.input_controls.map((control: { variable: string }) => control.variable)).toEqual([
        "flow_rate",
      ]);
      return jsonResponse(
        inspectedProject({ id: "legacy-project", name: "Legacy Project" }),
      );
    }
    if (path.endsWith("/api/projects/legacy-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/legacy-project")) {
      return jsonResponse(legacyProject);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([legacyProject]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Legacy Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Legacy Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Legacy Project" })).toBeInTheDocument();
    expect(screen.getByText("stock")).toBeInTheDocument();
    expect(screen.getByDisplayValue("1")).toBeInTheDocument();
  });
});

test("deduplicates graph options from project metadata", async () => {
  const duplicateProject = emptyProject({
    id: "duplicate-project",
    name: "Duplicate Project",
    model_file: "model/source_model.mdl",
    model_format: "mdl",
    model_summary: {
      name: "Duplicate Model",
      format: "mdl",
      variables: [
        {
          name: "stock",
          kind: "stock",
          units: null,
          default_value: 1,
          can_override: true,
        },
        {
          name: "stock",
          kind: "stock",
          units: null,
          default_value: 1,
          can_override: true,
        },
      ],
      run_controls: {},
      warnings: [],
      import_status: "success",
      import_error: null,
    },
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock", "stock"],
      input_controls: [],
      run_controls: {},
    },
  });

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/duplicate-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/duplicate-project")) {
      return jsonResponse(duplicateProject);
    }
    if (path.endsWith("/api/projects/duplicate-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([duplicateProject]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Duplicate Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Duplicate Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Duplicate Project" })).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: "Edit" })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Shown graphs" })).toBeInTheDocument();
  });
  expect(screen.getAllByText("stock")).toHaveLength(2);
});

test("manual runs persist control values and add comparative scenario traces", async () => {
  let project = inspectedProject({
    id: "scenario-project",
    name: "Scenario Project",
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock"],
      input_controls: [
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 4,
          options: [],
        },
      ],
      run_controls: {},
    },
  });
  const savedControlValues: Array<number | null> = [];
  const scenarioParams: Array<Record<string, number>> = [];

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/scenario-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/scenario-project/dashboard-config")) {
      expect(init?.method).toBe("PUT");
      const body = JSON.parse(String(init?.body));
      savedControlValues.push(body.input_controls[0].current_value);
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/scenario-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/scenario-project/runs/scenario")) {
      expect(init?.method).toBe("POST");
      const body = JSON.parse(String(init?.body));
      scenarioParams.push(body.params);
      return jsonResponse(scenarioResult(`scenario-${scenarioParams.length}`, 8));
    }
    if (path.endsWith("/api/projects/scenario-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Scenario Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Scenario Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Scenario Project" })).toBeInTheDocument();
    expect(screen.getByDisplayValue("4")).toBeInTheDocument();
    expect(screen.getAllByText("R1").length).toBeGreaterThan(0);
  });

  fireEvent.change(screen.getByLabelText("flow_rate"), {
    target: { value: "8" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Run" }));

  await waitFor(() => {
    expect(savedControlValues).toContain(8);
    expect(scenarioParams).toContainEqual({ flow_rate: 8 });
    expect(screen.getAllByText("R2").length).toBeGreaterThan(0);
  });
});

test("AI-updated control values sync to inputs and drive the next manual run", async () => {
  let project = inspectedProject({
    id: "ai-control-project",
    name: "AI Control Project",
  });
  const updatedProject = inspectedProject({
    id: "ai-control-project",
    name: "AI Control Project",
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock", "flow_rate"],
      input_controls: [
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 8,
          options: [],
        },
      ],
      run_controls: {},
    },
  });
  const savedControlValues: Array<number | null> = [];
  const scenarioParams: Array<Record<string, number>> = [];

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/ai-control-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/ai-control-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/ai-control-project/chat/attachments") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/ai-control-project/chat/stream") && init?.method === "POST") {
      project = updatedProject;
      return sseResponse([
        {
          type: "user_turn_created",
          turn: {
            id: "turn-user",
            role: "user",
            content: "Set flow_rate to 8",
            created_at: "2026-06-23T00:00:00Z",
            tool_calls: [],
            attachments: [],
          },
        },
        {
          type: "assistant_delta",
          delta: "I set flow_rate to 8.",
        },
        {
          type: "assistant_done",
          turn: {
            id: "turn-assistant",
            role: "assistant",
            content: "I set flow_rate to 8.",
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [],
            attachments: [],
          },
          turns: [],
          project: updatedProject,
          ui_updates: ["project", "dashboard_config"],
          usage: null,
        },
      ]);
    }
    if (path.endsWith("/api/projects/ai-control-project/dashboard-config")) {
      expect(init?.method).toBe("PUT");
      const body = JSON.parse(String(init?.body));
      savedControlValues.push(body.input_controls[0].current_value);
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/ai-control-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/ai-control-project/runs/scenario")) {
      expect(init?.method).toBe("POST");
      const body = JSON.parse(String(init?.body));
      scenarioParams.push(body.params);
      return jsonResponse(scenarioResult("scenario-ai-control", 8));
    }
    if (path.endsWith("/api/projects/ai-control-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("AI Control Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /AI Control Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "AI Control Project" })).toBeInTheDocument();
    expect(screen.getByLabelText("flow_rate")).toHaveValue(1);
  });

  fireEvent.change(screen.getByPlaceholderText("Ask about this model..."), {
    target: { value: "Set flow_rate to 8" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => {
    expect(screen.getByLabelText("flow_rate")).toHaveValue(8);
  });

  fireEvent.click(screen.getByRole("button", { name: "Run" }));

  await waitFor(() => {
    expect(savedControlValues).toContain(8);
    expect(scenarioParams).toContainEqual({ flow_rate: 8 });
  });
});

test("stock controls are sent as scenario initial conditions", async () => {
  let project = inspectedProject({
    id: "stock-control-project",
    name: "Stock Control Project",
    model_summary: {
      ...inspectedProject().model_summary,
      variables: [
        {
          name: "stock",
          kind: "stock",
          units: null,
          default_value: 1,
          can_override: true,
        },
        {
          name: "flow_rate",
          kind: "parameter",
          units: null,
          default_value: 1,
          can_override: true,
        },
      ],
    },
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock"],
      input_controls: [
        {
          variable: "stock",
          label: "stock",
          control_type: "number",
          default_value: 1,
          current_value: 1,
          options: [],
        },
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 1,
          options: [],
        },
      ],
      run_controls: {},
    },
  });
  let scenarioBody: Record<string, unknown> | null = null;

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/stock-control-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/stock-control-project/dashboard-config")) {
      const body = JSON.parse(String(init?.body));
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/stock-control-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/stock-control-project/runs/scenario")) {
      scenarioBody = JSON.parse(String(init?.body));
      return jsonResponse(scenarioResult("scenario-stock", 2));
    }
    if (path.endsWith("/api/projects/stock-control-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Stock Control Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Stock Control Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Stock Control Project" })).toBeInTheDocument();
  });

  fireEvent.change(screen.getByLabelText("stock"), {
    target: { value: "5" },
  });
  fireEvent.change(screen.getByLabelText("flow_rate"), {
    target: { value: "2" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Run" }));

  await waitFor(() => {
    expect(scenarioBody).toMatchObject({
      params: { flow_rate: 2 },
      initial_condition: { stock: 5 },
    });
  });
});

test("reset controls restores saved defaults and clear runs removes comparison traces", async () => {
  let project = inspectedProject({
    id: "reset-project",
    name: "Reset Project",
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock"],
      input_controls: [
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 9,
          options: [],
        },
      ],
      run_controls: {},
    },
  });
  const savedControlValues: Array<number | null> = [];

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/reset-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/reset-project/dashboard-config")) {
      const body = JSON.parse(String(init?.body));
      savedControlValues.push(body.input_controls[0].current_value);
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/reset-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/reset-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Reset Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Reset Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByDisplayValue("9")).toBeInTheDocument();
    expect(screen.getAllByText("R1").length).toBeGreaterThan(0);
  });

  fireEvent.click(screen.getByRole("button", { name: "Reset controls" }));

  await waitFor(() => {
    expect(screen.getByDisplayValue("1")).toBeInTheDocument();
    expect(savedControlValues).toContain(1);
  });

  fireEvent.click(screen.getByRole("button", { name: "Clear runs" }));

  await waitFor(() => {
    expect(screen.queryByText("R1")).not.toBeInTheDocument();
    expect(screen.getByText("No run data")).toBeInTheDocument();
  });
});

test("simulation controls can be edited and persisted", async () => {
  let project = inspectedProject({
    id: "simulation-controls-project",
    name: "Simulation Controls Project",
    model_summary: {
      ...inspectedProject().model_summary,
      run_controls: {
        initial_time: 1,
        final_time: 20,
        time_step: 2,
        saveper: 2,
      },
    },
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock"],
      input_controls: [
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 1,
          options: [],
        },
      ],
      run_controls: {
        initial_time: 0,
        final_time: 10,
        time_step: 1,
        saveper: 1,
      },
    },
  });
  let savedRunControls: Record<string, unknown> | null = null;

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (
      path.endsWith("/api/projects/simulation-controls-project/chat") &&
      init?.method === "DELETE"
    ) {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/simulation-controls-project/dashboard-config")) {
      expect(init?.method).toBe("PUT");
      const body = JSON.parse(String(init?.body));
      savedRunControls = body.run_controls;
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/simulation-controls-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/simulation-controls-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Simulation Controls Project")).toBeInTheDocument();
  });

  fireEvent.click(
    screen.getAllByRole("button", { name: /Simulation Controls Project/ })[0],
  );

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Simulation Controls Project" })).toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole("button", { name: "Simulation" }));

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Simulation controls" })).toBeInTheDocument();
    expect(screen.getByDisplayValue("Euler")).toBeDisabled();
  });

  fireEvent.change(screen.getByLabelText("Start time"), { target: { value: "5" } });
  fireEvent.change(screen.getByLabelText("Stop time"), { target: { value: "40" } });
  fireEvent.change(screen.getByLabelText("Time step"), { target: { value: "0.5" } });
  fireEvent.change(screen.getByLabelText("Save every"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Reset" }));
  expect(screen.getByLabelText("Start time")).toHaveValue(1);
  expect(screen.getByLabelText("Stop time")).toHaveValue(20);
  expect(screen.getByLabelText("Time step")).toHaveValue(2);
  expect(screen.getByLabelText("Save every")).toHaveValue(2);
  fireEvent.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() => {
    expect(savedRunControls).toMatchObject({
      initial_time: 1,
      final_time: 20,
      time_step: 2,
      saveper: 2,
      return_columns: [],
    });
  });
});

test("simulation controls show and save effective defaults when stored fields are missing", async () => {
  let project = inspectedProject({
    id: "simulation-defaults-project",
    name: "Simulation Defaults Project",
    model_summary: {
      ...inspectedProject().model_summary,
      run_controls: {
        final_time: 100,
        time_step: 0.03125,
      },
    },
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock"],
      input_controls: [],
      run_controls: {
        final_time: 100,
        time_step: 0.03125,
      },
    },
  });
  let savedRunControls: Record<string, unknown> | null = null;

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (
      path.endsWith("/api/projects/simulation-defaults-project/chat") &&
      init?.method === "DELETE"
    ) {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/simulation-defaults-project/dashboard-config")) {
      expect(init?.method).toBe("PUT");
      const body = JSON.parse(String(init?.body));
      savedRunControls = body.run_controls;
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/simulation-defaults-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/simulation-defaults-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Simulation Defaults Project")).toBeInTheDocument();
  });

  fireEvent.click(
    screen.getAllByRole("button", { name: /Simulation Defaults Project/ })[0],
  );

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Simulation Defaults Project" })).toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole("button", { name: "Simulation" }));

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Simulation controls" })).toBeInTheDocument();
  });

  expect(screen.getByLabelText("Start time")).toHaveValue(0);
  expect(screen.getByLabelText("Stop time")).toHaveValue(100);
  expect(screen.getByLabelText("Time step")).toHaveValue(0.03125);
  expect(screen.getByLabelText("Save every")).toHaveValue(0.03125);

  fireEvent.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() => {
    expect(savedRunControls).toMatchObject({
      initial_time: 0,
      final_time: 100,
      time_step: 0.03125,
      saveper: 0.03125,
      return_columns: [],
    });
  });
});

test("comparative run history keeps the latest seven runs", async () => {
  let project = inspectedProject({
    id: "cap-project",
    name: "Cap Project",
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock"],
      input_controls: [
        {
          variable: "flow_rate",
          label: "flow_rate",
          control_type: "number",
          default_value: 1,
          current_value: 1,
          options: [],
        },
      ],
      run_controls: {},
    },
  });
  let scenarioCount = 0;

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/cap-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/cap-project/dashboard-config")) {
      const body = JSON.parse(String(init?.body));
      project = { ...project, dashboard_config: body };
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/cap-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/cap-project/runs/scenario")) {
      scenarioCount += 1;
      return jsonResponse(scenarioResult(`scenario-${scenarioCount}`, scenarioCount + 1));
    }
    if (path.endsWith("/api/projects/cap-project")) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Cap Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Cap Project/ })[0]);

  await waitFor(() => {
    expect(screen.getAllByText("R1").length).toBeGreaterThan(0);
  });

  for (let index = 0; index < 8; index += 1) {
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    await waitFor(() => {
      expect(scenarioCount).toBe(index + 1);
    });
  }

  expect(screen.getAllByText("R7").length).toBeGreaterThan(0);
  expect(screen.queryByText("R8")).not.toBeInTheDocument();
});

test("dragging graph and control cards saves the new order", async () => {
  const sortableProject = inspectedProject({
    id: "sortable-project",
    name: "Sortable Project",
    model_summary: {
      name: "Sortable Model",
      format: "mdl",
      variables: [
        {
          name: "stock_a",
          kind: "stock",
          units: null,
          default_value: 1,
          can_override: true,
        },
        {
          name: "stock_b",
          kind: "stock",
          units: null,
          default_value: 2,
          can_override: true,
        },
        {
          name: "stock_c",
          kind: "stock",
          units: null,
          default_value: 3,
          can_override: true,
        },
      ],
      warnings: [],
      import_status: "success",
      import_error: null,
    },
    dashboard_config: {
      initialized: true,
      graph_variables: ["stock_a", "stock_b", "stock_c"],
      input_controls: [
        {
          variable: "stock_a",
          label: "stock_a",
          control_type: "number",
          default_value: 1,
          current_value: 1,
          options: [],
        },
        {
          variable: "stock_b",
          label: "stock_b",
          control_type: "number",
          default_value: 2,
          current_value: 2,
          options: [],
        },
      ],
      run_controls: {},
    },
  });
  const savedOrders: Array<{ graphs: string[]; controls: string[] }> = [];

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/sortable-project/chat") && init?.method === "DELETE") {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/sortable-project/dashboard-config")) {
      expect(init?.method).toBe("PUT");
      const body = JSON.parse(String(init?.body));
      savedOrders.push({
        graphs: body.graph_variables,
        controls: body.input_controls.map(
          (control: { variable: string }) => control.variable,
        ),
      });
      return jsonResponse({ ...sortableProject, dashboard_config: body });
    }
    if (path.endsWith("/api/projects/sortable-project/runs/baseline")) {
      return jsonResponse({
        ...baselineResult(),
        data: [
          { time: 0, stock_a: 1, stock_b: 2, stock_c: 3 },
          { time: 1, stock_a: 2, stock_b: 3, stock_c: 4 },
        ],
      });
    }
    if (path.endsWith("/api/projects/sortable-project")) {
      return jsonResponse(sortableProject);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([sortableProject]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getByText("Sortable Project")).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Sortable Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "Sortable Project" })).toBeInTheDocument();
  });

  const graphDrag = dragDataTransfer();
  const stockCGraph = screen.getByRole("heading", { name: "stock_c" }).closest(".graph-card")!;
  fireEvent.dragStart(
    stockCGraph.querySelector(".graph-card-header")!,
    { dataTransfer: graphDrag },
  );
  fireEvent.dragOver(
    screen.getByRole("heading", { name: "stock_a" }).closest(".graph-card-header")!,
    { dataTransfer: graphDrag },
  );
  fireEvent.drop(
    screen.getByRole("heading", { name: "stock_a" }).closest(".graph-card-header")!,
    { dataTransfer: graphDrag },
  );

  await waitFor(() => {
    expect(savedOrders[savedOrders.length - 1]?.graphs).toEqual([
      "stock_c",
      "stock_a",
      "stock_b",
    ]);
  });

  const controlDrag = dragDataTransfer();
  const stockBControl = screen.getByLabelText("stock_b").closest(".control-field")!;
  fireEvent.dragStart(stockBControl.querySelector(".control-field-header")!, {
    dataTransfer: controlDrag,
  });
  fireEvent.dragOver(
    screen.getByLabelText("stock_a").closest(".control-field")!.querySelector(".control-field-header")!,
    { dataTransfer: controlDrag },
  );
  fireEvent.drop(
    screen.getByLabelText("stock_a").closest(".control-field")!.querySelector(".control-field-header")!,
    { dataTransfer: controlDrag },
  );

  await waitFor(() => {
    expect(savedOrders[savedOrders.length - 1]?.controls).toEqual([
      "stock_b",
      "stock_a",
    ]);
  });
});

test("chat AI settings render defaults and save changes", async () => {
  const project = inspectedProject({
    id: "settings-chat-project",
    name: "Settings Chat Project",
  });
  let savedSettings: unknown = null;
  let usageReset = false;

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/ai-settings") && !init) {
      return jsonResponse(defaultAISettings());
    }
    if (path.endsWith("/api/ai-settings") && init?.method === "PUT") {
      savedSettings = JSON.parse(String(init.body));
      return jsonResponse(savedSettings);
    }
    if (
      path.endsWith("/api/projects/settings-chat-project/chat") &&
      init?.method === "DELETE"
    ) {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/settings-chat-project/ai-usage") && !init) {
      return jsonResponse({
        project_id: "settings-chat-project",
        openai_call_count: 2,
        input_tokens: 1000,
        output_tokens: 250,
        total_tokens: 1250,
      });
    }
    if (path.endsWith("/api/projects/settings-chat-project/ai-usage") && init?.method === "DELETE") {
      usageReset = true;
      return jsonResponse({
        project_id: "settings-chat-project",
        openai_call_count: 0,
        input_tokens: 0,
        output_tokens: 0,
        total_tokens: 0,
      });
    }
    if (path.endsWith("/api/projects/settings-chat-project") && !init) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/settings-chat-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/settings-chat-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/settings-chat-project/chat/attachments") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: /Settings Chat Project/ })[0]).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Settings Chat Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "AI chat" })).toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole("button", { name: "AI settings" }));

  expect(screen.getByRole("heading", { name: "AI settings and usage" })).toBeInTheDocument();
  expect(screen.getAllByText("1.3k tokens").length).toBeGreaterThanOrEqual(1);
  expect(screen.getByLabelText(/Full time-series/)).not.toBeChecked();
  expect(screen.getByLabelText(/Recent run limit/)).toHaveValue(3);
  expect(screen.getByTitle(/full time-series rows/i)).toBeInTheDocument();

  fireEvent.click(screen.getByLabelText(/Equations/));
  fireEvent.change(screen.getByLabelText(/Recent run limit/), {
    target: { value: "2" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save settings" }));

  await waitFor(() => {
    expect(savedSettings).toMatchObject({
      include_equations: true,
      recent_run_limit: 2,
      include_full_time_series: false,
    });
    expect(screen.getByText("AI settings saved")).toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole("button", { name: "Reset usage" }));

  await waitFor(() => {
    expect(usageReset).toBe(true);
    expect(screen.getByText("AI usage reset")).toBeInTheDocument();
  });
});

test("chat sends messages and renders assistant tool summaries", async () => {
  const project = inspectedProject({
    id: "chat-project",
    name: "Chat Project",
  });

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/chat-project") && !init) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/chat-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/chat-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/chat-project/chat") && init?.method === "DELETE") {
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    if (path.endsWith("/api/projects/chat-project/chat/attachments") && !init) {
      return jsonResponse([]);
    }
    if (path.endsWith("/api/projects/chat-project/chat/stream") && init?.method === "POST") {
      expect(JSON.parse(String(init.body))).toEqual({
        message: "Can this export to Excel?",
        attachment_ids: [],
      });
      return sseResponse([
        {
          type: "user_turn_created",
          turn: {
            id: "turn-user",
            role: "user",
            content: "Can this export to Excel?",
            created_at: "2026-06-23T00:00:00Z",
            tool_calls: [],
            attachments: [],
          },
        },
        {
          type: "tool_finished",
          call: {
            id: "call-1",
            name: "record_feature_request",
            arguments: {},
            result: {
              ok: true,
              tool: "record_feature_request",
              result: { recorded: true },
              ui_updates: ["feature_request"],
            },
            status: "complete",
            error: null,
            created_at: "2026-06-23T00:00:01Z",
          },
          ui_updates: ["feature_request"],
        },
        {
          type: "assistant_delta",
          delta: "I recorded that as a feature request.",
        },
        {
          type: "usage_updated",
          usage: {
            project_id: "chat-project",
            openai_call_count: 2,
            input_tokens: 1000,
            output_tokens: 234,
            total_tokens: 1234,
          },
        },
        {
          type: "assistant_done",
          turn: {
            id: "turn-assistant",
            role: "assistant",
            content: "I recorded that as a feature request.",
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [
              {
                id: "call-1",
                name: "record_feature_request",
                arguments: {},
                result: {
                  ok: true,
                  tool: "record_feature_request",
                  result: { recorded: true },
                  ui_updates: ["feature_request"],
                },
                status: "complete",
                error: null,
                created_at: "2026-06-23T00:00:01Z",
              },
            ],
            attachments: [],
          },
          turns: [
          {
            id: "turn-user",
            role: "user",
            content: "Can this export to Excel?",
            created_at: "2026-06-23T00:00:00Z",
            tool_calls: [],
            attachments: [],
          },
          {
            id: "turn-assistant",
            role: "assistant",
            content: "I recorded that as a feature request.",
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [
              {
                id: "call-1",
                name: "record_feature_request",
                arguments: {},
                result: {
                  ok: true,
                  tool: "record_feature_request",
                  result: { recorded: true },
                  ui_updates: ["feature_request"],
                },
                status: "complete",
                error: null,
                created_at: "2026-06-23T00:00:01Z",
              },
            ],
            attachments: [],
          },
          ],
          project,
          ui_updates: ["feature_request", "graph_data"],
          usage: {
            project_id: "chat-project",
            openai_call_count: 2,
            input_tokens: 1000,
            output_tokens: 234,
            total_tokens: 1234,
          },
        },
      ]);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: /Chat Project/ })[0]).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Chat Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "AI chat" })).toBeInTheDocument();
    expect(screen.getAllByText("R1").length).toBeGreaterThan(0);
  });

  fireEvent.change(screen.getByPlaceholderText("Ask about this model..."), {
    target: { value: "Can this export to Excel?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => {
    expect(screen.getByText("Can this export to Excel?")).toBeInTheDocument();
    expect(screen.getByText("I recorded that as a feature request.")).toBeInTheDocument();
    expect(screen.getByText("Ran record feature request")).toBeInTheDocument();
    expect(screen.getByText("1.2k tokens")).toBeInTheDocument();
    expect(screen.queryByText("R1")).not.toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole("button", { name: "New chat" }));

  await waitFor(() => {
    expect(screen.queryByText("Can this export to Excel?")).not.toBeInTheDocument();
    expect(screen.getByText("Ask the assistant to explain variables, change controls, or compare runs.")).toBeInTheDocument();
  });
});

test("chat renders assistant markdown while keeping user text literal", async () => {
  const project = inspectedProject({
    id: "markdown-chat-project",
    name: "Markdown Chat Project",
  });
  const assistantMarkdown = [
    "### Main takeaway",
    "",
    "**Lower transmission** keeps the outbreak small.",
    "",
    "| Scenario | Peak |",
    "|---|---:|",
    "| Baseline | 5 |",
    "",
    "<strong>unsafe html</strong>",
  ].join("\n");

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/markdown-chat-project") && !init) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/markdown-chat-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/markdown-chat-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (
      path.endsWith("/api/projects/markdown-chat-project/chat") &&
      init?.method === "DELETE"
    ) {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/markdown-chat-project/chat/attachments") && !init) {
      return jsonResponse([]);
    }
    if (
      path.endsWith("/api/projects/markdown-chat-project/chat/stream") &&
      init?.method === "POST"
    ) {
      expect(JSON.parse(String(init.body))).toEqual({
        message: "### User heading **literal**",
        attachment_ids: [],
      });
      return sseResponse([
        {
          type: "user_turn_created",
          turn: {
            id: "turn-user",
            role: "user",
            content: "### User heading **literal**",
            created_at: "2026-06-23T00:00:00Z",
            tool_calls: [],
            attachments: [],
          },
        },
        {
          type: "assistant_delta",
          delta: assistantMarkdown,
        },
        {
          type: "assistant_done",
          turn: {
            id: "turn-assistant",
            role: "assistant",
            content: assistantMarkdown,
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [],
            attachments: [],
          },
          turns: [
            {
              id: "turn-user",
              role: "user",
              content: "### User heading **literal**",
              created_at: "2026-06-23T00:00:00Z",
              tool_calls: [],
              attachments: [],
            },
            {
              id: "turn-assistant",
              role: "assistant",
              content: assistantMarkdown,
              created_at: "2026-06-23T00:00:01Z",
              tool_calls: [],
              attachments: [],
            },
          ],
          project,
          ui_updates: [],
          usage: {
            project_id: "markdown-chat-project",
            openai_call_count: 1,
            input_tokens: 100,
            output_tokens: 25,
            total_tokens: 125,
          },
        },
      ]);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: /Markdown Chat Project/ })[0]).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Markdown Chat Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "AI chat" })).toBeInTheDocument();
  });

  fireEvent.change(screen.getByPlaceholderText("Ask about this model..."), {
    target: { value: "### User heading **literal**" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => {
    expect(screen.getByText("### User heading **literal**")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 3, name: "Main takeaway" })).toBeInTheDocument();
    expect(screen.queryByText("### Main takeaway")).not.toBeInTheDocument();
    expect(screen.getByText("Lower transmission").tagName).toBe("STRONG");
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("table").parentElement).toHaveClass("chat-markdown-table-scroll");
    expect(
      Array.from(document.querySelectorAll("strong")).map((element) => element.textContent),
    ).not.toContain("unsafe html");
  });
});

test("chat uploads a PDF attachment chip and sends it with the next message", async () => {
  const project = inspectedProject({
    id: "attachment-chat-project",
    name: "Attachment Chat Project",
  });

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/attachment-chat-project") && !init) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/attachment-chat-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/attachment-chat-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (
      path.endsWith("/api/projects/attachment-chat-project/chat") &&
      init?.method === "DELETE"
    ) {
      return noContentResponse();
    }
    if (
      path.endsWith("/api/projects/attachment-chat-project/chat/attachments") &&
      !init
    ) {
      return jsonResponse([]);
    }
    if (
      path.endsWith("/api/projects/attachment-chat-project/chat/attachments") &&
      init?.method === "POST"
    ) {
      expect(init.body).toBeInstanceOf(FormData);
      return jsonResponse({
        id: "attachment-1",
        filename: "scenario.pdf",
        content_type: "application/pdf",
        path: "attachments/attachment-1.pdf",
        created_at: "2026-06-23T00:00:00Z",
        size_bytes: 12,
      });
    }
    if (
      path.endsWith("/api/projects/attachment-chat-project/chat/stream") &&
      init?.method === "POST"
    ) {
      expect(JSON.parse(String(init.body))).toEqual({
        message: "Use this PDF",
        attachment_ids: ["attachment-1"],
      });
      return sseResponse([
        {
          type: "user_turn_created",
          turn: {
            id: "turn-user",
            role: "user",
            content: "Use this PDF",
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [],
            attachments: [
              {
                id: "attachment-1",
                filename: "scenario.pdf",
                content_type: "application/pdf",
                path: "attachments/attachment-1.pdf",
                created_at: "2026-06-23T00:00:00Z",
                size_bytes: 12,
              },
            ],
          },
        },
        {
          type: "assistant_delta",
          delta: "I can use that PDF as chat context.",
        },
        {
          type: "assistant_done",
          turn: {
            id: "turn-assistant",
            role: "assistant",
            content: "I can use that PDF as chat context.",
            created_at: "2026-06-23T00:00:02Z",
            tool_calls: [],
            attachments: [],
          },
          turns: [
          {
            id: "turn-user",
            role: "user",
            content: "Use this PDF",
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [],
            attachments: [
              {
                id: "attachment-1",
                filename: "scenario.pdf",
                content_type: "application/pdf",
                path: "attachments/attachment-1.pdf",
                created_at: "2026-06-23T00:00:00Z",
                size_bytes: 12,
              },
            ],
          },
          {
            id: "turn-assistant",
            role: "assistant",
            content: "I can use that PDF as chat context.",
            created_at: "2026-06-23T00:00:02Z",
            tool_calls: [],
            attachments: [],
          },
          ],
          project,
          ui_updates: [],
        },
      ]);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(
      screen.getAllByRole("button", { name: /Attachment Chat Project/ })[0],
    ).toBeInTheDocument();
  });

  fireEvent.click(
    screen.getAllByRole("button", { name: /Attachment Chat Project/ })[0],
  );

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "AI chat" })).toBeInTheDocument();
  });

  fireEvent.change(screen.getByLabelText("Chat attachment"), {
    target: {
      files: [new File(["%PDF-1.7"], "scenario.pdf", { type: "application/pdf" })],
    },
  });

  await waitFor(() => {
    expect(screen.getByText("scenario.pdf")).toBeInTheDocument();
  });

  fireEvent.change(screen.getByPlaceholderText("Ask about this model..."), {
    target: { value: "Use this PDF" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => {
    expect(screen.getByText("Use this PDF")).toBeInTheDocument();
    expect(screen.getByText("I can use that PDF as chat context.")).toBeInTheDocument();
  });
});

test("chat displays streamed OpenAI quota errors", async () => {
  const project = inspectedProject({
    id: "quota-chat-project",
    name: "Quota Chat Project",
  });

  globalThis.fetch = vi.fn((url: string | URL | Request, init?: RequestInit) => {
    const path = String(url);
    if (path.endsWith("/api/health")) {
      return jsonResponse({ status: "ok" });
    }
    if (path.endsWith("/api/config")) {
      return jsonResponse({ hasOpenAiApiKey: true, projectsDir: "projects" });
    }
    if (path.endsWith("/api/projects/quota-chat-project") && !init) {
      return jsonResponse(project);
    }
    if (path.endsWith("/api/projects/quota-chat-project/runs/baseline")) {
      return jsonResponse(baselineResult());
    }
    if (path.endsWith("/api/projects/quota-chat-project/chat") && !init) {
      return jsonResponse([]);
    }
    if (
      path.endsWith("/api/projects/quota-chat-project/chat") &&
      init?.method === "DELETE"
    ) {
      return noContentResponse();
    }
    if (path.endsWith("/api/projects/quota-chat-project/chat/attachments") && !init) {
      return jsonResponse([]);
    }
    if (
      path.endsWith("/api/projects/quota-chat-project/chat/stream") &&
      init?.method === "POST"
    ) {
      return sseResponse([
        {
          type: "user_turn_created",
          turn: {
            id: "turn-user",
            role: "user",
            content: "What if the disease is more infections?",
            created_at: "2026-06-23T00:00:01Z",
            tool_calls: [],
            attachments: [],
          },
        },
        {
          type: "error",
          message: "OpenAI quota exceeded. Check the API key account plan and billing, then try again.",
        },
      ]);
    }
    if (path.endsWith("/api/projects")) {
      return jsonResponse([project]);
    }
    return Promise.reject(new Error(`Unexpected URL: ${path}`));
  }) as typeof fetch;

  render(<App />);

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: /Quota Chat Project/ })[0]).toBeInTheDocument();
  });

  fireEvent.click(screen.getAllByRole("button", { name: /Quota Chat Project/ })[0]);

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "AI chat" })).toBeInTheDocument();
  });

  fireEvent.change(screen.getByPlaceholderText("Ask about this model..."), {
    target: { value: "What if the disease is more infections?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => {
    expect(screen.getByText("What if the disease is more infections?")).toBeInTheDocument();
    expect(screen.queryByText("I’ll run the relevant simulation.")).not.toBeInTheDocument();
    expect(
      screen.getByText("OpenAI quota exceeded. Check the API key account plan and billing, then try again."),
    ).toBeInTheDocument();
  });
});
