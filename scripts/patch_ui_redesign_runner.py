from pathlib import Path

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main/java/com/dualai/app/ui/screens")

# The compact UI refresh can add the same Compose import twice.
common = root / "Common.kt"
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

# Make it explicit that leaderboard influence is experimental policy,
# not a claim that a model has proven an advantage at predicting jackpots.
models = root / "ModelsScreen.kt"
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
    models.write_text(source, encoding="utf-8")

print("V1.1.2 UI safety patch applied.")

# The V1.1.2 artifact must identify itself as V1.1.2 in Android package metadata.
gradle = Path("dual_source/DUAL_AI_V1.0_Android/app/build.gradle.kts")
if gradle.exists():
    source = gradle.read_text(encoding="utf-8")
    if 'versionName = "1.1.1"' in source:
        source = source.replace('versionName = "1.1.1"', 'versionName = "1.1.2"', 1)
    if "versionCode = 12" in source:
        source = source.replace("versionCode = 12", "versionCode = 13", 1)
    if 'versionName = "1.1.2"' not in source or "versionCode = 13" not in source:
        raise SystemExit("V1.1.2 Android version metadata was not updated as expected.")
    gradle.write_text(source, encoding="utf-8")
