import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "core", "ainex-core", "src"))

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "ainex_core.bot:app",
        host="127.0.0.1",
        port=7860,
        log_level="info",
    )
