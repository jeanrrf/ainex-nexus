import { execSync } from "node:child_process";
import path from "node:path";

const VENV_PYTHON = process.env.AINEX_VENV_PYTHON ?? "D:\\AINEX_Nexus\\.venv\\Scripts\\python.exe";
const ROOT = path.resolve("D:\\AINEX_Nexus");
const CORE_DIR = path.join(ROOT, "core/ainex-core");

function run(cmd, cwd) {
  console.log(`$ ${cmd}`);
  execSync(cmd, { cwd, stdio: "inherit" });
}

console.log("=== Rotina de qualidade AINEX NEXUS ===\n");

// 1. mypy — análise estática de tipos
console.log("\n--- mypy (type-check) ---");
run(`"${VENV_PYTHON}" -m mypy "${CORE_DIR}\\src\\ainex_core\\memory_adapter.py" "${CORE_DIR}\\src\\ainex_core\\memory_store.py" "${CORE_DIR}\\src\\ainex_core\\memory_api.py"`, ROOT);

// 2. pytest + coverage — testes e cobertura
console.log("\n--- pytest + coverage ---");
run(`"${VENV_PYTHON}" -m coverage run -m pytest "${CORE_DIR}/tests/" -v`, CORE_DIR);
run(`"${VENV_PYTHON}" -m coverage report`, CORE_DIR);
run(`"${VENV_PYTHON}" -m coverage html`, CORE_DIR);

console.log("\n=== Rotina concluída com sucesso ===");
