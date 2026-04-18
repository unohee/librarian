"""Entry point: `python -m librarian` runs the web server."""

import os

import uvicorn

from librarian.config import load_config

config = load_config()
dev_mode = os.environ.get("LIBRARIAN_DEV", "").lower() in ("1", "true")

uvicorn.run(
    "librarian.server:app",
    host=config.server_host,
    port=config.server_port,
    reload=dev_mode,
    **({"reload_dirs": [str(config.scan_root)]} if dev_mode else {}),
)
