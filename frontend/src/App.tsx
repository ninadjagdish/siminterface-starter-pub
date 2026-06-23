import {
  memo,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  clearChatHistory,
  clearProjects,
  createProject,
  deleteProject,
  fetchChatAttachments,
  fetchChatTurns,
  fetchHealth,
  fetchProject,
  fetchProjects,
  fetchAISettings,
  fetchAIUsage,
  fetchRunResult,
  fetchRuns,
  fetchSafeConfig,
  inspectModel,
  resetAIUsage,
  runBaseline,
  runScenario,
  saveOpenAiKey,
  streamChatMessage,
  updateAISettings,
  updateDashboardConfig,
  uploadChatAttachment,
  type AIChatSettings,
  type AIUsageSnapshot,
  type ChatAttachment,
  type ChatTurn,
  type ToolCallRecord,
  type DashboardConfig,
  type Project,
  type RunResult,
  type SafeConfigResponse,
  uploadModel,
} from "./api";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./styles.css";

type ConnectionState = "checking" | "connected" | "disconnected";
type Screen = "setup" | "chooser" | "dashboard";
type ChartRow = Record<string, number | string | null>;
const DEFAULT_GRAPH_LIMIT = 6;
const DEFAULT_CONTROL_LIMIT = 12;
const COMPARISON_RUN_LIMIT = 7;
const MAX_CHART_POINTS = 700;
const GRAPH_CARD_WIDTH = 480;
const GRAPH_CARD_GAP = 12;
const GRAPH_CARD_PITCH = GRAPH_CARD_WIDTH + GRAPH_CARD_GAP;
const GRAPH_CARD_OVERSCAN = 2;
const CHAT_PANEL_MIN_WIDTH = 260;
const CHAT_PANEL_DEFAULT_WIDTH = 320;
const CHAT_PANEL_MAX_WIDTH = 720;
const DASHBOARD_MIN_WIDTH = 520;
const RUN_STYLES = [
  { strokeDasharray: undefined, strokeWidth: 3 },
  { strokeDasharray: "7 5", strokeWidth: 2 },
  { strokeDasharray: "14 6", strokeWidth: 2 },
  { strokeDasharray: "2 5", strokeWidth: 2 },
  { strokeDasharray: "10 4 2 4", strokeWidth: 2 },
  { strokeDasharray: "16 5 3 5", strokeWidth: 2 },
  { strokeDasharray: "5 4", strokeWidth: 2 },
];

const ICONS = {
  attach: "/icons/attach-document.svg",
  back: "/icons/back.svg",
  chat: "/icons/chat.svg",
  eraser: "/icons/eraser.svg",
  play: "/icons/play.svg",
  preferences: "/icons/preferences.svg",
  reset: "/icons/redo.svg",
  send: "/icons/up-arrow.svg",
};

const THINKING_WORDS = [
  "Accomplishing",
  "Actioning",
  "Actualizing",
  "Architecting",
  "Baking",
  "Beaming",
  "Beboppin'",
  "Befuddling",
  "Billowing",
  "Blanching",
  "Bloviating",
  "Boogieing",
  "Boondoggling",
  "Booping",
  "Bootstrapping",
  "Brewing",
  "Burrowing",
  "Calculating",
  "Canoodling",
  "Caramelizing",
  "Cascading",
  "Catapulting",
  "Cerebrating",
  "Channeling",
  "Channelling",
  "Choreographing",
  "Churning",
  "Clauding",
  "Coalescing",
  "Cogitating",
  "Combobulating",
  "Composing",
  "Computing",
  "Concocting",
  "Considering",
  "Contemplating",
  "Cooking",
  "Crafting",
  "Creating",
  "Crunching",
  "Crystallizing",
  "Cultivating",
  "Deciphering",
  "Deliberating",
  "Determining",
  "Dilly-dallying",
  "Discombobulating",
  "Doing",
  "Doodling",
  "Drizzling",
  "Ebbing",
  "Effecting",
  "Elucidating",
  "Embellishing",
  "Enchanting",
  "Envisioning",
  "Evaporating",
  "Fermenting",
  "Fiddle-faddling",
  "Finagling",
  "Flambeing",
  "Flibbertigibbeting",
  "Flowing",
  "Flummoxing",
  "Fluttering",
  "Forging",
  "Forming",
  "Frolicking",
  "Frosting",
  "Gallivanting",
  "Galloping",
  "Garnishing",
  "Generating",
  "Gesticulating",
  "Germinating",
  "Gitifying",
  "Grooving",
  "Gusting",
  "Harmonizing",
  "Hashing",
  "Hatching",
  "Herding",
  "Honking",
  "Hullaballooing",
  "Hyperspacing",
  "Ideating",
  "Imagining",
  "Improvising",
  "Incubating",
  "Inferring",
  "Infusing",
  "Ionizing",
  "Jitterbugging",
  "Julienning",
  "Kneading",
  "Leavening",
  "Levitating",
  "Lollygagging",
  "Manifesting",
  "Marinating",
  "Meandering",
  "Metamorphosing",
  "Misting",
  "Moonwalking",
  "Moseying",
  "Mulling",
  "Mustering",
  "Musing",
  "Nebulizing",
  "Nesting",
  "Newspapering",
  "Noodling",
  "Nucleating",
  "Orbiting",
  "Orchestrating",
  "Osmosing",
  "Perambulating",
  "Percolating",
  "Perusing",
  "Philosophising",
  "Photosynthesizing",
  "Pollinating",
  "Pondering",
  "Pontificating",
  "Pouncing",
  "Precipitating",
  "Prestidigitating",
  "Processing",
  "Proofing",
  "Propagating",
  "Puttering",
  "Puzzling",
  "Quantumizing",
  "Razzle-dazzling",
  "Razzmatazzing",
  "Recombobulating",
  "Reticulating",
  "Roosting",
  "Ruminating",
  "Sauteing",
  "Scampering",
  "Schlepping",
  "Scurrying",
  "Seasoning",
  "Shenaniganing",
  "Shimmying",
  "Simmering",
  "Skedaddling",
  "Sketching",
  "Slithering",
  "Smooshing",
  "Sock-hopping",
  "Spelunking",
  "Spinning",
  "Sprouting",
  "Stewing",
  "Sublimating",
  "Swirling",
  "Swooping",
  "Symbioting",
  "Synthesizing",
  "Tempering",
  "Thundering",
  "Tinkering",
  "Tomfoolering",
  "Topsy-turvying",
  "Transfiguring",
  "Transmuting",
  "Twisting",
  "Undulating",
  "Unfurling",
  "Unravelling",
  "Vibing",
  "Waddling",
  "Wandering",
  "Warping",
  "Whatchamacalliting",
  "Whirlpooling",
  "Whirring",
  "Whisking",
  "Wibbling",
  "Working",
  "Wrangling",
  "Zesting",
  "Zigzagging",
];

function projectNameFromFile(fileName: string) {
  const baseName = fileName
    .split(/[\\/]/)
    .pop()
    ?.replace(/\.(xmile|mdl)$/i, "")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();

  return baseName || "Untitled model";
}

function relativeTime(value: string) {
  const timestamp = new Date(value).getTime();
  const deltaSeconds = Math.max(1, Math.floor((Date.now() - timestamp) / 1000));
  const units: Array<[Intl.RelativeTimeFormatUnit, number]> = [
    ["year", 60 * 60 * 24 * 365],
    ["month", 60 * 60 * 24 * 30],
    ["week", 60 * 60 * 24 * 7],
    ["day", 60 * 60 * 24],
    ["hour", 60 * 60],
    ["minute", 60],
  ];
  const formatter = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

  for (const [unit, seconds] of units) {
    if (deltaSeconds >= seconds) {
      return formatter.format(-Math.floor(deltaSeconds / seconds), unit);
    }
  }

  return "just now";
}

function graphCandidates(project: Project | null) {
  return uniqueStrings(project?.model_summary.variables.map((variable) => variable.name) ?? []);
}

function chartColor(index: number) {
  const colors = ["#23706f", "#9a5b34", "#34699a", "#7a5a9a", "#5f7f3d", "#9a3f5d", "#4d6f9f"];
  return colors[index % colors.length];
}

function uniqueNumericInputs(project: Project | null) {
  const variables = project?.model_summary.variables ?? [];
  const seen = new Set<string>();
  return variables.filter((variable) => {
    if (
      seen.has(variable.name) ||
      !variable.can_override ||
      typeof variable.default_value !== "number"
    ) {
      return false;
    }
    seen.add(variable.name);
    return true;
  });
}

function uniqueStrings(values: string[]) {
  return Array.from(new Set(values));
}

function reorderItems(items: string[], draggedItem: string, targetItem: string) {
  if (draggedItem === targetItem) return items;
  if (!items.includes(draggedItem) || !items.includes(targetItem)) return items;
  const nextItems = items.filter((item) => item !== draggedItem);
  const targetIndex = nextItems.indexOf(targetItem);
  if (targetIndex === -1) return items;
  nextItems.splice(targetIndex, 0, draggedItem);
  return nextItems;
}

function runLabel(index: number) {
  return `R${index + 1}`;
}

function formatCompactNumber(value: number, suffix = "") {
  return `${new Intl.NumberFormat(undefined, {
    maximumFractionDigits: 2,
  }).format(value)}${suffix}`;
}

export function formatChartValue(value: unknown) {
  if (typeof value !== "number") return String(value ?? "");
  if (!Number.isFinite(value)) return String(value);

  const absoluteValue = Math.abs(value);
  if (absoluteValue >= 999_500) return formatCompactNumber(value / 1_000_000, "M");
  if (absoluteValue >= 999.5) return formatCompactNumber(value / 1_000, "K");
  if (absoluteValue === 0 || absoluteValue >= 0.01) return formatCompactNumber(value);
  if (absoluteValue < 0.000001) return value.toExponential(2);

  return new Intl.NumberFormat(undefined, {
    maximumFractionDigits: 6,
  }).format(value);
}

function cappedRuns(runs: RunResult[]) {
  return runs.slice(-COMPARISON_RUN_LIMIT);
}

function controlValueFromConfig(
  control: DashboardConfig["input_controls"][number] | undefined,
  fallback: number | string | boolean | null | undefined,
) {
  const value = control?.current_value ?? fallback ?? "";
  return typeof value === "number" || typeof value === "string" ? String(value) : "";
}

function numericControlValue(value: string | number | boolean | null | undefined) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string") {
    if (!value.trim()) return null;
    const numericValue = Number(value);
    return Number.isFinite(numericValue) ? numericValue : null;
  }
  return null;
}

function effectiveRunControls(
  controls: DashboardConfig["run_controls"] | undefined,
  fallbackControls: DashboardConfig["run_controls"] | undefined = {},
) {
  const timeStep = controls?.time_step ?? fallbackControls?.time_step ?? null;
  const saveper = controls?.saveper ?? fallbackControls?.saveper ?? timeStep;

  return {
    initial_time: controls?.initial_time ?? fallbackControls?.initial_time ?? 0,
    final_time: controls?.final_time ?? fallbackControls?.final_time ?? null,
    time_step: timeStep,
    saveper,
    return_columns: controls?.return_columns ?? fallbackControls?.return_columns ?? [],
  };
}

function controlValuesFromProject(project: Project | null) {
  const values: Record<string, string> = {};
  const controlsByName = new Map(
    project?.dashboard_config.input_controls.map((control) => [control.variable, control]) ?? [],
  );
  uniqueNumericInputs(project).forEach((variable) => {
    values[variable.name] = controlValueFromConfig(
      controlsByName.get(variable.name),
      variable.default_value,
    );
  });
  return values;
}

function comparisonChartData(runs: RunResult[], column: string) {
  const rowsByTime = new Map<string, Record<string, number | string | null>>();
  runs.forEach((run, runIndex) => {
    const label = runLabel(runIndex);
    run.data.forEach((row) => {
      const time = row.time;
      if (time === undefined || time === null) return;
      const key = String(time);
      const chartRow = rowsByTime.get(key) ?? { time };
      chartRow[label] = row[column] ?? null;
      rowsByTime.set(key, chartRow);
    });
  });

  return Array.from(rowsByTime.values()).sort((left, right) => {
    const leftTime = Number(left.time);
    const rightTime = Number(right.time);
    if (Number.isFinite(leftTime) && Number.isFinite(rightTime)) {
      return leftTime - rightTime;
    }
    return String(left.time).localeCompare(String(right.time));
  });
}

function downsampleChartData(rows: ChartRow[], maxPoints = MAX_CHART_POINTS) {
  if (rows.length <= maxPoints) return rows;
  if (maxPoints < 3) return rows.slice(0, maxPoints);

  const sampled: ChartRow[] = [];
  const lastIndex = rows.length - 1;

  for (let index = 0; index < maxPoints; index += 1) {
    const sourceIndex = Math.round((index / (maxPoints - 1)) * lastIndex);
    const row = rows[sourceIndex];
    if (sampled[sampled.length - 1] !== row) {
      sampled.push(row);
    }
  }

  return sampled;
}

const GraphCard = memo(function GraphCard({
  column,
  data,
  runs,
  onReorder,
}: {
  column: string;
  data: ChartRow[];
  runs: RunResult[];
  onReorder: (draggedGraph: string, targetGraph: string) => void;
}) {
  return (
    <article className="graph-card">
      <header
        className="graph-card-header"
        draggable
        onDragStart={(event) => {
          event.dataTransfer.effectAllowed = "move";
          event.dataTransfer.setData("text/plain", column);
        }}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          onReorder(event.dataTransfer.getData("text/plain"), column);
        }}
        title="Drag to reorder"
      >
        <h3>{column}</h3>
      </header>
      {runs.length ? (
        <div className="graph-card-body">
          <div className="graph-card-chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data}>
                <CartesianGrid stroke="#d9e0e8" strokeDasharray="3 3" />
                <XAxis dataKey="time" />
                <YAxis />
                <Tooltip formatter={(value) => formatChartValue(value)} />
                {runs.map((run, runIndex) => {
                  const style = RUN_STYLES[runIndex] ?? RUN_STYLES[0];
                  const label = runLabel(runIndex);
                  return (
                    <Line
                      dataKey={label}
                      dot={false}
                      isAnimationActive={false}
                      key={`${run.run.id}-${column}`}
                      name={label}
                      stroke={chartColor(runIndex)}
                      strokeDasharray={style.strokeDasharray}
                      strokeWidth={style.strokeWidth}
                      type="monotone"
                    />
                  );
                })}
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="run-legend" aria-label={`${column} run legend`}>
            {runs.map((run, runIndex) => {
              const style = RUN_STYLES[runIndex] ?? RUN_STYLES[0];
              return (
                <span className="run-legend-item" key={run.run.id}>
                  <span
                    className="run-legend-line"
                    style={{
                      borderTopColor: chartColor(runIndex),
                      borderTopStyle: style.strokeDasharray ? "dashed" : "solid",
                      borderTopWidth: `${style.strokeWidth}px`,
                    }}
                  />
                  {runLabel(runIndex)}
                </span>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="graph-card-empty">No run data</div>
      )}
    </article>
  );
});

function inputControlsFromVariables(
  project: Project | null,
  variableNames: string[],
  currentValues: Record<string, string> = {},
) {
  const variablesByName = new Map(
    uniqueNumericInputs(project).map((variable) => [variable.name, variable]),
  );
  return variableNames
    .map((variableName) => variablesByName.get(variableName))
    .filter((variable): variable is NonNullable<typeof variable> => Boolean(variable))
    .map((variable) => ({
      variable: variable.name,
      label: variable.name,
      control_type: "number" as const,
      default_value: variable.default_value ?? null,
      current_value: numericControlValue(
        currentValues[variable.name] ?? variable.default_value,
      ),
      min_value: null,
      max_value: null,
      step: null,
      options: [],
    }));
}

function defaultDashboardConfig(project: Project): DashboardConfig {
  const graphVariables = graphCandidates(project).slice(0, DEFAULT_GRAPH_LIMIT);
  const controlVariables = uniqueNumericInputs(project)
    .slice(0, DEFAULT_CONTROL_LIMIT)
    .map((variable) => variable.name);
  return {
    initialized: true,
    graph_variables: graphVariables,
    input_controls: inputControlsFromVariables(project, controlVariables),
    run_controls: project.model_summary.run_controls ?? {},
  };
}

function SimulationControlsForm({
  defaultRunControls,
  runControls,
  onCancel,
  onSave,
}: {
  defaultRunControls: DashboardConfig["run_controls"];
  runControls: DashboardConfig["run_controls"];
  onCancel: () => void;
  onSave: (runControls: DashboardConfig["run_controls"]) => void;
}) {
  function valuesFromRunControls(controls: DashboardConfig["run_controls"]) {
    return {
      initial_time:
        typeof controls.initial_time === "number" ? String(controls.initial_time) : "",
      final_time:
        typeof controls.final_time === "number" ? String(controls.final_time) : "",
      time_step:
        typeof controls.time_step === "number" ? String(controls.time_step) : "",
      saveper: typeof controls.saveper === "number" ? String(controls.saveper) : "",
    };
  }

  const effectiveControls = effectiveRunControls(runControls, defaultRunControls);
  const [values, setValues] = useState(() => valuesFromRunControls(effectiveControls));

  function updateValue(field: keyof typeof values, value: string) {
    setValues((currentValues) => ({
      ...currentValues,
      [field]: value,
    }));
  }

  return (
    <form
      className="simulation-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSave({
          ...effectiveControls,
          initial_time: numericControlValue(values.initial_time),
          final_time: numericControlValue(values.final_time),
          time_step: numericControlValue(values.time_step),
          saveper: numericControlValue(values.saveper),
        });
      }}
    >
      <label>
        <span>Integration method</span>
        <input value="Euler" disabled />
      </label>
      <label>
        <span>Start time</span>
        <input
          type="number"
          value={values.initial_time}
          onChange={(event) => updateValue("initial_time", event.target.value)}
        />
      </label>
      <label>
        <span>Stop time</span>
        <input
          type="number"
          value={values.final_time}
          onChange={(event) => updateValue("final_time", event.target.value)}
        />
      </label>
      <label>
        <span>Time step</span>
        <input
          type="number"
          value={values.time_step}
          onChange={(event) => updateValue("time_step", event.target.value)}
        />
      </label>
      <label>
        <span>Save every</span>
        <input
          type="number"
          value={values.saveper}
          onChange={(event) => updateValue("saveper", event.target.value)}
        />
      </label>
      <div className="button-row">
        <button
          type="button"
          onClick={() =>
            setValues(
              valuesFromRunControls(
                effectiveRunControls(defaultRunControls, defaultRunControls),
              ),
            )
          }
        >
          Reset
        </button>
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
        <button type="submit">Save</button>
      </div>
    </form>
  );
}

const AI_SETTING_TOOLTIPS: Record<keyof AIChatSettings, string> = {
  include_model_variables:
    "Sends variable names, kinds, units, defaults, and whether each variable can be overridden.",
  include_equations:
    "Adds model equations to variable context. Useful for structure questions, but increases input tokens.",
  include_documentation:
    "Adds variable documentation/comments when available.",
  include_dashboard_state:
    "Sends visible graphs, visible controls, current input values, and run controls.",
  include_project_counts:
    "Sends counts of saved runs, scenarios, comparisons, and sensitivity tests in this project.",
  include_recent_run_summaries:
    "Sends compact metadata and summary stats for the most recent saved runs.",
  recent_run_limit:
    "Maximum number of recent run summaries to include in default AI context.",
  include_visible_graph_samples:
    "Sends evenly sampled points from currently visible graph variables instead of full time-series data.",
  graph_sample_points_per_series:
    "Maximum number of sampled points per graphed variable/run sent to the assistant.",
  include_full_time_series:
    "Sends full time-series rows to the assistant. This can be very expensive and is off by default.",
  max_tool_output_chars:
    "Hard character cap for any tool result sent back to the model.",
  max_agent_loops:
    "Maximum number of model-tool cycles for one chat message.",
  max_tool_calls_per_turn:
    "Maximum total tool calls allowed for one chat message.",
  allow_cross_turn_response_chaining:
    "Lets OpenAI carry hidden response context across turns. More conversational, but can greatly increase input tokens.",
  reasoning_effort:
    "OpenAI reasoning effort for assistant responses. Low is cheaper and is the default.",
};

function SettingTooltip({ setting }: { setting: keyof AIChatSettings }) {
  return (
    <span className="setting-tooltip" title={AI_SETTING_TOOLTIPS[setting]}>
      ?
    </span>
  );
}

function IconButton({
  icon,
  label,
  tooltip = label,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon: keyof typeof ICONS;
  label: string;
  tooltip?: string;
}) {
  return (
    <button
      {...props}
      aria-label={label}
      className={`icon-button icon-button--asset${className ? ` ${className}` : ""}`}
      title={tooltip}
    >
      <img src={ICONS[icon]} alt="" aria-hidden="true" />
    </button>
  );
}

function ChatMessageContent({ message }: { message: ChatTurn }) {
  if (message.role !== "assistant") {
    return <div>{message.content}</div>;
  }
  return (
    <div className="chat-markdown">
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          table({ children }) {
            return (
              <div className="chat-markdown-table-scroll">
                <table>{children}</table>
              </div>
            );
          },
        }}
      >
        {message.content}
      </Markdown>
    </div>
  );
}

function formatTokenCount(value: number | undefined) {
  const count = value ?? 0;
  if (count >= 1_000_000) return `${(count / 1_000_000).toFixed(2)}M`;
  if (count >= 1_000) return `${(count / 1_000).toFixed(1)}k`;
  return String(count);
}

export default function App() {
  const [connection, setConnection] = useState<ConnectionState>("checking");
  const [config, setConfig] = useState<SafeConfigResponse | null>(null);
  const [aiSettings, setAiSettings] = useState<AIChatSettings | null>(null);
  const [aiSettingsDraft, setAiSettingsDraft] = useState<AIChatSettings | null>(null);
  const [aiSettingsStatus, setAiSettingsStatus] = useState("");
  const [aiSettingsModalOpen, setAiSettingsModalOpen] = useState(false);
  const [aiUsage, setAiUsage] = useState<AIUsageSnapshot | null>(null);
  const [screen, setScreen] = useState<Screen>("setup");
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [setupStatus, setSetupStatus] = useState("Checking local backend...");
  const [setupError, setSetupError] = useState<string | null>(null);
  const [chooserStatus, setChooserStatus] = useState("Drop or choose a model file");
  const [chooserError, setChooserError] = useState<string | null>(null);
  const [dashboardStatus, setDashboardStatus] = useState("Preparing dashboard...");
  const [dashboardError, setDashboardError] = useState<string | null>(null);
  const [runHistory, setRunHistory] = useState<RunResult[]>([]);
  const [configOverlay, setConfigOverlay] = useState<
    "graphs" | "controls" | "simulation" | null
  >(null);
  const [draftGraphColumns, setDraftGraphColumns] = useState<string[]>([]);
  const [draftControlColumns, setDraftControlColumns] = useState<string[]>([]);
  const [graphStripMetrics, setGraphStripMetrics] = useState({
    scrollLeft: 0,
    width: GRAPH_CARD_PITCH * 2,
  });
  const [chatDraft, setChatDraft] = useState("");
  const [chatMessages, setChatMessages] = useState<ChatTurn[]>([]);
  const [chatAttachments, setChatAttachments] = useState<ChatAttachment[]>([]);
  const [pendingAttachmentIds, setPendingAttachmentIds] = useState<string[]>([]);
  const [chatPending, setChatPending] = useState(false);
  const [chatStreamingStarted, setChatStreamingStarted] = useState(false);
  const [chatThinkingLabel, setChatThinkingLabel] = useState("Thinking");
  const [chatError, setChatError] = useState<string | null>(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatPanelWidth, setChatPanelWidth] = useState(CHAT_PANEL_DEFAULT_WIDTH);
  const [chatPanelResizing, setChatPanelResizing] = useState(false);
  const [controlValues, setControlValues] = useState<Record<string, string>>({});
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);
  const modelFileInputRef = useRef<HTMLInputElement | null>(null);
  const chatFileInputRef = useRef<HTMLInputElement | null>(null);
  const chatTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const graphStripRef = useRef<HTMLDivElement | null>(null);
  const dashboardViewRef = useRef<HTMLElement | null>(null);
  const chartDataCacheRef = useRef(new Map<string, ChartRow[]>());

  useEffect(() => {
    let cancelled = false;

    async function loadStatus() {
      try {
        const [health, safeConfig, projectList] = await Promise.all([
          fetchHealth(),
          fetchSafeConfig(),
          fetchProjects(),
        ]);
        const nextAISettings = await fetchAISettings().catch(() => null);
        if (cancelled) return;
        setConnection(health.status === "ok" ? "connected" : "disconnected");
        setConfig(safeConfig);
        setAiSettings(nextAISettings);
        setAiSettingsDraft(nextAISettings);
        setProjects(projectList);
        setSetupStatus(
          safeConfig.hasOpenAiApiKey
            ? "OpenAI key configured"
            : "OpenAI key required",
        );
        setScreen(safeConfig.hasOpenAiApiKey ? "chooser" : "setup");
      } catch {
        if (cancelled) return;
        setConnection("disconnected");
        setConfig(null);
        setSetupStatus("Backend is not reachable");
        setSetupError("Start the backend server, then refresh this page.");
      }
    }

    void loadStatus();

    return () => {
      cancelled = true;
    };
  }, []);

  const inputVariables = uniqueNumericInputs(activeProject);
  const availableGraphColumns = useMemo(
    () => graphCandidates(activeProject),
    [activeProject],
  );
  const graphColumns = useMemo(
    () => uniqueStrings(activeProject?.dashboard_config.graph_variables ?? []),
    [activeProject?.dashboard_config.graph_variables],
  );
  const inputVariablesByName = useMemo(
    () => new Map(inputVariables.map((variable) => [variable.name, variable])),
    [inputVariables],
  );
  const visibleInputs =
    activeProject?.dashboard_config.input_controls
      .map((control) => inputVariablesByName.get(control.variable))
      .filter((variable): variable is NonNullable<typeof variable> => Boolean(variable)) ??
    [];
  const visibleRuns = useMemo(() => cappedRuns(runHistory), [runHistory]);
  const visibleRunSignature = useMemo(
    () => visibleRuns.map((run) => `${run.run.id}:${run.data.length}`).join("|"),
    [visibleRuns],
  );
  const chartDataByColumn = useMemo(
    () => {
      const cache = chartDataCacheRef.current;
      const nextData = new Map<string, ChartRow[]>();

      graphColumns.forEach((column) => {
        const cacheKey = `${visibleRunSignature}::${column}`;
        let chartData = cache.get(cacheKey);
        if (!chartData) {
          chartData = downsampleChartData(comparisonChartData(visibleRuns, column));
          cache.set(cacheKey, chartData);
        }
        nextData.set(column, chartData);
      });

      if (cache.size > 160) {
        const activeKeys = new Set(
          graphColumns.map((column) => `${visibleRunSignature}::${column}`),
        );
        for (const key of cache.keys()) {
          if (!activeKeys.has(key)) cache.delete(key);
        }
      }

      return nextData;
    },
    [graphColumns, visibleRuns, visibleRunSignature],
  );
  const visibleGraphRange = useMemo(() => {
    const maxFirstVisible = Math.max(0, graphColumns.length - 1);
    const firstVisible = Math.min(
      maxFirstVisible,
      Math.max(
      0,
      Math.floor(graphStripMetrics.scrollLeft / GRAPH_CARD_PITCH) - GRAPH_CARD_OVERSCAN,
      ),
    );
    const visibleCount =
      Math.ceil(graphStripMetrics.width / GRAPH_CARD_PITCH) + GRAPH_CARD_OVERSCAN * 2;
    const lastVisible = Math.min(graphColumns.length, firstVisible + visibleCount);
    return { firstVisible, lastVisible };
  }, [graphColumns.length, graphStripMetrics]);
  const renderedGraphColumns = graphColumns.slice(
    visibleGraphRange.firstVisible,
    visibleGraphRange.lastVisible,
  );

  useEffect(() => {
    setControlValues(controlValuesFromProject(activeProject));
  }, [activeProject]);

  useEffect(() => {
    const element = graphStripRef.current;
    if (!element) return;
    const graphStripElement = element;

    function updateMetrics() {
      setGraphStripMetrics({
        scrollLeft: graphStripElement.scrollLeft,
        width: graphStripElement.clientWidth || GRAPH_CARD_PITCH * 2,
      });
    }

    updateMetrics();
    if (typeof ResizeObserver === "undefined") return undefined;

    const resizeObserver = new ResizeObserver(updateMetrics);
    resizeObserver.observe(graphStripElement);
    return () => resizeObserver.disconnect();
  }, [screen, activeProject?.id]);

  useEffect(() => {
    const textarea = chatTextareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`;
  }, [chatDraft]);

  useEffect(() => {
    if (!chatPending || chatStreamingStarted) {
      setChatThinkingLabel("Thinking");
      return undefined;
    }

    setChatThinkingLabel("Thinking");
    const timeoutId = window.setTimeout(
      () => {
        const word =
          THINKING_WORDS[Math.floor(Math.random() * THINKING_WORDS.length)] ??
          "Working";
        setChatThinkingLabel(word);
      },
      3000 + Math.floor(Math.random() * 2000),
    );

    return () => window.clearTimeout(timeoutId);
  }, [chatPending, chatStreamingStarted]);

  async function refreshProjects() {
    const projectList = await fetchProjects();
    setProjects(projectList);
    return projectList;
  }

  function storeProject(project: Project) {
    setActiveProject(project);
    setProjects((currentProjects) =>
      currentProjects.map((candidate) =>
        candidate.id === project.id ? project : candidate,
      ),
    );
  }

  async function refreshActiveProject(projectId: string) {
    const project = await fetchProject(projectId);
    storeProject(project);
    return project;
  }

  async function refreshRunHistory(projectId: string) {
    const runSummaries = await fetchRuns(projectId);
    const selectedRuns = runSummaries.slice(0, COMPARISON_RUN_LIMIT).reverse();
    const results = await Promise.all(
      selectedRuns.map((run) => fetchRunResult(projectId, run.id)),
    );
    setRunHistory(cappedRuns(results));
    return results;
  }

  async function refreshChatState(projectId: string) {
    const [turns, attachments, usage] = await Promise.all([
      fetchChatTurns(projectId),
      fetchChatAttachments(projectId),
      fetchAIUsage(projectId).catch(() => null),
    ]);
    setChatMessages(turns);
    setChatAttachments(attachments);
    setAiUsage(usage);
  }

  function chatAttachmentById(attachmentId: string) {
    return chatAttachments.find((attachment) => attachment.id === attachmentId);
  }

  function toolCallLabel(toolName: string) {
    return toolName.replace(/_/g, " ");
  }

  function toolCallSummary(turn: ChatTurn) {
    if (!turn.tool_calls.length) return null;
    return turn.tool_calls
      .map((call) => {
        const status = call.status === "complete" ? "Ran" : "Issue with";
        return `${status} ${toolCallLabel(call.name)}`;
      })
      .join(" · ");
  }

  function appendRunFromToolCall(call: ToolCallRecord) {
    const runId = (call.result?.result?.run_result as { run?: { id?: string } } | undefined)
      ?.run?.id;
    if (!activeProject || !runId) return;
    void fetchRunResult(activeProject.id, runId)
      .then((result) => {
        setRunHistory((currentRuns) => {
          if (currentRuns.some((run) => run.run.id === result.run.id)) {
            return currentRuns;
          }
          return cappedRuns([...currentRuns, result]);
        });
      })
      .catch(() => undefined);
  }

  async function handleClearChatHistory() {
    if (!activeProject) return;
    setChatError(null);
    try {
      await clearChatHistory(activeProject.id);
      setChatMessages([]);
      setPendingAttachmentIds([]);
      storeProject({ ...activeProject, active_response_id: null });
    } catch {
      setChatError("Could not start a new chat.");
    }
  }

  function updateAISettingsDraft(patch: Partial<AIChatSettings>) {
    setAiSettingsDraft((current) => (current ? { ...current, ...patch } : current));
    setAiSettingsStatus("");
  }

  function boundedNumber(value: string, minimum: number, maximum: number) {
    const parsed = Number(value);
    if (!Number.isFinite(parsed)) return minimum;
    return Math.max(minimum, Math.min(maximum, Math.round(parsed)));
  }

  async function handleSaveAISettings() {
    if (!aiSettingsDraft) return;
    setAiSettingsStatus("Saving AI settings...");
    try {
      const savedSettings = await updateAISettings(aiSettingsDraft);
      setAiSettings(savedSettings);
      setAiSettingsDraft(savedSettings);
      setAiSettingsStatus("AI settings saved");
    } catch {
      setAiSettingsStatus("Could not save AI settings");
    }
  }

  async function handleResetAIUsage() {
    if (!activeProject) return;
    setAiSettingsStatus("Resetting AI usage...");
    try {
      const nextUsage = await resetAIUsage(activeProject.id);
      setAiUsage(nextUsage);
      setAiSettingsStatus("AI usage reset");
    } catch {
      setAiSettingsStatus("Could not reset AI usage");
    }
  }

  async function handleUploadChatAttachment(file: File | null) {
    if (!activeProject || !file) return;
    setChatError(null);
    try {
      const attachment = await uploadChatAttachment(activeProject.id, file);
      setChatAttachments((currentAttachments) => [...currentAttachments, attachment]);
      setPendingAttachmentIds((currentIds) => [...currentIds, attachment.id]);
    } catch {
      setChatError("Only PDF attachments are supported.");
    } finally {
      if (chatFileInputRef.current) {
        chatFileInputRef.current.value = "";
      }
    }
  }

  async function handleSendChatMessage() {
    if (!activeProject || chatPending) return;
    const content = chatDraft.trim();
    if (!content) return;

    const projectId = activeProject.id;
    const selectedAttachmentIds = pendingAttachmentIds;
    const selectedAttachments = selectedAttachmentIds
      .map((attachmentId) => chatAttachmentById(attachmentId))
      .filter((attachment): attachment is ChatAttachment => Boolean(attachment));
    const localUserId = `local-user-${Date.now()}`;
    const localAssistantId = `local-assistant-${Date.now()}`;

    setChatPending(true);
    setChatStreamingStarted(false);
    setChatError(null);
    setChatDraft("");
    setPendingAttachmentIds([]);
    setChatMessages((currentMessages) => [
      ...currentMessages,
      {
        id: localUserId,
        role: "user",
        content,
        created_at: new Date().toISOString(),
        tool_calls: [],
        attachments: selectedAttachments,
      },
    ]);
    let streamErrorMessage = "The assistant could not complete that request.";
    try {
      let draftCreated = false;
      let finalDelta = "";
      await streamChatMessage(
        projectId,
        content,
        selectedAttachmentIds,
        (event) => {
          if (event.type === "user_turn_created") {
            setChatMessages((currentMessages) =>
              currentMessages.map((message) =>
                message.id === localUserId ? event.turn : message,
              ),
            );
          } else if (event.type === "tool_started") {
            return;
          } else if (event.type === "tool_finished") {
            appendRunFromToolCall(event.call as ToolCallRecord);
            setChatMessages((currentMessages) =>
              currentMessages.map((message) =>
                message.id === localAssistantId
                  ? {
                      ...message,
                      tool_calls: [
                        ...message.tool_calls,
                        event.call as ToolCallRecord,
                      ],
                    }
                  : message,
              ),
            );
          } else if (event.type === "usage_updated") {
            setAiUsage(event.usage);
          } else if (event.type === "assistant_delta") {
            finalDelta += event.delta;
            const nextContent = finalDelta;
            if (!draftCreated) {
              draftCreated = true;
              setChatStreamingStarted(true);
              setChatMessages((currentMessages) => [
                ...currentMessages,
                {
                  id: localAssistantId,
                  role: "assistant",
                  content: nextContent,
                  created_at: new Date().toISOString(),
                  tool_calls: [],
                  attachments: [],
                },
              ]);
            } else {
              setChatMessages((currentMessages) =>
                currentMessages.map((message) =>
                  message.id === localAssistantId
                    ? { ...message, content: nextContent }
                    : message,
                ),
              );
            }
          } else if (event.type === "assistant_done") {
            setChatMessages(event.turns);
            storeProject(event.project);
            if (event.usage) {
              setAiUsage(event.usage);
            }
            if (
              event.ui_updates.some((update) =>
                ["project", "dashboard_config"].includes(update),
              )
            ) {
              void refreshActiveProject(projectId);
            }
            if (event.ui_updates.includes("graph_data")) {
              setRunHistory([]);
            }
            if (
              event.ui_updates.some((update) =>
                ["runs", "run_result"].includes(update),
              )
              && !event.ui_updates.includes("run_result")
            ) {
              void refreshRunHistory(projectId);
            }
            setDashboardStatus("Assistant response complete");
          } else if (event.type === "error") {
            streamErrorMessage = event.message;
            throw new Error(event.message);
          }
        },
      );
    } catch {
      setChatError(streamErrorMessage);
    } finally {
      setChatPending(false);
      setChatStreamingStarted(false);
    }
  }

  async function handleSaveApiKey(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = apiKey.trim();
    if (!key) return;

    setSetupError(null);
    setSetupStatus("Saving OpenAI key...");

    try {
      const nextConfig = await saveOpenAiKey(key);
      setConfig(nextConfig);
      setApiKey("");
      setSetupStatus("OpenAI key configured");
      setScreen("chooser");
    } catch {
      setSetupStatus("OpenAI key was not saved");
      setSetupError("Check the key and try again.");
    }
  }

  async function prepareDashboard(project: Project, options?: { runBaselineNow?: boolean }) {
    setActiveProject(project);
    setScreen("dashboard");
    setDashboardError(null);
    setRunHistory([]);
    setChatMessages([]);
    setChatAttachments([]);
    setPendingAttachmentIds([]);
    setChatError(null);

    let readyProject = project;

    if (project.model_file && project.model_summary.import_status === "not_attempted") {
      setDashboardStatus("Inspecting model...");
      try {
        readyProject = await inspectModel(project.id);
        setActiveProject(readyProject);
        setProjects((currentProjects) =>
          currentProjects.map((candidate) =>
            candidate.id === readyProject.id ? readyProject : candidate,
          ),
        );
      } catch {
        setDashboardStatus("Model inspection failed");
        setDashboardError("The model loaded, but inspection did not complete.");
        return;
      }
    }

    if (
      readyProject.model_summary.variables.length &&
      !readyProject.dashboard_config.initialized
    ) {
      const initializedConfig = defaultDashboardConfig(readyProject);
      readyProject = await updateDashboardConfig(readyProject.id, initializedConfig);
      setActiveProject(readyProject);
      setProjects((currentProjects) =>
        currentProjects.map((candidate) =>
          candidate.id === readyProject.id ? readyProject : candidate,
        ),
      );
    }

    if (options?.runBaselineNow && readyProject.model_file) {
      setDashboardStatus("Running baseline...");
      try {
        const result = await runBaseline(readyProject.id);
        setRunHistory(cappedRuns([result]));
        setDashboardStatus(`Baseline complete: ${result.run.summary.row_count} rows`);
        void refreshProjects();
        void refreshChatState(readyProject.id).catch(() => undefined);
      } catch {
        setDashboardStatus("Dashboard ready");
        setDashboardError("The model was inspected, but the baseline run failed.");
      }
      return;
    }

    setDashboardStatus(
      readyProject.model_summary.variables.length
        ? `Dashboard ready: ${readyProject.model_summary.variables.length} variables`
        : "Dashboard ready",
    );
    void refreshChatState(readyProject.id).catch(() => undefined);
  }

  async function handleOpenProject(projectId: string) {
    setChooserError(null);
    setChooserStatus("Opening project...");

    try {
      const project = await fetchProject(projectId);
      await clearChatHistory(project.id);
      await refreshProjects();
      setChooserStatus(`Opened ${project.name}`);
      await prepareDashboard(
        { ...project, active_response_id: null },
        { runBaselineNow: true },
      );
    } catch {
      setChooserStatus("Project was not opened");
      setChooserError("Could not open the project.");
    }
  }

  async function uploadSelectedModel(file: File) {
    setChooserError(null);
    setDashboardError(null);
    setChooserStatus(`Creating ${projectNameFromFile(file.name)}...`);

    try {
      const project = await createProject(projectNameFromFile(file.name));
      setProjects((currentProjects) => [project, ...currentProjects]);
      setChooserStatus(`Uploading ${file.name}...`);
      const uploadedProject = await uploadModel(project.id, file);
      if (modelFileInputRef.current) {
        modelFileInputRef.current.value = "";
      }
      setProjects((currentProjects) =>
        currentProjects.map((candidate) =>
          candidate.id === uploadedProject.id ? uploadedProject : candidate,
        ),
      );
      await prepareDashboard(uploadedProject, { runBaselineNow: true });
    } catch {
      setChooserStatus("Model was not loaded");
      setChooserError("Drop or choose a non-empty .xmile or .mdl file.");
    }
  }

  async function handleDeleteProject(projectId: string) {
    setChooserError(null);
    try {
      await deleteProject(projectId);
      setProjects((currentProjects) =>
        currentProjects.filter((project) => project.id !== projectId),
      );
      if (activeProject?.id === projectId) {
        setActiveProject(null);
        setScreen("chooser");
      }
    } catch {
      setChooserError("Could not delete that project.");
    }
  }

  async function handleClearProjects() {
    setChooserError(null);
    try {
      await clearProjects();
      setProjects([]);
      setActiveProject(null);
      setRunHistory([]);
      setConfirmClearOpen(false);
      setScreen("chooser");
    } catch {
      setChooserError("Could not clear projects.");
    }
  }

  function dashboardConfigWithControlValues(
    project: Project,
    values: Record<string, string>,
  ): DashboardConfig {
    const inputControls = project.dashboard_config.input_controls.map((control) => {
      const variable = inputVariablesByName.get(control.variable);
      const rawValue = values[control.variable] ?? "";
      const numericValue = numericControlValue(rawValue);
      return {
        ...control,
        current_value: numericValue,
        default_value: control.default_value ?? variable?.default_value ?? null,
      };
    });

    return {
      ...project.dashboard_config,
      initialized: true,
      input_controls: inputControls,
    };
  }

  function scenarioOverridesFromControls(values: Record<string, string>) {
    const params: Record<string, number> = {};
    const initialCondition: Record<string, number> = {};
    visibleInputs.forEach((variable) => {
      const rawValue = values[variable.name] ?? "";
      const numericValue = numericControlValue(rawValue);
      if (numericValue === null) return;
      if (variable.kind === "stock") {
        initialCondition[variable.name] = numericValue;
      } else {
        params[variable.name] = numericValue;
      }
    });
    return {
      params,
      initialCondition: Object.keys(initialCondition).length ? initialCondition : null,
    };
  }

  async function handleRunScenario() {
    if (!activeProject?.model_file) return;
    setDashboardError(null);
    setDashboardStatus("Running scenario...");

    try {
      const updatedProject = await saveDashboardConfig(
        dashboardConfigWithControlValues(activeProject, controlValues),
      );
      const { params, initialCondition } = scenarioOverridesFromControls(
        controlValues,
      );
      const result = await runScenario(updatedProject.id, {
        name: `Scenario ${Math.min(runHistory.length + 1, COMPARISON_RUN_LIMIT)}`,
        params,
        initial_condition: initialCondition,
        run_controls: updatedProject.dashboard_config.run_controls,
        initiated_by: "user",
      });
      setRunHistory((currentRuns) => cappedRuns([...currentRuns, result]));
      setDashboardStatus(`Scenario complete: ${result.run.summary.row_count} rows`);
      void refreshProjects();
    } catch {
      setDashboardStatus("Scenario run failed");
      setDashboardError("Could not run this model with PySD.");
    }
  }

  async function saveDashboardConfig(dashboardConfig: DashboardConfig) {
    if (!activeProject) throw new Error("No active project.");
    const updatedProject = await updateDashboardConfig(activeProject.id, dashboardConfig);
    setActiveProject(updatedProject);
    setProjects((currentProjects) =>
      currentProjects.map((project) =>
        project.id === updatedProject.id ? updatedProject : project,
      ),
    );
    return updatedProject;
  }

  function updateGraphSelection(graphVariables: string[]) {
    if (!activeProject) return;
    void saveDashboardConfig({
      ...activeProject.dashboard_config,
      initialized: true,
      graph_variables: uniqueStrings(graphVariables),
    });
  }

  function updateControlSelection(variableNames: string[]) {
    if (!activeProject) return;
    void saveDashboardConfig({
      ...activeProject.dashboard_config,
      initialized: true,
      input_controls: inputControlsFromVariables(
        activeProject,
        variableNames,
        controlValues,
      ),
    });
  }

  function openConfigOverlay(nextOverlay: "graphs" | "controls" | "simulation") {
    if (nextOverlay === "graphs") {
      setDraftGraphColumns(graphColumns);
    } else if (nextOverlay === "controls") {
      setDraftControlColumns(
        activeProject?.dashboard_config.input_controls.map((control) => control.variable) ??
          [],
      );
    }
    setConfigOverlay(nextOverlay);
  }

  function toggleDraftGraph(column: string) {
    setDraftGraphColumns((currentColumns) =>
      currentColumns.includes(column)
        ? currentColumns.filter((candidate) => candidate !== column)
        : [...currentColumns, column],
    );
  }

  function toggleDraftControl(variableName: string) {
    setDraftControlColumns((currentVariables) =>
      currentVariables.includes(variableName)
        ? currentVariables.filter((candidate) => candidate !== variableName)
        : [...currentVariables, variableName],
    );
  }

  function handleApplyConfigOverlay() {
    if (configOverlay === "graphs") {
      updateGraphSelection(draftGraphColumns);
    } else if (configOverlay === "controls") {
      updateControlSelection(draftControlColumns);
    }
    setConfigOverlay(null);
  }

  const reorderGraphs = useCallback((draggedGraph: string, targetGraph: string) => {
    updateGraphSelection(reorderItems(graphColumns, draggedGraph, targetGraph));
  }, [graphColumns, updateGraphSelection]);

  function reorderControls(draggedControl: string, targetControl: string) {
    updateControlSelection(
      reorderItems(
        visibleInputs.map((variable) => variable.name),
        draggedControl,
        targetControl,
      ),
    );
  }

  async function handleResetControls() {
    if (!activeProject) return;
    const resetValues: Record<string, string> = {};
    visibleInputs.forEach((variable) => {
      resetValues[variable.name] =
        typeof variable.default_value === "number" ? String(variable.default_value) : "";
    });
    const nextControlValues = {
      ...controlValues,
      ...resetValues,
    };
    setControlValues(nextControlValues);
    try {
      await saveDashboardConfig(
        dashboardConfigWithControlValues(activeProject, {
          ...nextControlValues,
        }),
      );
    } catch {
      setDashboardError("Could not reset controls.");
    }
  }

  function handleClearRuns() {
    setRunHistory([]);
    setDashboardStatus("Comparison runs cleared");
  }

  function chatPanelWidthFromPointer(clientX: number) {
    const dashboardView = dashboardViewRef.current;
    if (!dashboardView) return chatPanelWidth;
    const bounds = dashboardView.getBoundingClientRect();
    const maxWidth = Math.max(
      CHAT_PANEL_MIN_WIDTH,
      Math.min(CHAT_PANEL_MAX_WIDTH, bounds.width - DASHBOARD_MIN_WIDTH),
    );
    return Math.min(
      maxWidth,
      Math.max(CHAT_PANEL_MIN_WIDTH, Math.round(bounds.right - clientX)),
    );
  }

  function handleChatResizePointerDown(event: ReactPointerEvent<HTMLButtonElement>) {
    event.preventDefault();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    setChatPanelResizing(true);
    setChatPanelWidth(chatPanelWidthFromPointer(event.clientX));
  }

  function handleChatResizePointerMove(event: ReactPointerEvent<HTMLButtonElement>) {
    if (!chatPanelResizing) return;
    setChatPanelWidth(chatPanelWidthFromPointer(event.clientX));
  }

  function handleChatResizePointerUp(event: ReactPointerEvent<HTMLButtonElement>) {
    if (!chatPanelResizing) return;
    event.currentTarget.releasePointerCapture?.(event.pointerId);
    setChatPanelResizing(false);
  }

  async function handleSaveSimulationControls(
    nextRunControls: DashboardConfig["run_controls"],
  ) {
    if (!activeProject) return;

    try {
      await saveDashboardConfig({
        ...activeProject.dashboard_config,
        initialized: true,
        run_controls: nextRunControls,
      });
      setConfigOverlay(null);
      setDashboardError(null);
    } catch {
      setDashboardError("Could not save simulation controls.");
    }
  }

  const isSetup = screen === "setup" || connection !== "connected";

  return (
    <main className={`app-shell${screen === "dashboard" ? " app-shell--dashboard" : ""}`}>
      <header className="topbar">
        <div>
          <p className="eyebrow">Local System Dynamics AI Interface</p>
        </div>
      </header>

      {isSetup ? (
        <section className="setup-view" aria-labelledby="setup-title">
          <div className="setup-copy">
            <p className="panel-kicker">Setup</p>
            <h2 id="setup-title">Connect your OpenAI key</h2>
            <p className="muted">{setupStatus}</p>
          </div>
          <form className="key-form" onSubmit={handleSaveApiKey}>
            <label htmlFor="openai-key">OpenAI API key</label>
            <div className="inline-form-row">
              <input
                id="openai-key"
                value={apiKey}
                type="password"
                autoComplete="off"
                placeholder="OpenAI API key"
                onChange={(event) => setApiKey(event.target.value)}
              />
              <button type="submit" disabled={!apiKey.trim()}>
                Save
              </button>
            </div>
          </form>
          {setupError ? <p className="error-text">{setupError}</p> : null}
        </section>
      ) : null}

      {screen === "chooser" && connection === "connected" ? (
        <section
          className={`chooser-view${projects.length ? "" : " chooser-view--empty"}`}
          aria-label="Choose project or model"
        >
          <section className="drop-section" aria-labelledby="drop-title">
            <p className="panel-kicker">New Project</p>
            <h2 id="drop-title">Drop an XMILE or MDL file</h2>
            <div
              className="drop-zone"
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault();
                const file = event.dataTransfer.files[0];
                if (file) {
                  void uploadSelectedModel(file);
                }
              }}
            >
              <input
                ref={modelFileInputRef}
                aria-label="Model file"
                type="file"
                accept=".xmile,.mdl"
                onChange={(event) => {
                  const file = event.target.files?.[0] ?? null;
                  if (file) {
                    void uploadSelectedModel(file);
                  }
                }}
              />
              <button
                type="button"
                className="drop-zone-button"
                aria-label="Choose model file"
                onClick={() => modelFileInputRef.current?.click()}
              >
                <span>.xmile</span>
                <span>.mdl</span>
              </button>
            </div>
            <p className="status-text">{chooserStatus}</p>
            {chooserError ? <p className="error-text">{chooserError}</p> : null}
          </section>

          {projects.length ? (
            <section className="project-stack" aria-labelledby="projects-title">
              <div className="section-header">
                <div>
                  <p className="panel-kicker">Existing</p>
                  <h2 id="projects-title">Load a project</h2>
                </div>
                <button
                  type="button"
                  className="danger-button"
                  onClick={() => setConfirmClearOpen(true)}
                >
                  Clear
                </button>
              </div>
              <div className="project-list" aria-label="Project list">
                {projects.map((project) => (
                  <article className="project-card" key={project.id}>
                    <button
                      className="project-open"
                      type="button"
                      onClick={() => void handleOpenProject(project.id)}
                    >
                      <strong>{project.name}</strong>
                      <span>{relativeTime(project.updated_at)}</span>
                    </button>
                    <button
                      className="icon-button"
                      type="button"
                      aria-label={`Delete ${project.name}`}
                      onClick={() => void handleDeleteProject(project.id)}
                    >
                      x
                    </button>
                  </article>
                ))}
              </div>
            </section>
          ) : null}
        </section>
      ) : null}

      {screen === "dashboard" && activeProject ? (
        <section
          className={`dashboard-view${chatPanelResizing ? " dashboard-view--resizing" : ""}`}
          aria-label="Dashboard workspace"
          ref={dashboardViewRef}
          style={{ "--chat-panel-width": `${chatPanelWidth}px` } as CSSProperties}
        >
          <section className="dashboard-main">
            <div className="dashboard-toolbar">
              <IconButton
                type="button"
                icon="back"
                label="Back"
                onClick={() => {
                  setActiveProject(null);
                  setRunHistory([]);
                  setChatMessages([]);
                  setScreen("chooser");
                  void refreshProjects();
                }}
              />
              <div>
                <p className="panel-kicker">Dashboard</p>
                <h2>{activeProject.name}</h2>
              </div>
              <IconButton
                type="button"
                icon="play"
                label="Run"
                tooltip="Run"
                onClick={() => void handleRunScenario()}
                disabled={!activeProject.model_file}
              />
              <IconButton
                type="button"
                icon="preferences"
                label="Simulation"
                tooltip="Simulation settings"
                onClick={() => openConfigOverlay("simulation")}
              />
              <IconButton
                type="button"
                icon="chat"
                label="Chat"
                className="chat-toggle"
                onClick={() => setChatOpen(true)}
              />
            </div>

            {dashboardError ? <p className="error-text">{dashboardError}</p> : null}

            <div className="dashboard-content">
              <section className="graphs-panel" aria-labelledby="chart-title">
                <div className="section-header">
                  <div>
                    <p className="panel-kicker">Graphs</p>
                    <h2 id="chart-title">Comparative outputs</h2>
                  </div>
                  <div className="button-row">
                    <IconButton
                      type="button"
                      icon="eraser"
                      label="Clear runs"
                      tooltip="Clear graphs"
                      onClick={handleClearRuns}
                      disabled={!visibleRuns.length}
                    />
                    <IconButton
                      type="button"
                      icon="preferences"
                      label="Edit"
                      tooltip="Configure graphs"
                      onClick={() => openConfigOverlay("graphs")}
                    />
                  </div>
                </div>
                <div
                  className="graph-strip"
                  aria-label="Graph cards"
                  ref={graphStripRef}
                  onScroll={(event) => {
                    const scrollLeft = event.currentTarget.scrollLeft;
                    setGraphStripMetrics((currentMetrics) => ({
                      scrollLeft,
                      width: currentMetrics.width,
                    }));
                  }}
                >
                  {graphColumns.length ? (
                    <div
                      className="graph-strip-virtual"
                      style={{
                        width: `${Math.max(
                          GRAPH_CARD_WIDTH,
                          graphColumns.length * GRAPH_CARD_PITCH - GRAPH_CARD_GAP,
                        )}px`,
                      }}
                    >
                      {renderedGraphColumns.map((column, offset) => {
                        const absoluteIndex = visibleGraphRange.firstVisible + offset;
                        return (
                          <div
                            className="graph-card-slot"
                            key={column}
                            style={{
                              transform: `translateX(${absoluteIndex * GRAPH_CARD_PITCH}px)`,
                            }}
                          >
                            <GraphCard
                              column={column}
                              data={chartDataByColumn.get(column) ?? []}
                              runs={visibleRuns}
                              onReorder={reorderGraphs}
                            />
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="graph-empty">No graph variables selected</div>
                  )}
                </div>
              </section>

              <section className="config-panel" aria-labelledby="config-title">
                <div className="section-header">
                  <div>
                    <p className="panel-kicker">Controls</p>
                    <h2 id="config-title">Inputs</h2>
                  </div>
                  <div className="button-row">
                    <IconButton
                      type="button"
                      icon="reset"
                      label="Reset controls"
                      tooltip="Reset controls"
                      onClick={() => void handleResetControls()}
                      disabled={!visibleInputs.length}
                    />
                    <IconButton
                      type="button"
                      icon="preferences"
                      label="Edit"
                      tooltip="Configure controls"
                      onClick={() => openConfigOverlay("controls")}
                    />
                  </div>
                </div>

                <div className="controls-grid">
                  {visibleInputs.length ? (
                    visibleInputs.map((variable) => (
                      <div
                        className="control-field"
                        key={variable.name}
                      >
                        <div
                          className="control-field-header"
                          draggable
                          onDragStart={(event) => {
                            event.dataTransfer.effectAllowed = "move";
                            event.dataTransfer.setData("text/plain", variable.name);
                          }}
                          onDragOver={(event) => event.preventDefault()}
                          onDrop={(event) => {
                            event.preventDefault();
                            reorderControls(
                              event.dataTransfer.getData("text/plain"),
                              variable.name,
                            );
                          }}
                          title="Drag to reorder"
                        >
                          {variable.name}
                        </div>
                        <input
                          aria-label={variable.name}
                          data-control-variable={variable.name}
                          type="number"
                          value={controlValues[variable.name] ?? ""}
                          onChange={(event) => {
                            const nextValue = event.target.value;
                            setControlValues((currentValues) => ({
                              ...currentValues,
                              [variable.name]: nextValue,
                            }));
                          }}
                        />
                      </div>
                    ))
                  ) : (
                    <p className="muted">No adjustable inputs detected yet.</p>
                  )}
                </div>
              </section>
            </div>
          </section>

          <button
            type="button"
            className="chat-resize-handle"
            aria-label="Resize chat panel"
            aria-orientation="vertical"
            onPointerDown={handleChatResizePointerDown}
            onPointerMove={handleChatResizePointerMove}
            onPointerUp={handleChatResizePointerUp}
            onPointerCancel={handleChatResizePointerUp}
          />
          <aside
            className={`chat-panel${chatOpen ? " chat-panel--open" : ""}`}
            aria-labelledby="chat-title"
          >
            <div className="section-header">
              <div>
                <p className="panel-kicker">Assistant</p>
                <h2 id="chat-title" className="chat-title-row">
                  AI chat
                  <span
                    className="usage-tooltip"
                    title={
                      aiUsage
                        ? `OpenAI usage since server start for this project: ${aiUsage.openai_call_count} calls, ${aiUsage.input_tokens} input tokens, ${aiUsage.output_tokens} output tokens, ${aiUsage.total_tokens} total tokens.`
                        : "OpenAI usage since server start for this project: no calls recorded."
                    }
                    aria-hidden="true"
                  >
                    {formatTokenCount(aiUsage?.total_tokens)} tokens
                  </span>
                </h2>
              </div>
              <div className="button-row">
                <IconButton
                  type="button"
                  icon="preferences"
                  label="AI settings"
                  tooltip="AI settings"
                  onClick={() => setAiSettingsModalOpen(true)}
                  disabled={!aiSettingsDraft}
                />
                <IconButton
                  type="button"
                  icon="chat"
                  label="New chat"
                  tooltip="New chat"
                  onClick={() => void handleClearChatHistory()}
                  disabled={!chatMessages.length || chatPending}
                />
                <button
                  type="button"
                  className="chat-close"
                  aria-label="Hide chat"
                  onClick={() => setChatOpen(false)}
                >
                  x
                </button>
              </div>
            </div>
            <div className="chat-thread">
              {chatMessages.length ? (
                chatMessages
                  .filter((message) => message.role === "user" || message.role === "assistant")
                  .map((message) => {
                    const summary = toolCallSummary(message);
                    return (
                      <div
                        className={`chat-message chat-message--${message.role}`}
                        key={message.id}
                      >
                        <ChatMessageContent message={message} />
                        {message.attachments.length ? (
                          <div className="attachment-row">
                            {message.attachments.map((attachment) => (
                              <span className="attachment-chip" key={attachment.id}>
                                {attachment.filename}
                              </span>
                            ))}
                          </div>
                        ) : null}
                        {summary ? (
                          <div className="tool-summary">{summary}</div>
                        ) : null}
                      </div>
                    );
                  })
              ) : (
                <p className="muted">Ask the assistant to explain variables, change controls, or compare runs.</p>
              )}
              {chatPending && !chatStreamingStarted ? (
                <div className="chat-message chat-message--assistant chat-message--thinking">
                  {chatThinkingLabel}
                  <span className="thinking-dots" aria-hidden="true">
                    <span />
                    <span />
                    <span />
                  </span>
                </div>
              ) : null}
            </div>
            {pendingAttachmentIds.length ? (
              <div className="attachment-row">
                {pendingAttachmentIds.map((attachmentId) => {
                  const attachment = chatAttachmentById(attachmentId);
                  if (!attachment) return null;
                  return (
                    <span className="attachment-chip" key={attachment.id}>
                      {attachment.filename}
                      <button
                        type="button"
                        aria-label={`Remove ${attachment.filename}`}
                        onClick={() =>
                          setPendingAttachmentIds((currentIds) =>
                            currentIds.filter((id) => id !== attachment.id),
                          )
                        }
                      >
                        x
                      </button>
                    </span>
                  );
                })}
              </div>
            ) : null}
            {chatError ? <p className="error-text">{chatError}</p> : null}
            <form
              className="chat-input"
              onSubmit={(event) => {
                event.preventDefault();
                void handleSendChatMessage();
              }}
            >
              <textarea
                ref={chatTextareaRef}
                value={chatDraft}
                placeholder="Ask about this model..."
                rows={1}
                onChange={(event) => setChatDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void handleSendChatMessage();
                  }
                }}
              />
              <input
                ref={chatFileInputRef}
                aria-label="Chat attachment"
                type="file"
                accept="application/pdf,.pdf"
                className="visually-hidden"
                onChange={(event) =>
                  void handleUploadChatAttachment(event.target.files?.[0] ?? null)
                }
              />
              <div className="chat-actions">
                <IconButton
                  type="button"
                  icon="attach"
                  label="Attach"
                  tooltip="Attach"
                  onClick={() => chatFileInputRef.current?.click()}
                />
                <IconButton
                  type="submit"
                  icon="send"
                  label="Send"
                  tooltip="Send"
                  disabled={!chatDraft.trim() || chatPending}
                />
              </div>
            </form>
          </aside>
          {chatOpen ? (
            <button
              className="chat-scrim"
              type="button"
              aria-label="Hide chat overlay"
              onClick={() => setChatOpen(false)}
            />
          ) : null}
        </section>
      ) : null}

      {confirmClearOpen ? (
        <div className="modal-backdrop" role="presentation">
          <section className="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="clear-title">
            <h2 id="clear-title">Clear all projects?</h2>
            <p className="muted">This removes every local project folder from this workspace.</p>
            <div className="button-row">
              <button type="button" onClick={() => setConfirmClearOpen(false)}>
                Cancel
              </button>
              <button
                type="button"
                className="danger-button"
                onClick={() => void handleClearProjects()}
              >
                Clear projects
              </button>
            </div>
          </section>
        </div>
      ) : null}

      {aiSettingsModalOpen && aiSettingsDraft ? (
        <div className="modal-backdrop" role="presentation">
          <section
            className="config-modal ai-settings-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="ai-settings-title"
          >
            <div className="section-header">
              <div>
                <p className="panel-kicker">Assistant</p>
                <h2 id="ai-settings-title">AI settings and usage</h2>
              </div>
              <button
                type="button"
                className="icon-button"
                aria-label="Close AI settings"
                onClick={() => setAiSettingsModalOpen(false)}
              >
                x
              </button>
            </div>

            <div className="ai-settings-scroll">
              <section className="ai-usage-summary" aria-label="AI usage totals">
                <div>
                  <span>Calls</span>
                  <strong>{aiUsage?.openai_call_count ?? 0}</strong>
                </div>
                <div>
                  <span>Input</span>
                  <strong>{formatTokenCount(aiUsage?.input_tokens)} tokens</strong>
                </div>
                <div>
                  <span>Output</span>
                  <strong>{formatTokenCount(aiUsage?.output_tokens)} tokens</strong>
                </div>
                <div>
                  <span>Total</span>
                  <strong>{formatTokenCount(aiUsage?.total_tokens)} tokens</strong>
                </div>
              </section>

              <div className="ai-settings-grid">
                {([
                  ["include_model_variables", "Model variables"],
                  ["include_equations", "Equations"],
                  ["include_documentation", "Documentation"],
                  ["include_dashboard_state", "Dashboard state"],
                  ["include_project_counts", "Project counts"],
                  ["include_recent_run_summaries", "Recent run summaries"],
                  ["include_visible_graph_samples", "Graph samples"],
                  ["include_full_time_series", "Full time-series"],
                  ["allow_cross_turn_response_chaining", "Cross-turn chaining"],
                ] as Array<[keyof AIChatSettings, string]>).map(([key, label]) => (
                  <label className="ai-setting ai-setting--check" key={key}>
                    <input
                      type="checkbox"
                      checked={Boolean(aiSettingsDraft[key])}
                      onChange={(event) =>
                        updateAISettingsDraft({ [key]: event.target.checked })
                      }
                    />
                    <span>{label}</span>
                    <SettingTooltip setting={key} />
                  </label>
                ))}
                <label className="ai-setting">
                  <span>
                    Recent run limit <SettingTooltip setting="recent_run_limit" />
                  </span>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    value={aiSettingsDraft.recent_run_limit}
                    onChange={(event) =>
                      updateAISettingsDraft({
                        recent_run_limit: boundedNumber(event.target.value, 0, 50),
                      })
                    }
                  />
                </label>
                <label className="ai-setting">
                  <span>
                    Graph sample points{" "}
                    <SettingTooltip setting="graph_sample_points_per_series" />
                  </span>
                  <input
                    type="number"
                    min={0}
                    max={200}
                    value={aiSettingsDraft.graph_sample_points_per_series}
                    onChange={(event) =>
                      updateAISettingsDraft({
                        graph_sample_points_per_series: boundedNumber(
                          event.target.value,
                          0,
                          200,
                        ),
                      })
                    }
                  />
                </label>
                <label className="ai-setting">
                  <span>
                    Max tool-output chars <SettingTooltip setting="max_tool_output_chars" />
                  </span>
                  <input
                    type="number"
                    min={1000}
                    max={500000}
                    value={aiSettingsDraft.max_tool_output_chars}
                    onChange={(event) =>
                      updateAISettingsDraft({
                        max_tool_output_chars: boundedNumber(
                          event.target.value,
                          1000,
                          500000,
                        ),
                      })
                    }
                  />
                </label>
                <label className="ai-setting">
                  <span>
                    Max agent loops <SettingTooltip setting="max_agent_loops" />
                  </span>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={aiSettingsDraft.max_agent_loops}
                    onChange={(event) =>
                      updateAISettingsDraft({
                        max_agent_loops: boundedNumber(event.target.value, 1, 20),
                      })
                    }
                  />
                </label>
                <label className="ai-setting">
                  <span>
                    Max tool calls <SettingTooltip setting="max_tool_calls_per_turn" />
                  </span>
                  <input
                    type="number"
                    min={1}
                    max={60}
                    value={aiSettingsDraft.max_tool_calls_per_turn}
                    onChange={(event) =>
                      updateAISettingsDraft({
                        max_tool_calls_per_turn: boundedNumber(event.target.value, 1, 60),
                      })
                    }
                  />
                </label>
                <label className="ai-setting">
                  <span>
                    Reasoning effort <SettingTooltip setting="reasoning_effort" />
                  </span>
                  <select
                    value={aiSettingsDraft.reasoning_effort}
                    onChange={(event) =>
                      updateAISettingsDraft({
                        reasoning_effort: event.target.value as AIChatSettings["reasoning_effort"],
                      })
                    }
                  >
                    <option value="minimal">minimal</option>
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                  </select>
                </label>
              </div>
            </div>

            <div className="ai-settings-actions">
              <span>{aiSettingsStatus}</span>
              <button
                type="button"
                onClick={() => {
                  setAiSettingsDraft(aiSettings);
                  setAiSettingsStatus("");
                }}
                disabled={!aiSettings}
              >
                Reset settings
              </button>
              <button type="button" onClick={() => void handleResetAIUsage()}>
                Reset usage
              </button>
              <button type="button" onClick={() => void handleSaveAISettings()}>
                Save settings
              </button>
            </div>
          </section>
        </div>
      ) : null}

      {configOverlay && activeProject ? (
        <div className="modal-backdrop" role="presentation">
          <section
            className="config-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="config-modal-title"
          >
            <div className="section-header">
              <div>
                <p className="panel-kicker">Edit</p>
                <h2 id="config-modal-title">
                  {configOverlay === "graphs"
                    ? "Shown graphs"
                    : configOverlay === "controls"
                      ? "Shown controls"
                      : "Simulation controls"}
                </h2>
              </div>
              <button
                type="button"
                className="icon-button"
                aria-label="Close configuration"
                onClick={() => setConfigOverlay(null)}
              >
                x
              </button>
            </div>

            {configOverlay === "simulation" ? (
              <SimulationControlsForm
                key={activeProject.id}
                defaultRunControls={activeProject.model_summary.run_controls}
                runControls={activeProject.dashboard_config.run_controls}
                onCancel={() => setConfigOverlay(null)}
                onSave={(nextRunControls) =>
                  void handleSaveSimulationControls(nextRunControls)
                }
              />
            ) : (
              <>
                <div className="option-list">
                  {configOverlay === "graphs" ? (
                    <div className="bulk-actions">
                      <button
                        type="button"
                        onClick={() => setDraftGraphColumns(availableGraphColumns)}
                      >
                        All variables
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setDraftGraphColumns(
                            activeProject?.model_summary.variables
                              .filter((variable) => variable.kind === "stock")
                              .map((variable) => variable.name) ?? [],
                          )
                        }
                      >
                        Stocks
                      </button>
                      <button type="button" onClick={() => setDraftGraphColumns([])}>
                        Clear
                      </button>
                    </div>
                  ) : (
                    <div className="bulk-actions">
                      <button
                        type="button"
                        onClick={() =>
                          setDraftControlColumns(inputVariables.map((variable) => variable.name))
                        }
                      >
                        All controls
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setDraftControlColumns(
                            inputVariables
                              .filter((variable) => variable.kind === "stock")
                              .map((variable) => variable.name),
                          )
                        }
                      >
                        Stocks
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setDraftControlColumns(
                            inputVariables
                              .filter((variable) => variable.kind === "parameter")
                              .map((variable) => variable.name),
                          )
                        }
                      >
                        Parameters
                      </button>
                      <button type="button" onClick={() => setDraftControlColumns([])}>
                        Clear
                      </button>
                    </div>
                  )}
                  {configOverlay === "graphs"
                    ? availableGraphColumns.map((column) => (
                    <label className="check-row" key={column}>
                      <input
                        type="checkbox"
                        checked={draftGraphColumns.includes(column)}
                        onChange={() => toggleDraftGraph(column)}
                      />
                      <span>{column}</span>
                    </label>
                  ))
                : inputVariables.map((variable) => (
                    <label className="check-row" key={variable.name}>
                      <input
                        type="checkbox"
                        checked={draftControlColumns.includes(variable.name)}
                        onChange={() => toggleDraftControl(variable.name)}
                      />
                      <span>{variable.name}</span>
                    </label>
                  ))}
                </div>

                <div className="button-row">
                  <button type="button" onClick={handleApplyConfigOverlay}>
                    Done
                  </button>
                </div>
              </>
            )}
          </section>
        </div>
      ) : null}
    </main>
  );
}
