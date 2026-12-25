from pathlib import Path

project = Path("dual_source/DUAL_AI_V1.0_Android")
test = project / "app/src/androidTest/java/com/dualai/app/DeviceTest.kt"
text = test.read_text(encoding="utf-8")

if "fun strictRollingBacktest()" not in text:
    markers = (
        "    @Test fun memoryAndRestore(){",
        "    @Test fun savedPlanSurvivesActivityRecreation(){"
    )
    marker = next((candidate for candidate in markers if candidate in text), None)
    addition = '''    @Test fun strictRollingBacktest() {
        org.junit.Assume.assumeTrue(android.os.Build.VERSION.SDK_INT >= 37)
        awaitText("首页")
        runBlocking {
            for (game in LotteryGame.entries) {
                val registry = com.dualai.app.data.DefaultDrawSourceRegistry
                val sources = if (game == LotteryGame.SSQ) registry.ssqSources else registry.dltSources
                val policy = if (game == LotteryGame.SSQ) registry.ssqPolicy else registry.dltPolicy
                val sync = com.dualai.app.data.DrawSyncCoordinator(sources, policy)
                    .sync(game, 120, System.currentTimeMillis())
                val draws = sync.reconciliation.accepted
                check(draws.size >= 100) { "已核验历史不足100期，无法运行滚动回测：${game.name} ${draws.size}" }
                val report = RollingBacktestEngine.run(
                    draws, game, ticketCount = 5, minimumTrainingDraws = 80,
                    targetCount = 20, seed = 0x4455414cL
                )
                val detail = report.models.joinToString(" | ") {
                    "${it.modelId}:一等${it.modelFirstPrizeCount}/随机${it.randomFirstPrizeCount},二等${it.modelSecond}/随机${it.randomSecond},BH-p=${"%.4f".format(java.util.Locale.ROOT, it.adjustedPValue)}"
                }
                android.util.Log.i(
                    "DualBacktest",
                    "ROLLING_BACKTEST ${game.name} verified=${draws.size} evaluated=${report.evaluatedTargetCount} skipped=${report.skippedTargetCount} randomFirst=${report.randomFirstPrizeCount} models=$detail"
                )
                check(report.evaluatedTargetCount >= 10) { "有效滚动回测目标不足：${game.name}" }
                check(report.models.size == ResearchModelRegistry.definitions.size) { "模型回测结果不完整：${game.name}" }
                check(report.targetAudits.size == 20 && report.targetAudits.all { it.trainingDrawCount >= 80 }) {
                    "回测训练窗口或审计记录不完整：${game.name}"
                }
                check(report.models.all { it.adjustedPValue.isFinite() && it.improvementLower95.isFinite() })
            }
        }
    }

    @Test fun cameraCaptureOnAndroid15Emulator() {
        org.junit.Assume.assumeTrue(android.os.Build.VERSION.SDK_INT == 35)
        awaitText("首页")
        ui.onNodeWithText("记录").performClick()
        awaitText("使用应用内相机")
        val ins = InstrumentationRegistry.getInstrumentation()
        ins.uiAutomation.grantRuntimePermission(ins.targetContext.packageName, android.Manifest.permission.CAMERA)
        ui.onNodeWithText("使用应用内相机").performScrollTo().performClick()
        awaitText("拍照并预览")
        ui.waitUntil(30000) {
            ui.onAllNodes(hasText("拍照并预览") and isEnabled()).fetchSemanticsNodes().isNotEmpty()
        }
        ui.onNodeWithText("拍照并预览").performScrollTo().performClick()
        awaitText("清除图片")
        ui.onNodeWithText("清除图片").performScrollTo().performClick()
        awaitText("打开手机自带相机")
        android.util.Log.i("DualCameraTest", "CAMERA_CAPTURE_API35_OK")
    }

'''
    if marker is None:
        raise SystemExit("DeviceTest insertion anchor not found (expected either legacy or saved-plan persistence test)")
    text = text.replace(marker, addition + marker, 1)
    test.write_text(text, encoding="utf-8")

print("Added a strict 20-target rolling backtest on Android 17 using at least 100 verified historical draws, plus a strict CameraX capture test on Android 15.")
