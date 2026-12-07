import sys
import os
import uvicorn

# Ensure ainex_core is importable when running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "core", "ainex-core", "src"))

# Import the FastAPI app from ainex_core.bot
from ainex_core.bot import app

# Ensure ainex_core is importable when running from project root
if __name__ == "__main__":
    if not os.environ.get("AINEX_SESSION_TOKEN"):
        raise SystemExit(
            "AINEX_SESSION_TOKEN ausente. Para a sessão integrada, inicie o backend pelo Tauri."
        )
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=7860,
        log_level="info",
    )
