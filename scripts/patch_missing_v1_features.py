from pathlib import Path

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main")
pkg = root / "java/com/dualai/app"
screens = pkg / "ui/screens"
screens.mkdir(parents=True, exist_ok=True)

def replace_once(path: Path, old: str, new: str, label: str):
    content = path.read_text(encoding="utf-8")
    if new in content:
        return
    if old not in content:
        raise SystemExit(label + ": source anchor not found in " + str(path))
    path.write_text(content.replace(old, new, 1), encoding="utf-8")

# Home screen: render the actual latest draw balls, clearly distinguishing unverified rows.
home = screens / "HomeScreen.kt"
replace_once(home,
    "import com.dualai.app.domain.model.LotteryGame\n",
    "import com.dualai.app.domain.model.LotteryGame\nimport com.dualai.app.ui.components.NumberBall\n",
    "home NumberBall import")
replace_once(home,
    '    val latestDraw = verifiedDraws.maxByOrNull { it.issue.toLongOrNull() ?: 0L }\n',
    '    val latestDraw = verifiedDraws.maxByOrNull { it.issue.toLongOrNull() ?: 0L }\n'
    '    val latestDisplayDraw = latestDraw ?: savedDraws.maxByOrNull { it.drawDateBoundaryEpochMillis ?: it.importedAt }\n',
    "latest draw source")
replace_once(home,
    '        SectionCard("开奖数据更新") {\n',
    r'''        SectionCard("最近一期开奖号码") {
            val draw = latestDisplayDraw
            if (draw == null) {
                Text("当前没有本地开奖记录。请先点击下方“手动更新最近200期”。", style = MaterialTheme.typography.bodySmall)
            } else {
                val isVerified = draw.verified && draw.confirmedBy.isNotBlank()
                Text("第" + draw.issue + "期 · " + draw.drawDate, style = MaterialTheme.typography.titleMedium)
                Text(
                    if (isVerified) "来源核验通过" else "待核验数据：仅供查看，不参与模型、回测或判奖",
                    color = if (isVerified) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall
                )
                Text(if (game == LotteryGame.SSQ) "红球" else "前区", style = MaterialTheme.typography.labelLarge)
                val front = draw.frontNumbers.split(Regex("[,，、\\s]+")).mapNotNull { it.toIntOrNull() }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    front.forEach { NumberBall(it) }
                }
                Text(if (game == LotteryGame.SSQ) "蓝球" else "后区", style = MaterialTheme.typography.labelLarge)
                val back = draw.backNumbers.split(Regex("[,，、\\s]+")).mapNotNull { it.toIntOrNull() }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    back.forEach { NumberBall(it, isBack = true) }
                }
            }
        }
        SectionCard("开奖数据更新") {
''',
    "latest draw visual section")
replace_once(home,
    'TextButton(onClick = { onNavigate(2) }) { Text("查看完整概率说明 →") }',
    'TextButton(onClick = { onNavigate(2) }) { Text("查看冷热号与概率分析 →") }',
    "home data hub link")

# Compact, phone-friendly top-level navigation. Probability/model pages remain inside the Data hub.
(pkg / "ui/DualApp.kt").write_text(r'''package com.dualai.app.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Analytics
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.ReceiptLong
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.dualai.app.DualApplication
import com.dualai.app.data.local.UserSettingsEntity
import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.ui.screens.DataHubScreen
import com.dualai.app.ui.screens.HomeScreen
import com.dualai.app.ui.screens.RecordsScreen
import com.dualai.app.ui.screens.SelectionHubScreen
import com.dualai.app.ui.screens.SettingsScreen
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

private enum class MainTab(val label: String) {
    HOME("首页"), SELECT("选号"), DATA("数据"), RECORDS("记录"), SETTINGS("设置")
}

@Composable
fun DualApp() {
    val context = LocalContext.current
    val database = (context.applicationContext as DualApplication).database
    val userSettings by database.userSettingsDao().observe().collectAsStateWithLifecycle(initialValue = null)
    val scope = rememberCoroutineScope()
    var selectedTab by rememberSaveable { mutableIntStateOf(0) }
    var selectedGame by rememberSaveable { mutableStateOf(LotteryGame.SSQ) }
    var darkTheme by rememberSaveable { mutableStateOf(true) }
    var plainMode by rememberSaveable { mutableStateOf(true) }
    LaunchedEffect(userSettings?.id) {
        userSettings?.let { darkTheme = it.darkTheme; plainMode = it.plainMode }
    }

    com.dualai.app.ui.theme.DualTheme(darkTheme = darkTheme) {
        Scaffold(
            bottomBar = {
                NavigationBar {
                    MainTab.entries.forEachIndexed { index, tab ->
                        val icon = when (tab) {
                            MainTab.HOME -> Icons.Rounded.Home
                            MainTab.SELECT -> Icons.Rounded.AutoAwesome
                            MainTab.DATA -> Icons.Rounded.Analytics
                            MainTab.RECORDS -> Icons.Rounded.ReceiptLong
                            MainTab.SETTINGS -> Icons.Rounded.Settings
                        }
                        NavigationBarItem(
                            selected = selectedTab == index,
                            onClick = { selectedTab = index },
                            icon = { Icon(icon, contentDescription = tab.label) },
                            label = { Text(tab.label) }
                        )
                    }
                }
            }
        ) { padding ->
            Box(Modifier.padding(padding)) {
                when (MainTab.entries[selectedTab]) {
                    MainTab.HOME -> HomeScreen(
                        selectedGame, plainMode,
                        onGameChange = { selectedGame = it },
                        onNavigate = { selectedTab = it.coerceIn(0, MainTab.entries.lastIndex) }
                    )
                    MainTab.SELECT -> SelectionHubScreen(selectedGame, plainMode) { selectedGame = it }
                    MainTab.DATA -> DataHubScreen(selectedGame, plainMode) { selectedGame = it }
                    MainTab.RECORDS -> RecordsScreen(selectedGame) { selectedGame = it }
                    MainTab.SETTINGS -> SettingsScreen(
                        darkTheme = darkTheme,
                        onDarkThemeChange = { value ->
                            darkTheme = value
                            scope.launch(Dispatchers.IO) {
                                val current = database.userSettingsDao().get() ?: UserSettingsEntity()
                                database.userSettingsDao().save(current.copy(darkTheme = value))
                            }
                        },
                        plainMode = plainMode,
                        onPlainModeChange = { value ->
                            plainMode = value
                            scope.launch(Dispatchers.IO) {
                                val current = database.userSettingsDao().get() ?: UserSettingsEntity()
                                database.userSettingsDao().save(current.copy(plainMode = value))
                            }
                        }
                    )
                }
            }
        }
    }
}
''', encoding="utf-8")

# Replace embedded CameraX capture with a full-resolution capture through the phone's camera app.
records = screens / "RecordsScreen.kt"
replace_once(records, "import android.net.Uri\n",
    "import android.net.Uri\nimport androidx.activity.compose.rememberLauncherForActivityResult\nimport androidx.activity.result.contract.ActivityResultContracts\nimport androidx.core.content.FileProvider\n",
    "system camera imports")
replace_once(records,
    '    var showCamera by remember { mutableStateOf(false) }\n    var capturedImageUri by remember { mutableStateOf<Uri?>(null) }\n',
    '    var capturedImageUri by remember { mutableStateOf<Uri?>(null) }\n'
    '    var capturedImageFile by remember { mutableStateOf<File?>(null) }\n'
    '    var pendingCameraUri by remember { mutableStateOf<Uri?>(null) }\n'
    '    var pendingCameraFile by remember { mutableStateOf<File?>(null) }\n',
    "system camera state")
replace_once(records,
    '    val ocr = remember { OfflineTicketOcr() }\n'
    '    DisposableEffect(ocr) { onDispose { ocr.close() } }\n'
    '    DisposableEffect(capturedImageUri) {\n'
    '        val fileUri = capturedImageUri\n'
    '        onDispose { fileUri?.path?.let { File(it).delete() } }\n'
    '    }\n',
    r'''    val ocr = remember { OfflineTicketOcr() }
    val systemCameraLauncher = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { success ->
        val uri = pendingCameraUri
        val file = pendingCameraFile
        pendingCameraUri = null
        pendingCameraFile = null
        if (success && uri != null && file?.exists() == true) {
            capturedImageFile = file
            capturedImageUri = uri
            message = "已调用手机自带相机拍摄。照片已返回，请检查后再识别。"
        } else {
            file?.delete()
            message = "拍照已取消或未成功；你可以重新打开相机。"
        }
    }
    DisposableEffect(ocr) { onDispose { ocr.close() } }
    DisposableEffect(capturedImageFile) {
        val file = capturedImageFile
        onDispose { file?.delete() }
    }

    fun launchSystemCamera() {
        val file = File(context.cacheDir, "dual-ticket-" + System.currentTimeMillis() + ".jpg")
        try {
            val uri = FileProvider.getUriForFile(context, "com.dualai.app.debug.alpha03.fileprovider", file)
            pendingCameraFile = file
            pendingCameraUri = uri
            systemCameraLauncher.launch(uri)
        } catch (error: Exception) {
            pendingCameraFile = null
            pendingCameraUri = null
            file.delete()
            message = "无法打开手机相机：" + (error.message ?: "请检查是否安装相机应用")
        }
    }
''',
    "system camera launcher")
replace_once(records,
    r'''            if (showCamera) {
                CameraCapturePanel(
                    onImageCaptured = { uri ->
                        capturedImageUri = uri
                        showCamera = false
                        message = "照片已拍摄。请先检查图片，再点击识别。"
                    },
                    onClose = { showCamera = false }
                )
            } else if (capturedImageUri != null) {
''',
    '            if (capturedImageUri != null) {\n',
    "remove embedded CameraX panel")
replace_once(records,
    'OutlinedButton(onClick = { capturedImageUri = null; showCamera = true }, enabled = !ocrRunning, modifier = Modifier.fillMaxWidth()) { Text("重新拍照") }',
    'OutlinedButton(onClick = { capturedImageUri = null; capturedImageFile = null; launchSystemCamera() }, enabled = !ocrRunning, modifier = Modifier.fillMaxWidth()) { Text("重新打开手机相机") }',
    "system camera retake")
replace_once(records,
    'Button(onClick = { showCamera = true }, modifier = Modifier.fillMaxWidth()) { Text("打开相机") }',
    'Button(onClick = { launchSystemCamera() }, modifier = Modifier.fillMaxWidth()) { Text("打开手机自带相机") }',
    "system camera open")

# FileProvider grants the external camera app temporary write access to a private cache image.
manifest = root / "AndroidManifest.xml"
replace_once(manifest,
    '''        </activity>
    </application>
</manifest>
''',
    '''        </activity>
        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="com.dualai.app.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/file_paths" />
        </provider>
    </application>
</manifest>
''',
    "FileProvider manifest")
xml_dir = root / "res/xml"
xml_dir.mkdir(parents=True, exist_ok=True)
(xml_dir / "file_paths.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path name="ticket_camera_images" path="." />
</paths>
''', encoding="utf-8")

# Manual custom picker: taps actual number chips and saves a validated ticket to the local record database.
(screens / "CustomSelectionScreen.kt").write_text(r'''package com.dualai.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.room.withTransaction
import com.dualai.app.DualApplication
import com.dualai.app.data.local.TicketEntity
import com.dualai.app.domain.engine.BudgetGuard
import com.dualai.app.domain.engine.BudgetPolicy
import com.dualai.app.domain.engine.NumberPreferencePolicy
import com.dualai.app.domain.engine.SpendSnapshot
import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.model.Ticket
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Calendar
import java.util.TimeZone

@Composable
fun CustomSelectionScreen(game: LotteryGame, onGameChange: (LotteryGame) -> Unit) {
    val context = LocalContext.current
    val database = (context.applicationContext as DualApplication).database
    val savedDraws by database.drawDao().observeGame(game.name).collectAsStateWithLifecycle(initialValue = emptyList())
    val savedPreferences by database.numberPreferenceDao().observeGame(game.name).collectAsStateWithLifecycle(initialValue = emptyList())
    val settings by database.userSettingsDao().observe().collectAsStateWithLifecycle(initialValue = null)
    val verifiedDraws = remember(game, savedDraws) { savedDraws.filter { it.verified } }
    val preferenceState = remember(game, savedPreferences, verifiedDraws.size) {
        NumberPreferencePolicy.evaluate(game, savedPreferences, verifiedDraws.size)
    }
    val constraints = preferenceState.constraints
    val fixedFront = constraints.fixedFront.toSet()
    val excludedFront = constraints.excludedFront.toSet()
    val fixedBack = constraints.fixedBack.toSet()
    val excludedBack = constraints.excludedBack.toSet()
    var selectedFront by remember(game) { mutableStateOf(emptySet<Int>()) }
    var selectedBack by remember(game) { mutableStateOf(emptySet<Int>()) }
    var issueInput by remember(game) { mutableStateOf("") }
    var status by remember { mutableStateOf("点选号码即可自定义一注；固定号自动选中，弃号不能选择。") }
    var saving by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(game, fixedFront, fixedBack) {
        selectedFront = fixedFront
        selectedBack = fixedBack
    }

    fun toggleNumber(number: Int, current: Set<Int>, fixed: Set<Int>, excluded: Set<Int>, max: Int, update: (Set<Int>) -> Unit) {
        if (number in fixed || number in excluded) return
        if (number in current) update(current - number)
        else if (current.size < max) update(current + number)
        else status = "已达到" + max + "个号码上限；先取消一个再选。"
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        PageTitle("自定义选号", "不运行模型替你决定号码；由你逐个点选，确认后保存到购买记录。")
        GameSelector(game, onGameChange)
        SectionCard("前区 · 选择" + game.frontPickCount + "个") {
            Text("已选 " + selectedFront.size + " / " + game.frontPickCount + " 个", style = MaterialTheme.typography.titleSmall)
            (1..game.frontPoolSize).toList().chunked(6).forEach { numbers ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    numbers.forEach { number ->
                        FilterChip(
                            selected = number in selectedFront,
                            onClick = { toggleNumber(number, selectedFront, fixedFront, excludedFront, game.frontPickCount) { selectedFront = it } },
                            enabled = number !in excludedFront,
                            label = { Text(number.toString().padStart(2, '0')) },
                            modifier = Modifier.weight(1f)
                        )
                    }
                    repeat(6 - numbers.size) { Spacer(Modifier.weight(1f)) }
                }
            }
            Text("固定号已自动勾选；弃号不可点选。", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
        }
        SectionCard("后区 · 选择" + game.backPickCount + "个") {
            Text("已选 " + selectedBack.size + " / " + game.backPickCount + " 个", style = MaterialTheme.typography.titleSmall)
            (1..game.backPoolSize).toList().chunked(6).forEach { numbers ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    numbers.forEach { number ->
                        FilterChip(
                            selected = number in selectedBack,
                            onClick = { toggleNumber(number, selectedBack, fixedBack, excludedBack, game.backPickCount) { selectedBack = it } },
                            enabled = number !in excludedBack,
                            label = { Text(number.toString().padStart(2, '0')) },
                            modifier = Modifier.weight(1f)
                        )
                    }
                    repeat(6 - numbers.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
        SectionCard("保存这注号码") {
            OutlinedTextField(
                value = issueInput,
                onValueChange = { issueInput = it.filter(Char::isDigit).take(7) },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                label = { Text(if (settings?.budgetEnabled == true) "购买期号（预算保护启用时必填）" else "购买期号（可选）") },
                placeholder = { Text("例如：2026121") }
            )
            Text(
                "当前组合：" + selectedFront.sorted().joinToString(" ") { it.toString().padStart(2, '0') } +
                    "  +  " + selectedBack.sorted().joinToString(" ") { it.toString().padStart(2, '0') },
                style = MaterialTheme.typography.bodyMedium
            )
            Button(
                onClick = {
                    saving = true
                    scope.launch {
                        try {
                            val ticket = Ticket.create(game, selectedFront.toList(), selectedBack.toList())
                            val now = System.currentTimeMillis()
                            val issue = issueInput.trim().ifBlank { null }
                            if (issue != null && !issue.matches(Regex("20\\d{5}"))) error("期号必须为7位YYYYNNN格式")
                            val result = withContext(Dispatchers.IO) {
                                database.withTransaction {
                                    val duplicate = database.ticketDao().existingCanonicalKeys(game.name, listOf(ticket.canonicalKey)).isNotEmpty()
                                    if (duplicate) return@withTransaction "这注号码已经保存过，没有重复添加。"
                                    val currentSettings = database.userSettingsDao().get()
                                    if (currentSettings?.budgetEnabled == true) {
                                        require(issue != null) { "已启用预算保护，请填写本期期号后再保存。" }
                                        val calendar = Calendar.getInstance(TimeZone.getTimeZone("Asia/Shanghai"))
                                        calendar.timeInMillis = now
                                        calendar.set(Calendar.DAY_OF_MONTH, 1)
                                        calendar.set(Calendar.HOUR_OF_DAY, 0)
                                        calendar.set(Calendar.MINUTE, 0)
                                        calendar.set(Calendar.SECOND, 0)
                                        calendar.set(Calendar.MILLISECOND, 0)
                                        val monthStart = calendar.timeInMillis
                                        val currentSpend = database.ticketDao().spentForIssue(game.name, issue).coerceAtMost(Int.MAX_VALUE.toLong()).toInt()
                                        val monthSpend = database.ticketDao().spentBetween(monthStart, now).coerceAtMost(Int.MAX_VALUE.toLong()).toInt()
                                        val decision = BudgetGuard.check(
                                            game, 1,
                                            BudgetPolicy(currentSettings.perDrawLimitFen, currentSettings.monthlyLimitFen),
                                            SpendSnapshot(currentSpend, monthSpend)
                                        )
                                        if (!decision.allowed) error(decision.reason)
                                    }
                                    val id = database.ticketDao().insert(
                                        TicketEntity(
                                            game = game.name,
                                            frontNumbers = ticket.front.joinToString(","),
                                            backNumbers = ticket.back.joinToString(","),
                                            canonicalKey = ticket.canonicalKey,
                                            source = "custom",
                                            purchaseDate = now,
                                            issue = issue,
                                            amountFen = game.basicPriceFen,
                                            createdAt = now
                                        )
                                    )
                                    if (id >= 0L) "自定义号码已保存到购买记录。" else "这注号码已存在，没有重复保存。"
                                }
                            }
                            status = result
                            if (result.startsWith("自定义号码已保存")) {
                                selectedFront = fixedFront
                                selectedBack = fixedBack
                                issueInput = ""
                            }
                        } catch (error: Exception) {
                            status = "保存失败：" + (error.message ?: "请检查号码、期号和预算")
                        } finally {
                            saving = false
                        }
                    }
                },
                enabled = !saving && selectedFront.size == game.frontPickCount && selectedBack.size == game.backPickCount,
                modifier = Modifier.fillMaxWidth()
            ) { Text(if (saving) "正在保存…" else "确认并保存到购买记录") }
            OutlinedButton(
                onClick = {
                    selectedFront = fixedFront
                    selectedBack = fixedBack
                    status = "已清空本次手选号码；固定号仍保留。"
                },
                enabled = !saving,
                modifier = Modifier.fillMaxWidth()
            ) { Text("清空本次选择") }
            Text(status, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
        }
        SectionCard("选号说明") {
            Text("自定义选号只负责记录你手动选择的组合，不会提高或降低这注号码的理论中奖概率。保存后可在“记录”页面查看和核对。", style = MaterialTheme.typography.bodySmall)
        }
    }
}
''', encoding="utf-8")

# Descriptive hot/cold analysis from the existing audited history feature extractor.
(screens / "ColdHotScreen.kt").write_text(r'''package com.dualai.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.dualai.app.DualApplication
import com.dualai.app.domain.engine.HistoricalFeatureExtractor
import com.dualai.app.domain.engine.NumberFeature
import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.ui.components.NumberBall
import java.util.Locale

@Composable
fun ColdHotScreen(game: LotteryGame, onGameChange: (LotteryGame) -> Unit) {
    val context = LocalContext.current
    val database = (context.applicationContext as DualApplication).database
    val savedDraws by database.drawDao().observeGame(game.name).collectAsStateWithLifecycle(initialValue = emptyList())
    val verifiedDraws = remember(game, savedDraws) { savedDraws.filter { it.verified && it.confirmedBy.isNotBlank() } }
    val snapshotResult = remember(game, verifiedDraws) { runCatching { HistoricalFeatureExtractor.extract(game, verifiedDraws) } }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        PageTitle("冷热号分析", "只统计已经核验的历史开奖；冷热是历史描述，不是下一期预测。")
        GameSelector(game, onGameChange)
        SectionCard("数据范围") {
            Text("当前彩种已核验 " + verifiedDraws.size + " 期", style = MaterialTheme.typography.titleMedium)
            Text("至少需要20期，并且每期有完整来源摘要和开奖日期，才能计算号码特征。", style = MaterialTheme.typography.bodySmall)
        }
        val snapshot = snapshotResult.getOrNull()
        if (snapshot == null) {
            SectionCard("暂时无法计算") {
                Text(snapshotResult.exceptionOrNull()?.message ?: "历史数据不足或未通过核验。", color = MaterialTheme.colorScheme.error)
                Text("请先到首页更新开奖数据。未核验号码不会混入统计。", style = MaterialTheme.typography.bodySmall)
            }
        } else {
            SectionCard("统计口径") {
                Text("统计截止期：" + snapshot.cutoffIssue + " · 样本：" + snapshot.drawCount + "期", style = MaterialTheme.typography.bodyMedium)
                Text("近20/50/100期出现次数、遗漏期数和Z值均为历史统计。Z值≥1标记偏热，≤-1标记偏冷，其余为中性。", style = MaterialTheme.typography.bodySmall)
                Text("公平开奖下每期相互独立；偏冷不代表下一期必出，偏热也不代表下一期更容易出。", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
            SectionCard(if (game == LotteryGame.SSQ) "红球热度" else "前区热度") {
                snapshot.front.sortedBy { it.number }.forEach { FeatureRow(it, false) }
            }
            SectionCard(if (game == LotteryGame.SSQ) "蓝球热度" else "后区热度") {
                snapshot.back.sortedBy { it.number }.forEach { FeatureRow(it, true) }
            }
            SectionCard("整体历史结构") {
                Text("前区平均和值：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanSum))
                Text("前区平均奇数个数：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanOddCount))
                Text("前区平均连号对数：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanConsecutivePairs))
                Text("后区平均和值：" + String.format(Locale.ROOT, "%.2f", snapshot.backMeanSum))
                Text("这些是历史样本描述值，不是推荐和值或中奖概率。", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun FeatureRow(feature: NumberFeature, isBack: Boolean) {
    val label = when {
        feature.zScore100 >= 1.0 -> "偏热"
        feature.zScore100 <= -1.0 -> "偏冷"
        else -> "中性"
    }
    Row(
        Modifier.fillMaxWidth().padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        NumberBall(feature.number, isBack = isBack)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text("近20期 " + feature.count20 + "次 · 近50期 " + feature.count50 + "次 · 近100期 " + feature.count100 + "次", style = MaterialTheme.typography.bodySmall)
            Text("遗漏 " + feature.gap + "期 · Z值 " + String.format(Locale.ROOT, "%.2f", feature.zScore100) + " · 第" + (feature.zoneId + 1) + "区", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelSmall)
        }
        Text(label, color = when (label) {
            "偏热" -> MaterialTheme.colorScheme.error
            "偏冷" -> MaterialTheme.colorScheme.tertiary
            else -> MaterialTheme.colorScheme.onSurfaceVariant
        }, style = MaterialTheme.typography.labelMedium)
    }
}
''', encoding="utf-8")

# Two inner hubs keep all functions visible without overcrowding the phone's bottom navigation.
(screens / "Hubs.kt").write_text(r'''package com.dualai.app.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.dualai.app.domain.model.LotteryGame

@Composable
fun SelectionHubScreen(game: LotteryGame, plainMode: Boolean, onGameChange: (LotteryGame) -> Unit) {
    var page by rememberSaveable { mutableIntStateOf(0) }
    Column(Modifier.fillMaxSize()) {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 14.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            FilterChip(selected = page == 0, onClick = { page = 0 }, label = { Text("智能选号") })
            FilterChip(selected = page == 1, onClick = { page = 1 }, label = { Text("自定义选号") })
        }
        Box(Modifier.weight(1f)) {
            if (page == 0) SelectionScreen(game, plainMode, onGameChange)
            else CustomSelectionScreen(game, onGameChange)
        }
    }
}

@Composable
fun DataHubScreen(game: LotteryGame, plainMode: Boolean, onGameChange: (LotteryGame) -> Unit) {
    var page by rememberSaveable { mutableIntStateOf(0) }
    Column(Modifier.fillMaxSize()) {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 14.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            FilterChip(selected = page == 0, onClick = { page = 0 }, label = { Text("冷热号") })
            FilterChip(selected = page == 1, onClick = { page = 1 }, label = { Text("中奖概率") })
            FilterChip(selected = page == 2, onClick = { page = 2 }, label = { Text("模型竞争") })
        }
        Box(Modifier.weight(1f)) {
            when (page) {
                0 -> ColdHotScreen(game, onGameChange)
                1 -> ProbabilityScreen(game, plainMode, onGameChange)
                else -> ModelsScreen(game, plainMode)
            }
        }
    }
}
''', encoding="utf-8")

# Give Alpha03 a side-by-side application ID so it never overwrites the installed Alpha02 test app.
gradle = root.parent.parent / "build.gradle.kts"
replace_once(gradle, 'applicationIdSuffix = ".debug"', 'applicationIdSuffix = ".debug.alpha03"', "Alpha03 application ID suffix")
replace_once(gradle, 'versionCode = 2', 'versionCode = 7', "Alpha03 version code")
replace_once(gradle, 'versionName = "1.0.0-alpha02"', 'versionName = "1.0.0-alpha07"', "Alpha03 version name")
replace_once(
    gradle,
    '    buildTypes {\n        debug {\n',
    '    signingConfigs {\n'
    '        getByName("debug") {\n'
    '            storeFile = file(System.getProperty("user.home") + "/.android/debug.keystore")\n'
    '            storePassword = "android"\n'
    '            keyAlias = "androiddebugkey"\n'
    '            keyPassword = "android"\n'
    '        }\n'
    '    }\n\n'
    '    buildTypes {\n'
    '        debug {\n'
    '            signingConfig = signingConfigs.getByName("debug")\n',
    "explicit stable debug signing config"
)
replace_once(manifest, 'android:label="DUAL AI"', 'android:label="DUAL AI Alpha07"', "Alpha03 launcher label")

print("Applied DUAL V1.0 feature restoration: latest draw numbers, system camera, hot/cold analysis, custom manual picker, and compact navigation.")

# Alpha04: isolate lifecycle collectors without resetting the selected sub-tab.
import re
for screen in screens.glob("*.kt"):
    source = screen.read_text(encoding="utf-8")
    source = re.sub(r"(?m)^( +val \w+ by )(database\.\w+\(\)\.observeGame\(game.name\)\.collectAsStateWithLifecycle\(initialValue = emptyList\(\)\))$",
                    r"\1androidx.compose.runtime.key(game) { \2 }", source)
    source = source.replace("savedDraws.filter { it.verified }", "savedDraws.filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }")
    screen.write_text(source, encoding="utf-8")

policy = pkg / "domain/engine/NumberPreferencePolicy.kt"
replace_once(policy, "object NumberPreferencePolicy {", """object NumberPreferencePolicy {
    fun remaining(row: NumberPreferenceEntity, verifiedCount: Int): Int? {
        val duration = row.durationDraws ?: return null
        val elapsed = (verifiedCount - row.createdAtDrawCount).coerceAtLeast(0)
        return (duration - elapsed).coerceAtLeast(0)
    }
""", "remaining draws")
replace_once(policy, "row.durationDraws == null || currentVerifiedDrawCount - row.createdAtDrawCount < row.durationDraws",
             "remaining(row, currentVerifiedDrawCount) != 0", "consistent expiry")
selection = screens / "SelectionScreen.kt"
anchor = '        SectionCard("固号与弃号管理") {'
replace_once(selection, anchor, anchor + """
            if (savedPreferences.isNotEmpty()) {
                val groups = savedPreferences.groupBy { row ->
                    Triple(row.side, row.kind, NumberPreferencePolicy.remaining(row, verifiedDraws.size))
                }
                groups.entries.sortedBy { it.key.third ?: Int.MAX_VALUE }.forEach { entry ->
                    val (side, kind, left) = entry.key
                    val area = if (game == LotteryGame.SSQ) {
                        if (side == "FRONT") "红球" else "蓝球"
                    } else if (side == "FRONT") "前区" else "后区"
                    val label = if (kind == "FIXED") "固定" else "弃用"
                    val numbers = entry.value.map { it.number }.sorted().joinToString(" ") { it.toString().padStart(2, '0') }
                    val hint = when (left) {
                        null -> "长期有效"
                        0 -> if (kind == "FIXED") "已到期，解除固定" else "已到期，可重新入选"
                        1 -> "剩 1 期，下一期核验后到期"
                        else -> "剩 " + left + " 期"
                    }
                    Text("$area · $label  $numbers  |  $hint",
                        color = if (left == 1) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                        style = MaterialTheme.typography.bodySmall)
                }
                Text("按本地已核验开奖总数的增量计期，补录往期也会计入。重新保存会重设全部输入号码的有效期。", style = MaterialTheme.typography.bodySmall)
            }
""", "expiry reminders")
replace_once(selection, 'require(verifiedDraws.size >= 20) { "请先更新至少20期已核验开奖数据',
    'require(preferenceDurationInput.toIntOrNull() == 0 || (fixedFront + fixedBack + excludedFront + excludedBack).isEmpty() || verifiedDraws.size >= 20) { "请先更新至少20期已核验开奖数据', "allow clearing or permanent preferences offline")

test = root.parent / "test/java/com/dualai/app/domain/engine/PreferenceExpiryTest.kt"
test.write_text("""package com.dualai.app.domain.engine

import com.dualai.app.data.local.NumberPreferenceEntity
import com.dualai.app.domain.model.LotteryGame
import org.junit.Assert.*
import org.junit.Test

class PreferenceExpiryTest {
    private val row = NumberPreferenceEntity(game="SSQ", side="FRONT", number=7, kind="FIXED", createdAtDrawCount=20, durationDraws=3)
    @Test fun countdown() {
        assertEquals(listOf(3,3,2,1,0,0), (19..24).map { NumberPreferencePolicy.remaining(row,it) })
    }
    @Test fun permanent() {
        assertNull(NumberPreferencePolicy.remaining(row.copy(durationDraws=null), 300))
    }
    @Test fun releasesBoth() {
        val rows = listOf(row, row.copy(kind="EXCLUDED", number=8))
        assertEquals(rows, NumberPreferencePolicy.evaluate(LotteryGame.SSQ, rows, 22).active)
        assertEquals(rows, NumberPreferencePolicy.evaluate(LotteryGame.SSQ, rows, 23).expired)
    }
    @Test(expected=IllegalArgumentException::class) fun rejectOtherGame() {
        NumberPreferencePolicy.evaluate(LotteryGame.DLT, listOf(row), 21)
    }
}
""", encoding="utf-8")

# Alpha05: remember the last verified issue and preserve elapsed draws on upgrade.
local = pkg / "data/local"
replace_once(local / "Entities.kt", "val durationDraws: Int? = null", """val durationDraws: Int? = null,
    val anchorIssue: Int? = null,
    @ColumnInfo(defaultValue = "0") val elapsedAtAnchor: Int = 0""", "issue anchor")
db = local / "DualDatabase.kt"
replace_once(db, "version = 3,", "version = 4,", "Room v4")
replace_once(db, "    companion object {", """    companion object {
        val MIGRATION_3_4 = object : Migration(3, 4) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE number_preferences ADD COLUMN anchorIssue INTEGER")
                db.execSQL("ALTER TABLE number_preferences ADD COLUMN elapsedAtAnchor INTEGER NOT NULL DEFAULT 0")
                db.execSQL("UPDATE number_preferences SET anchorIssue = (SELECT MAX(CAST(issue AS INTEGER)) FROM draws WHERE draws.game = number_preferences.game AND verified = 1 AND TRIM(confirmedBy) <> ''), elapsedAtAnchor = MIN(durationDraws, MAX(0, (SELECT COUNT(*) FROM draws WHERE draws.game = number_preferences.game AND verified = 1 AND TRIM(confirmedBy) <> '') - createdAtDrawCount)) WHERE durationDraws IS NOT NULL")
            }
        }
""", "preference migration")
replace_once(pkg / "DualApplication.kt","DualDatabase.MIGRATION_2_3).build()", "DualDatabase.MIGRATION_2_3, DualDatabase.MIGRATION_3_4).build()", "register migration")
replace_once(policy, "object NumberPreferencePolicy {", """object NumberPreferencePolicy {
    fun verifiedIssues(game: LotteryGame, draws: List<com.dualai.app.data.local.DrawEntity>): Set<Int> =
        draws.asSequence().filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
            .mapNotNull { it.issue.toIntOrNull() }.filter { it in 2000000..2099999 }.toSet()

    fun remaining(row: NumberPreferenceEntity, issues: Set<Int>): Int? {
        val duration = row.durationDraws ?: return null
        val start = row.anchorIssue ?: return remaining(row, issues.size)
        return (duration - row.elapsedAtAnchor - issues.count { it > start }).coerceAtLeast(0)
    }

    fun upgrade(row: NumberPreferenceEntity, issues: Set<Int>): NumberPreferenceEntity {
        val duration = row.durationDraws ?: return row
        if (row.anchorIssue != null) return row
        return row.copy(anchorIssue = issues.maxOrNull(),
            elapsedAtAnchor = (issues.size - row.createdAtDrawCount).coerceIn(0, duration))
    }
""", "issue policy")
replace_once(policy,"currentVerifiedDrawCount: Int): NumberPreferenceState {","currentVerifiedDrawCount: Int, verifiedIssues: Set<Int>? = null): NumberPreferenceState {","issue evaluation")
replace_once(policy,"remaining(row, currentVerifiedDrawCount) != 0", "(if (verifiedIssues == null) remaining(row, currentVerifiedDrawCount) else remaining(row, verifiedIssues)) != 0","use issue numbers")
for page in [selection, screens / "CustomSelectionScreen.kt"]:
    replace_once(page,"val preferenceState = remember(game, savedPreferences, verifiedDraws.size) {","""val verifiedIssues = remember(game, verifiedDraws) { NumberPreferencePolicy.verifiedIssues(game, verifiedDraws) }
    val preferenceState = remember(game, savedPreferences, verifiedIssues) {""","refresh issues")
    replace_once(page,"NumberPreferencePolicy.evaluate(game, savedPreferences, verifiedDraws.size)", "NumberPreferencePolicy.evaluate(game, savedPreferences, verifiedIssues.size, verifiedIssues)", "active constraints")
replace_once(selection, "NumberPreferencePolicy.remaining(row, verifiedDraws.size)", "NumberPreferencePolicy.remaining(row, verifiedIssues)", "display remaining")
replace_once(selection,"按本地已核验开奖总数的增量计期，补录往期也会计入。","只计算保存后高于起始期号的已核验开奖。补录起始期及更早的开奖不会扣减。","explain counting")
replace_once(selection, "database.numberPreferenceDao().insertAll(rows)", """database.numberPreferenceDao().insertAll(rows.map { row ->
                                    row.copy(anchorIssue = if (row.durationDraws == null) null else requireNotNull(verifiedIssues.maxOrNull()) { "缺少有效的已核验期号" })
                                })""", "save anchor")
backup = local / "BackupRepository.kt"
replace_once(backup, "private const val BACKUP_SCHEMA_VERSION = 2", "private const val BACKUP_SCHEMA_VERSION = 3", "backup v3")
replace_once(backup, '.putNullable("durationDraws", durationDraws)', """.putNullable("durationDraws", durationDraws)
        .putNullable("anchorIssue", anchorIssue).put("elapsedAtAnchor", elapsedAtAnchor)""","export anchors")
replace_once(backup, "createdAtDrawCount = createdAtDrawCount, durationDraws = duration)", """createdAtDrawCount = createdAtDrawCount, durationDraws = duration,
            anchorIssue = json.longOrNull("anchorIssue")?.let {
                require(it in 2000000L..2099999L) { "起始期号无效" }
                it.toInt()
            }, elapsedAtAnchor = (json.longOrNull("elapsedAtAnchor") ?: 0L).also {
                require(it in 0L..(duration ?: 0).toLong()) { "已用期数无效" }
            }.toInt())""", "read anchors")
replace_once(backup, 'val preferenceRows = parseArray(root, "numberPreferences", 1_000, ::parseNumberPreference)', """val issueSets = LotteryGame.values().associateWith { game ->
                com.dualai.app.domain.engine.NumberPreferencePolicy.verifiedIssues(game, drawRows)
            }
            val preferenceRows = parseArray(root, "numberPreferences", 1_000, ::parseNumberPreference).map { row ->
                com.dualai.app.domain.engine.NumberPreferencePolicy.upgrade(row, issueSets.getValue(LotteryGame.valueOf(row.game)))
            }""", "old backups")
replace_once(backup, "val preferenceIds = if (preferenceRows.isEmpty())", """val combinedPreferences = (database.numberPreferenceDao().exportAll() + preferenceRows)
                    .distinctBy { Triple(it.game, it.side, it.number) to it.kind }
                combinedPreferences.groupBy { it.game }.forEach { (name, group) ->
                    require(group.distinctBy { it.side to it.number }.size == group.size) { "备份与本地固号、弃号冲突，请先核对号码设置" }
                    val game = LotteryGame.valueOf(name)
                    val issues = com.dualai.app.domain.engine.NumberPreferencePolicy.verifiedIssues(game, database.drawDao().latest(name, Int.MAX_VALUE))
                    com.dualai.app.domain.engine.NumberPreferencePolicy.evaluate(game, group, issues.size, issues)
                }
                val preferenceIds = if (preferenceRows.isEmpty())""", "validate merged preferences inside transaction")
replace_once(test,"class PreferenceExpiryTest {","""class PreferenceExpiryTest {
    @Test fun ignoresBackfillAndCountsNewYear() {
        val saved = row.copy(anchorIssue=2026150)
        assertEquals(3, NumberPreferencePolicy.remaining(saved, setOf(2026001,2026150)))
        assertEquals(2, NumberPreferencePolicy.remaining(saved, setOf(2026001,2026150,2027001)))
    }
    @Test fun preservesOldRemaining() {
        val old = (2026001..2026022).toSet()
        val saved = NumberPreferencePolicy.upgrade(row, old)
        assertEquals(1, NumberPreferencePolicy.remaining(saved, old + 2025001))
        assertTrue(NumberPreferencePolicy.evaluate(LotteryGame.SSQ, listOf(saved), 23, old + 2026023).active.isEmpty())
    }
    @Test fun oldExpiredStaysExpired() {
        val old = (2026001..2026030).toSet()
        assertEquals(0, NumberPreferencePolicy.remaining(NumberPreferencePolicy.upgrade(row,old), old))
    }
    @Test fun countsOnlyDistinctConfirmedSameGame() {
        val draw = com.dualai.app.data.local.DrawEntity(game="SSQ",issue="2026001",drawDate="2026-01-01",
            frontNumbers="",backNumbers="",source="a",sourceUrl=null,verified=true,rawPayloadHash="",confirmedBy="a,b")
        val draws = listOf(draw,draw,draw.copy(game="DLT",issue="2026002"),draw.copy(verified=false,issue="2026003"),draw.copy(confirmedBy="",issue="2026004"))
        assertEquals(setOf(2026001), NumberPreferencePolicy.verifiedIssues(LotteryGame.SSQ, draws))
    }
""","backfill tests")

# Alpha06. Preview holds a single-use operation over the validated snapshot.
(local / "BackupPreview.kt").write_text("""package com.dualai.app.data.local

import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.util.concurrent.atomic.AtomicReference

internal fun readBackup(input: InputStream, limit: Int = 20 * 1024 * 1024 + 1024): ByteArray {
    val output = ByteArrayOutputStream()
    val buffer = ByteArray(8192)
    while (true) {
        val n = input.read(buffer)
        if (n < 0) break
        require(n > 0 && n <= limit - output.size()) { "备份文件过大或无法读取" }
        output.write(buffer, 0, n)
    }
    require(output.size() > 0) { "备份文件为空" }
    return output.toByteArray()
}

internal class BackupPreview(val summary: String, operation: suspend () -> BackupImportSummary) {
    private val pending = AtomicReference<(suspend () -> BackupImportSummary)?>(operation)
    fun discard() { pending.set(null) }
    suspend fun confirm(): BackupImportSummary {
        val action = checkNotNull(pending.getAndSet(null)) { "预览已失效，请重新选择文件" }
        return action()
    }
}
""", encoding="utf-8")
replace_once(backup, "suspend fun importBackup(encryptedFile: ByteArray, passphrase: CharArray): BackupImportSummary", "internal suspend fun previewBackup(encryptedFile: ByteArray, passphrase: CharArray): BackupPreview","preview entry")
replace_once(backup, "            val inserted = database.withTransaction {", """            val existing = database.drawDao().exportAll().associateBy { it.game to it.issue }
            val conflicts = drawRows.count { row ->
                val prior = existing[row.game to row.issue]
                prior != null && (prior.frontNumbers != row.frontNumbers || prior.backNumbers != row.backNumbers)
            }
            val restoreSettings = settingsRow != null && database.userSettingsDao().get() == null
            val summary = listOf(
                "文件中的记录（非实际新增量）",
                "购买记录  " + ticketRows.size + " 条",
                "双色球 " + ticketRows.count { it.game == "SSQ" } + " 条 · 大乐透 " + ticketRows.count { it.game == "DLT" } + " 条",
                "开奖  " + drawRows.size + " 期，其中已核验 " + drawRows.count { it.verified } + " 期",
                "预测锁定 " + lockRows.size + " 条 · 模型档案 " + modelRows.size + " 条",
                "固号与弃号 " + preferenceRows.size + " 条 · 回测 " + backtestRows.size + " 条",
                if (restoreSettings) "将导入备份中的设置" else "保留本机设置",
                "当前有 " + conflicts + " 期开奖号码与本机冲突，将跳过。重复记录不覆盖。固号与弃号冲突时整次恢复取消。"
            ).joinToString("\\n")
            return BackupPreview(summary) {
            val inserted = database.withTransaction {
                check(restoreSettings == (settingsRow != null && database.userSettingsDao().get() == null)) { "设置已变化，请重新预览" }""", "read only summary")
replace_once(backup,"                val drawIds = if (safeDraws.isEmpty())","""                check(drawConflicts == conflicts) { "开奖冲突数量已变化，请重新预览" }
                val drawIds = if (safeDraws.isEmpty())""","conflict refresh")
replace_once(backup,"            return BackupImportSummary(inserted[0]", "            BackupImportSummary(inserted[0]", "defer result")
replace_once(backup, "inserted[6] == 1, inserted[7])", """inserted[6] == 1, inserted[7])
            }""","end confirmation")
settings = screens / "SettingsScreen.kt"
ui = settings.read_text(encoding="utf-8")
begin = ui.index("                                    val result = withContext(Dispatchers.IO) { repository.importBackup")
end = ui.index("                                } catch (error: Exception)", begin)
done = ui[ui.index("                                    val restoredSettings",begin):end]
done = done.replace("                                    onDarkThemeChange(restoredSettings.darkTheme)", "                                    if (result.settingsRestored) onDarkThemeChange(restoredSettings.darkTheme)").replace("                                    onPlainModeChange(restoredSettings.plainMode)", "                                    if (result.settingsRestored) onPlainModeChange(restoredSettings.plainMode)")
ui = ui[:begin] + """                                    val snapshot = withContext(Dispatchers.IO) {
                                        val chars = pass.toCharArray()
                                        try { repository.previewBackup(encrypted, chars) }
                                        finally { chars.fill(0.toChar()); encrypted.fill(0) }
                                    }
                                    restorePreview = snapshot
                                    status = "已读取备份，尚未写入本机。"
""" + ui[end:]
ui = ui.replace("val scope = rememberCoroutineScope()", """val scope = rememberCoroutineScope()
    var restorePreview by remember { mutableStateOf<com.dualai.app.data.local.BackupPreview?>(null) }""")
ui = ui.replace("it.readBytes()", "com.dualai.app.data.local.readBackup(it)")
ui = ui.replace('Text("导入并恢复备份")','Text("选择备份并预览")').replace('恢复失败：','读取备份失败：')
ui = ui.replace('Text("继续")','Text(if (backupAction == "import") "查看预览" else "继续")')
dialog = """
    restorePreview?.let { snapshot ->
        val cancel = {
            snapshot.discard()
            restorePreview = null
            status = "已取消恢复，本机数据未变。"
        }
        AlertDialog(
            onDismissRequest = cancel,
            title = { Text("恢复前核对") },
            text = { Column(Modifier.verticalScroll(rememberScrollState())) { Text(snapshot.summary) } },
            dismissButton = { TextButton(onClick = cancel) { Text("取消") } },
            confirmButton = {
                TextButton(enabled = !busy, onClick = {
                    if (!busy && restorePreview === snapshot) {
                        restorePreview = null
                        busy = true
                        status = "正在合并记录…"
                        scope.launch {
                            var committed = false
                            try {
                                val result = withContext(Dispatchers.IO) { snapshot.confirm() }
                                committed = true
""" + done + """
                            } catch (error: Exception) {
                                status = if (committed) "数据已合并，设置刷新失败，请重新打开应用。"
                                    else "恢复未完成，未写入本次记录。" + (error.message ?: "请重新预览")
                            } finally {
                                busy = false
                            }
                        }
                    }
                }) { Text("确认合并") }
            }
        )
    }
"""
assert '    if (showPasswordDialog) {' in ui and "repository.importBackup" not in ui
settings.write_text(ui.replace("    if (showPasswordDialog) {",dialog+"    if (showPasswordDialog) {"),encoding="utf-8")
previewTest = root.parent / "test/java/com/dualai/app/data/local/BackupPreviewTest.kt"
previewTest.write_text("""package com.dualai.app.data.local

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class BackupPreviewTest {
    private val result = BackupImportSummary(1,0,0,0,0,0,false,0)
    @Test fun confirmedExactlyOnce() {
        var writes = 0
        val preview = BackupPreview("preview") { writes++; result }
        assertEquals(0, writes)
        assertEquals(result, runBlocking { preview.confirm() })
        assertTrue(runCatching { runBlocking { preview.confirm() } }.isFailure)
        assertEquals(1, writes)
    }
    @Test fun cancelNeverWrites() {
        var writes = 0
        val preview = BackupPreview("preview") { writes++; result }
        preview.discard()
        assertTrue(runCatching { runBlocking { preview.confirm() } }.isFailure)
        assertEquals(0, writes)
    }
    @Test fun failureRequiresNewPreview() {
        var tries = 0
        val preview = BackupPreview("preview") { tries++; error("conflict") }
        repeat(2) { assertTrue(runCatching { runBlocking { preview.confirm() } }.isFailure) }
        assertEquals(1, tries)
    }
    @Test fun acceptsExactLimit() {
        val data = ByteArray(9000) { it.toByte() }
        assertArrayEquals(data, readBackup(data.inputStream(), data.size))
    }
    @Test(expected=IllegalArgumentException::class) fun rejectsOversize() {
        readBackup(ByteArray(9001).inputStream(),9000)
    }
    @Test(expected=IllegalArgumentException::class) fun rejectsEmpty() {
        readBackup(ByteArray(0).inputStream())
    }
}
""",encoding="utf-8")

# Issue-scoped purchase ledger, version 5. Keep historical ticket hashes unchanged.
entity = local / "Entities.kt"
replace_once(entity, '["game", "canonicalKey"]', '["game", "issueKey", "canonicalKey"]', "purchase identity")
replace_once(entity, "val createdAt: Long = System.currentTimeMillis()\n)", """val createdAt: Long = System.currentTimeMillis(),
    @ColumnInfo(defaultValue = "''") val issueKey: String = issue.orEmpty()
)""", "normalized issue")
replace_once(db, "version = 4,", "version = 5,", "ledger version")
replace_once(db, "    companion object {", """    companion object {
        val MIGRATION_4_5 = object : Migration(4, 5) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE tickets ADD COLUMN issueKey TEXT NOT NULL DEFAULT ''")
                db.execSQL("UPDATE tickets SET issueKey = COALESCE(issue, '')")
                db.execSQL("DROP INDEX IF EXISTS index_tickets_game_canonicalKey")
                db.execSQL("CREATE UNIQUE INDEX index_tickets_game_issueKey_canonicalKey ON tickets(game, issueKey, canonicalKey)")
            }
        }
""","ledger migration")
replace_once(pkg / "DualApplication.kt", "DualDatabase.MIGRATION_3_4).build()", "DualDatabase.MIGRATION_3_4, DualDatabase.MIGRATION_4_5).build()", "register ledger migration")
dao = local / "Daos.kt"
replace_once(dao, "AND canonicalKey IN (:keys)", "AND issueKey = :period AND canonicalKey IN (:keys)", "check purchase issue")
replace_once(dao, "existingCanonicalKeys(game: String, keys:", "existingCanonicalKeys(game: String, period: String, keys:", "purchase period")
replace_once(dao, "interface TicketDao {", """interface TicketDao {
    @Query("SELECT * FROM tickets WHERE id = :id")
    suspend fun findPurchase(id: Long): TicketEntity?

    @androidx.room.Update
    suspend fun editPurchase(row: TicketEntity): Int
""","edit DAO")
for page in [records, screens / "CustomSelectionScreen.kt"]:
    replace_once(page, "existingCanonicalKeys(game.name, ", "existingCanonicalKeys(game.name, issue.orEmpty(), ", "scope duplicate check")
    t=page.read_text()
    t=t.replace('val issue = issueInput.trim().ifBlank { null }','val issue = com.dualai.app.domain.engine.PurchaseRules.issue(issueInput)')
    page.write_text(t)

engine = pkg / "domain/engine"
(engine / "PurchaseRules.kt").write_text("""package com.dualai.app.domain.engine

object PurchaseRules {
    fun issue(raw: String): String? {
        val text = raw.trim()
        if (text.isEmpty()) return null
        val value = if (text.matches(Regex("[0-9]{5}"))) "20" + text else text
        require(value.matches(Regex("20[0-9]{5}")) && !value.endsWith("000")) { "期号请填 2026123 或 26123，末三位不能为 000" }
        return value
    }

    fun checkMove(oldIssue: String?, newIssue: String?, amount: Int, targetSpend: Long, limit: Int) {
        require(newIssue != null) { "启用预算保护时请填写期号" }
        if (oldIssue != newIssue) require(targetSpend <= limit.toLong() - amount) { "修改后将超过目标期预算，原记录已保留" }
    }
}
""",encoding="utf-8")
t=records.read_text()
t=t.replace('var parsedTickets by remember {','var parsedTickets by remember(game) {').replace('var input by remember {','var input by remember(game) {').replace('var message by remember {','var message by remember(game) {')
t=t.replace('var deleteTarget by remember {','''var editTarget by remember(game) { mutableStateOf<TicketEntity?>(null) }
    var historyIssue by remember(game) { mutableStateOf("") }
    var visibleCount by remember(game, historyIssue) { mutableStateOf(20) }
    var deleteTarget by remember(game) {''')
start=t.index('        SectionCard("本地已保存记录')
end=t.index('        SectionCard("拍照识别',start)
t=t[:start]+t[end:]
t=t.replace('val gameTickets = savedTickets.filter { it.game == game.name }.sortedByDescending { it.createdAt }','''val gameTickets = remember(savedTickets, game, historyIssue) {
                savedTickets.filter { it.game == game.name && (historyIssue.isBlank() || it.issue.orEmpty().contains(historyIssue)) }
            }
            OutlinedTextField(value = historyIssue, onValueChange = { historyIssue = it.filter(Char::isDigit).take(7) },
                label = { Text("按期号筛选，留空显示全部") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Text("同一期相同号码只记一注。不同期可分别保存，未填期号的记录单独去重。", style = MaterialTheme.typography.bodySmall)
            Text("共 " + gameTickets.size + " 注 · 合计 " + String.format(java.util.Locale.ROOT, "%.2f", gameTickets.sumOf { it.amountFen.toLong() } / 100.0) + " 元", style = MaterialTheme.typography.titleMedium)''')
t=t.replace('当前彩种还没有购买记录。','没有符合条件的记录。').replace('gameTickets.forEach { row ->','gameTickets.take(visibleCount).forEach { row ->')
t=t.replace('                        IconButton(onClick = { deleteTarget', '''                        TextButton(onClick = { editTarget = row }) { Text("编辑") }
                        IconButton(onClick = { deleteTarget''')
t=t.replace('''            }
        }
        SectionCard("数据说明")''','''                if (gameTickets.size > visibleCount) {
                    OutlinedButton(onClick = { visibleCount += 20 }, modifier = Modifier.fillMaxWidth()) { Text("查看更多记录") }
                }
            }
        }
        SectionCard("数据说明")''')
t=t.replace("旧版本记录不会自动迁移。V1.0 从空白数据开始；","可编辑期号和号码，金额与原录入时间保持不变。")
t=t.replace('    deleteTarget?.let { target ->', '''    editTarget?.let { target ->
        var period by remember(target) { mutableStateOf(target.issue.orEmpty()) }
        var numbers by remember(target) { mutableStateOf(target.frontNumbers.replace(',', ' ') + " + " + target.backNumbers.replace(',', ' ')) }
        var warning by remember(target) { mutableStateOf("") }
        var writing by remember(target) { mutableStateOf(false) }
        AlertDialog(
            onDismissRequest = { if (!writing) editTarget = null },
            title = { Text("编辑购买记录") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(game.displayName + " · 只修改本机记录，原金额和时间不变。")
                    OutlinedTextField(value = period, onValueChange = { period = it }, enabled = !writing, singleLine = true, label = { Text("期号，如 2026123") })
                    OutlinedTextField(value = numbers, onValueChange = { numbers = it }, enabled = !writing, label = { Text("一注号码，用 + 分隔两区") })
                    if (warning.isNotBlank()) Text(warning, color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = { TextButton(enabled = !writing, onClick = { editTarget = null }) { Text("取消") } },
            confirmButton = { TextButton(enabled = !writing, onClick = {
                writing = true
                scope.launch {
                    try {
                        val nextIssue = com.dualai.app.domain.engine.PurchaseRules.issue(period)
                        val parsed = when (val result = NumberInputParser.parse(numbers, game)) {
                            is ParseResult.Success -> result.tickets.singleOrNull() ?: error("每次只能修改一注")
                            is ParseResult.Failure -> error(result.message)
                        }
                        database.withTransaction {
                            val ledger = database.ticketDao()
                            require(ledger.findPurchase(target.id) == target) { "记录已变化，请关闭后重新打开" }
                            if (nextIssue != target.issue || parsed.canonicalKey != target.canonicalKey) {
                                require(ledger.existingCanonicalKeys(game.name, nextIssue.orEmpty(), listOf(parsed.canonicalKey)).isEmpty()) { "该期已有这注号码，请勿重复保存" }
                            }
                            val limits = database.userSettingsDao().get()
                            if (limits?.budgetEnabled == true) {
                                com.dualai.app.domain.engine.PurchaseRules.checkMove(target.issue, nextIssue, target.amountFen,
                                    ledger.spentForIssue(game.name, nextIssue.orEmpty()), limits.perDrawLimitFen)
                            }
                            check(ledger.editPurchase(target.copy(issue = nextIssue, issueKey = nextIssue.orEmpty(),
                                frontNumbers = parsed.front.joinToString(","), backNumbers = parsed.back.joinToString(","),
                                canonicalKey = parsed.canonicalKey, source = "手动修订")) == 1)
                        }
                        editTarget = null
                        historyIssue = ""
                        android.widget.Toast.makeText(context, "记录已更新", android.widget.Toast.LENGTH_SHORT).show()
                    } catch (e: Exception) {
                        warning = e.message ?: "保存失败，原记录已保留"
                    } finally { writing = false }
                }
            }) { Text("保存修改") } }
        )
    }
    deleteTarget?.let { target ->''')
assert '查看更多记录' in t
records.write_text(t)

(engine / "DrawReview.kt").write_text("""package com.dualai.app.domain.engine

import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.model.Ticket
import com.dualai.app.data.local.DrawEntity

object DrawReview {
    fun zoneCounts(front: List<Int>) = (0..6).map { zone -> front.count { (it - 1) / 5 == zone } }
    fun thirds(front: List<Int>) = listOf(front.count { it <= 12 }, front.count { it in 13..24 }, front.count { it >= 25 })
    fun consecutive(front: List<Int>) = front.sorted().zipWithNext().any { (a,b) -> b == a + 1 }
    fun misses(zones: List<List<Int>>): Pair<Int,Int> {
        var flagged = 0
        var hit = 0
        for (i in 4 until zones.size) for (z in 0..6) {
            if ((i-4 until i).all { zones[it][z] == 0 }) {
                flagged++
                if (zones[i][z] > 0) hit++
            }
        }
        return hit to flagged
    }
    fun format(ticket: Ticket): String {
        fun side(nums: List<Int>) = nums.joinToString(" ") { it.toString().padStart(2,'0') }
        return side(ticket.front) + " + " + side(ticket.back)
    }
    fun report(game: LotteryGame, draws: List<DrawEntity>): List<String> {
        val rows = draws.filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
            .distinctBy { it.issue }.sortedBy { it.issue.toIntOrNull() ?: 0 }.takeLast(100)
        if (rows.isEmpty()) return listOf("暂无已核验记录，请在首页更新开奖。")
        val fronts = rows.map { row ->
            val numbers = row.frontNumbers.split(',', '，', '、', ' ').filter { it.isNotBlank() }.map { it.trim().toInt() }
            require(numbers.distinct().size == game.frontPickCount && numbers.size == game.frontPickCount && numbers.all { it in 1..game.frontPoolSize })
            numbers
        }
        return buildList {
            add("截至 " + rows.last().issue + " 期 · 最近 " + rows.size + " 条已核验记录")
            add("有连号的记录  " + fronts.count { consecutive(it) } + " / " + fronts.size)
            if (fronts.size > 1) {
                val repeated = fronts.zipWithNext().count { (a,b) -> a.any { it in b } }
                add("与上一条有重号  " + repeated + " / " + (fronts.size - 1))
            }
            if (game == LotteryGame.DLT) {
                val zones = fronts.map { zoneCounts(it) }
                val recent = zones.takeLast(5)
                add("前区七区 · 每区 5 个号，最近 " + recent.size + " 条出号数从旧到新")
                for (z in 0..6) {
                    val values = recent.map { it[z] }
                    val flag = when {
                        values.size >= 4 && values.takeLast(4).all { it == 0 } -> "连续空区"
                        values.size >= 2 && values.takeLast(2).all { it >= 3 } -> "连续密集"
                        values.size >= 3 && values.takeLast(3).all { it <= 1 } -> "连续偏少"
                        else -> ""
                    }
                    add((z*5+1).toString().padStart(2,'0') + "–" + (z*5+5).toString().padStart(2,'0') + "    " + values.joinToString("   ") + "   " + flag)
                }
                add("三分区 01–12 / 13–24 / 25–35")
                fronts.indices.toList().takeLast(5).forEach { i -> add(rows[i].issue + "    " + thirds(fronts[i]).joinToString("  /  ")) }
                val (miss, total) = misses(zones)
                add(if (total == 0) "尚无可检验的连续四次空区样本。" else "若排除连续 4 条未出号的区，" + total + " 次排除中有 " + miss + " 次会漏掉下一条的开奖号码。每个区单独计次。")
            }
            add("按已核验记录相邻顺序统计，缺期时可能不连续。历史形态不改变单注一等奖概率，不自动排除号码。")
        }
    }
}
""",encoding="utf-8")
cold = screens / "ColdHotScreen.kt"
replace_once(cold, '        SectionCard("数据范围") {', '''        val review = remember(game, verifiedDraws) {
            runCatching { com.dualai.app.domain.engine.DrawReview.report(game, verifiedDraws) }
                .getOrElse { listOf("开奖记录格式异常，请检查数据。") }
        }
        SectionCard(if (game == LotteryGame.DLT) "七区断区与误杀复盘" else "红球连号与重号") {
            review.forEachIndexed { index, line ->
                Text(line, style = MaterialTheme.typography.bodyMedium,
                    color = if (index == 0) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface)
            }
        }
        SectionCard("数据范围") {''',"review")
replace_once(selection, '                Text("生成结果", style = MaterialTheme.typography.titleMedium)', '''                Text("生成结果", style = MaterialTheme.typography.titleMedium)
                TextButton(onClick = {
                    val lines = tickets.joinToString("\\n") { com.dualai.app.domain.engine.DrawReview.format(it) }
                    val clipboard = context.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                    clipboard.setPrimaryClip(android.content.ClipData.newPlainText("DUAL", lines))
                    android.widget.Toast.makeText(context, "已复制 " + tickets.size + " 注", android.widget.Toast.LENGTH_SHORT).show()
                }) { Text("复制全部") }''',"copy")
replace_once(selection, '                Text("有效去重组合：', '''                Text("基本投注金额 " + (tickets.size * game.basicPriceFen / 100.0) + " 元 · 重复 " + (tickets.size - result.distinctTicketCount) + " 注", style = MaterialTheme.typography.bodyMedium)
                Text("同一期重复号码不增加一等奖覆盖。公平开奖下，同注数且不重复的方案一等奖概率相同。", style = MaterialTheme.typography.bodySmall)
                Text("有效去重组合：''',"coverage")
replace_once(settings, '        SectionCard("隐私与权限") {','''        SectionCard("使用说明 · 从更新到复盘") {
            Text("1  首页更新开奖。研究模型至少需要 20 期已核验记录，未核验数据不参与判奖。")
            Text("2  选号页可选智能或自定义。固定号每注保留，弃号暂不入选。有效期为 0 时长期生效。重新保存会重设周期。")
            Text("3  查看本套方案的去重注数与金额。模型票数表示意见一致程度，不能当成中奖率。复制全部后，可在记录页粘贴核对。")
            Text("4  记录页只保存实际购票。输入期号、核对识别结果后保存。同一注跨期可分别登记，重复购买同一期同一注暂不支持倍数记账。")
            Text("5  数据页可查冷热、概率和模型竞争。遗漏指距上次出现的期数。Z 值表示历史频次偏离理论均值的程度。断区表示区内没有开出号码。")
            Text("6  开奖后在记录页按期号核对。上期未中不会提高下期命中率，不建议因亏损加注。预算保护可在设置中开启。")
            Text("7  换机前导出加密备份，保管好密码。恢复时先预览再合并，冲突时保留原记录。")
        }
        SectionCard("隐私与权限") {''',"guide")
probability = screens / "ProbabilityScreen.kt"
replace_once(probability,'val rows = savedTickets.filter { it.game == game.name && it.issue == issueInput }','''val lookupIssue = runCatching { com.dualai.app.domain.engine.PurchaseRules.issue(issueInput) }.getOrNull()
                val rows = savedTickets.filter { lookupIssue != null && it.game == game.name && it.issue == lookupIssue }''',"short issue lookup")
test.with_name("LedgerReviewTest.kt").write_text("""package com.dualai.app.domain.engine

import com.dualai.app.domain.model.*
import com.dualai.app.domain.parser.*
import com.dualai.app.data.local.TicketEntity
import org.junit.Assert.*
import org.junit.Test

class LedgerReviewTest {
    @Test fun period() {
        assertEquals("2026123",PurchaseRules.issue("26123"))
        assertEquals("2026123",PurchaseRules.issue(" 2026123 "))
        assertNull(PurchaseRules.issue(""))
        assertTrue(runCatching { PurchaseRules.issue("2026000") }.isFailure)
    }
    @Test fun ledgerKey() {
        fun key(period: String?) = TicketEntity(game="SSQ",frontNumbers="",backNumbers="",canonicalKey="A",source="manual",purchaseDate=null,issue=period,amountFen=200).issueKey
        assertNotEquals(key("2026001"),key("2026002"))
        assertEquals("",key(null))
    }
    @Test fun budgetMove() {
        PurchaseRules.checkMove("2026001","2026002",200,800L,1000)
        PurchaseRules.checkMove("2026001","2026001",200,1000L,1000)
        assertTrue(runCatching { PurchaseRules.checkMove(null,"2026002",200,801L,1000) }.isFailure)
        assertTrue(runCatching { PurchaseRules.checkMove("2026001",null,200,0L,1000) }.isFailure)
    }
    @Test fun zoneEdges() {
        assertEquals(listOf(2,1,0,0,0,0,2), DrawReview.zoneCounts(listOf(1,5,6,31,35)))
        assertEquals(listOf(1,2,2),DrawReview.thirds(listOf(12,13,24,25,35)))
    }
    @Test fun noFutureLeakage() {
        val before = List(4) { listOf(0,1,1,1,1,1,0) }
        assertEquals(0 to 0,DrawReview.misses(before))
        assertEquals(1 to 2,DrawReview.misses(before + listOf(listOf(1,0,1,1,1,1,0))))
    }
    @Test fun pairCheck() {
        assertTrue(DrawReview.consecutive(listOf(9,4,8)))
        assertFalse(DrawReview.consecutive(listOf(1,3,5)))
    }
    @Test fun clipboardRoundTrip() {
        for (game in LotteryGame.values()) {
            val ticket = Ticket.create(game,(1..game.frontPickCount).toList(),(1..game.backPickCount).toList())
            val text = DrawReview.format(ticket)
            val result = NumberInputParser.parse(text + System.lineSeparator() + text,game) as ParseResult.Success
            assertEquals(listOf(ticket,ticket),result.tickets)
        }
    }
}
""",encoding="utf-8")
