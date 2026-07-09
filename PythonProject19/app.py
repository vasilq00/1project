from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
WEBAPP_DIR = ROOT_DIR / "webapp"
WEBAPP_APP = WEBAPP_DIR / "app.py"

if str(WEBAPP_DIR) not in sys.path:
    sys.path.insert(0, str(WEBAPP_DIR))

spec = importlib.util.spec_from_file_location("freshcart_webapp", WEBAPP_APP)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load Flask app from {WEBAPP_APP}")

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

app = module.app
create_app = module.create_app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    debug = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes", "on"}
    app.run(host="0.0.0.0", port=port, debug=debug)
