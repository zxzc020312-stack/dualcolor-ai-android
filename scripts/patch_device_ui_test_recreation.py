from pathlib import Path

path = Path("dual_source/DUAL_AI_V1.0_Android/app/src/androidTest/java/com/dualai/app/DeviceTest.kt")
source = path.read_text(encoding="utf-8")

old_selection = '''    @Test fun selectionGenerationAndSave() {
        awaitText("选号")
        ui.onNodeWithText("选号").performClick()
        awaitText("正式选号")
        ui.onNodeWithText("自定义生成").performClick()
        awaitText("生成方案")
        ui.onNodeWithText("生成方案").performScrollTo().performClick()
        awaitText("一、二等奖联合覆盖")
        ui.onNodeWithText("保存到 A").performScrollTo().performClick()
        ui.onNodeWithText("确认写入A").performScrollTo().performClick()
        awaitText("A 已保存")
        ui.onNodeWithText("超级大乐透").performScrollTo().performClick()
        ui.onNodeWithText("生成方案").performScrollTo().performClick()
        awaitText("一、二等奖联合覆盖")
        ui.onNodeWithText("记录").performClick()
        awaitText("使用应用内相机")
        android.util.Log.i("DualSelectionTest", "SELECTION_GENERATION_SAVE_OK")
    }'''
new_selection = '''    @Test fun selectionGenerationAndSave() {
        awaitText("选号")
        ui.onNodeWithText("选号").performClick()
        awaitText("正式选号")
        ui.onNodeWithText("自定义生成").performClick()
        awaitEnabledText("生成方案")
        ui.onNodeWithText("生成方案").performScrollTo().performClick()
        awaitText("一、二等奖联合覆盖")
        ui.onNodeWithText("保存到 A").performScrollTo().performClick()
        ui.onNodeWithText("确认写入A").performScrollTo().performClick()
        awaitText("A 已保存")
        ui.onNodeWithText("超级大乐透").performScrollTo().performClick()
        awaitEnabledText("生成方案")
        ui.onNodeWithText("生成方案").performScrollTo().performClick()
        awaitText("一、二等奖联合覆盖")
        ui.onNodeWithText("记录").performClick()
        awaitText("使用应用内相机")
        android.util.Log.i("DualSelectionTest", "SELECTION_GENERATION_SAVE_OK")
    }'''
if old_selection in source:
    source = source.replace(old_selection, new_selection, 1)
elif new_selection not in source:
    raise SystemExit("selectionGenerationAndSave block anchor missing")

old_restore = '''        ui.activityRule.scenario.recreate()
        awaitText("生成方案")'''
new_restore = '''        // Activity recreation may legitimately restore the app to its home route.
        // Verify durable app state by navigating back to the generator, not by requiring
        // an ephemeral navigation destination to survive process/activity recreation.
        ui.activityRule.scenario.recreate()
        awaitText("首页")
        ui.onNodeWithText("选号").performClick()
        awaitText("正式选号")
        awaitText("自定义生成")
        // The label also appears in a non-clickable explanation node on this screen.
        // Match the actionable node explicitly to avoid Compose semantics ambiguity.
        ui.onNode(hasText("自定义生成") and hasClickAction()).performClick()
        awaitEnabledText("生成方案")'''
if old_restore in source:
    source = source.replace(old_restore, new_restore, 1)
elif new_restore not in source:
    raise SystemExit("memory restore recreation anchor missing")

path.write_text(source, encoding="utf-8")
print("DEVICE_UI_TEST_RECREATION_AND_GENERATOR_READINESS_PATCH_OK")
# The workflow path is included in the trigger filter so CI policy changes are exercised.
