import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { join } from "node:path";
import { platform } from "node:os";

const isWindows = platform() === "win32";
const shell = isWindows;
const npmCommand = isWindows ? "npm.cmd" : "npm";

function run(command, args) {
  const result = spawnSync(command, args, { stdio: "inherit", shell });
  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

function commandWorks(command, args) {
  const result = spawnSync(command, args, { stdio: "ignore", shell });
  return result.status === 0;
}

function resolvePythonLauncher() {
  if (isWindows) {
    return { command: "py", args: [] };
  }

  if (commandWorks("python", ["--version"])) {
    return { command: "python", args: [] };
  }

  return { command: "python3", args: [] };
}

const rootDependency = join("node_modules", "concurrently");
if (!existsSync(rootDependency)) {
  run(npmCommand, ["install"]);
}

const frontendDependency = join("frontend", "node_modules", "vite");
if (!existsSync(frontendDependency)) {
  run(npmCommand, ["install", "--prefix", "frontend"]);
}

const venvPython = isWindows
  ? join(".venv", "Scripts", "python.exe")
  : join(".venv", "bin", "python");

if (!existsSync(venvPython)) {
  const python = resolvePythonLauncher();
  run(python.command, [...python.args, "-m", "venv", ".venv"]);
}

const backendReady = commandWorks(venvPython, [
  "-c",
  "import fastapi, openai, pandas, pydantic, pysd, pytest, uvicorn",
]);

if (!backendReady) {
  run(venvPython, ["-m", "pip", "install", "-r", "backend/requirements.txt"]);
}
