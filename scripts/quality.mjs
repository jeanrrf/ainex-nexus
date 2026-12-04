import { execSync } from "node:child_process";
import path from "node:path";

const VENV_PYTHON = process.env.AINEX_VENV_PYTHON ?? "D:\\AINEX_Nexus\\poc\\mission-002-nemotron-voice\\.venv\\Scripts\\python.exe";
const ROOT = path.resolve("D:\\AINEX_Nexus");
const MEMORY_DIR = path.join(ROOT, "poc/mission-008-memory");
const MEMORY_API = path.join(ROOT, "poc/mission-005-pipecat-voice/memory_api.py");

function run(cmd, cwd) {
  console.log(`$ ${cmd}`);
  execSync(cmd, { cwd, stdio: "inherit" });
}

console.log("=== Rotina de qualidade AINEX NEXUS ===\n");

// 1. mypy — análise estática de tipos
console.log("\n--- mypy (type-check) ---");
run(`"${VENV_PYTHON}" -m mypy "${MEMORY_DIR}\\memory_adapter.py" "${MEMORY_DIR}\\memory_store.py" "${MEMORY_API}"`, ROOT);

// 2. pytest + coverage — testes e cobertura
console.log("\n--- pytest + coverage ---");
run(`"${VENV_PYTHON}" -m coverage run -m pytest "${MEMORY_DIR}/tests/" -v`, MEMORY_DIR);
run(`"${VENV_PYTHON}" -m coverage report`, MEMORY_DIR);
run(`"${VENV_PYTHON}" -m coverage html`, MEMORY_DIR);

console.log("\n=== Rotina concluída com sucesso ===");
