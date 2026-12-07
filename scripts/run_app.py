#!/usr/bin/env python3
"""Script de automação para rodar o AINEX NEXUS completo com hot reload.

Gerencia:
  - Variáveis de ambiente (NVIDIA_API_KEY, AINEX_DEV, PYTHONPATH)
  - Vite dev server (frontend, porta 5173)
  - Tauri + backend Python (porta 7860, janela GUI)
  - Encerramento limpo de todos os processos ao sair (Ctrl+C)

Uso:
    python scripts/run_app.py
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "core" / "ainex-core"
FRONTEND_DIR = ROOT / "desktop" / "ainex-local"
TAURI_DIR = FRONTEND_DIR / "src-tauri"
ENV_FILE = ROOT / ".env"

# Caminhos dos interpretadores
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
NPM_CMD = "npm.cmd" if os.name == "nt" else "npm"
CARGO_CMD = "cargo.exe" if os.name == "nt" else "cargo"

# MinGW (necessário para toolchain GNU do Rust no Windows)
MINGW_BIN = (
    Path(os.environ.get("LOCALAPPDATA", ""))
    / "Microsoft"
    / "WinGet"
    / "Packages"
    / "BrechtSanders.WinLibs.POSIX.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe"
    / "mingw64"
    / "bin"
)

processes: list[subprocess.Popen] = []


def load_env() -> None:
    """Carrega variáveis do arquivo .env (se existir) no ambiente do processo.

    O arquivo .env é lido uma vez e as variáveis ficam disponíveis para
    todo o ciclo de vida do script e processos filhos (Vite, Tauri, Python).
    """
    if not ENV_FILE.exists():
        log(f"Arquivo .env não encontrado em {ENV_FILE}")
        log("   Copie .env.example para .env e preencha sua NVIDIA_API_KEY")
        return

    loaded = 0
    with open(ENV_FILE, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
                loaded += 1
    log(f"{loaded} variável(ões) carregada(s) de .env")


def check_env() -> None:
    """Valida variáveis de ambiente obrigatórias e opcionais."""
    nvidia_key = os.environ.get("NVIDIA_API_KEY", "")
    if not nvidia_key:
        log("AVISO: NVIDIA_API_KEY não definida. O chat/voz não funcionarão.")
        log("   Defina-a antes de rodar:  $env:NVIDIA_API_KEY='sua-chave'")
    else:
        log(f"NVIDIA_API_KEY configurada (tamanho: {len(nvidia_key)})")

    if not VENV_PYTHON.exists():
        log(f"ERRO: venv não encontrado em {VENV_PYTHON}")
        sys.exit(1)

    if not (FRONTEND_DIR / "node_modules").exists():
        log("AVISO: node_modules não encontrado. Rode 'npm install' primeiro.")


def ensure_path() -> None:
    """Garante que MinGW esteja no PATH para build Rust/Tauri."""
    if os.name == "nt" and MINGW_BIN.exists():
        mingw_str = str(MINGW_BIN)
        if mingw_str not in os.environ["PATH"]:
            os.environ["PATH"] = mingw_str + os.pathsep + os.environ["PATH"]
            log(f"MinGW adicionado ao PATH: {MINGW_BIN}")


def start_vite() -> subprocess.Popen:
    """Inicia o Vite dev server em background."""
    log("Iniciando Vite dev server (porta 5173)...")
    env = os.environ.copy()
    proc = subprocess.Popen(
        [NPM_CMD, "run", "dev"],
        cwd=str(FRONTEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    processes.append(proc)
    return proc


def start_tauri() -> subprocess.Popen:
    """Inicia o Tauri (que sobe o backend Python automaticamente)."""
    log("Iniciando Tauri (janela GUI + backend na porta 7860)...")
    env = os.environ.copy()
    env["AINEX_DEV"] = "1"
    env["PYTHONPATH"] = str(BACKEND_DIR / "src")
    # Passa NVIDIA_API_KEY para o ambiente do Tauri (ele repassa ao backend Python)
    if "NVIDIA_API_KEY" in os.environ:
        env["NVIDIA_API_KEY"] = os.environ["NVIDIA_API_KEY"]

    proc = subprocess.Popen(
        [CARGO_CMD, "run", "--locked", "--manifest-path", str(TAURI_DIR / "Cargo.toml")],
        cwd=str(FRONTEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    processes.append(proc)
    return proc


def stream_output(proc: subprocess.Popen, label: str) -> None:
    """Lê stdout de um processo e imprime com prefixo."""
    for line in iter(proc.stdout.readline, ""):
        if line:
            print(f"[{label}] {line.rstrip()}", flush=True)


def shutdown(signum=None, frame=None) -> None:
    """Encerra todos os processos filhos limpo."""
    log("Encerrando processos...")
    for proc in processes:
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    log("Todos os processos encerrados.")
    sys.exit(0)


def main() -> None:
    load_env()
    check_env()
    ensure_path()

    # Registra handlers para encerramento limpo
    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    # 1. Vite dev server (frontend com hot reload)
    vite_proc = start_vite()
    time.sleep(3)  # aguarda o Vite subir

    # 2. Tauri (inicia backend + janela GUI, consome Vite na 5173)
    tauri_proc = start_tauri()

    log("=== AINEX NEXUS rodando ===")
    log("Frontend (Vite):   http://localhost:5173")
    log("Backend (FastAPI): http://127.0.0.1:7860")
    log("Pressione Ctrl+C para encerrar tudo.")

    # Stream de saída em threads simples (não bloqueantes)
    import threading

    threading.Thread(target=stream_output, args=(vite_proc, "vite"), daemon=True).start()
    threading.Thread(target=stream_output, args=(tauri_proc, "tauri"), daemon=True).start()

    # Loop principal: mantém vivo até Ctrl+C
    try:
        while True:
            # Verifica se algum processo crítico morreu
            if vite_proc.poll() is not None:
                log("ERRO: Vite encerrou inesperadamente.")
                break
            if tauri_proc.poll() is not None:
                log("ERRO: Tauri encerrou inesperadamente.")
                break
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        shutdown()


if __name__ == "__main__":
    main()
