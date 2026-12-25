#!/usr/bin/env python3
"""Persist DUAL AI custom-builder drafts across navigation, process restarts and backups."""
from pathlib import Path
import sys

project = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dual_source/DUAL_AI_V1.0_Android")
if not project.exists():
    raise SystemExit(f"Android project not found: {project}")


def read(rel: str) -> str:
    path = project / rel
    if not path.exists():
        raise SystemExit(f"Required file missing: {path}")
    return path.read_text(encoding="utf-8")


def write(rel: str, content: str) -> None:
    path = project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one {label} anchor, found {count}")
    return text.replace(old, new, 1)

codec_path = "app/src/main/java/com/dualai/app/domain/engine/CustomPlanDraftCodec.kt"
codec_source = Path(__file__).with_name("CustomPlanDraftCodec.kt").read_text(encoding="utf-8")
write(codec_path, codec_source)

rel = "app/src/main/java/com/dualai/app/DualApplication.kt"
text = read(rel)
text = replace_once(
    text,
    "    val ready=MutableStateFlow(0)\n    override fun onCreate() {\n        super.onCreate()\n        CoroutineScope(SupervisorJob()+Dispatchers.IO).launch {",
    "    val ready=MutableStateFlow(0)\n    val applicationScope = CoroutineScope(SupervisorJob()+Dispatchers.IO)\n    override fun onCreate() {\n        super.onCreate()\n        applicationScope.launch {",
    "application IO scope"
)
write(rel, text)

rel = "app/src/main/java/com/dualai/app/data/local/Daos.kt"
text = read(rel)
if "suspend fun upsertPlan(plan:SavedPlan)" not in text:
    text = replace_once(
        text,
        "    @Insert(onConflict = OnConflictStrategy.IGNORE)\n    suspend fun addPlan(plan:SavedPlan):Long\n",
        "    @Insert(onConflict = OnConflictStrategy.IGNORE)\n    suspend fun addPlan(plan:SavedPlan):Long\n    @Insert(onConflict = OnConflictStrategy.REPLACE)\n    suspend fun upsertPlan(plan:SavedPlan)\n",
        "saved plan upsert DAO"
    )
write(rel, text)

rel = "app/src/main/java/com/dualai/app/ui/screens/BuilderScreen.kt"
text = read(rel)
text = replace_once(
    text,
    "    val db = (context.applicationContext as DualApplication).database\n",
    "    val app = context.applicationContext as DualApplication\n    val db = app.database\n    val savedPlansState by db.ticketDao().plans().collectAsStateWithLifecycle(initialValue = null)\n",
    "builder saved-plan flow"
)
text = replace_once(
    text,
    "    val latest = history?.filter { it.verified && it.confirmedBy.isNotBlank() }?.maxByOrNull { it.issue }\n",
    "    val latest = history?.filter { it.verified && it.confirmedBy.isNotBlank() }?.maxByOrNull { it.issue }\n    val currentSourceFingerprint = remember(game, history, prefs) {\n        val material = buildString {\n            append(game.name).append('\\n')\n            history.orEmpty().filter { it.verified && it.confirmedBy.isNotBlank() }.sortedBy { it.issue }.forEach { row ->\n                append(row.issue).append('|').append(row.drawDate).append('|').append(row.frontNumbers).append('|')\n                    .append(row.backNumbers).append('|').append(row.rawPayloadHash).append('|').append(row.confirmedBy).append('\\n')\n            }\n            prefs.orEmpty().sortedWith(compareBy<com.dualai.app.data.local.NumberPreferenceEntity> { it.side }.thenBy { it.number }.thenBy { it.kind }.thenBy { it.id }).forEach { row ->\n                append(row.side).append('|').append(row.number).append('|').append(row.kind).append('|')\n                    .append(row.createdAtDrawCount).append('|').append(row.durationDraws).append('|')\n                    .append(row.anchorIssue).append('|').append(row.elapsedAtAnchor).append('\\n')\n            }\n        }\n        java.security.MessageDigest.getInstance(\"SHA-256\").digest(material.toByteArray(Charsets.UTF_8))\n            .joinToString(\"\") { (it.toInt() and 0xff).toString(16).padStart(2, '0') }\n    }\n",
    "builder source fingerprint"
)
text = replace_once(
    text,
    "    var plan by remember { mutableStateOf(PlanOptions()) }\n",
    "    var plan by remember(game) { mutableStateOf(PlanOptions(consecutiveMax = game.frontPickCount - 1, repeatMax = game.frontPickCount)) }\n",
    "game-aware default plan options"
)
text = replace_once(
    text,
    "    var stale by remember { mutableStateOf(false) }\n    fun changed() { stale = true; notice = \"条件已更改，请重新生成。原锁定项会重新检查。\" }\n",
    "    var stale by remember { mutableStateOf(false) }\n    var sourceFingerprint by remember(game) { mutableStateOf(\"\") }\n    var hydrated by remember(game) { mutableStateOf(false) }\n    var saveJob by remember(game) { mutableStateOf<Job?>(null) }\n    fun changed() { stale = true; notice = \"条件已更改，请重新生成。原锁定项会重新检查。\" }\n",
    "builder persistence state"
)
text = replace_once(
    text,
    "    val b = if(ssq) \"蓝球\" else \"后区\"\n    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {\n        PageTitle(\"自定义生成\",\"按个人条件组合，不使用实验评分。切换页面前请复制需要保留的结果。\")\n",
    "    val b = if(ssq) \"蓝球\" else \"后区\"\n    LaunchedEffect(game, savedPlansState, history, prefs, currentSourceFingerprint) {\n        val records = savedPlansState ?: return@LaunchedEffect\n        if (!hydrated && history != null && prefs != null) {\n            val record = records.firstOrNull { it.slot == CustomPlanDraftCodec.slot(game) }\n            if (record != null) {\n                val draft = runCatching { CustomPlanDraftCodec.decode(record.payload) }.getOrElse { error ->\n                    notice = \"本机自定义草稿读取失败：\" + (error.message ?: \"数据格式异常\")\n                    null\n                }\n                if (draft != null && draft.game == game) {\n                    count = draft.count; budget = draft.budget; budgetPeriod = draft.budgetPeriod; optimize = draft.optimize\n                    fields.clear(); fields.addAll(draft.fields)\n                    rows = draft.rows; pinned = draft.rows.filter { it.canonicalKey in draft.pinnedKeys }.toSet()\n                    plan = draft.plan; stale = draft.stale || (draft.sourceFingerprint.isNotBlank() && draft.sourceFingerprint != currentSourceFingerprint)\n                    sourceFingerprint = draft.sourceFingerprint; old = draft.old; baseline = draft.baseline\n                    details = draft.details; show = draft.showAdvanced\n                    if (stale && !draft.stale) notice = \"开奖历史或固号/弃号设置已变化，旧方案已标记过期，请重新生成。\"\n                }\n            }\n            hydrated = true\n        }\n    }\n    LaunchedEffect(currentSourceFingerprint, sourceFingerprint, rows) {\n        if (rows.isNotEmpty() && sourceFingerprint.isNotBlank() && sourceFingerprint != currentSourceFingerprint) {\n            stale = true\n            notice = \"开奖历史或固号/弃号设置已变化，旧方案已标记过期，请重新生成。\"\n        }\n    }\n    val draftSnapshot = CustomPlanDraft(\n        game = game, count = count, budget = budget, budgetPeriod = budgetPeriod, optimize = optimize,\n        fields = fields.toList(), rows = rows, pinnedKeys = pinned.map { it.canonicalKey }.toSet(), plan = plan,\n        stale = stale, showAdvanced = show, details = details, sourceFingerprint = sourceFingerprint, old = old, baseline = baseline\n    )\n    LaunchedEffect(game, hydrated, draftSnapshot) {\n        if (hydrated) {\n            saveJob?.cancel()\n            saveJob = app.applicationScope.launch {\n                if (draftSnapshot.rows.isEmpty()) delay(160)\n                db.ticketDao().upsertPlan(\n                    SavedPlan(CustomPlanDraftCodec.slot(game), CustomPlanDraftCodec.encode(draftSnapshot), System.currentTimeMillis())\n                )\n            }\n        }\n    }\n    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {\n        PageTitle(\"自定义生成\",\"方案、条件和锁定注自动保存在本机；切换页面或重新打开后可继续。\")\n",
    "builder hydration and autosave"
)
text = replace_once(
    text,
    "            Text(\"已保存的固号与弃号同步生效。以下条件只在本页使用。\",style=MaterialTheme.typography.bodySmall)\n",
    "            Text(\"已保存的固号与弃号同步生效；本页附加条件、生成结果和锁定注会分别按彩种自动保存。\",style=MaterialTheme.typography.bodySmall)\n",
    "builder persistence copy"
)
text = replace_once(
    text,
    "                        plan=o\n                        rows=result.first\n                        baseline=if(o.optimize) result.second?.let { TopPlan.report(it) } else null\n",
    "                        plan=o\n                        rows=result.first\n                        sourceFingerprint=currentSourceFingerprint\n                        baseline=if(o.optimize) result.second?.let { TopPlan.report(it) } else null\n",
    "builder generation source snapshot"
)
text = replace_once(
    text,
    "        val sets=remember(saved,game){ saved.filter { it.slot.startsWith(game.name) }.associate {\n",
    "        val sets=remember(saved,game){ saved.filter { it.slot == game.name+\"A\" || it.slot == game.name+\"B\" }.associate {\n",
    "comparison slots exclude custom drafts"
)
write(rel, text)

rel = "app/src/main/java/com/dualai/app/data/local/BackupRepository.kt"
text = read(rel)
text = replace_once(
    text,
    "import com.dualai.app.domain.engine.DrawValidation\nimport com.dualai.app.domain.engine.TicketPayloadCodec\n",
    "import com.dualai.app.domain.engine.DrawValidation\nimport com.dualai.app.domain.engine.CustomPlanDraftCodec\nimport com.dualai.app.domain.engine.GeneratedPlanPayloadCodec\nimport com.dualai.app.domain.engine.TicketPayloadCodec\n",
    "backup codec import"
)
text = replace_once(
    text,
    "            val plans = parseArray(root,\"plans\",4) { item ->\n                val plan = SavedPlan(item.getString(\"slot\"),item.getString(\"payload\"),item.getLong(\"savedAt\"))\n                val rows = com.dualai.app.domain.engine.TicketPayloadCodec.decode(plan.payload)\n                require(rows.size in 1..30 && rows.all { plan.slot in listOf(it.game.name+\"A\",it.game.name+\"B\") })\n                plan\n            }\n",
    "            val plans = parseArray(root,\"plans\",10) { item ->\n                val plan = SavedPlan(item.getString(\"slot\"),item.getString(\"payload\"),item.getLong(\"savedAt\"))\n                val comparisonSlots = LotteryGame.values().flatMap { listOf(it.name+\"A\",it.name+\"B\") }.toSet()\n                when {\n                    plan.slot in comparisonSlots -> {\n                        val rows = TicketPayloadCodec.decode(plan.payload)\n                        require(rows.size in 1..30 && rows.all { plan.slot == it.game.name+\"A\" || plan.slot == it.game.name+\"B\" })\n                    }\n                    plan.slot.startsWith(\"__GENERATED__\") -> {\n                        val snapshot = GeneratedPlanPayloadCodec.decode(plan.payload)\n                        val expected = GeneratedPlanPayloadCodec.slot(snapshot.tickets.first().game.name, plan.slot.endsWith(\"_RESEARCH\"))\n                        require(plan.slot == expected)\n                    }\n                    plan.slot.startsWith(\"CUSTOM_DRAFT_\") -> {\n                        val draft = CustomPlanDraftCodec.decode(plan.payload)\n                        require(plan.slot == CustomPlanDraftCodec.slot(draft.game))\n                    }\n                    else -> error(\"备份中包含未知的自定义方案槽位\")\n                }\n                plan\n            }\n",
    "backup plan validation"
)
text = replace_once(
    text,
    "                \"对比方案 \"+plans.size+\" 份（仅填空位）\",\n",
    "                \"对比方案 \"+plans.count { it.slot.endsWith(\"A\") || it.slot.endsWith(\"B\") }+\" 份 · 生成结果 \"+plans.count { it.slot.startsWith(\"__GENERATED__\") }+\" 份 · 自定义草稿 \"+plans.count { it.slot.startsWith(\"CUSTOM_DRAFT_\") }+\" 份（仅填空位）\",\n",
    "backup preview plan summary"
)
write(rel, text)

test_path = "app/src/test/java/com/dualai/app/domain/engine/CustomPlanDraftCodecTest.kt"
test_source = r'''package com.dualai.app.domain.engine

import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.model.Ticket
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CustomPlanDraftCodecTest {
    @Test fun roundTripPreservesInputsResultsOrderLocksAndReports() {
        val game = LotteryGame.SSQ
        val first = Ticket.create(game, listOf(6, 1, 2, 3, 4, 5), listOf(9))
        val second = Ticket.create(game, listOf(7, 8, 9, 10, 11, 12), listOf(10))
        val rows = listOf(second, first)
        val options = PlanOptions(
            c = NumberConstraints(setOf(1), setOf(33), setOf(2), setOf(16)),
            frontMin = mapOf(3 to 2), backMin = mapOf(4 to 1),
            pairMax = 4, consecutiveMax = 3, previous = setOf(5, 6), repeatMax = 2, optimize = true
        )
        val draft = CustomPlanDraft(
            game = game, count = "2", budget = "4", budgetPeriod = "2026126", optimize = true,
            fields = listOf("01 02 03", "04", "01", "02", "33", "16", "03:2", "04:1", "4", "3", "2"),
            rows = rows, pinnedKeys = setOf(first.canonicalKey), plan = options, stale = false,
            showAdvanced = true, details = "已保留 1 注 | 条件：03:2\n继续", sourceFingerprint = "abc123",
            old = TopPlan.report(listOf(first)), baseline = TopPlan.report(rows)
        )
        val restored = CustomPlanDraftCodec.decode(CustomPlanDraftCodec.encode(draft))
        assertEquals(draft, restored)
        assertEquals(listOf(second.canonicalKey, first.canonicalKey), restored.rows.map { it.canonicalKey })
        assertEquals(setOf(first.canonicalKey), restored.pinnedKeys)
    }

    @Test fun emptyDraftCanPersistBeforeFirstGeneration() {
        val draft = CustomPlanDraft(
            game = LotteryGame.DLT, count = "5", budget = "10", budgetPeriod = "", optimize = false,
            fields = List(11) { "" }, rows = emptyList(), pinnedKeys = emptySet(), plan = PlanOptions(consecutiveMax = 4, repeatMax = 5),
            stale = false, showAdvanced = false, details = "", sourceFingerprint = "", old = null, baseline = null
        )
        val restored = CustomPlanDraftCodec.decode(CustomPlanDraftCodec.encode(draft))
        assertEquals(draft, restored)
        assertTrue(restored.rows.isEmpty())
        assertFalse(restored.stale)
    }

    @Test fun eachLotteryHasAnIndependentDraftSlot() {
        assertTrue(CustomPlanDraftCodec.slot(LotteryGame.SSQ) != CustomPlanDraftCodec.slot(LotteryGame.DLT))
        assertEquals("CUSTOM_DRAFT_SSQ", CustomPlanDraftCodec.slot(LotteryGame.SSQ))
        assertEquals("CUSTOM_DRAFT_DLT", CustomPlanDraftCodec.slot(LotteryGame.DLT))
    }

    @Test(expected = IllegalArgumentException::class)
    fun corruptDraftIsRejected() {
        CustomPlanDraftCodec.decode("not-a-custom-draft")
    }
}
'''
write(test_path, test_source)

device_test_path = "app/src/androidTest/java/com/dualai/app/CustomPlanPersistenceDeviceTest.kt"
device_test_source = r'''package com.dualai.app

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.dualai.app.domain.engine.CustomPlanDraftCodec
import com.dualai.app.domain.model.LotteryGame
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class CustomPlanPersistenceDeviceTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()

    private fun awaitText(value: String) {
        ui.waitUntil(60_000) { ui.onAllNodesWithText(value).fetchSemanticsNodes().isNotEmpty() }
    }

    private fun awaitEnabledText(value: String) {
        ui.waitUntil(60_000) { ui.onAllNodes(hasText(value) and isEnabled()).fetchSemanticsNodes().isNotEmpty() }
    }

    @Test fun generatedPlanAndPinnedTicketSurviveNavigationAndActivityRecreation() {
        awaitText("首页")
        val db = (ui.activity.application as DualApplication).database
        val slot = CustomPlanDraftCodec.slot(LotteryGame.SSQ)
        runBlocking { db.ticketDao().saved().filter { it.slot == slot }.forEach { db.ticketDao().deletePlan(it) } }
        try {
            ui.onNodeWithText("选号").performClick()
            awaitText("正式选号")
            ui.onNodeWithText("自定义生成").performClick()
            awaitEnabledText("生成方案")
            ui.onNodeWithText("生成方案").performScrollTo().performClick()
            awaitText("一、二等奖联合覆盖")
            ui.onAllNodesWithText("锁定本注").onFirst().performScrollTo().performClick()
            awaitText("已锁定 · 点击解除")

            val before = runBlocking {
                val record = db.ticketDao().saved().first { it.slot == slot }
                CustomPlanDraftCodec.decode(record.payload)
            }
            check(before.rows.isNotEmpty() && before.pinnedKeys.isNotEmpty())

            ui.onNodeWithText("数据").performClick()
            awaitText("冷热号")
            ui.onNodeWithText("选号").performClick()
            awaitText("正式选号")
            ui.onNodeWithText("自定义生成").performClick()
            awaitText("一、二等奖联合覆盖")
            awaitText("已锁定 · 点击解除")

            val afterNavigation = runBlocking {
                val record = db.ticketDao().saved().first { it.slot == slot }
                CustomPlanDraftCodec.decode(record.payload)
            }
            assertEquals(before.rows, afterNavigation.rows)
            assertEquals(before.pinnedKeys, afterNavigation.pinnedKeys)
            assertEquals(before.fields, afterNavigation.fields)

            ui.activityRule.scenario.recreate()
            awaitText("一、二等奖联合覆盖")
            awaitText("已锁定 · 点击解除")
            val afterRecreation = runBlocking {
                val record = db.ticketDao().saved().first { it.slot == slot }
                CustomPlanDraftCodec.decode(record.payload)
            }
            assertEquals(before, afterRecreation)
            android.util.Log.i("DualCustomPlanTest", "CUSTOM_PLAN_DRAFT_NAVIGATION_AND_RECREATION_OK")
        } finally {
            runBlocking { db.ticketDao().saved().filter { it.slot == slot }.forEach { db.ticketDao().deletePlan(it) } }
        }
    }
}
'''
write(device_test_path, device_test_source)

rel = "app/build.gradle.kts"
text = read(rel)
if 'versionName = "1.1.1"' in text:
    text = replace_once(text, "        versionCode = 12\n        versionName = \"1.1.1\"\n", "        versionCode = 13\n        versionName = \"1.1.2\"\n", "app version bump")
elif 'versionName = "1.1.2"' not in text:
    raise SystemExit("Unexpected app version while applying custom-plan persistence")
write(rel, text)

print("PASS: custom plan persistence patch applied")
print("- per-lottery draft slots in existing Room saved_plans table")
print("- automatic restore and debounced app-scope autosave")
print("- custom fields, generated rows, pin locks, plan options and coverage reports persisted")
print("- custom drafts included in encrypted backup validation")
print("- comparison A/B slots isolated from custom draft slots")
print("- UI navigation/recreation instrumentation test added")
print("- version bumped to 1.1.2 / versionCode 13")
