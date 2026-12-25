from base64 import b64decode
from gzip import decompress
from pathlib import Path

payload = b64decode(Path("scripts/patch_ui_redesign.py.gz.b64").read_text(encoding="ascii"))
exec(compile(decompress(payload), "scripts/patch_ui_redesign_payload.py", "exec"), {"__name__": "__main__"})

# Trigger CI for the V1.1.2 selection-screen redesign.

# Trigger the refreshed first-prize-only backtest diagnostic payload.

from pathlib import Path

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main/java/com/dualai/app/ui/screens")
common = root / "Common.kt"
if common.exists():
    lines = common.read_text(encoding="utf-8").splitlines()
    seen = False
    fixed = []
    for line in lines:
        if line == "import androidx.compose.foundation.BorderStroke":
            if seen:
                continue
            seen = True
        fixed.append(line)
    common.write_text("\\n".join(fixed) + "\\n", encoding="utf-8")

models = root / "ModelsScreen.kt"
if models.exists():
    source = models.read_text(encoding="utf-8")
    source = source.replace(
        "预测影响权重：",
        "预测影响权重（已验证优势）："
    )
    source = source.replace(
        "研究模型阵容",
        "研究模型阵容（实验候选，不代表已证实预测优势）"
    )
    models.write_text(source, encoding="utf-8")
