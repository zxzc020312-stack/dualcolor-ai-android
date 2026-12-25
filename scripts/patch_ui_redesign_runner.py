from base64 import b64decode
from gzip import decompress
from pathlib import Path

payload = b64decode(Path("scripts/patch_ui_redesign.py.gz.b64").read_text(encoding="ascii"))
exec(compile(decompress(payload), "scripts/patch_ui_redesign_payload.py", "exec"), {"__name__": "__main__"})

# Remove any duplicate Compose imports introduced by the compact refresh step.
common = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main/java/com/dualai/app/ui/screens/Common.kt")
if common.exists():
    lines = common.read_text(encoding="utf-8").splitlines()
    seen = set()
    result = []
    for line in lines:
        if line.startswith("import "):
            if line in seen:
                continue
            seen.add(line)
        result.append(line)
    common.write_text("\n".join(result) + "\n", encoding="utf-8")
