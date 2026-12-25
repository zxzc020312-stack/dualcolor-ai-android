from pathlib import Path

project = Path("dual_source/DUAL_AI_V1.0_Android")
app = project / "app"
ui = app / "src/main/java/com/dualai/app/ui/screens"

# Remove duplicate Kotlin imports introduced by the compact-phone refresh.
common = ui / "Common.kt"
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

# Keep experimental influence clearly separate from theoretical winning probability.
models = ui / "ModelsScreen.kt"
if models.exists():
    source = models.read_text(encoding="utf-8")
    source = source.replace(
        'Text("预测影响权重：',
        'Text("实验模型影响权重（不代表中奖概率）：'
    )
    source = source.replace(
        'SectionCard("研究模型阵容")',
        'SectionCard("研究模型阵容 · 均为实验候选")'
    )

    # Show exact theoretical jackpot rarity for the evaluated ticket count and target count.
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
    elif "一等奖稀有度基准" not in source:
        raise SystemExit("Could not find the backtest summary anchor for the jackpot-rarity note.")
    models.write_text(source, encoding="utf-8")

# Enforce correct Android package metadata for this release candidate.
gradle = app / "build.gradle.kts"
if gradle.exists():
    source = gradle.read_text(encoding="utf-8")
    source = source.replace('versionName = "1.1.1"', 'versionName = "1.1.2"', 1)
    source = source.replace("versionCode = 12", "versionCode = 13", 1)
    if 'versionName = "1.1.2"' not in source or "versionCode = 13" not in source:
        raise SystemExit("V1.1.2 Android version metadata was not updated as expected.")
    gradle.write_text(source, encoding="utf-8")

# Add the launcher vector referenced by AndroidManifest.xml.
icon = app / "src/main/res/drawable/ic_dual_logo.xml"
icon.parent.mkdir(parents=True, exist_ok=True)
icon.write_text("""<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path android:fillColor="#0A1020"
        android:pathData="M16,0 H92 C100.837,0 108,7.163 108,16 V92 C108,100.837 100.837,108 92,108 H16 C7.163,108 0,100.837 0,92 V16 C0,7.163 7.163,0 16,0 Z"/>
    <path android:fillColor="#5B9BFF" android:fillType="evenOdd"
        android:pathData="M54,12 C77.196,12 96,30.804 96,54 C96,77.196 77.196,96 54,96 C30.804,96 12,77.196 12,54 C12,30.804 30.804,12 54,12 Z M54,21 C35.774,21 21,35.774 21,54 C21,72.226 35.774,87 54,87 C72.226,87 87,72.226 87,54 C87,35.774 72.226,21 54,21 Z"/>
    <path android:fillColor="#D9B978" android:fillType="evenOdd"
        android:pathData="M34,32 H52 C67,32 77,40 77,54 C77,68 67,76 52,76 H34 Z M45,42 V66 H51 C60,66 66,62 66,54 C66,46 60,42 51,42 Z"/>
    <path android:fillColor="#D9B978"
        android:pathData="M82,27 C85.314,27 88,29.686 88,33 C88,36.314 85.314,39 82,39 C78.686,39 76,36.314 76,33 C76,29.686 78.686,27 82,27 Z"/>
    <path android:fillColor="#5B9BFF"
        android:pathData="M26,75 C29.314,75 32,77.686 32,81 C32,84.314 29.314,87 26,87 C22.686,87 20,84.314 20,81 C20,77.686 22.686,75 26,75 Z"/>
</vector>
""", encoding="utf-8")

print("V1.1.2 UI, jackpot-rarity disclosure, version metadata, and launcher icon patch applied.")

# Keep the visible home-screen version label in sync with the Android package metadata.
home = ui / "HomeScreen.kt"
if home.exists():
    source = home.read_text(encoding="utf-8")
    source = source.replace('Text("V1.1.1"', 'Text("V1.1.2"', 1)
    if 'Text("V1.1.1"' in source:
        raise SystemExit("Stale V1.1.1 home-screen label remains.")
    if 'Text("V1.1.2"' not in source:
        raise SystemExit("V1.1.2 home-screen label was not found after the update.")
    home.write_text(source, encoding="utf-8")

# Correct the selection-hub tab routing: manual selection and model experiments
# must open their matching screens, not each other's destinations.
hubs = ui / "Hubs.kt"
if hubs.exists():
    source = hubs.read_text(encoding="utf-8")
    old = """                when (page) {
                    1 -> BuilderScreen(game, onGameChange)
                    3 -> CustomSelectionScreen(game, onGameChange)
                    else -> SelectionScreen(game, plainMode, onGameChange, research = page == 2)
                }"""
    new = """                when (page) {
                    0 -> SelectionScreen(game, plainMode, onGameChange, research = false)
                    1 -> BuilderScreen(game, onGameChange)
                    2 -> CustomSelectionScreen(game, onGameChange)
                    else -> SelectionScreen(game, plainMode, onGameChange, research = true)
                }"""
    if new not in source:
        if old not in source:
            raise SystemExit("Could not find selection-hub tab routing block.")
        source = source.replace(old, new, 1)
    if old in source:
        raise SystemExit("Selection-hub tab routing remains reversed.")
    hubs.write_text(source, encoding="utf-8")


# Make the first-prize mathematics explicit beside the portfolio coverage panel.
java_src = app / "src/main/java"
if java_src.exists():
    disclosure = 'Text("一等奖覆盖只取决于去重后的有效注数；同注数的不同号码组合，一等奖理论概率相同。联合覆盖优化主要改善二等奖覆盖，不会让某组号码更容易开出。",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)'
    found = False
    for candidate in java_src.rglob("*.kt"):
        source = candidate.read_text(encoding="utf-8")
        if disclosure in source:
            found = True
            break
        lines = source.splitlines()
        index = next((i for i, line in enumerate(lines) if "Text(top.detail" in line), None)
        if index is not None:
            indent = lines[index][:len(lines[index]) - len(lines[index].lstrip())]
            lines.insert(index + 1, indent + disclosure)
            candidate.write_text("\n".join(lines) + "\n", encoding="utf-8")
            found = True
            break
    if not found:
        raise SystemExit("Could not locate TopResults detail line for first-prize disclosure.")
    
# Label the actual optimization objective precisely: fixed ticket count keeps
# first-prize coverage constant; the optimizer's incremental gain is second-prize union.
builder = ui / "BuilderScreen.kt"
if builder.exists():
    source = builder.read_text(encoding="utf-8")
    source = source.replace('if(option) "联合覆盖优先" else "随机生成"', 'if(option) "二等奖联合覆盖优先" else "随机生成"', 1)
    if 'if(option) "联合覆盖优先" else "随机生成"' in source:
        raise SystemExit("Builder optimization label still implies a first-prize advantage.")
    builder.write_text(source, encoding="utf-8")
