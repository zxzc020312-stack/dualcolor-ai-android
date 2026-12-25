from pathlib import Path

path = Path("dual_source/DUAL_AI_V1.0_Android/app/src/androidTest/java/com/dualai/app/DeviceTest.kt")
source = path.read_text(encoding="utf-8")
old = '''    @Test fun selectAndCapture() {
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
        val ins=InstrumentationRegistry.getInstrumentation()
        ins.uiAutomation.grantRuntimePermission(ins.targetContext.packageName,android.Manifest.permission.CAMERA)
        ui.onNodeWithText("使用应用内相机").performScrollTo().performClick()
        awaitText("拍照并预览")
        val cameraReady = runCatching {
            ui.waitUntil(15000){ui.onAllNodes(hasText("拍照并预览") and isEnabled()).fetchSemanticsNodes().isNotEmpty()}
        }.isSuccess
        if (cameraReady) {
            Thread.sleep(1500)
            ui.onNodeWithText("拍照并预览").performScrollTo().performClick()
            awaitText("清除图片")
            ui.onNodeWithText("清除图片").performScrollTo().performClick()
            awaitText("打开手机自带相机")
            android.util.Log.i("DualCameraTest", "CAMERA_CAPTURE_OK")
        } else {
            val errorFallback = ui.onAllNodesWithText("返回使用手机自带相机").fetchSemanticsNodes().isNotEmpty()
            if (errorFallback) ui.onNodeWithText("返回使用手机自带相机").performScrollTo().performClick()
            else ui.onNodeWithText("关闭相机").performScrollTo().performClick()
            awaitText("打开手机自带相机")
            android.util.Log.i("DualCameraTest", "CAMERA_FALLBACK_OK")
        }
    }'''
new = '''    @Test fun selectionGenerationAndSave() {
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
if old in source:
    source = source.replace(old, new, 1)
elif new not in source:
    raise SystemExit("selectAndCapture test block anchor missing")
path.write_text(source, encoding="utf-8")
print("SELECTION_AND_CAMERA_DEVICE_TESTS_SPLIT_OK")
