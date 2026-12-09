#!/usr/bin/env python3
"""AINEX NEXUS — Install + Build completo (backend + frontend + Tauri)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "core" / "ainex-core"
FRONTEND_DIR = ROOT / "desktop" / "ainex-local"
TAURI_DIR = FRONTEND_DIR / "src-tauri"

VENV_DIR = BACKEND_DIR / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
VENV_PIP = VENV_DIR / "Scripts" / "pip.exe"

NPM_CMD = "npm.cmd" if os.name == "nt" else "npm"
CARGO_CMD = "cargo.exe" if os.name == "nt" else "cargo"


def log(msg: str, level: str = "INFO") -> None:
    print(f"[ainex-build] [{level}] {msg}", flush=True)


def run(cmd: list[str], cwd: Path, env=None) -> None:
    log(" ".join(cmd), "CMD")
    result = subprocess.run(cmd, cwd=str(cwd), env=env or os.environ)
    if result.returncode != 0:
        log(f"Comando falhou com código {result.returncode}", "ERRO")
        sys.exit(result.returncode)


def main() -> None:
    print("=" * 60)
    print("  AINEX NEXUS — Install + Build completo")
    print("=" * 60)

    # ── 1. Backend: venv + dependências Python ──────────────────────────
    if not VENV_PYTHON.exists():
        log("Criando venv Python no backend...")
        run([sys.executable, "-m", "venv", str(VENV_DIR)], ROOT)

    venv_scripts = str(VENV_DIR / "Scripts")
    if venv_scripts not in os.environ["PATH"]:
        os.environ["PATH"] = venv_scripts + os.pathsep + os.environ["PATH"]

    log("Instalando dependências Python (.[voice,dev])...")
    run([str(VENV_PIP), "install", "-e", ".[voice,dev]"], BACKEND_DIR)

    # ── 2. Frontend: node_modules ───────────────────────────────────────
    log("Instalando dependências Node (npm install)...")
    run([NPM_CMD, "install"], FRONTEND_DIR)

    # ── 3. Frontend: build completo (tsc + vite build) ──────────────────
    log("Rodando build do frontend (tsc + vite build)...")
    run([NPM_CMD, "run", "build"], FRONTEND_DIR)

    # ── 4. Tauri: cargo check --locked ──────────────────────────────────
    log("Verificando toolchain Rust/Tauri (cargo check --locked)...")
    run([CARGO_CMD, "check", "--locked"], TAURI_DIR)

    print("=" * 60)
    print("  AINEX NEXUS — Install + Build concluído com sucesso")
    print("=" * 60)


if __name__ == "__main__":
    main()
