import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const core = path.join(root, "core", "ainex-core");
const frontend = path.join(root, "desktop", "ainex-local");
const python = process.env.AINEX_PYTHON ?? "python";

function run(command, args, cwd, description) {
  console.log(`\n🔍 ${description}`);
  console.log(`   ${command} ${args.join(" ")}`);
  const result = spawnSync(command, args, {
    cwd,
    stdio: "inherit",
    shell: process.platform === "win32" && command === "npm",
  });
  if (result.error) throw result.error;
  if (result.status !== 0) {
    console.error(`❌ Falhou: ${description}`);
    process.exit(result.status ?? 1);
  }
  console.log(`✅ ${description}`);
}

// Python quality checks
run(python, ["-m", "ruff", "check", "src", "tests"], core, "Ruff lint");
run(python, ["-m", "ruff", "format", "--check", "src", "tests"], core, "Ruff format");
run(python, ["-m", "pytest", "tests", "-v", "--tb=short"], core, "Pytest (governance, API, whisper)");
run(python, ["-m", "compileall", "-q", "src"], core, "Python compileall");

// Frontend quality checks
run("npx", ["tsc", "--noEmit"], frontend, "TypeScript strict check");
run("npm", ["run", "build"], frontend, "Vite production build");

// Tauri native check
run("cargo", ["check", "--locked"], path.join(frontend, "src-tauri"), "Cargo check (Rust)");

console.log("\n🎉 Auditoria completa — todos os checks passaram!");
console.log("   Pronto para commit / PR / deploy.");