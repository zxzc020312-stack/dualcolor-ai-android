from pathlib import Path
import re

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main")
print("=== SOURCE FILE INVENTORY ===")
for p in sorted(root.rglob("*")):
    if p.is_file() and p.suffix in {".kt", ".xml"}:
        print(p.relative_to(root))

patterns = [
    r"Cold|Hot|冷热|温号|冷号|热号",
    r"Custom|自定义|custom|customize",
    r"camera|Camera|相机|TakePicture|ACTION_IMAGE_CAPTURE|ActivityResultContracts",
    r"winningNumbers|winning_numbers|drawNumbers|开奖号码|开奖",
    r"NavigationBarItem|Screen\(|route\s*=|composable\(",
    r"latestDraw|DrawResult|DrawEntity|IssueEntity|number1|redBalls|blueBall",
]
print("\\n=== FEATURE SYMBOL MATCHES ===")
for p in sorted(root.rglob("*.kt")):
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    hits = []
    for i, line in enumerate(lines):
        if any(re.search(pattern, line, re.IGNORECASE) for pattern in patterns):
            hits.append((i, line.strip()))
    if hits:
        print(f"\\n--- {p.relative_to(root)} ({len(hits)} matches) ---")
        for i, line in hits[:45]:
            print(f"{i+1}: {line[:240]}")
print("\\n=== SELECTED SCREEN AND NAVIGATION FILE HEADS ===")
for p in sorted(root.rglob("*.kt")):
    rel = str(p.relative_to(root)).lower()
    if any(key in rel for key in ["navigation", "screen", "activity", "camera", "draw", "number", "lottery"]):
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"\\n--- {p.relative_to(root)} (first 90 lines) ---")
        print("\\n".join(f"{i+1}: {line}" for i, line in enumerate(lines[:90])))

print("\\n=== FULL NAVIGATION AND DATA IMPLEMENTATION ===")
selected = [
    root / "java/com/dualai/app/ui/DualApp.kt",
    root / "java/com/dualai/app/ui/screens/HomeScreen.kt",
    root / "java/com/dualai/app/domain/engine/HistoricalFeatureExtractor.kt",
    root / "java/com/dualai/app/domain/model/LotteryGame.kt",
    root / "java/com/dualai/app/data/ocr/OfflineTicketOcr.kt",
]
for p in selected:
    if p.exists():
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"\\n--- FULL {p.relative_to(root)} ({len(lines)} lines) ---")
        for i, line in enumerate(lines, 1):
            print(f"{i}: {line}")

print("\\n=== FULL UI, ENTITY AND SAVE FLOW FILES ===")
selected_more = [
    root / "java/com/dualai/app/data/local/Entities.kt",
    root / "java/com/dualai/app/domain/model/Ticket.kt",
    root / "java/com/dualai/app/ui/components/NumberBall.kt",
    root / "java/com/dualai/app/data/local/Daos.kt",
    root / "java/com/dualai/app/ui/screens/RecordsScreen.kt",
    root / "java/com/dualai/app/ui/screens/SelectionScreen.kt",
    root / "AndroidManifest.xml",
    root.parent.parent / "build.gradle.kts",
]
for p in selected_more:
    if p.exists():
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"\\n--- FULL {p.relative_to(root.parent.parent)} ({len(lines)} lines) ---")
        for i, line in enumerate(lines, 1):
            print(f"{i}: {line}")
