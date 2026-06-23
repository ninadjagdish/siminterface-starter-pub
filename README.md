# Sim Interface Starter

Sim Interface Starter is a local-first web app for loading, inspecting, running,
comparing, and chatting with System Dynamics models on your own machine.

## Who This Is For

This project is provided as-is for local experimentation. It is intended for
people who are comfortable downloading software, running a local server from
Terminal, managing an OpenAI API key, and monitoring their own usage-based API
billing.

This project uses your own OpenAI API key. OpenAI may charge you based on your
account, model pricing, and usage. You are responsible for your OpenAI charges,
usage, billing settings, budgets, limits, and account management. The repo owner
does not receive or control OpenAI charges and cannot resolve billing disputes.

No support or maintenance is promised. Issues and pull requests may not be
reviewed or answered, and there is no commitment to troubleshooting, bug fixes,
compatibility work, security response, or feature development.

If you are not comfortable running local software, using Terminal, managing an
API key, understanding usage-based API billing, and troubleshooting your own
machine, this project may not be the right fit.

## Quick Start

1. Download this folder.
2. Open Terminal in the folder.
3. Run:

   ```bash
   npm run dev
   ```

   The first run may install local dependencies before starting the app.

4. Open the localhost link shown in Terminal.
5. Paste your OpenAI API key when the app asks for it.

You need Node.js/npm and Python installed on your machine before running the
app.

## OpenAI API Key, Usage, and Costs

You must use your own OpenAI API key. The key is stored only in your local
project folder when you enter it through the app.

Useful official OpenAI pages:

- [API keys](https://platform.openai.com/api-keys)
- [Billing](https://platform.openai.com/settings/organization/billing/overview)
- [Usage limits](https://platform.openai.com/settings/organization/limits)

Before using the AI features, review your OpenAI billing setup and configure
whatever budgets, limits, or account controls you need. OpenAI charges are your
responsibility.

## Intended Use

Starter is designed for a local app workflow:

1. Start the local backend and frontend with `npm run dev`.
2. Open the browser dashboard on localhost.
3. Add your own OpenAI API key when prompted.
4. Create or open a local project.
5. Upload an XMILE or Vensim MDL model.
6. Inspect the model with PySD-backed tooling.
7. Let the app inspect the model and initialize a starter dashboard.
8. Run baseline and scenario simulations.
9. Compare runs and run simple one-variable sensitivity tests.
10. Use the side-panel AI assistant to operate app-defined workflows.
11. Attach PDFs to individual chat turns for chat-scoped reference metadata.

The app is browser-based, but it is not a hosted service. The browser dashboard
talks to a local backend running on your machine. That local backend owns model
files, simulations, project state, and OpenAI calls.

## What This Project Is Not

Starter v1 is not:

- a hosted platform
- a no-code publishing product
- a user-account or team-collaboration system
- cloud storage for models or runs
- a replacement for Stella, Vensim, or another System Dynamics authoring tool
- a model-structure editor
- a persistent document library or vector-search system
- a multi-provider AI abstraction
- a supported or maintained software product

The v1 implementation is OpenAI-only and targets model `gpt-5.5`.

## No Support or Maintenance

This repository is public, but it is provided as-is and may not be maintained.

There is no promised support, maintenance, troubleshooting, bug fixing,
compatibility work, security response, feature development, or issue response.
Opening an issue, sending a message, forking the repo, or using the software
does not create a support obligation.

You are responsible for your local environment, API key, OpenAI account, model
files, generated outputs, private data, and all costs associated with your use
of the software.

## Model Files

Starter is designed for user-provided:

- `.xmile` files
- Vensim `.mdl` files

The backend uses PySD to import and run these models. Import success depends
on the specific constructs used by the model.

## AI Boundaries

The AI assistant may operate the app only through explicit backend tools. It can
help with intended workflows such as:

- recommending dashboard graphs and controls
- setting parameter overrides
- setting initial-condition overrides
- setting run controls
- running baselines and scenarios
- comparing runs
- running one-variable sensitivity tests
- explaining results from saved run data
- attaching PDFs to the active chat turn as local chat-scoped files

The AI assistant must not edit model structure. It cannot add or remove stocks,
flows, auxiliaries, equations, lookup shapes, or source model files. If a user
asks for work outside the app's intended capabilities, the app should route that
request through a `feature_request` tool rather than pretending the capability
exists.

## Developer Commands

For normal local use, run:

```bash
npm run dev
```

The frontend proxies `/api/...` requests to the FastAPI backend on port `8000`.

Existing lower-level scripts are available for development:

```bash
npm run install:frontend
npm run install:backend
npm run dev:backend
npm run dev:frontend
npm run test
```

## Local Configuration

The app can save your OpenAI API key through the browser setup screen. You can
also set it in a local `.env` file:

```text
OPENAI_API_KEY=<your-openai-api-key>
SIM_INTERFACE_PROJECTS_DIR=projects
```

Optional assistant cost-safety settings:

```text
OPENAI_ASSISTANT_MODEL=gpt-5.5
OPENAI_ASSISTANT_REASONING_EFFORT=low
OPENAI_ASSISTANT_MAX_TOOL_LOOPS=6
OPENAI_ASSISTANT_MAX_TOOL_CALLS_PER_TURN=15
OPENAI_ASSISTANT_MAX_PARALLEL_TOOL_CALLS_PER_LOOP=4
OPENAI_ASSISTANT_CHAIN_RESPONSES=false
```

By default, the backend does not chain each new chat turn onto the previous
stored OpenAI response. Same-turn tool chaining still works, but long hidden
cross-turn context is opt-in through `OPENAI_ASSISTANT_CHAIN_RESPONSES=true`.

The frontend must never receive the API key. The local backend exposes only a
safe boolean such as `hasOpenAiApiKey`.

You can also set the key in the shell for a single session.

macOS/Linux:

```bash
export OPENAI_API_KEY="<your-openai-api-key>"
```

Windows PowerShell:

```powershell
$env:OPENAI_API_KEY="<your-openai-api-key>"
```

## Privacy

Starter runs locally, and simulation runs happen locally through PySD. When AI
features are used, model summaries, chat messages, saved run context, and tool
outputs may be sent to OpenAI using your API key. Current PDF attachment behavior
stores PDF files locally and sends attachment metadata to the assistant; it does
not yet extract PDF text or upload PDF content to OpenAI.

No hosted Sim Interface service receives model data unless you change, deploy,
or extend the app to do that.

Do not commit private models, PDFs, generated project data, local run outputs,
`.env` files, or API keys. The repository is configured to ignore generated
contents under `projects/`.

## PDF Attachments

PDF uploads are chat-scoped local files in v1. A PDF can be attached to a chat
turn so the conversation records which document the user was referencing.

Current implementation note: PDF text extraction is not implemented yet, and
PDF bytes are not uploaded to OpenAI by the chat orchestrator.

Starter v1 does not implement persistent document libraries, OpenAI vector
stores, or `file_search`.

## PySD Caveats

This app uses PySD to import and run XMILE and Vensim MDL models. Some
functions, lookup behavior, units, external data references, subscripts, source
tool metadata, or integration behavior may not match the original authoring
tool exactly.

The app should surface warnings when it detects likely compatibility concerns,
including non-Euler or RK4-style integration metadata where possible.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

Support is not promised. See [SUPPORT.md](SUPPORT.md).
