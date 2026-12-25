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

# Show the mathematically expected jackpot rarity beside the historical backtest.
# This prevents a short backtest with zero jackpots from being misread as model failure
# or a handful of lower-tier hits from being misread as jackpot evidence.
if models.exists():
    source = models.read_text(encoding="utf-8")
    needle = 'Text("评估${report.evaluatedTargetCount}期 · 跳过${report.skippedTargetCount}期 · 每期${report.ticketCount}注", style = MaterialTheme.typography.titleMedium)'
    if needle in source and "一等奖稀有度基准" not in source:
        replacement = needle + """
                    val jackpotSpace = com.dualai.app.domain.engine.ExactProbabilityEngine.totalOutcomes(game).toDouble()
                    val expectedJackpots = report.ticketCount.toDouble() * report.evaluatedTargetCount.toDouble() / jackpotSpace
                    val chanceAtLeastOneJackpot = (1.0 - Math.pow(1.0 - report.ticketCount.toDouble() / jackpotSpace, report.evaluatedTargetCount.toDouble())) * 100.0
                    Text(
                        "一等奖稀有度基准：随机理论期望${String.format(Locale.ROOT, "%.6f", expectedJackpots)}次；至少命中一次约${String.format(Locale.ROOT, "%.6f", chanceAtLeastOneJackpot)}%。零命中是小样本常态，不能据此判定模型优劣。",
                        color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall
                    )"""
        source = source.replace(needle, replacement, 1)
        models.write_text(source, encoding="utf-8")
    elif "一等奖稀有度基准" not in source:
        raise SystemExit("Could not find the backtest summary anchor for the jackpot-rarity note.")

# Ensure the launcher icon referenced by AndroidManifest.xml is present in the packaged source.
app = Path("dual_source/DUAL_AI_V1.0_Android/app")
icon = app / "src/main/res/drawable/ic_dual_logo.xml"
icon.parent.mkdir(parents=True, exist_ok=True)
icon.write_text("""<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#0A1020"
        android:pathData="M16,0 H92 C100.837,0 108,7.163 108,16 V92 C108,100.837 100.837,108 92,108 H16 C7.163,108 0,100.837 0,92 V16 C0,7.163 7.163,0 16,0 Z"/>
    <path
        android:fillColor="#5B9BFF"
        android:fillType="evenOdd"
        android:pathData="M54,12 C77.196,12 96,30.804 96,54 C96,77.196 77.196,96 54,96 C30.804,96 12,77.196 12,54 C12,30.804 30.804,12 54,12 Z M54,21 C35.774,21 21,35.774 21,54 C21,72.226 35.774,87 54,87 C72.226,87 87,72.226 87,54 C87,35.774 72.226,21 54,21 Z"/>
    <path
        android:fillColor="#D9B978"
        android:fillType="evenOdd"
        android:pathData="M34,32 H52 C67,32 77,40 77,54 C77,68 67,76 52,76 H34 Z M45,42 V66 H51 C60,66 66,62 66,54 C66,46 60,42 51,42 Z"/>
    <path android:fillColor="#D9B978" android:pathData="M82,27 C85.314,27 88,29.686 88,33 C88,36.314 85.314,39 82,39 C78.686,39 76,36.314 76,33 C76,29.686 78.686,27 82,27 Z"/>
    <path android:fillColor="#5B9BFF" android:pathData="M26,75 C29.314,75 32,77.686 32,81 C32,84.314 29.314,87 26,87 C22.686,87 20,84.314 20,81 C20,77.686 22.686,75 26,75 Z"/>
</vector>
""", encoding="utf-8")

