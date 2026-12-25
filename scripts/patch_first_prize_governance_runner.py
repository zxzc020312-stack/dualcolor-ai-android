from base64 import b64decode
from gzip import decompress
from pathlib import Path

payload = b64decode(Path("scripts/patch_first_prize_governance.py.gz.b64").read_text(encoding="ascii"))
exec(compile(decompress(payload), "scripts/patch_first_prize_governance_payload.py", "exec"), {"__name__": "__main__"})

# CI-triggering source revision for the first-prize governance build.
