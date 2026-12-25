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
