from pathlib import Path

path = Path("dual_source/DUAL_AI_V1.0_Android/app/src/test/java/com/dualai/app/domain/engine/IntegratedTest.kt")
source = path.read_text(encoding="utf-8")
old = "        assertEquals(2,r.modelOnlyWins)"
new = "        assertEquals(1,r.modelOnlyWins) // first-prize-only paired advantage\n        assertEquals(2,r.modelTopOnlyWins) // first-or-second prize advantage"
if old in source:
    source = source.replace(old, new, 1)
elif new not in source:
    raise SystemExit("IntegratedTest first-prize assertion anchor not found")
path.write_text(source, encoding="utf-8")
print("INTEGRATED_FIRST_PRIZE_TEST_PATCH_OK")
