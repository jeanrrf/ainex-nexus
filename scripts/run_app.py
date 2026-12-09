#!/usr/bin/env python3
"""
AINEX NEXUS — Executor Autônomo e Inteligente

Faz tudo sozinho:
  1. Carrega variáveis de .env (NVIDIA_API_KEY, AINEX_DEV, etc.)
  2. Detecta e ativa o venv Python automaticamente
  3. Verifica e instala dependências Python ausentes
  4. Verifica node_modules e roda npm install se necessário
  5. Verifica toolchain Rust/MinGW
  6. Mata processos órfãos nas portas 5173 e 7860
  7. Inicia Vite dev server (porta 5173, hot reload)
  8. Inicia Tauri (consome Vite na 5173 + sobe backend Python na 7860)
  9. Repassa NVIDIA_API_KEY para o backend automaticamente
  10. Encerra tudo limpo com Ctrl+C

Uso:
    python scripts/run_app.py
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "core" / "ainex-core"
FRONTEND_DIR = ROOT / "desktop" / "ainex-local"
TAURI_DIR = FRONTEND_DIR / "src-tauri"
ENV_FILE = ROOT / ".env"

# ── Caminhos do venv ─────────────────────────────────────────────────────────
VENV_DIR = BACKEND_DIR / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
VENV_PIP = VENV_DIR / "Scripts" / "pip.exe"

# Python atual (qualquer um que o usuário usar para rodar este script)
CURRENT_PYTHON = sys.executable

# ── Comandos do sistema ──────────────────────────────────────────────────────
NPM_CMD = "npm.cmd" if os.name == "nt" else "npm"
CARGO_CMD = "cargo.exe" if os.name == "nt" else "cargo"

# ── MinGW (toolchain GNU do Rust no Windows) ─────────────────────────────────
# Tenta vários caminhos possíveis do MinGW instalado via WinGet
MINGW_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", ""))
    / "Microsoft"
    / "WinGet"
    / "Packages"
    / "BrechtSanders.WinLibs.POSIX.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe"
    / "mingw64"
    / "bin",
    Path("C:/msys64/mingw64/bin"),
    Path("C:/mingw64/bin"),
]

processes: list[subprocess.Popen] = []


def log(msg: str, level: str = "INFO") -> None:
    print(f"[ainex-run] [{level}] {msg}", flush=True)


def error(msg: str) -> None:
    log(msg, "ERRO")


def success(msg: str) -> None:
    log(msg, "OK")


def warn(msg: str) -> None:
    log(msg, "AVISO")


# ── 1. Variáveis de ambiente (.env) ──────────────────────────────────────────


def load_env() -> None:
    """Carrega variáveis do .env no ambiente do processo."""
    if not ENV_FILE.exists():
        warn(f".env não encontrado em {ENV_FILE}")
        warn("   Copie .env.example para .env e preencha sua NVIDIA_API_KEY")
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
    if loaded:
        success(f"{loaded} variável(ões) carregada(s) de .env")


# ── 2. Detecção e ativação do venv ───────────────────────────────────────────


def ensure_venv() -> bool:
    """Garante que o venv exista e esteja ativado no PATH."""
    if VENV_PYTHON.exists():
        success(f"Venv encontrado: {VENV_PYTHON}")
        venv_scripts = str(VENV_DIR / "Scripts")
        if venv_scripts not in os.environ["PATH"]:
            os.environ["PATH"] = venv_scripts + os.pathsep + os.environ["PATH"]
        return True

    warn("Venv não encontrado. Tentando criar automaticamente...")
    try:
        subprocess.run(
            [CURRENT_PYTHON, "-m", "venv", str(VENV_DIR)],
            check=True,
            capture_output=True,
            text=True,
        )
        success("Venv criado com sucesso")
        venv_scripts = str(VENV_DIR / "Scripts")
        if venv_scripts not in os.environ["PATH"]:
            os.environ["PATH"] = venv_scripts + os.pathsep + os.environ["PATH"]
        return True
    except subprocess.CalledProcessError as exc:
        error(f"Falha ao criar venv: {exc.stderr}")
        return False


def install_python_deps() -> bool:
    """Instala dependências Python do pyproject.toml se necessário."""
    log("Verificando dependências Python...")
    try:
        result = subprocess.run(
            [str(VENV_PYTHON), "-c", "import ainex_core; print('ok')"],
            capture_output=True,
            text=True,
            cwd=str(BACKEND_DIR),
            env=os.environ,
        )
        if result.returncode == 0:
            success("Dependências Python já instaladas")
            return True
    except Exception:
        pass

    warn("Instalando dependências Python (pode demorar)...")
    try:
        subprocess.run(
            [str(VENV_PIP), "install", "-e", ".[voice,dev]"],
            check=True,
            cwd=str(BACKEND_DIR),
            env=os.environ,
        )
        success("Dependências Python instaladas")
        return True
    except subprocess.CalledProcessError as exc:
        error(f"Falha ao instalar dependências Python: {exc}")
        return False


# ── 3. Node.js / frontend ────────────────────────────────────────────────────

def ensure_node_modules() -> bool:
    """Verifica node_modules e roda npm install se necessário."""
    if (FRONTEND_DIR / "node_modules").exists():
        success("node_modules já instalado")
        return True

    warn("node_modules não encontrado. Rodando npm install...")
    try:
        subprocess.run(
            [NPM_CMD, "install"],
            check=True,
            cwd=str(FRONTEND_DIR),
            env=os.environ,
        )
        success("node_modules instalado")
        return True
    except subprocess.CalledProcessError as exc:
        error(f"Falha ao instalar node_modules: {exc}")
        return False


# ── 4. Rust / MinGW / Tauri ──────────────────────────────────────────────────

def find_mingw() -> Path | None:
    """Busca o MinGW em vários caminhos possíveis."""
    for candidate in MINGW_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def ensure_rust_and_mingw() -> bool:
    """Verifica Rust/Cargo e adiciona MinGW ao PATH."""
    # Verifica Rust/Cargo
    try:
        result = subprocess.run(
            [CARGO_CMD, "--version"],
            capture_output=True,
            text=True,
            env=os.environ,
        )
        if result.returncode == 0:
            success(f"Rust/Cargo disponível: {result.stdout.strip()}")
        else:
            error("Rust/Cargo não respondeu corretamente.")
            return False
    except FileNotFoundError:
        error("Rust/Cargo não encontrado. Instale o Rust primeiro.")
        return False

    # Adiciona MinGW ao PATH
    mingw = find_mingw()
    if mingw:
        mingw_str = str(mingw)
        if mingw_str not in os.environ["PATH"]:
            os.environ["PATH"] = mingw_str + os.pathsep + os.environ["PATH"]
            success(f"MinGW adicionado ao PATH: {mingw}")
    else:
        warn("MinGW não encontrado. O build Tauri pode falhar sem ele.")

    return True


# ── 5. Limpeza de processos órfãos ───────────────────────────────────────────


def _get_pids_on_port(port: int) -> list[str]:
    """Retorna os PIDs de qualquer processo conectado na porta especificada (Windows).

    Usa Get-NetTCPConnection do PowerShell para detecção confiável de todos os
    estados de conexão na porta, garantindo que nada esteja ocupando-a antes
    de iniciar um novo servidor.
    """
    pids: list[str] = []
    if os.name != "nt":
        return pids
    try:
        ps_cmd = (
            f"Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue "
            f"| Select-Object -ExpandProperty OwningProcess"
        )
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
        )
        for line in result.stdout.splitlines():
            pid = line.strip()
            if pid.isdigit() and int(pid) != 0 and int(pid) != os.getpid():
                pids.append(pid)
    except Exception as exc:
        warn(f"Não foi possível verificar porta {port}: {exc}")
    return pids


def _wait_for_port_free(port: int, max_wait_sec: float = 10.0) -> bool:
    """Aguarda até que a porta esteja livre, retornando True se liberada."""
    import time as _time

    deadline = _time.monotonic() + max_wait_sec
    while _time.monotonic() < deadline:
        if not _get_pids_on_port(port):
            return True
        _time.sleep(0.5)
    return False


def kill_process_on_port(port: int, max_retries: int = 3) -> None:
    """Mata qualquer processo conectado na porta especificada (Windows).

    Tenta encerrar árvores de processos e aguarda a liberação real da porta
    antes de retornar, evitando erros de "port already in use" ao reiniciar.
    Faz múltiplas tentativas se a porta continuar ocupada.
    """
    if os.name != "nt":
        return
    for attempt in range(1, max_retries + 1):
        pids = _get_pids_on_port(port)
        if not pids:
            return
        for pid in pids:
            log(f"Encerrando processo órfão na porta {port} (PID {pid})...", "WARN")
            subprocess.run(
                ["taskkill", "/PID", pid, "/T", "/F"],
                capture_output=True,
                text=True,
            )
        if _wait_for_port_free(port, max_wait_sec=3.0):
            return
        warn(f"Tentativa {attempt}/{max_retries}: porta {port} ainda ocupada.")
    warn(f"Porta {port} ainda ocupada após {max_retries} tentativas de encerramento.")


# ── 6. Inicialização dos processos ───────────────────────────────────────────


def _try_start_vite(max_retries: int = 3, retry_delay_sec: float = 3.0) -> subprocess.Popen | None:
    """Tenta iniciar o Vite dev server com retry automático se a porta estiver ocupada."""
    import time as _time

    for attempt in range(1, max_retries + 1):
        log(f"Iniciando Vite dev server (porta 5173, hot reload) — tentativa {attempt}/{max_retries}...")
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
        _time.sleep(3)
        if proc.poll() is None:
            processes.append(proc)
            return proc
        # Processo morreu, provavelmente porta em uso
        log(f"Vite encerrou na tentativa {attempt}. Aguardando antes de retry...", "WARN")
        _time.sleep(retry_delay_sec)
        kill_process_on_port(5173)
    return None


def start_vite() -> subprocess.Popen | None:
    """Inicia o Vite dev server separado (necessário antes do Tauri)."""
    proc = _try_start_vite()
    if proc is None:
        error("Não foi possível iniciar o Vite após múltiplas tentativas.")
    return proc


def start_tauri() -> subprocess.Popen:
    """Inicia o Tauri (que consome Vite na 5173 e sobe o backend Python)."""
    log("Iniciando Tauri (janela GUI + backend na porta 7860)...")
    env = os.environ.copy()
    env["AINEX_DEV"] = "1"
    env["PYTHONPATH"] = str(BACKEND_DIR / "src")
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


# ── 7. Stream de saída ───────────────────────────────────────────────────────


def stream_output(proc: subprocess.Popen, label: str) -> None:
    """Lê stdout de um processo e imprime com prefixo."""
    for line in iter(proc.stdout.readline, ""):
        if line:
            print(f"[{label}] {line.rstrip()}", flush=True)


# ── 8. Encerramento limpo ────────────────────────────────────────────────────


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


# ── 9. Fluxo principal ───────────────────────────────────────────────────────


def main() -> None:
    print("=" * 60)
    print("  AINEX NEXUS — Executor Autônomo")
    print("=" * 60)

    # Registra handlers para encerramento limpo
    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    # 1. Carrega .env
    load_env()

    # 2. Garante venv
    if not ensure_venv():
        error("Não foi possível configurar o venv. Abortando.")
        sys.exit(1)

    # 3. Instala dependências Python
    if not install_python_deps():
        error("Falha nas dependências Python. Abortando.")
        sys.exit(1)

    # 4. Garante node_modules
    if not ensure_node_modules():
        error("Falha no node_modules. Abortando.")
        sys.exit(1)

    # 5. Verifica Rust/Cargo e MinGW
    if not ensure_rust_and_mingw():
        error("Rust/Cargo não disponível. Abortando.")
        sys.exit(1)

    # 6. Mata processos órfãos nas portas
    kill_process_on_port(5173)
    kill_process_on_port(7860)
    time.sleep(2)

    # Verifica se as portas estão realmente livres antes de prosseguir
    remaining_5173 = _get_pids_on_port(5173)
    remaining_7860 = _get_pids_on_port(7860)
    if remaining_5173 or remaining_7860:
        warn(f"Portas ainda ocupadas: 5173={remaining_5173}, 7860={remaining_7860}")
        warn("Tente encerrar manualmente os processos e reiniciar o executor.")

    # 8. Inicia Vite dev server (porta 5173)
    vite_proc = start_vite()
    if vite_proc is None:
        error("Falha ao iniciar Vite. Abortando.")
        sys.exit(1)

    # 9. Inicia Tauri (consome Vite na 5173 + sobe backend Python)
    tauri_proc = start_tauri()

    print("=" * 60)
    print("  AINEX NEXUS rodando!")
    print("  Frontend (Vite):           http://localhost:5173")
    print("  Backend (FastAPI):         http://127.0.0.1:7860")
    print("  Pressione Ctrl+C para encerrar tudo.")
    print("=" * 60)

    # Stream de saída em threads não-bloqueantes
    threading.Thread(target=stream_output, args=(vite_proc, "vite"), daemon=True).start()
    threading.Thread(target=stream_output, args=(tauri_proc, "tauri"), daemon=True).start()

    # Loop principal: monitora se algum processo morreu
    try:
        while True:
            if vite_proc.poll() is not None:
                error("Vite encerrou inesperadamente.")
                break
            if tauri_proc.poll() is not None:
                error("Tauri encerrou inesperadamente.")
                break
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        shutdown()


if __name__ == "__main__":
    main()
