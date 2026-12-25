from pathlib import Path

path = Path("dual_source/DUAL_AI_V1.0_Android/app/src/androidTest/java/com/dualai/app/DeviceTest.kt")
source = path.read_text(encoding="utf-8")
anchor = """    private fun awaitText(t:String) {
        ui.waitUntil(60000){ ui.onAllNodesWithText(t).fetchSemanticsNodes().isNotEmpty() }
    }
"""
replacement = anchor + """    private fun awaitEnabledText(t:String) {
        ui.waitUntil(60000){ ui.onAllNodes(hasText(t) and isEnabled()).fetchSemanticsNodes().isNotEmpty() }
    }
"""
if "private fun awaitEnabledText" not in source:
    if anchor not in source:
        raise SystemExit("DeviceTest awaitText anchor not found")
    source = source.replace(anchor, replacement, 1)
source = source.replace('        awaitText("生成方案")\n', '        awaitEnabledText("生成方案")\n', 1)
game_switch = '        ui.onNodeWithText("超级大乐透").performScrollTo().performClick()\n'
wait_after_switch = game_switch + '        awaitEnabledText("生成方案")\n'
if game_switch in source and wait_after_switch not in source:
    source = source.replace(game_switch, wait_after_switch, 1)
path.write_text(source, encoding="utf-8")
print("DEVICE_TEST_WAIT_FOR_ENABLED_BUILDER_OK")
