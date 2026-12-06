import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const core = path.join(root, "core", "ainex-core");
const frontend = path.join(root, "desktop", "ainex-local");
const python = process.env.AINEX_PYTHON ?? path.join(
  root,
  ".venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);

function run(command, args, cwd) {
  console.log(`\n> ${command} ${args.join(" ")}`);
  const result = spawnSync(command, args, {
    cwd,
    stdio: "inherit",
    shell: process.platform === "win32" && command === "npm",
  });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}

run(python, ["-m", "ruff", "check", "src", "tests"], core);
run(python, ["-m", "ruff", "format", "--check", "src", "tests"], core);
run(python, ["-m", "pytest", "tests", "-q"], core);
run(python, ["-m", "compileall", "-q", "src"], core);
run(process.execPath, [path.join(frontend, "node_modules", "typescript", "bin", "tsc")], frontend);
run(
  process.execPath,
  [path.join(frontend, "node_modules", "vite", "bin", "vite.js"), "build"],
  frontend,
);
