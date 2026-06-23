export type HealthResponse = {
  status: string;
};

export type SafeConfigResponse = {
  hasOpenAiApiKey: boolean;
  projectsDir: string;
};

export type AIChatSettings = {
  include_model_variables: boolean;
  include_equations: boolean;
  include_documentation: boolean;
  include_dashboard_state: boolean;
  include_project_counts: boolean;
  include_recent_run_summaries: boolean;
  recent_run_limit: number;
  include_visible_graph_samples: boolean;
  graph_sample_points_per_series: number;
  include_full_time_series: boolean;
  max_tool_output_chars: number;
  max_agent_loops: number;
  max_tool_calls_per_turn: number;
  allow_cross_turn_response_chaining: boolean;
  reasoning_effort: "minimal" | "low" | "medium" | "high";
};

export type DashboardConfig = {
  initialized: boolean;
  graph_variables: string[];
  input_controls: Array<{
    variable: string;
    label: string;
    control_type?: "number" | "slider" | "stepper" | "select";
    default_value?: number | string | boolean | null;
    current_value?: number | string | boolean | null;
    min_value?: number | null;
    max_value?: number | null;
    step?: number | null;
    options?: string[];
  }>;
  run_controls: {
    initial_time?: number | null;
    final_time?: number | null;
    time_step?: number | null;
    saveper?: number | null;
    return_columns?: string[];
  };
};

export type Project = {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
  model_file: string | null;
  model_format: "xmile" | "mdl" | null;
  model_summary: {
    name: string | null;
    format: "xmile" | "mdl" | null;
    variables: Array<{
      name: string;
      kind: string;
      equation?: string | null;
      units: string | null;
      default_value?: number | string | boolean | null;
      can_override: boolean;
    }>;
    run_controls: {
      initial_time?: number | null;
      final_time?: number | null;
      time_step?: number | null;
      saveper?: number | null;
      return_columns?: string[];
    };
    warnings: string[];
    import_status: "not_attempted" | "success" | "failed";
    import_error: string | null;
  };
  dashboard_config: DashboardConfig;
  active_response_id: string | null;
};

export type RunResult = {
  run: {
    id: string;
    name: string;
    type: string;
    results_path: string;
    summary: {
      row_count: number;
      column_names: string[];
      time_start: number | null;
      time_end: number | null;
      final_values: Record<string, number | string | null>;
      min_values: Record<string, number | null>;
      max_values: Record<string, number | null>;
    };
  };
  data: Array<Record<string, number | string | null>>;
};

export type RunSummary = RunResult["run"];

export type ChatAttachment = {
  id: string;
  filename: string;
  content_type: string;
  path: string;
  created_at: string;
  size_bytes?: number | null;
};

export type ToolCallRecord = {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
  result?: {
    ok?: boolean;
    tool?: string;
    result?: Record<string, unknown>;
    ui_updates?: string[];
    error?: string;
  } | null;
  status: "pending" | "complete" | "error";
  error?: string | null;
  created_at: string;
};

export type ChatTurn = {
  id: string;
  role: "user" | "assistant" | "tool" | "system";
  content: string;
  created_at: string;
  response_id?: string | null;
  previous_response_id?: string | null;
  tool_calls: ToolCallRecord[];
  attachments: ChatAttachment[];
};

export type ChatResponse = {
  turns: ChatTurn[];
  assistant_turn: ChatTurn;
  project: Project;
  ui_updates: string[];
};

export type AIUsageSnapshot = {
  project_id: string;
  openai_call_count: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
};

export type ChatStreamEvent =
  | { type: "user_turn_created"; turn: ChatTurn }
  | { type: "assistant_started"; message: string }
  | {
      type: "tool_started";
      call_id: string;
      name: string;
      message: string;
    }
  | { type: "tool_finished"; call: ToolCallRecord; ui_updates: string[] }
  | { type: "usage_updated"; usage: AIUsageSnapshot }
  | { type: "assistant_delta"; delta: string }
  | {
      type: "assistant_done";
      turn: ChatTurn;
      turns: ChatTurn[];
      project: Project;
      ui_updates: string[];
      usage?: AIUsageSnapshot;
    }
  | { type: "error"; message: string; details?: string };

export type ScenarioRunRequest = {
  name?: string;
  description?: string | null;
  params?: Record<string, number | string | boolean | null>;
  initial_condition?: Record<string, number | string | boolean | null> | string | null;
  run_controls?: DashboardConfig["run_controls"];
  initiated_by?: "user" | "tool" | "system";
};

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export function fetchSafeConfig(): Promise<SafeConfigResponse> {
  return requestJson<SafeConfigResponse>("/api/config");
}

export function saveOpenAiKey(apiKey: string): Promise<SafeConfigResponse> {
  return requestJson<SafeConfigResponse>("/api/config/openai-key", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ api_key: apiKey }),
  });
}

export function fetchAISettings(): Promise<AIChatSettings> {
  return requestJson<AIChatSettings>("/api/ai-settings");
}

export function fetchAIUsage(projectId: string): Promise<AIUsageSnapshot> {
  return requestJson<AIUsageSnapshot>(
    `/api/projects/${encodeURIComponent(projectId)}/ai-usage`,
  );
}

export function resetAIUsage(projectId: string): Promise<AIUsageSnapshot> {
  return requestJson<AIUsageSnapshot>(
    `/api/projects/${encodeURIComponent(projectId)}/ai-usage`,
    { method: "DELETE" },
  );
}

export function updateAISettings(settings: AIChatSettings): Promise<AIChatSettings> {
  return requestJson<AIChatSettings>("/api/ai-settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
}

export function fetchProjects(): Promise<Project[]> {
  return requestJson<Project[]>("/api/projects");
}

export function createProject(name: string): Promise<Project> {
  return requestJson<Project>("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

export function fetchProject(projectId: string): Promise<Project> {
  return requestJson<Project>(`/api/projects/${encodeURIComponent(projectId)}`);
}

export function updateDashboardConfig(
  projectId: string,
  dashboardConfig: DashboardConfig,
): Promise<Project> {
  return requestJson<Project>(
    `/api/projects/${encodeURIComponent(projectId)}/dashboard-config`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(dashboardConfig),
    },
  );
}

export async function deleteProject(projectId: string): Promise<void> {
  const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }
}

export async function clearProjects(): Promise<void> {
  const response = await fetch("/api/projects", { method: "DELETE" });
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }
}

export async function uploadModel(projectId: string, file: File): Promise<Project> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson<Project>(
    `/api/projects/${encodeURIComponent(projectId)}/model`,
    {
      method: "POST",
      body: formData,
    },
  );
}

export function inspectModel(projectId: string): Promise<Project> {
  return requestJson<Project>(
    `/api/projects/${encodeURIComponent(projectId)}/model/inspect`,
    { method: "POST" },
  );
}

export function runBaseline(projectId: string): Promise<RunResult> {
  return requestJson<RunResult>(
    `/api/projects/${encodeURIComponent(projectId)}/runs/baseline`,
    { method: "POST", headers: { "Content-Type": "application/json" } },
  );
}

export function runScenario(
  projectId: string,
  request: ScenarioRunRequest,
): Promise<RunResult> {
  return requestJson<RunResult>(
    `/api/projects/${encodeURIComponent(projectId)}/runs/scenario`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export function fetchRuns(projectId: string): Promise<RunSummary[]> {
  return requestJson<RunSummary[]>(
    `/api/projects/${encodeURIComponent(projectId)}/runs`,
  );
}

export function fetchRunResult(projectId: string, runId: string): Promise<RunResult> {
  return requestJson<RunResult>(
    `/api/projects/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}`,
  );
}

export function fetchChatTurns(projectId: string): Promise<ChatTurn[]> {
  return requestJson<ChatTurn[]>(
    `/api/projects/${encodeURIComponent(projectId)}/chat`,
  );
}

export async function clearChatHistory(projectId: string): Promise<void> {
  const response = await fetch(
    `/api/projects/${encodeURIComponent(projectId)}/chat`,
    { method: "DELETE" },
  );
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }
}

export function sendChatMessage(
  projectId: string,
  message: string,
  attachmentIds: string[] = [],
): Promise<ChatResponse> {
  return requestJson<ChatResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/chat`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, attachment_ids: attachmentIds }),
    },
  );
}

export async function streamChatMessage(
  projectId: string,
  message: string,
  attachmentIds: string[],
  onEvent: (event: ChatStreamEvent) => void,
): Promise<void> {
  const response = await fetch(
    `/api/projects/${encodeURIComponent(projectId)}/chat/stream`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, attachment_ids: attachmentIds }),
    },
  );
  if (!response.ok || !response.body) {
    throw new Error(`Request failed with status ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  function consumeChunk(chunk: string) {
    buffer += chunk;
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const rawEvent = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const dataLine = rawEvent
        .split("\n")
        .find((line) => line.startsWith("data: "));
      if (dataLine) {
        onEvent(JSON.parse(dataLine.slice(6)) as ChatStreamEvent);
      }
      boundary = buffer.indexOf("\n\n");
    }
  }

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    consumeChunk(decoder.decode(value, { stream: true }));
  }
  consumeChunk(decoder.decode());
}

export function fetchChatAttachments(projectId: string): Promise<ChatAttachment[]> {
  return requestJson<ChatAttachment[]>(
    `/api/projects/${encodeURIComponent(projectId)}/chat/attachments`,
  );
}

export async function uploadChatAttachment(
  projectId: string,
  file: File,
): Promise<ChatAttachment> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson<ChatAttachment>(
    `/api/projects/${encodeURIComponent(projectId)}/chat/attachments`,
    {
      method: "POST",
      body: formData,
    },
  );
}
