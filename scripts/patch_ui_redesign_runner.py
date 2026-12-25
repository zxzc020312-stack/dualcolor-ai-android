from base64 import b64decode
from gzip import decompress
from pathlib import Path

payload = b64decode(Path("scripts/patch_ui_redesign.py.gz.b64").read_text(encoding="ascii"))
exec(compile(decompress(payload), "scripts/patch_ui_redesign_payload.py", "exec"), {"__name__": "__main__"})

# Trigger CI for the V1.1.2 selection-screen redesign.

# Trigger the refreshed first-prize-only backtest diagnostic payload.
