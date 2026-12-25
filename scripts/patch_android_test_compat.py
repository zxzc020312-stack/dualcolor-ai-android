from pathlib import Path

project = Path("dual_source/DUAL_AI_V1.0_Android")
gradle = project / "app/build.gradle.kts"
content = gradle.read_text(encoding="utf-8")
old = 'androidTestImplementation("androidx.test.espresso:espresso-core:3.6.1")'
new = 'androidTestImplementation("androidx.test.espresso:espresso-core:3.7.0")'
if new not in content:
    if old not in content:
        raise SystemExit("Expected Espresso 3.6.1 dependency anchor not found")
    gradle.write_text(content.replace(old, new, 1), encoding="utf-8")
print("Android 17 instrumentation compatibility: explicitly pin Espresso 3.7.0.")


# Replace the repeated-generation smoke loop with a real saved-plan persistence test.
# Four back-to-back expensive UI generations were timing-sensitive on the Android 17
# emulator and did not verify that anything was actually restored after recreation.
import re

device_test = project / "app/src/androidTest/java/com/dualai/app/DeviceTest.kt"
if device_test.exists():
    source = device_test.read_text(encoding="utf-8")
    pattern = r"    @Test fun memoryAndRestore\(\)\s*\{.*?\n    \}"
    replacement = """    @Test fun savedPlanSurvivesActivityRecreation(){
        awaitText("首页")
        ui.onNodeWithText("选号").performClick()
        awaitText("自定义生成")
        ui.onNode(hasText("自定义生成") and hasClickAction()).performClick()
        awaitText("按个人条件组合，不使用实验评分。切换页面前请复制需要保留的结果。")
        awaitText("生成方案")
        ui.onNodeWithText("生成方案").performScrollTo().performClick()
        awaitText("一、二等奖联合覆盖")
        ui.onNodeWithText("保存到 A").performScrollTo().performClick()
        awaitText("确认写入A")
        ui.onNodeWithText("确认写入A").performScrollTo().performClick()
        awaitText("A 已保存")

        ui.activityRule.scenario.recreate()

        awaitText("首页")
        ui.onNodeWithText("选号").performClick()
        awaitText("自定义生成")
        ui.onNode(hasText("自定义生成") and hasClickAction()).performClick()
        awaitText("按个人条件组合，不使用实验评分。切换页面前请复制需要保留的结果。")
        awaitText("生成方案")
        ui.onNodeWithText("生成方案").performScrollTo().performClick()
        awaitText("一、二等奖联合覆盖")
        ui.waitUntil(60000) {
            ui.onAllNodes(hasText("A · 5 注", substring = true)).fetchSemanticsNodes().isNotEmpty()
        }
        awaitText("看号码")
        ui.onNodeWithText("看号码").performScrollTo().performClick()
        awaitText("收起")
        android.util.Log.i("DualMemoryTest", "SAVED_PLAN_RESTORED_AFTER_ACTIVITY_RECREATION")
    }"""
    updated, count = re.subn(pattern, replacement, source, count=1, flags=re.S)
    if count != 1:
        raise SystemExit("Could not replace the flaky memoryAndRestore instrumentation test.")

    # The original selection smoke test also needs to wait for the BuilderScreen,
    # otherwise the shared "生成方案" text can match the previous formal-selection page.
    select_old = """    @Test fun selectAndCapture() {
        awaitText("选号")
        ui.onNodeWithText("选号").performClick()
        awaitText("正式选号")
        ui.onNodeWithText("自定义生成").performClick()
        awaitText("生成方案")"""
    select_new = """    @Test fun selectAndCapture() {
        awaitText("选号")
        ui.onNodeWithText("选号").performClick()
        awaitText("正式选号")
        ui.onNode(hasText("自定义生成") and hasClickAction()).performClick()
        awaitText("按个人条件组合，不使用实验评分。切换页面前请复制需要保留的结果。")
        awaitText("生成方案")"""
    if select_old not in updated:
        raise SystemExit("Could not find selectAndCapture BuilderScreen navigation anchor.")
    updated = updated.replace(select_old, select_new, 1)

    # Saving/restoring slot A is covered by savedPlanSurvivesActivityRecreation.
    # Keep this smoke test focused on generation, game switching and camera; the
    # save button can be conditionally hidden while a generated plan is stale.
    select_start = updated.index("    @Test fun selectAndCapture() {")
    select_end = updated.index("\n    }", select_start)
    select_block = updated[select_start:select_end]
    save_start = select_block.find('        ui.onNodeWithText("保存到 A")')
    if save_start >= 0:
        save_end_marker = '        awaitText("A 已保存")'
        save_end = select_block.find(save_end_marker, save_start)
        if save_end < 0:
            raise SystemExit("Found save action but not its completion marker in selectAndCapture.")
        save_end += len(save_end_marker)
        select_block = select_block[:save_start] + select_block[save_end:]
    # If the source already omits the save action, leave the smoke test unchanged.
    updated = updated[:select_start] + select_block + updated[select_end:]

    device_test.write_text(updated, encoding="utf-8")
    print("Android device test now verifies saved-plan persistence across Activity recreation.")
    if "fun selectionHubTabsOpenCorrectScreens()" not in updated:
        test = """
    @Test fun selectionHubTabsOpenCorrectScreens(){
        awaitText("首页")
        ui.onNodeWithText("选号").performClick()
        awaitText("正式选号")
        ui.onNodeWithText("手动选号").performClick()
        awaitText("自定义选号")
        ui.onNodeWithText("模型实验").performClick()
        awaitText("仅供回测和开奖前锁定。实验结果不进入默认选号。")
        android.util.Log.i("DualNavigationTest", "SELECTION_HUB_TABS_ROUTE_CORRECTLY")
    }
"""
        close = updated.rfind("\n}")
        if close < 0:
            raise SystemExit("Could not find DeviceTest class closing brace.")
        updated = updated[:close] + "\n" + test + updated[close:]
        device_test.write_text(updated, encoding="utf-8")

else:
    raise SystemExit("DeviceTest.kt was not found in the extracted Android source.")
