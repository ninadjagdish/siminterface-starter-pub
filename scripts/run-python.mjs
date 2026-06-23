import { accessSync, constants } from "node:fs";
import { spawn } from "node:child_process";
import { join } from "node:path";
import { platform } from "node:os";

function canExecute(commandPath) {
  try {
    accessSync(commandPath, constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

function resolvePythonCommand() {
  const venvPython =
    platform() === "win32"
      ? join(".venv", "Scripts", "python.exe")
      : join(".venv", "bin", "python");

  if (canExecute(venvPython)) {
    return { command: venvPython, args: [] };
  }

  if (platform() === "win32") {
    return { command: "py", args: [] };
  }

  return { command: "python", args: [] };
}

const python = resolvePythonCommand();
const child = spawn(python.command, [...python.args, ...process.argv.slice(2)], {
  stdio: "inherit",
  shell: platform() === "win32",
});

child.on("exit", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
  }
  process.exit(code ?? 1);
});
