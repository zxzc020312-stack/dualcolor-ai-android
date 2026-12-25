from pathlib import Path

path = Path("dual_source/DUAL_AI_V1.0_Android/app/src/androidTest/java/com/dualai/app/DeviceTest.kt")
source = path.read_text(encoding="utf-8")
helper = """    private fun awaitEnabledText(t:String) {
        ui.waitUntil(60000) {
            ui.onAllNodes(hasText(t) and isEnabled()).fetchSemanticsNodes().isNotEmpty()
        }
    }
"""
anchor = """    private fun awaitText(t:String) {
        ui.waitUntil(60000){ ui.onAllNodesWithText(t).fetchSemanticsNodes().isNotEmpty() }
    }
"""
if "private fun awaitEnabledText" not in source:
    if anchor not in source:
        raise SystemExit("awaitText helper anchor not found")
    source = source.replace(anchor, anchor + helper, 1)
old = """        repeat(4) {
            ui.onNodeWithText("生成方案").performScrollTo().performClick()
            awaitText("一、二等奖联合覆盖")
            ui.waitUntil(10000) { ui.onAllNodes(hasText("生成方案") and isEnabled()).fetchSemanticsNodes().isNotEmpty() }
        }
"""
new = """        repeat(4) {
            // The button is rendered before Room's history/preferences flows finish loading.
            // Wait for the real enabled state before tapping; visible text alone is insufficient.
            awaitEnabledText("生成方案")
            ui.onNodeWithText("生成方案").performScrollTo().performClick()
            awaitText("一、二等奖联合覆盖")
            // The same result label may remain visible from the prior iteration.
            // Requiring the button to become enabled again proves generation has finished.
            awaitEnabledText("生成方案")
        }
"""
if old in source:
    source = source.replace(old, new, 1)
elif new not in source:
    raise SystemExit("memoryAndRestore repeat block anchor not found")
path.write_text(source, encoding="utf-8")
print("MEMORY_RESTORE_ASYNC_READY_PATCH_OK")
