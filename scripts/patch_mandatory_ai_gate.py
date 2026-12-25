from pathlib import Path

BASE = Path("dual_source/DUAL_AI_V1.0_Android")

def patch(path, old, new, label):
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if old not in source:
        raise SystemExit("Missing patch anchor: " + label)
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch_last(path, old, new, label):
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    index = source.rfind(old)
    if index < 0:
        raise SystemExit("Missing patch anchor: " + label)
    path.write_text(source[:index] + new + source[index + len(old):], encoding="utf-8")

entities = BASE / "app/src/main/java/com/dualai/app/data/local/Entities.kt"
entities_source = entities.read_text(encoding="utf-8")
if "data class AiAnalysisGateEntity" not in entities_source:
    marker = 'tableName = "number_preferences",'
    marker_index = entities_source.find(marker)
    if marker_index < 0:
        raise SystemExit("Missing patch anchor: AI gate entity marker")
    annotation_start = entities_source.rfind("@Entity(", 0, marker_index)
    if annotation_start < 0:
        raise SystemExit("Missing patch anchor: AI gate entity annotation")
    gate_block = '''@Entity(tableName = "ai_analysis_gates")
data class AiAnalysisGateEntity(
    @PrimaryKey val game: String,
    val fingerprint: String,
    val cutoffIssue: String,
    val drawCount: Int,
    val ticketCount: Int,
    val modelCount: Int,
    val randomBaselineCount: Int,
    val completedAt: Long,
    val summary: String
)

'''
    entities_source = entities_source[:annotation_start] + gate_block + entities_source[annotation_start:]
    entities.write_text(entities_source, encoding="utf-8")

daos = BASE / "app/src/main/java/com/dualai/app/data/local/Daos.kt"
dao_block = '''

@Dao
interface AiAnalysisGateDao {
    @Query("SELECT * FROM ai_analysis_gates WHERE game = :game LIMIT 1")
    fun observe(game: String): Flow<AiAnalysisGateEntity?>

    @Query("SELECT * FROM ai_analysis_gates WHERE game = :game LIMIT 1")
    suspend fun get(game: String): AiAnalysisGateEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(row: AiAnalysisGateEntity)

    @Query("DELETE FROM ai_analysis_gates WHERE game = :game")
    suspend fun invalidate(game: String): Int
}
'''
source = daos.read_text(encoding="utf-8")
if "interface AiAnalysisGateDao" not in source:
    daos.write_text(source.rstrip() + dao_block, encoding="utf-8")

database = BASE / "app/src/main/java/com/dualai/app/data/local/DualDatabase.kt"
patch(database,
    'entities = [SavedPlan::class, TicketEntity::class, DrawEntity::class, PredictionLockEntity::class, ModelForecastEntity::class, UserSettingsEntity::class, NumberPreferenceEntity::class, SyncStatusEntity::class, BacktestRunEntity::class],\n    version = 6',
    'entities = [SavedPlan::class, TicketEntity::class, DrawEntity::class, PredictionLockEntity::class, ModelForecastEntity::class, UserSettingsEntity::class, NumberPreferenceEntity::class, SyncStatusEntity::class, BacktestRunEntity::class, AiAnalysisGateEntity::class],\n    version = 7',
    "database version and entity")
patch(database,
    '    abstract fun backtestRunDao(): BacktestRunDao\n\n    companion object {',
    '''    abstract fun backtestRunDao(): BacktestRunDao
    abstract fun aiAnalysisGateDao(): AiAnalysisGateDao

    companion object {
        val MIGRATION_6_7 = object : Migration(6, 7) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("CREATE TABLE IF NOT EXISTS ai_analysis_gates (game TEXT NOT NULL PRIMARY KEY, fingerprint TEXT NOT NULL, cutoffIssue TEXT NOT NULL, drawCount INTEGER NOT NULL, ticketCount INTEGER NOT NULL, modelCount INTEGER NOT NULL, randomBaselineCount INTEGER NOT NULL, completedAt INTEGER NOT NULL, summary TEXT NOT NULL)")
            }
        }
''',
    "database migration and dao")

vault = BASE / "app/src/main/java/com/dualai/app/data/local/Vault.kt"
patch(vault,
    '.addMigrations(DualDatabase.MIGRATION_1_2,DualDatabase.MIGRATION_2_3,DualDatabase.MIGRATION_3_4,DualDatabase.MIGRATION_4_5,DualDatabase.MIGRATION_5_6)',
    '.addMigrations(DualDatabase.MIGRATION_1_2,DualDatabase.MIGRATION_2_3,DualDatabase.MIGRATION_3_4,DualDatabase.MIGRATION_4_5,DualDatabase.MIGRATION_5_6,DualDatabase.MIGRATION_6_7)',
    "vault migration registration")
patch(vault,
    '"sync_status","backtest_runs","saved_plans"',
    '"sync_status","backtest_runs","saved_plans","ai_analysis_gates"',
    "legacy vault table migration")

draw_daos = BASE / "app/src/main/java/com/dualai/app/data/local/Daos.kt"
patch(draw_daos,
    '    @Insert(onConflict = OnConflictStrategy.IGNORE)\n    suspend fun insert(draw: DrawEntity): Long',
    '    @Insert(onConflict = OnConflictStrategy.IGNORE)\n    suspend fun insert(draw: DrawEntity): Long\n\n    @Query("DELETE FROM draws WHERE game = :game AND issue = :issue")\n    suspend fun deleteByIssue(game: String, issue: String): Int',
    "draw fixture cleanup dao")

gate_engine = BASE / "app/src/main/java/com/dualai/app/domain/engine/AiAnalysisGate.kt"
gate_engine.parent.mkdir(parents=True, exist_ok=True)
gate_engine.write_text('''package com.dualai.app.domain.engine

import com.dualai.app.data.local.DrawEntity
import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.rules.OfficialRules
import java.security.MessageDigest

/**
 * A formal selection is unlocked only by a successful A-H + R analysis of the
 * current trusted draw snapshot and the exact saved user constraints.
 */
object AiAnalysisGate {
    fun fingerprint(
        game: LotteryGame,
        input: List<DrawEntity>,
        ticketCount: Int,
        constraints: NumberConstraints
    ): String {
        require(ticketCount in listOf(5, 10, 20, 30)) { "AI前置分析注数无效" }
        val trusted = input.asSequence()
            .filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
            .distinctBy { it.issue }
            .sortedWith(compareBy<DrawEntity> { it.drawDateBoundaryEpochMillis ?: 0L }.thenBy { it.issue })
            .toList()
        val payload = buildString {
            append("DUAL-AI-PREFLIGHT-v1|").append(game.name).append('|')
            append("rule=").append(if (game == LotteryGame.SSQ) OfficialRules.ssq2026.version else OfficialRules.dlt2026.version).append('|')
            append("tickets=").append(ticketCount).append('|')
            append("models=").append(ResearchModelRegistry.definitions.joinToString(",") {
                it.id.id + ":" + it.version
            }).append("|R:1.0.0|")
            append("fixedFront=").append(constraints.fixedFront.sorted().joinToString(",")).append('|')
            append("excludedFront=").append(constraints.excludedFront.sorted().joinToString(",")).append('|')
            append("fixedBack=").append(constraints.fixedBack.sorted().joinToString(",")).append('|')
            append("excludedBack=").append(constraints.excludedBack.sorted().joinToString(",")).append('|')
            trusted.forEach { draw ->
                append(draw.issue).append('|')
                    .append(draw.drawDate).append('|')
                    .append(draw.drawDateBoundaryEpochMillis ?: 0L).append('|')
                    .append(draw.frontNumbers).append('|')
                    .append(draw.backNumbers).append('|')
                    .append(draw.rawPayloadHash).append('|')
                    .append(draw.confirmedBy).append('\\n')
            }
        }
        return MessageDigest.getInstance("SHA-256")
            .digest(payload.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
    }
}
''', encoding="utf-8")

sync_repo = BASE / "app/src/main/java/com/dualai/app/data/local/DrawSyncRepository.kt"
patch(sync_repo,
    '    suspend fun sync(game: LotteryGame, limit: Int): DrawSyncSummary = locks.getValue(game).withLock { update(game,limit) }',
    '''    suspend fun sync(game: LotteryGame, limit: Int): DrawSyncSummary = locks.getValue(game).withLock {
        database.aiAnalysisGateDao().invalidate(game.name)
        try {
            update(game,limit)
        } finally {
            database.aiAnalysisGateDao().invalidate(game.name)
        }
    }''',
    "sync invalidates AI preflight before network attempt")
patch(sync_repo,
    '        database.aiAnalysisGateDao().invalidate(game.name)\n        return DrawSyncSummary(report, inserted, confirmed, conflicts.distinct(), settled, warnings)',
    '        return DrawSyncSummary(report, inserted, confirmed, conflicts.distinct(), settled, warnings)',
    "remove end-of-sync invalidation")

selection = BASE / "app/src/main/java/com/dualai/app/ui/screens/SelectionScreen.kt"
patch(selection,
    'import com.dualai.app.domain.engine.ModelCompetitionEngine',
    '''import com.dualai.app.domain.engine.ModelCompetitionEngine
import com.dualai.app.domain.engine.AiAnalysisGate
import com.dualai.app.domain.engine.ResearchModelRegistry''',
    "selection imports")
patch(selection,
    '    val guardSettings by database.userSettingsDao().observe().collectAsStateWithLifecycle(initialValue=null)',
    '''    val guardSettings by database.userSettingsDao().observe().collectAsStateWithLifecycle(initialValue=null)
    val aiAnalysisGate by remember(game) { database.aiAnalysisGateDao().observe(game.name) }.collectAsStateWithLifecycle(initialValue=null)''',
    "selection observes AI gate")
patch(selection,
    '    val constraints = preferenceState.constraints\n    var tickets by remember(game) { mutableStateOf(emptyList<Ticket>())',
    '''    val constraints = preferenceState.constraints
    val aiAnalysisFingerprint = remember(game, verifiedDraws, count, constraints) {
        AiAnalysisGate.fingerprint(game, verifiedDraws, count, constraints)
    }
    val aiAnalysisReady = aiAnalysisGate?.let {
        it.fingerprint == aiAnalysisFingerprint &&
            it.ticketCount == count &&
            it.drawCount >= 20 && it.cutoffIssue.isNotBlank() &&
            it.modelCount == ResearchModelRegistry.definitions.size &&
            it.randomBaselineCount == count &&
            it.completedAt > 0L
    } == true
    var tickets by remember(game) { mutableStateOf(emptyList<Ticket>())''',
    "selection fingerprint and ready state")

analysis_function = '''
    fun runMandatoryAiAnalysis() {
        if (verifiedDraws.size < 20) {
            error = "硬性条件未满足：当前只有${verifiedDraws.size}期已核验数据，至少需要20期。请先更新并核对开奖数据。"
            return
        }
        val requestedCount = count
        val capturedConstraints = constraints
        val expectedFingerprint = AiAnalysisGate.fingerprint(game, verifiedDraws, requestedCount, capturedConstraints)
        calculating = true
        progress = 0f
        clearResults()
        scope.launch {
            try {
                withContext(Dispatchers.IO) { database.aiAnalysisGateDao().invalidate(game.name) }
                val archive = withContext(Dispatchers.IO) {
                    database.modelForecastDao().exportAll().filter { it.game == game.name }
                }
                val past = withContext(Dispatchers.Default) {
                    com.dualai.app.domain.engine.ExperimentAudit.recheck(archive, verifiedDraws)
                }
                val leaderboard = withContext(Dispatchers.Default) {
                    com.dualai.app.domain.engine.ModelPerformanceRepository.summarize(past)
                }
                val result = withContext(Dispatchers.Default) {
                    ModelCompetitionEngine.run(verifiedDraws, game, requestedCount, constraints = capturedConstraints)
                }
                require(result.modelCandidates.size == ResearchModelRegistry.definitions.size) {
                    "A-H研究模型未全部完成，不能解锁正式选号"
                }
                require(result.modelCandidates.all { it.tickets.size == requestedCount } &&
                    result.randomBaseline.size == requestedCount) {
                    "模型候选或R随机对照注数不完整，不能解锁正式选号"
                }
                require(result.cutoffIssue.isNotBlank() && result.drawCount >= 20) {
                    "AI分析缺少有效截止期号或历史样本"
                }
                val weights = com.dualai.app.domain.engine.ExperimentAudit.weights(result, leaderboard)
                val audit = com.dualai.app.domain.engine.ExperimentAudit.describe(result, weights)
                val summary = "前置分析完成：A-H ${result.modelCandidates.size}个研究模型全部运行，R随机对照${result.randomBaseline.size}注；已核验历史${result.drawCount}期，截止${result.cutoffIssue}；历史锁定档案重新核验${past.size}条，已结算配对期${leaderboard.settledIssueCount}期。模型治理参考：$audit。结构评分不是中奖概率。"
                val latestRows = withContext(Dispatchers.IO) {
                    database.drawDao().exportAll().filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
                }
                val latestPreferences = withContext(Dispatchers.IO) { database.numberPreferenceDao().getGame(game.name) }
                val latestIssues = NumberPreferencePolicy.verifiedIssues(game, latestRows)
                val latestConstraints = NumberPreferencePolicy.evaluate(game, latestPreferences, latestIssues.size, latestIssues).constraints
                val latestFingerprint = AiAnalysisGate.fingerprint(game, latestRows, requestedCount, latestConstraints)
                require(latestFingerprint == expectedFingerprint) {
                    "分析期间开奖数据、注数或固号/弃号设置发生变化；本次分析作废，请重新运行。"
                }
                val gate = com.dualai.app.data.local.AiAnalysisGateEntity(
                    game = game.name,
                    fingerprint = expectedFingerprint,
                    cutoffIssue = result.cutoffIssue,
                    drawCount = result.drawCount,
                    ticketCount = requestedCount,
                    modelCount = result.modelCandidates.size,
                    randomBaselineCount = result.randomBaseline.size,
                    completedAt = System.currentTimeMillis(),
                    summary = summary
                )
                withContext(Dispatchers.IO) {
                    database.aiAnalysisGateDao().upsert(gate)
                    val saved = database.aiAnalysisGateDao().get(game.name)
                    require(saved?.fingerprint == expectedFingerprint) { "AI分析状态保存失败，请重新运行。" }
                }
                competition = result
                auditInfo = summary
            } catch (e: Exception) {
                error = "AI前置分析失败，正式选号仍保持锁定：${e.message ?: e.javaClass.simpleName}"
            } finally {
                calculating = false
            }
        }
    }

'''
patch(selection,
    '    fun generateResearchPlan() {',
    analysis_function + '    fun generateResearchPlan() {',
    "mandatory AI analysis function")

patch(selection,
    '''    fun generateFormalPlan() {
        clearResults()
        calculating = true
        progress = 0f
        scope.launch {
            try {
                val limits = database.userSettingsDao().get()''',
    '''    fun generateFormalPlan() {
        clearResults()
        calculating = true
        progress = 0f
        scope.launch {
            try {
                val currentDraws = withContext(Dispatchers.IO) {
                    database.drawDao().exportAll().filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
                }
                require(currentDraws.size >= 20) { "正式选号已锁定：至少需要20期已核验数据，先更新开奖并完成AI分析。" }
                val currentPreferences = withContext(Dispatchers.IO) { database.numberPreferenceDao().getGame(game.name) }
                val currentIssues = NumberPreferencePolicy.verifiedIssues(game, currentDraws)
                val currentConstraints = NumberPreferencePolicy.evaluate(game, currentPreferences, currentIssues.size, currentIssues).constraints
                val currentFingerprint = AiAnalysisGate.fingerprint(game, currentDraws, count, currentConstraints)
                val savedGate = withContext(Dispatchers.IO) { database.aiAnalysisGateDao().get(game.name) }
                require(savedGate != null &&
                    savedGate.fingerprint == currentFingerprint &&
                    savedGate.ticketCount == count &&
                    savedGate.drawCount >= 20 && savedGate.cutoffIssue.isNotBlank() &&
                    savedGate.modelCount == ResearchModelRegistry.definitions.size &&
                    savedGate.randomBaselineCount == count &&
                    savedGate.completedAt > 0L) {
                    "硬性前置条件未满足：必须先对当前开奖数据、当前注数和当前固号/弃号设置运行完整A-H模型及R随机对照分析。"
                }
                val limits = database.userSettingsDao().get()''',
    "formal generation preflight check")

patch(selection,
    '''                    com.dualai.app.domain.engine.FormalSelectionEngine.generate(
                        verifiedDraws, game, count, constraints
                    )
                }
                tickets = formal.tickets''',
    '''                    com.dualai.app.domain.engine.FormalSelectionEngine.generate(
                        currentDraws, game, count, currentConstraints
                    )
                }
                require(formal.modelCompetition != null &&
                    formal.modelCompetition.modelCandidates.size == ResearchModelRegistry.definitions.size &&
                    formal.modelCompetition.randomBaseline.size == count) {
                    "正式方案生成时AI交叉复核未全部完成；本次不允许跳过AI直接出号，请重新运行前置分析。"
                }
                val latestRows = withContext(Dispatchers.IO) {
                    database.drawDao().exportAll().filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
                }
                val latestPreferences = withContext(Dispatchers.IO) { database.numberPreferenceDao().getGame(game.name) }
                val latestIssues = NumberPreferencePolicy.verifiedIssues(game, latestRows)
                val latestConstraints = NumberPreferencePolicy.evaluate(game, latestPreferences, latestIssues.size, latestIssues).constraints
                val latestFingerprint = AiAnalysisGate.fingerprint(game, latestRows, count, latestConstraints)
                val latestGate = withContext(Dispatchers.IO) { database.aiAnalysisGateDao().get(game.name) }
                require(latestFingerprint == currentFingerprint && latestGate?.fingerprint == currentFingerprint) {
                    "生成过程中开奖数据或选号条件发生变化；本套方案已作废，请重新运行AI分析。"
                }
                tickets = formal.tickets''',
    "formal generation requires successful AI review and revalidates snapshot")

patch_last(selection,
    'com.dualai.app.domain.engine.ExperimentAudit.recheck(archive, verifiedDraws)',
    'com.dualai.app.domain.engine.ExperimentAudit.recheck(archive, currentDraws)',
    "formal archive recheck uses current trusted snapshot")
patch_last(selection,
    'val specialState = if (game == LotteryGame.SSQ) SsqSpecialRuleResolver.nextDrawState(verifiedDraws) else null\n                coverage = withContext(Dispatchers.Default) {',
    'val specialState = if (game == LotteryGame.SSQ) SsqSpecialRuleResolver.nextDrawState(currentDraws) else null\n                coverage = withContext(Dispatchers.Default) {',
    "formal coverage uses current trusted snapshot")

patch(selection,
    '        SectionCard(if (research) "实验规模" else "本期方案") {',
    '''        if (!research) SectionCard("硬性前置：先完成AI分析") {
            Text("每次开奖数据更新后，或注数、固号、弃号设置变化后，都必须重新运行A-H八个研究模型和R同注数随机对照。未完成前，正式选号按钮保持锁定。")
            when {
                verifiedDraws.size < 20 -> Text("当前已核验${verifiedDraws.size}期；至少20期才能运行AI研究。未核验、来源冲突或单源待确认数据不计入。", color = MaterialTheme.colorScheme.error)
                aiAnalysisReady -> {
                    Text("本次前置分析已通过 · 截止期号 ${aiAnalysisGate?.cutoffIssue} · ${aiAnalysisGate?.drawCount}期 · ${aiAnalysisGate?.modelCount}个模型 + R对照", color = MaterialTheme.colorScheme.secondary)
                    aiAnalysisGate?.summary?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                }
                aiAnalysisGate == null -> Text("尚未完成本次数据的AI前置分析。请先运行分析，再生成正式方案。", color = MaterialTheme.colorScheme.error)
                else -> Text("上次分析与当前开奖数据、注数或固号/弃号条件不一致，已自动判定失效。请重新分析。", color = MaterialTheme.colorScheme.error)
            }
            Button(
                onClick = { runMandatoryAiAnalysis() },
                enabled = !calculating && verifiedDraws.size >= 20,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(if (calculating) "AI正在分析…" else if (aiAnalysisReady) "重新运行AI分析" else "运行AI前置分析（A-H + R）")
            }
        }
        SectionCard(if (research) "实验规模" else "本期方案") {''',
    "mandatory preflight UI card")
patch(selection,
    'enabled = !calculating && available >= count && (!research || verifiedDraws.size >= 20), modifier = Modifier.fillMaxWidth()) {',
    'enabled = !calculating && available >= count && (if (research) verifiedDraws.size >= 20 else aiAnalysisReady), modifier = Modifier.fillMaxWidth()) {',
    "formal button hard disabled until AI preflight")
patch(selection,
    'Text(if (calculating) "计算中…" else if (research) "运行 A–H 与随机对照" else "生成正式方案 + AI交叉审查")',
    'Text(if (calculating) "计算中…" else if (research) "运行 A–H 与随机对照" else if (!aiAnalysisReady) "先完成AI分析（正式选号已锁定）" else "生成正式方案 + AI交叉审查")',
    "formal button label")
patch(selection,
    'Text(if (research) "实验组合仅用于核对与验证。" else "正式号码由数学覆盖引擎独立生成；A-H/R只提供可核验的影子意见，不把历史冷热当成预测概率。不会自动购票。", style = MaterialTheme.typography.bodySmall)',
    'Text(if (research) "实验组合仅用于核对与验证。" else "AI前置分析通过后，正式号码仍由数学覆盖引擎生成；A-H/R意见只作影子审查，不冒充中奖概率。不会自动购票。", style = MaterialTheme.typography.bodySmall)',
    "formal explanation")
patch(selection,
    '    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {',
    '''    LaunchedEffect(game, aiAnalysisReady, calculating) {
        if (!research && !aiAnalysisReady && tickets.isNotEmpty() && !calculating) {
            clearResults()
            error = "开奖数据或选号条件已变化；旧方案已作废，请重新完成AI前置分析。"
        }
    }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {''',
    "clear stale formal result after gate invalidation")
patch(selection,
    '''                Button(onClick = { openLockDialog() }, modifier = Modifier.fillMaxWidth(), enabled = !locking && challengeReport?.valid == true) {
                    Text(if (research) "开奖前锁定本期实验（保存后不可修改）" else "开奖前锁定正式方案 + A-H/R对照")
                }''',
    '''                if (tickets.isNotEmpty()) {
                    Button(onClick = { openLockDialog() }, modifier = Modifier.fillMaxWidth(),
                        enabled = !locking && challengeReport?.valid == true && (research || aiAnalysisReady)) {
                        Text(if (research) "开奖前锁定本期实验（保存后不可修改）" else "开奖前锁定正式方案 + A-H/R对照")
                    }
                } else {
                    Text("AI前置分析已完成，但正式方案尚未生成。请返回上方生成正式方案后再锁定。", style = MaterialTheme.typography.bodySmall)
                }''',
    "lock button only after formal tickets")
patch(selection,
    '''                        scope.launch {
                            try {
                                val locked = withContext(Dispatchers.IO) {
                                    ForecastLockRepository(database).lockExperiment(portfolio, modelRequests)
                                }''',
    '''                        scope.launch {
                            try {
                                if (!research) {
                                    val latestRows = withContext(Dispatchers.IO) {
                                        database.drawDao().exportAll().filter { it.game == game.name && it.verified && it.confirmedBy.isNotBlank() }
                                    }
                                    val latestPreferences = withContext(Dispatchers.IO) { database.numberPreferenceDao().getGame(game.name) }
                                    val latestIssues = NumberPreferencePolicy.verifiedIssues(game, latestRows)
                                    val latestConstraints = NumberPreferencePolicy.evaluate(game, latestPreferences, latestIssues.size, latestIssues).constraints
                                    val latestFingerprint = AiAnalysisGate.fingerprint(game, latestRows, count, latestConstraints)
                                    val latestGate = withContext(Dispatchers.IO) { database.aiAnalysisGateDao().get(game.name) }
                                    require(latestGate?.fingerprint == latestFingerprint && latestFingerprint == aiAnalysisFingerprint) {
                                        "开奖数据或选号条件已变化，AI分析门槛失效；请重新分析后再锁定。"
                                    }
                                }
                                val locked = withContext(Dispatchers.IO) {
                                    ForecastLockRepository(database).lockExperiment(portfolio, modelRequests)
                                }''',
    "final lock rechecks AI gate")

patch(selection,
    'Text("正式方案已由数学覆盖引擎独立生成。A-H提供号码层面的赞成、反对、待定意见，R提供同注数随机对照；当前没有模型获得正式预测影响权重。")',
    'Text(if (tickets.isEmpty()) "这是正式选号前置分析，尚未生成正式组合。A-H提供号码层面的赞成、反对、待定意见，R提供同注数随机对照；当前没有模型获得正式预测影响权重。" else "正式方案已由数学覆盖引擎独立生成。A-H提供号码层面的赞成、反对、待定意见，R提供同注数随机对照；当前没有模型获得正式预测影响权重。")',
    "preflight panel wording")

settings = BASE / "app/src/main/java/com/dualai/app/ui/screens/SettingsScreen.kt"
old_manual = '''        SectionCard("使用说明 · 从更新到复盘") {
            Text("1  首页更新开奖。研究模型至少需要 20 期已核验记录，未核验数据不参与判奖。")
            Text("2  正式选号不读取实验评分。自定义生成支持预算、号码池与锁定，手动选号可逐个点选。模型实验仅供对照。固定号每注保留，弃号暂不入选。有效期为 0 时长期生效。重新保存会重设周期。")
            Text("3  查看本套方案的去重注数与金额。模型票数表示意见一致程度，不能当成中奖率。复制全部后，可在记录页粘贴核对。")
            Text("4  记录页只保存实际购票。输入期号、核对识别结果后保存。同一注跨期可分别登记，同一期相同号码请点编辑登记倍数和整笔实收。")
            Text("5  数据页可查冷热、概率和模型竞争。遗漏指距上次出现的期数。Z 值表示历史频次偏离理论均值的程度。断区表示区内没有开出号码。")
            Text("6  开奖后在记录页按期号核对。上期未中不会提高下期命中率，不建议因亏损加注。预算保护可在设置中开启。")
            Text("7  换机前导出加密备份，保管好密码。恢复时先预览再合并，冲突时保留原记录。")
        }'''
new_manual = '''        SectionCard("使用说明 · 必须按顺序完成") {
            Text("1  先在首页选择彩种并更新开奖。检查最新期号、已核验期数、来源状态和冲突提示；未核验、来源冲突或单一备用源记录不会进入AI分析。")
            Text("2  进入“正式选号”，先点击“运行AI前置分析（A-H + R）”。至少需要20期已核验开奖；系统必须完整运行A-H八个研究模型、同注数R随机对照，并重新核验已有的开奖前预测档案。全部完成后才会解锁正式选号。")
            Text("3  这是硬性门槛：每次开奖更新尝试后，AI前置状态都会重置；开奖数据、注数、固号或弃号条件变化时，旧分析自动失效。必须重新运行，不能跳过AI直接生成正式方案。分析失败时正式选号保持锁定。")
            Text("4  AI分析通过后，再选择5、10、20或30注并生成正式方案。查看号码投票中的赞成、反对、待定意见，以及R随机对照。模型结构分和意见一致程度不是中奖概率；未经独立验证的模型不会改变正式组合。")
            Text("5  检查去重注数、预算和一等奖理论概率，再核对官方本期期号、销售截止和休市公告，最后才可开奖前锁定。锁定后记录不可修改；不会自动购票。")
            Text("6  自定义生成和手动选号属于非AI辅助路径，适合按个人条件编辑，不代表已经完成A-H模型分析。固号每注保留，弃号暂不入选；有效期填0表示永久，重新保存会重设周期。")
            Text("7  开奖后在记录页按期号核对。上期未中不会提高下期命中率，不建议追投或因亏损加注。预算保护可在设置中开启。")
            Text("8  换机前导出加密备份并保管密码。恢复备份后请重新更新数据并运行AI前置分析；恢复的历史预测档案可供复核，但不会自动解锁正式选号。")
        }'''
patch(settings, old_manual, new_manual, "plain-language mandatory workflow manual")

home = BASE / "app/src/main/java/com/dualai/app/ui/screens/HomeScreen.kt"
patch(home,
    '                                if (summary.settlementWarnings.isNotEmpty()) syncMessage += "\\n" + summary.settlementWarnings.joinToString("；")',
    '                                if (summary.settlementWarnings.isNotEmpty()) syncMessage += "\\n" + summary.settlementWarnings.joinToString("；")\n                                syncMessage += "\\nAI前置分析状态已重置：进入正式选号后，必须重新运行A-H模型 + R随机对照，完成后才能生成正式方案。"',
    "home sync message explains mandatory AI rerun")

patch(home,
    '                                syncMessage = "更新失败：${error.message ?: "请检查网络后重试"}。已保存的历史数据不会删除。"',
    '                                syncMessage = "更新失败：${error.message ?: "请检查网络后重试"}。已保存的历史数据不会删除。\\nAI前置分析状态已重置；重新联网核验后，请在正式选号前运行A-H+R分析。"',
    "home sync failure explains gate reset")

test = BASE / "app/src/test/java/com/dualai/app/domain/engine/AiAnalysisGateTest.kt"
test.parent.mkdir(parents=True, exist_ok=True)
test.write_text('''package com.dualai.app.domain.engine

import com.dualai.app.data.local.DrawEntity
import com.dualai.app.domain.model.LotteryGame
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class AiAnalysisGateTest {
    private fun draw(issue: String, hash: String = "a".repeat(64), confirmedBy: String = "official") =
        DrawEntity(
            game = "SSQ",
            issue = issue,
            drawDate = "2026-12-01",
            frontNumbers = "01,02,03,04,05,06",
            backNumbers = "01",
            source = "test",
            sourceUrl = null,
            verified = true,
            rawPayloadHash = hash,
            drawDateBoundaryEpochMillis = 1796083200000L,
            confirmedBy = confirmedBy
        )

    @Test fun fingerprintIsOrderIndependentForSameTrustedDrawSnapshot() {
        val rows = listOf(draw("2026001"), draw("2026002", "b".repeat(64)))
        val a = AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows, 5, NumberConstraints())
        val b = AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows.reversed(), 5, NumberConstraints())
        assertEquals(a, b)
    }

    @Test fun fingerprintChangesWhenTicketCountChanges() {
        val rows = listOf(draw("2026001"))
        assertNotEquals(
            AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows, 5, NumberConstraints()),
            AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows, 10, NumberConstraints())
        )
    }

    @Test fun fingerprintChangesWhenDrawEvidenceChanges() {
        val a = AiAnalysisGate.fingerprint(LotteryGame.SSQ, listOf(draw("2026001")), 5, NumberConstraints())
        val b = AiAnalysisGate.fingerprint(LotteryGame.SSQ, listOf(draw("2026001", "b".repeat(64))), 5, NumberConstraints())
        assertNotEquals(a, b)
    }

    @Test fun fingerprintChangesWhenFixedOrExcludedNumbersChange() {
        val rows = listOf(draw("2026001"))
        val a = AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows, 5, NumberConstraints())
        val b = AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows, 5, NumberConstraints(fixedFront = setOf(3)))
        val c = AiAnalysisGate.fingerprint(LotteryGame.SSQ, rows, 5, NumberConstraints(excludedBack = setOf(2)))
        assertNotEquals(a, b)
        assertNotEquals(a, c)
    }
}
''', encoding="utf-8")

backup = BASE / "app/src/main/java/com/dualai/app/data/local/BackupRepository.kt"
patch(backup,
    '                val backtestIds = if (backtestRows.isEmpty()) emptyList() else database.backtestRunDao().importAll(backtestRows)\n                listOf(ticketIds.count',
    '                val backtestIds = if (backtestRows.isEmpty()) emptyList() else database.backtestRunDao().importAll(backtestRows)\n                LotteryGame.values().forEach { database.aiAnalysisGateDao().invalidate(it.name) }\n                listOf(ticketIds.count',
    "backup restore invalidates mandatory AI preflight")

device_test = BASE / "app/src/androidTest/java/com/dualai/app/DeviceTest.kt"
device_test_block = '''    @Test fun formalSelectionRequiresCurrentAiPreflight() {
        awaitText("首页")
        val app = ui.activity.application as DualApplication
        val db = app.database
        val fixtures = (1..20).map { index ->
            val date = java.time.LocalDate.of(2025, 1, 1).plusDays((index - 1).toLong())
            val dateText = date.toString()
            DrawEntity(
                game = "SSQ",
                issue = "2099" + index.toString().padStart(3, '0'),
                drawDate = dateText,
                frontNumbers = "01,03,05,07,09,11",
                backNumbers = "02",
                source = "test-fixture",
                sourceUrl = null,
                verified = true,
                rawPayloadHash = "a".repeat(64),
                drawDateBoundaryEpochMillis = date.atStartOfDay(java.time.ZoneId.of("Asia/Shanghai")).toInstant().toEpochMilli(),
                confirmedBy = "test-fixture"
            )
        }
        val extra = fixtures.last().copy(
            issue = "2099021",
            drawDate = "2025-01-21",
            rawPayloadHash = "b".repeat(64),
            drawDateBoundaryEpochMillis = java.time.LocalDate.of(2025, 1, 21)
                .atStartOfDay(java.time.ZoneId.of("Asia/Shanghai")).toInstant().toEpochMilli()
        )
        try {
            runBlocking { fixtures.forEach { check(db.drawDao().insert(it) > 0L) } }
            ui.onNodeWithText("选号").performClick()
            awaitText("正式选号")
            ui.onAllNodes(hasText("正式选号") and hasClickAction()).onFirst().performClick()
            awaitText("双色球")
            ui.onNodeWithText("双色球").performScrollTo().performClick()
            awaitText("硬性前置：先完成AI分析")
            awaitEnabledText("运行AI前置分析（A-H + R）")
            ui.onNodeWithText("先完成AI分析（正式选号已锁定）").assertIsNotEnabled()
            ui.onNodeWithText("运行AI前置分析（A-H + R）").performScrollTo().performClick()
            ui.waitUntil(60000) {
                ui.onAllNodes(hasText("本次前置分析已通过", substring = true)).fetchSemanticsNodes().isNotEmpty()
            }
            awaitEnabledText("生成正式方案 + AI交叉审查")
            ui.onNodeWithText("生成正式方案 + AI交叉审查").performScrollTo().performClick()
            ui.waitUntil(60000) {
                ui.onAllNodes(hasText("本套方案精确覆盖结果", substring = true)).fetchSemanticsNodes().isNotEmpty()
            }
            ui.onAllNodes(hasText("一等奖方案概率", substring = true)).onFirst().assertExists()
            runBlocking { check(db.drawDao().insert(extra) > 0L) }
            ui.waitUntil(60000) {
                val stale = ui.onAllNodes(hasText("上次分析与当前开奖数据", substring = true)).fetchSemanticsNodes().isNotEmpty()
                val oldResults = ui.onAllNodes(hasText("本套方案精确覆盖结果", substring = true)).fetchSemanticsNodes().isNotEmpty()
                stale && !oldResults
            }
            ui.onNodeWithText("先完成AI分析（正式选号已锁定）").assertIsNotEnabled()
            android.util.Log.i("DualAiGateTest", "FORMAL_SELECTION_HARD_GATE_OK")
        } finally {
            runBlocking {
                fixtures.forEach { db.drawDao().deleteByIssue(it.game, it.issue) }
                db.drawDao().deleteByIssue(extra.game, extra.issue)
                db.aiAnalysisGateDao().invalidate("SSQ")
            }
            runCatching { ui.onNodeWithText("首页").performClick() }
        }
    }

'''
patch(device_test,
    '    @Test fun encryptedBackup() {',
    device_test_block + '    @Test fun encryptedBackup() {',
    "device test enforces AI preflight before formal selection")

patch(device_test,
    '            val id=dao.insert(row)\n            val repo=BackupRepository(db)',
    '''            val id=dao.insert(row)
            val gateDao=db.aiAnalysisGateDao()
            gateDao.upsert(AiAnalysisGateEntity(
                game="SSQ", fingerprint="a".repeat(64), cutoffIssue="2026001",
                drawCount=20, ticketCount=5, modelCount=8, randomBaselineCount=5,
                completedAt=1L, summary="pre-restore test"
            ))
            val repo=BackupRepository(db)''',
    "backup test seeds AI gate")
patch(device_test,
    '            check(dao.exportAll().any { it.paidPrizeFen==1212L && it.amountFen==400 })',
    '            check(dao.exportAll().any { it.paidPrizeFen==1212L && it.amountFen==400 })\n            check(gateDao.get("SSQ") == null) { "备份恢复后必须重新运行AI前置分析" }',
    "backup restore invalidates AI gate")

audit = Path("scripts/export_source_audit.py")
patch(audit,
    '    Path("scripts/patch_paired_first_prize_ci.py"),',
    '    Path("scripts/patch_paired_first_prize_ci.py"),\n    Path("scripts/patch_mandatory_ai_gate.py"),',
    "source audit includes mandatory AI gate patch")

(BASE / "BUILD_STATUS.txt").write_text("""DUAL AI V1.1.2 — 当前构建与交付状态
====================================

应用信息
--------
- applicationId：com.dualai.app
- versionCode：13
- versionName：1.1.2
- minSdk：23（Android 6.0）
- targetSdk：35
- 原生 Kotlin + Jetpack Compose 安卓应用；不是网页壳。
- 快速注数：5 / 10 / 20 / 30。
- 本地优先；加密备份/恢复；不自动购票。

已实现的核心能力
----------------
- 双色球、大乐透独立规则、奖级核对、单注概率和多注一等奖/任意奖精确覆盖。
- A-H八个研究模型与同注数R随机基准；逐号意见、模型竞争、挑战审查和严格滚动回测。
- 正式选号强制AI前置门槛：必须先运行A-H+R；开奖数据、规则版本、注数、固号/弃号条件变化后，旧授权失效。
- 开奖同步开始和结束都会清除旧AI授权；备份恢复也清除旧授权，必须重新分析。
- 开奖前预测锁定、数据与规则快照哈希、开奖后结算和模型/随机基准配对比较。
- 中央官方主源 + 上海福彩/上海体彩官方区域公告回退源 + 500.com/17500.cn第三方交叉核对；冲突数据隔离。官方区域公告属于官方结果发布，不代表独立摇奖来源；第三方两运营方交叉核对不等于上游独立性已证实。
- CameraX拍照、预览、重拍、清除；离线OCR待确认后写入。
- 固号/弃号周期、预算保护、购买记录、历史分析和加密备份。

最新CI验收
-----------
- 完整Android Gradle构建通过；通用Debug APK和测试签名Release APK均已生成。
- APK签名验证通过；16 KB APK ZIP alignment检查通过。
- Android 17（API 37，16 KB页）模拟器：9项DeviceTest，0失败、0错误、1项跳过（相机专项只在API 35执行）。
- Android 15（API 35）模拟器：CameraX相机专项1项通过。
- 153项JVM单元测试通过，0失败、0错误。
- AI前置门槛端到端测试通过：先锁住正式选号，运行A-H+R后解锁；实际生成正式组合并显示一等奖概率；开奖证据变化后旧方案失效。
- 加密备份/恢复、离线OCR、购买记录、号码生成、历史回测和网络来源信任自动化测试通过。
- 新增上海福彩官方往期开奖页作为双色球区域官方回退源（最近100期），上海体彩官方最新开奖公告作为大乐透区域官方回退源（最新一期）；它们与中央官方源归入同一官方机构组，不计为独立摇奖源。500.com与17500.cn仍作为第三方交叉核对，数据上游独立性未证实。
- 单次CI实网测试中，中央官方主源分别返回HTTP 403/567；区域官方回退源实际状态以本次来源健康报告为准，不能据一次成功宣称长期稳定。
- 一次实际数据滚动回测：每种彩票120期符合当前来源核验规则的历史、20个目标期、0跳过；其中第三方来源记录为不同运营方交叉确认，未证明独立上游。A-H与R随机基准均未命中一等奖或二等奖，BH校正p值均为1.0000。当前没有证据证明模型优于随机。

尚未完成/不能宣称完成
--------------------
- 尚未在Redmi K80等实体手机上安装验收；模拟器测试不能替代真机测试。
- 官方数据端点的长期可用性、备用来源的上游数据独立性仍需持续验证。
- 120期训练历史、20个目标期只是初步实测样本，不等于完整长期历史回测，也不足以证明或否定长期预测优势。
- 目前没有任何A-H模型被证明能稳定提高公平随机开奖的一等奖概率；模型分数、冷热趋势和模型共识不等于中奖概率。
- APK当前使用Android Debug测试证书签名，不是正式商店生产签名；隐私、权限、商店合规审查和正式发布尚未完成。
- 购买方案、概率和模型分析仅供辅助决策，不保证中奖，也不会自动购票。
""", encoding="utf-8")

(BASE / "TEST_REPORT.md").write_text("""# DUAL AI V1.1.2 — 最新CI测试报告

## 构建信息
- applicationId：com.dualai.app
- versionCode：13
- versionName：1.1.2
- minSdk：23（Android 6.0）
- targetSdk：35
- Android Gradle构建、Debug APK、测试签名Release APK：通过。
- APK签名验证：通过。
- 16 KB APK ZIP alignment：通过。

## 自动化测试
| 环境/项目 | 结果 |
|---|---:|
| JVM单元测试 | 153通过，0失败 |
| Android 17 / API 37 DeviceTest | 9项，0失败、0错误、1项跳过 |
| Android 15 / API 35 CameraX专项 | 1项通过 |
| AI前置门槛与正式组合生成 | 通过 |
| 离线OCR | 通过 |
| 加密备份/恢复 | 通过 |
| 号码生成与保存 | 通过 |
| 严格滚动回测测试 | 通过 |
| 网络来源信任流程 | 通过 |

Android 17中的相机专用测试因测试设计而跳过；相机专项在Android 15/API 35模拟器单独执行并通过。

## AI正式选号门槛
端到端测试验证：
1. 未完成AI分析时，正式选号按钮保持禁用。
2. 运行A-H八个研究模型和R同注数随机对照后，正式选号解锁。
3. 点击正式生成后，组合结果与一等奖概率面板实际出现。
4. 开奖证据发生变化后，旧分析授权和旧组合失效，必须重新分析。
5. 固号/弃号和注数变化通过指纹单元测试验证会改变授权指纹。
6. 开奖同步开始/结束时，以及备份恢复后，清除旧授权。

## 实网数据与回测（单次CI测试窗口）
- 双色球、大乐透各取得120期符合当前来源核验规则的历史记录；其中官方区域公告与中央官方源属于同一官方机构组，第三方交叉确认也不证明上游独立。
- 500.com、17500.cn在本次测试中可访问；官方主源本次分别返回HTTP 403、HTTP 567。
- 每种彩票进行20个目标期滚动回测，训练数据严格早于目标期，0跳过；第三方来源交叉确认不等于上游独立。
- A-H与R随机基准均未命中一等奖或二等奖，BH校正p值均为1.0000。
- 该样本不构成模型优于随机的证据；不得据此宣称提高一等奖概率。

## 仍需真机/长期验证
- Redmi K80及其他品牌实体设备的安装、相机、OCR、联网、性能和低内存验收。
- 官方和备用数据源长期稳定性，以及备用来源上游数据是否真正独立。
- 更长时间、更大样本的真实历史滚动回测和前瞻开奖前锁定评估。
- 正式生产签名、隐私/权限审查、应用商店合规和正式发布。
- 任何模型均未被证明能预测公平随机开奖；理论一等奖概率仍由去重后的有效投注组合数决定。
""", encoding="utf-8")


(BASE / "README.md").write_text("""# 双彩 AI V1.1.2 — Android 应用

> 唯一宗旨：在不虚构、不夸大、不承诺中奖的前提下，尽最大努力科学地研究预算内真实一等奖机会。公平随机开奖不能被历史冷热号或模型共识预测。

## 当前状态（2026-12-25 CI 最新提交）
- 原生 Kotlin + Jetpack Compose Android 应用；不是网页壳。
- applicationId：com.dualai.app；versionCode：13；versionName：1.1.2。
- minSdk：23（Android 6.0）；targetSdk / compileSdk：35。
- 最新 GitHub Actions 提交：完整构建、测试、APK签名校验、16 KB APK ZIP 对齐和模拟器验收全部通过。
- JVM 单元测试：153 项通过。
- Android 17（API 37）模拟器：9 项测试，0 失败、0 错误；相机专项按设计跳过。
- Android 15（API 35）模拟器：CameraX 相机专项 1 项通过。
- APK 是测试签名包，不是正式商店生产签名包；尚未完成 Redmi K80 等实体设备验收。

## 核心能力
- 双色球和大乐透分别使用版本化规则；大乐透第26014期起采用2026新规则，双色球2026特别规定福运奖按奖池双门槛状态处理。
- 单注各奖级精确组合概率；多注去重后一等奖覆盖；最多30注的任意奖结果空间并集精确计算。
- A-H八个实验研究模型、同注数R随机对照、逐号赞成/反对/待定、模型挑战审查。
- 正式选号前必须完成A-H+R前置分析；开奖数据、规则、注数、固号/弃号条件改变或恢复备份后，旧授权失效。
- 正式组合由合法且去重的组合覆盖引擎生成；未被样本外数据证明有效的模型分数不会被冒充为中奖概率，也不会偷偷提高正式选号权重。
- 开奖前预测锁定、历史快照哈希、开奖后结算、严格滚动回测和配对随机对照。
- 官方与备用开奖数据源、冲突隔离、离线导入；购买记录、固号/弃号周期、预算保护。
- CameraX拍照预览/重拍/清除；捆绑离线OCR只识别到待确认文本，不会未经确认自动保存。
- 本地数据、AES-GCM加密备份/恢复；深浅主题、白话/专业模式。

## 一等奖概率必须这样理解
每一组不同的合法基本投注组合，对应一个不同的一等奖开奖结果。因此，去重后有N注时：
- 双色球：一等奖概率 = N / 17,721,088。
- 大乐透：一等奖概率 = N / 21,425,712。
- 例如30注且全部不重复：双色球约 1/590,703；大乐透约 1/714,190。
- 冷热号、断区、和值、连号、结构分和模型投票不会改变单个组合的理论概率。只有增加预算并增加不同组合数，才会线性增加覆盖；应用不会鼓励超预算投注。

## 当前真实数据与回测边界
- 单次CI实网窗口中，双色球和大乐透各取得120期交叉核验历史数据；500.com与17500.cn可访问，但其上游独立性仍需核实。
- 本次官方主源分别返回HTTP 403和HTTP 567；这是单次访问结果，不代表长期可用性。
- 每种彩票以120期数据开展20个目标期的初步滚动回测；A-H与R随机基准均未命中一等奖或二等奖，校正后p值为1.0000。
- 目前没有证据证明任何模型稳定优于同注数随机基准；这既不是预测成功，也不足以证明未来永远无效。
- 真实历史样本外验证、长期开奖前锁定评估和数据源持续性仍需扩大。

## 正式发布前仍需完成
1. Redmi K80及多品牌实体手机安装、启动、相机、OCR、联网、低内存和升级验收。
2. 官方开奖源长期可用性、两个备用源的上游独立性和数据完整性核验。
3. 更长历史窗口和持续开奖前锁定的前瞻评估。
4. 正式生产签名密钥、签名升级链和商店发布包；当前测试签名不能作为生产密钥。
5. 隐私政策、权限说明、数据库静态加密审查和应用分发合规。
6. Android 6/32位/低内存设备的性能与兼容性实测。

## 构建
需要 JDK 17、Android SDK Platform 35、Build Tools 35.0.0、Gradle Wrapper 8.11.1。
构建命令：./gradlew :app:testDebugUnitTest、./gradlew :app:assembleDebug、./gradlew :app:assembleRelease。
CI生成的测试安装包使用测试证书；正式发布必须使用用户自己保管的生产签名密钥。

详细结果见 TEST_REPORT.md、BUILD_STATUS.txt、docs/RELEASE_BLOCKERS.md。
""", encoding="utf-8")

(BASE / "README_DUAL_AI_V1.1.2.md").write_text("""# DUAL AI V1.1.2 Android Source

This is the complete native Android project used by the latest successful CI run. It includes the app, resources, bundled offline OCR integration, local database, exact probability and portfolio-coverage engines, model experiments, and regression tests.

## Verified build
- applicationId: com.dualai.app
- versionCode: 13; versionName: 1.1.2
- Minimum Android: 6.0 / API 23
- Compile/target SDK: 35
- JDK 17; Gradle wrapper 8.11.1
- 153 JVM tests passed.
- Android 17 / API 37: 9 instrumentation tests, 0 failures, 0 errors; camera-only case skipped by design.
- Android 15 / API 35: CameraX test passed.
- APK signature verification and 16 KB ZIP alignment passed.

## Important signing note
The CI APK is signed with a stable test/debug certificate so it can be installed for device testing. It is not a production Play Store signing identity. A production release must be built and signed with a private release keystore controlled by the owner.

## Build commands
- Unit tests: ./gradlew :app:testDebugUnitTest
- Debug APK: ./gradlew :app:assembleDebug
- Unsigned release APK: ./gradlew :app:assembleRelease

Debug package ID: com.dualai.app.debug.alpha03.
Test release package ID: com.dualai.app.

User data is stored locally. Export an in-app encrypted backup before uninstalling or changing signing keys. Never commit keystores, passwords, or personal lottery records to source control.

Lottery model scores and historical patterns are experimental research signals, not probabilities or guarantees. Exact theoretical odds and unique-ticket coverage are calculated separately. No model has demonstrated a stable advantage over an equal-ticket-count random baseline.
""", encoding="utf-8")

(BASE / "NEXT_STEPS.md").write_text("""# DUAL AI V1.1.2 下一步构建与验收

## 已通过的自动化验收
- [x] Android Gradle 完整构建、JVM 153 项单元测试。
- [x] Android 17（API 37）模拟器 8 项测试：0 失败、0 错误、1 项按设计跳过。
- [x] Android 15（API 35）CameraX 相机专项 1 项通过。
- [x] AI 前置门槛、正式组合实际生成、一等奖概率面板、开奖数据变化后旧授权失效。
- [x] 离线 OCR、加密备份/恢复、历史回测、购买记录、网络来源信任流程。
- [x] APK 签名校验、16 KB APK ZIP 对齐、源码 SHA-256 清单核验。

## 仍需完成的验收
1. 在 Redmi K80 和其他实体设备上测试冷启动、安装、升级、相机预览/重拍/清除、离线 OCR、5/10/20/30 注生成、历史和备份恢复。
2. 复核官方开奖端点的持续可用性；核实 500.com、17500.cn 是否来自真正独立的上游，避免把不同域名误当独立数据源。
3. 扩大真实历史回测窗口，并持续保存开奖前锁定记录；同注数随机对照必须保留。
4. 完成 Android 6、32 位 ABI、低内存和多厂商兼容测试。
5. 完成数据库静态加密审查、隐私政策、权限说明、正式生产签名和应用分发合规检查。

## 实体机验收记录模板
- 设备品牌/型号：
- Android版本：
- ABI（32/64位）：
- 安装/升级结果：
- 双色球数据更新：
- 大乐透数据更新：
- 5/10/20/30注生成：
- 实际方案概率计算：
- 模型竞争/挑战审查：
- 购买记录保存/删除/核奖：
- 相机预览/拍摄/离线OCR/确认/清除：
- 备份/恢复：
- 崩溃或异常日志：

## 规则与概率纪律
公平随机开奖下，N注不同合法组合的一等奖概率为 N / 全部可能开奖组合数。历史冷热、模型评分或共识不能改变单注理论概率；任何可能的增量价值必须经严格样本外回测、开奖前锁定和同注数随机对照证明。
""", encoding="utf-8")

(BASE / "docs/RELEASE_BLOCKERS.md").write_text("""# DUAL AI V1.1.2 正式发布前剩余阻塞项

## 已经通过 CI 的项目（不再是构建阻塞）
- Android Gradle 完整构建和 APK 产出。
- JVM 153 项单元测试。
- Android 17（API 37）模拟器 8 项测试：0 失败、0 错误、1 项相机专项按设计跳过。
- Android 15（API 35）CameraX 相机专项 1 项通过。
- AI 前置门槛、正式组合生成、开奖证据变化后旧方案失效、备份恢复后清除旧授权。
- 离线 OCR 流程、加密备份/恢复、历史回测和网络来源信任自动化测试。
- APK 测试签名校验、16 KB APK ZIP 对齐、源码 SHA-256 清单校验。

## 正式发布仍阻塞
1. 实体设备验收：尚未在 Redmi K80 等真机验证安装、冷启动、相机、OCR、联网、低内存和升级。
2. 数据源可靠性：单次测试窗口中官方主源出现 HTTP 403 / 567；需持续验证恢复策略、数据完整性和端点稳定性。
3. 备用源独立性：500.com 与 17500.cn 可访问，但尚未证明两者拥有真正独立的上游开奖数据链；域名不同不等于来源独立。
4. 统计证据不足：每种彩票当前初步回测只有 120 期训练历史和 20 个目标期；A-H 与 R 均未命中一等奖或二等奖，当前没有模型优于随机的证据。需扩大滚动窗口并持续做开奖前锁定评估。
5. Android 6 / 32位 / 低内存：需在真实设备或可信模拟器矩阵中完成性能、ABI、后台限制和数据库迁移测试。
6. OCR 真机准确率：模拟器验证不代表真实彩票照片识别率；需在多种票面、光照、角度和低端设备上测量，且保留人工确认。
7. 数据安全：完成数据库静态加密、密钥管理、备份损坏/错误密码/迁移和隐私权限审查。
8. 生产签名：当前 APK 使用测试/debug 证书，不是正式生产签名。正式发布必须使用由应用所有者保管的私有 keystore，并验证升级签名一致性。
9. 隐私与分发：完成隐私政策、相机权限说明、数据处理说明及应用商店合规审查。

## 不得宣称的事项
- 不得宣称模型能够预知开奖号码或保证一等奖。
- 不得把结构分、冷热号、模型共识或回测命中率称为理论中奖概率。
- 不得把 20 个目标期的初步回测包装成长期优势证明。
- 不得把模拟器测试称为 Redmi K80 真机验收。
""", encoding="utf-8")

(BASE / "docs/RELEASE_CHECKLIST.md").write_text("""# V1.1.2 正式发布验收清单

## 已通过 CI
- [x] 单注奖级概率与组合计数单元测试。
- [x] 多注去重后一等奖覆盖率与精确并集测试。
- [x] 多注任意奖覆盖率算法通过单注对照和多注小样本穷举测试。
- [x] Android Gradle 完整构建与 153 项 JVM 测试。
- [x] AI 前置门槛、正式组合生成和旧授权失效保护。
- [x] 开奖前锁定/严格滚动回测核心逻辑自动化测试。
- [x] 购买记录、离线 OCR 待确认、加密备份/恢复自动化测试。
- [x] Android 17 模拟器测试和 Android 15 CameraX 专项测试。
- [x] 测试 APK 签名、16 KB APK ZIP 对齐和源码 SHA-256 清单核验。

## 发布前仍需人工/长期验收
- [ ] 官方规则及特别规定状态由独立人员再次复核。
- [ ] Android 6 目标设备的覆盖计算性能基准，确认不阻塞主线程。
- [ ] 官方开奖主源与备用源长期可用性、数据完整性和真正独立上游核验。
- [ ] 扩大真实历史滚动样本外回测，并持续积累开奖前锁定记录。
- [ ] Redmi K80 及目标品牌/系统/ABI 兼容矩阵真机通过。
- [ ] 真实彩票照片 OCR 准确率、相机权限拒绝/允许/永久拒绝场景通过。
- [ ] 数据库静态加密、密钥管理、备份损坏和版本迁移通过安全审查。
- [ ] 隐私政策、权限最小化、数据处理说明完成。
- [ ] 生产签名 keystore 由应用所有者安全保管；正式签名和升级链校验通过。
- [ ] 应用分发渠道合规审查通过。
""", encoding="utf-8")


settings = BASE / "app/src/main/java/com/dualai/app/ui/screens/SettingsScreen.kt"
patch(
    settings,
    '        SectionCard("隐私与权限") {',
    '''        SectionCard("指标说明书 · 白话版") {
            Text("1  一等奖理论概率：双色球 = 去重后的有效注数 ÷ 17,721,088；大乐透 = 去重后的有效注数 ÷ 21,425,712。每一注不同的合法组合对应一个不同的一等奖开奖结果。冷热号、模型投票和号码形态不会改变单注概率。")
            Text("2  一、二等奖联合覆盖：统计整套号码能覆盖多少种不同的一、二等奖开奖结果，重复结果只算一次。任意奖覆盖则遍历完整开奖空间取并集，不把每注概率简单相加。双色球2026福运奖按奖池状态判定：达到15亿元启动，期开奖后低于3亿元停止；状态未知时暂缓核奖。")
            Text("3  近20/50/100期次数：号码在对应历史窗口实际出现了几次。遗漏期数：距离最近一次出现，已经连续多少期没出现。它们描述过去，不代表下期更容易出现或必须回补。")
            Text("4  Z值：把近100期实际次数（不足100期时用现有已核验期）与随机抽取下的理论期望比较，再按波动标准差标准化。Z≥1表示历史偏热，Z≤-1表示历史偏冷，其余接近常态；这不是未来概率。")
            Text("5  趋势值：比较最近20期与此前最多80期按20期折算后的出现次数；历史不足100期时，按实际可用窗口折算。正值表示最近偏多，负值表示最近偏少；它只提示历史变化，不证明趋势会延续。")
            Text("6  大乐透七区：前区01–35分为7个、每区5个号码；另用01–12、13–24、25–35三个大区交叉检查。近5期中，连续2期每期≥3个为过热候选，连续3期每期≤1个为过冷候选，连续断区≥4期或刚结束断区会单独标记；三分区活跃时可保护子区。候选池通常观察5区，理论上限15个；当前算法按注数需要生成5–10个，热/温/冷目标60/30/10，每区最多2个（用户固号优先时会提示例外）。这些规则只用于候选池研究，不是开奖规律保证。")
            Text("7  和值=本注号码相加；跨度=最大号码减最小号码；奇偶=奇数和偶数个数；质合=质数和合数个数（1既不是质数也不是合数）；连号=相邻整数号码对；重号=与上期相同的号码。")
            Text("8  AC值=本注所有号码两两正差值的不同数量−（号码个数−1）。和值、跨度、奇偶、质合、连号、重号和AC值都是组合形态描述，不改变这注号码的理论中奖概率。")
            Text("9  A-H模型：A频次Z值、B近期趋势、C遗漏挑战、D分区缺口（大乐透七区/三分区）、E尾数与组合形态、F综合评分与方案去重/多样性、G逻辑回归挑战者、H指数衰减趋势挑战者。模型分数只用于实验排序和交叉审查，不是中奖概率。")
            Text("10  R随机对照：与模型方案注数相同的随机组合，用来检查模型有没有可重复的增量价值。只有经过开奖前锁定、严格样本外回测并稳定优于同注数随机基准，才考虑让模型影响正式选号；目前没有模型获得正式预测权重。")
            Text("11  数据可信度：官方主源通过校验可单独采纳；备用记录需不同来源运营方交叉一致。不同网站不等于上游数据完全独立；冲突、单一备用源和未核验记录不会进入正式研究。")
            Text("12  p值与校正p值：p值衡量在模型没有增量优势时，观察到当前差异有多罕见；它不是中奖概率。BH校正用于同时比较多个模型，减少多重检验误报。95%差值下界表示模型相对同注数随机基准的增量估计下界；目标期太少时区间很不稳定，不能只凭一个小p值宣布模型有效。")
        }
        SectionCard("隐私与权限") {''',
    "plain-language metric manual"
)


settings_version = BASE / "app/src/main/java/com/dualai/app/ui/screens/SettingsScreen.kt"
patch(
    settings_version,
    'Text("V1.0不强制注册、不启用云同步、不接广告。',
    'Text("V1.1.0不强制注册、不启用云同步、不接广告。',
    "settings version label"
)
model_version = BASE / "app/src/main/java/com/dualai/app/domain/engine/ModelCompetitionEngine.kt"
patch(
    model_version,
    'V1.0快速方案仅支持5、10、20、30注',
    'V1.1.0快速方案仅支持5、10、20、30注',
    "quick ticket error version label"
)

print("MANDATORY_AI_PREFLIGHT_GATE_PATCH_OK")


# Persist generated combinations locally so leaving the selection page does not discard them.
def write_generated_source(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_text(encoding="utf-8") != content:
            raise SystemExit("Unexpected existing generated-plan source: " + str(path))
    else:
        path.write_text(content, encoding="utf-8")

codec = BASE / "app/src/main/java/com/dualai/app/domain/engine/GeneratedPlanPayloadCodec.kt"
write_generated_source(codec, r'''package com.dualai.app.domain.engine

import com.dualai.app.domain.model.Ticket
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

data class GeneratedPlanSnapshot(
    val tickets: List<Ticket>,
    val supportByTicket: Map<String, List<String>> = emptyMap(),
    val reasonByTicket: Map<String, String> = emptyMap(),
    val randomSeed: Long,
    val aiFingerprint: String,
    val ticketCount: Int,
    val auditInfo: String,
    val coverage: PortfolioCoverage?
)

object GeneratedPlanPayloadCodec {
    private const val HEADER = "DUAL-GENERATED-PLAN|1"
    private const val META_MARKER = "--META--"
    private const val UNIT_SEPARATOR = '\u001f'

    fun slot(gameName: String, research: Boolean): String =
        "__GENERATED__" + gameName + "_" + (if (research) "RESEARCH" else "FORMAL")

    fun encode(snapshot: GeneratedPlanSnapshot): String {
        require(snapshot.tickets.isNotEmpty()) { "不能保存空方案" }
        require(snapshot.tickets.map { it.canonicalKey }.distinct().size == snapshot.tickets.size) { "方案包含重复组合" }
        require(snapshot.tickets.all { it.game == snapshot.tickets.first().game }) { "不能保存混合彩种方案" }
        require(snapshot.ticketCount == snapshot.tickets.size) { "方案注数与号码数量不一致" }
        val metadata = mutableListOf<String>()
        metadata += "seed\t" + snapshot.randomSeed
        metadata += "fingerprint\t" + field(snapshot.aiFingerprint)
        metadata += "count\t" + snapshot.ticketCount
        metadata += "audit\t" + field(snapshot.auditInfo)
        snapshot.supportByTicket.toSortedMap().forEach { (key, models) ->
            metadata += "support\t" + field(key) + "\t" + field(models.joinToString(UNIT_SEPARATOR.toString()))
        }
        snapshot.reasonByTicket.toSortedMap().forEach { (key, reason) ->
            metadata += "reason\t" + field(key) + "\t" + field(reason)
        }
        snapshot.coverage?.let { coverage ->
            metadata += listOf(
                "coverage", coverage.totalOutcomes.toString(), coverage.firstPrizeOutcomes.toString(),
                coverage.anyPrizeOutcomes.toString(), coverage.anyPrizeOutcomesIfFuYunActive?.toString() ?: "-",
                coverage.ssqFuYunActive?.toString() ?: "-", field(coverage.ruleVersion)
            ).joinToString("\t")
        }
        return buildString {
            append(HEADER).append('\n')
            append(snapshot.tickets.joinToString("\n") { ticket ->
                listOf(
                    ticket.game.name,
                    ticket.front.joinToString(",") { it.toString().padStart(2, '0') },
                    ticket.back.joinToString(",") { it.toString().padStart(2, '0') }
                ).joinToString("|")
            }).append('\n')
            append(META_MARKER).append('\n')
            append(metadata.joinToString("\n"))
        }
    }

    fun decode(payload: String): GeneratedPlanSnapshot {
        require(payload.isNotBlank()) { "本机保存的方案为空" }
        if (!payload.startsWith(HEADER + "\n")) {
            val legacyTickets = TicketPayloadCodec.decode(payload)
            return GeneratedPlanSnapshot(
                tickets = legacyTickets, randomSeed = 0L, aiFingerprint = "",
                ticketCount = legacyTickets.size, auditInfo = "", coverage = null
            )
        }
        val content = payload.removePrefix(HEADER + "\n")
        val marker = "\n" + META_MARKER + "\n"
        val markerIndex = content.indexOf(marker)
        require(markerIndex > 0) { "本机保存的方案缺少元数据分隔符" }
        val tickets = TicketPayloadCodec.decode(content.substring(0, markerIndex))
        val support = linkedMapOf<String, List<String>>()
        val reasons = linkedMapOf<String, String>()
        var seed: Long? = null
        var fingerprint = ""
        var count: Int? = null
        var audit = ""
        var coverage: PortfolioCoverage? = null
        content.substring(markerIndex + marker.length).lineSequence().filter { it.isNotBlank() }.forEach { line ->
            val parts = line.split('\t')
            when (parts.firstOrNull()) {
                "seed" -> { require(parts.size == 2); seed = parts[1].toLong() }
                "fingerprint" -> { require(parts.size == 2); fingerprint = unfield(parts[1]) }
                "count" -> { require(parts.size == 2); count = parts[1].toInt() }
                "audit" -> { require(parts.size == 2); audit = unfield(parts[1]) }
                "support" -> {
                    require(parts.size == 3)
                    support[unfield(parts[1])] = unfield(parts[2]).split(UNIT_SEPARATOR).filter { it.isNotBlank() }
                }
                "reason" -> {
                    require(parts.size == 3)
                    reasons[unfield(parts[1])] = unfield(parts[2])
                }
                "coverage" -> {
                    require(parts.size == 7)
                    coverage = PortfolioCoverage(
                        game = tickets.first().game,
                        distinctTicketCount = tickets.size,
                        totalOutcomes = parts[1].toLong(),
                        firstPrizeOutcomes = parts[2].toLong(),
                        anyPrizeOutcomes = parts[3].toLong(),
                        anyPrizeOutcomesIfFuYunActive = parts[4].takeUnless { it == "-" }?.toLong(),
                        ssqFuYunActive = parts[5].takeUnless { it == "-" }?.toBooleanStrict(),
                        ruleVersion = unfield(parts[6]),
                        top = TopPlan.report(tickets)
                    )
                }
                else -> error("本机保存的方案包含未知元数据")
            }
        }
        val resolvedCount = count ?: error("本机保存的方案缺少注数")
        require(resolvedCount == tickets.size) { "本机保存的方案注数校验失败" }
        require(seed != null) { "本机保存的方案缺少模型随机种子" }
        require(tickets.all { it.game == tickets.first().game }) { "本机保存的方案包含不同彩种" }
        return GeneratedPlanSnapshot(
            tickets = tickets, supportByTicket = support, reasonByTicket = reasons,
            randomSeed = seed!!, aiFingerprint = fingerprint, ticketCount = resolvedCount,
            auditInfo = audit, coverage = coverage
        )
    }

    private fun field(value: String): String = URLEncoder.encode(value, StandardCharsets.UTF_8.name())
    private fun unfield(value: String): String = URLDecoder.decode(value, StandardCharsets.UTF_8.name())
}
''')

tests = BASE / "app/src/test/java/com/dualai/app/domain/engine/GeneratedPlanPayloadCodecTest.kt"
write_generated_source(tests, r'''package com.dualai.app.domain.engine

import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.model.Ticket
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class GeneratedPlanPayloadCodecTest {
    @Test fun roundTripKeepsTicketsModelEvidenceAndExactCoverage() {
        val tickets = listOf(
            Ticket.create(LotteryGame.SSQ, listOf(2, 3, 4, 5, 6, 7), listOf(2)),
            Ticket.create(LotteryGame.SSQ, listOf(1, 2, 3, 4, 5, 6), listOf(1))
        )
        val coverage = PortfolioCoverage(
            game = LotteryGame.SSQ, distinctTicketCount = tickets.size,
            totalOutcomes = 17_721_088L, firstPrizeOutcomes = 2L,
            anyPrizeOutcomes = 3_456_789L, anyPrizeOutcomesIfFuYunActive = 4_567_890L,
            ssqFuYunActive = false, ruleVersion = "SSQ-2026-test", top = TopPlan.report(tickets)
        )
        val snapshot = GeneratedPlanSnapshot(
            tickets = tickets,
            supportByTicket = mapOf(tickets.first().canonicalKey to listOf("A", "C", "H")),
            reasonByTicket = mapOf(tickets.first().canonicalKey to "红球说明：近20期偏热；保留待验证。"),
            randomSeed = 987654321L, aiFingerprint = "a".repeat(64),
            ticketCount = tickets.size, auditInfo = "已完成A-H与R对照；不代表预测概率。",
            coverage = coverage
        )
        val decoded = GeneratedPlanPayloadCodec.decode(GeneratedPlanPayloadCodec.encode(snapshot))
        assertEquals(snapshot.tickets, decoded.tickets)
        assertEquals(snapshot.supportByTicket, decoded.supportByTicket)
        assertEquals(snapshot.reasonByTicket, decoded.reasonByTicket)
        assertEquals(snapshot.randomSeed, decoded.randomSeed)
        assertEquals(snapshot.aiFingerprint, decoded.aiFingerprint)
        assertEquals(snapshot.ticketCount, decoded.ticketCount)
        assertEquals(snapshot.auditInfo, decoded.auditInfo)
        assertNotNull(decoded.coverage)
        assertEquals(coverage.totalOutcomes, decoded.coverage!!.totalOutcomes)
        assertEquals(coverage.firstPrizeOutcomes, decoded.coverage!!.firstPrizeOutcomes)
        assertEquals(coverage.anyPrizeOutcomes, decoded.coverage!!.anyPrizeOutcomes)
        assertEquals(coverage.anyPrizeOutcomesIfFuYunActive, decoded.coverage!!.anyPrizeOutcomesIfFuYunActive)
        assertEquals(coverage.ssqFuYunActive, decoded.coverage!!.ssqFuYunActive)
        assertEquals(coverage.ruleVersion, decoded.coverage!!.ruleVersion)
    }

    @Test fun legacyTicketPayloadCanStillBeRead() {
        val tickets = listOf(Ticket.create(LotteryGame.DLT, listOf(1, 2, 3, 4, 5), listOf(1, 2)))
        val decoded = GeneratedPlanPayloadCodec.decode(TicketPayloadCodec.encode(tickets))
        assertEquals(tickets, decoded.tickets)
        assertEquals(0L, decoded.randomSeed)
        assertNull(decoded.coverage)
    }

    @Test fun generatedPlanSlotsAreIsolatedByGameAndMode() {
        assertEquals("__GENERATED__SSQ_FORMAL", GeneratedPlanPayloadCodec.slot("SSQ", false))
        assertEquals("__GENERATED__SSQ_RESEARCH", GeneratedPlanPayloadCodec.slot("SSQ", true))
        assertEquals("__GENERATED__DLT_FORMAL", GeneratedPlanPayloadCodec.slot("DLT", false))
    }
}
''')

daos = BASE / "app/src/main/java/com/dualai/app/data/local/Daos.kt"
patch(daos,
    '''    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun addPlan(plan:SavedPlan):Long
    @androidx.room.Update
    suspend fun replacePlan(plan:SavedPlan):Int
    @androidx.room.Delete
    suspend fun deletePlan(plan:SavedPlan):Int
''',
    '''    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun addPlan(plan:SavedPlan):Long
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertPlan(plan:SavedPlan)
    @Query("DELETE FROM saved_plans WHERE slot = :slot")
    suspend fun deletePlanBySlot(slot: String): Int
    @androidx.room.Update
    suspend fun replacePlan(plan:SavedPlan):Int
    @androidx.room.Delete
    suspend fun deletePlan(plan:SavedPlan):Int
''',
    "saved plan upsert and delete dao"
)

selection = BASE / "app/src/main/java/com/dualai/app/ui/screens/SelectionScreen.kt"
patch(selection, 'import com.dualai.app.data.local.ForecastLockRepository\n',
    'import com.dualai.app.data.local.ForecastLockRepository\nimport com.dualai.app.data.local.SavedPlan\n',
    "saved plan entity import")
patch(selection, 'import com.dualai.app.domain.engine.ModelCompetitionEngine\n',
    'import com.dualai.app.domain.engine.ModelCompetitionEngine\nimport com.dualai.app.domain.engine.GeneratedPlanPayloadCodec\nimport com.dualai.app.domain.engine.GeneratedPlanSnapshot\n',
    "generated plan codec imports")
patch(selection,
    '''    val database = (context.applicationContext as DualApplication).database
    val guardSettings by database.userSettingsDao().observe().collectAsStateWithLifecycle(initialValue=null)
''',
    '''    val database = (context.applicationContext as DualApplication).database
    val savedPlanRows by database.ticketDao().plans().collectAsStateWithLifecycle(initialValue = emptyList())
    val latestGeneratedPlan = remember(savedPlanRows, game, research) {
        savedPlanRows.firstOrNull { it.slot == GeneratedPlanPayloadCodec.slot(game.name, research) }
    }
    val guardSettings by database.userSettingsDao().observe().collectAsStateWithLifecycle(initialValue=null)
''',
    "observe locally saved generated plan")
patch(selection,
    '''    val scope = rememberCoroutineScope()
    LaunchedEffect(game, preferenceState) {
''',
    '''    val scope = rememberCoroutineScope()
    var restoredPlanSavedAt by remember(game, research) { mutableStateOf<Long?>(null) }
    var restoringPlan by remember(game, research) { mutableStateOf(false) }

    suspend fun persistGeneratedPlan(
        rows: List<Ticket>,
        supports: Map<String, List<String>>,
        reasons: Map<String, String>,
        modelResult: ModelCompetitionResult?,
        exactCoverage: PortfolioCoverage?,
        fingerprint: String,
        audit: String
    ) {
        require(rows.isNotEmpty()) { "没有可保存的生成号码" }
        val savedAt = System.currentTimeMillis()
        val snapshot = GeneratedPlanSnapshot(
            tickets = rows, supportByTicket = supports, reasonByTicket = reasons,
            randomSeed = modelResult?.randomSeed ?: 0L, aiFingerprint = fingerprint,
            ticketCount = rows.size, auditInfo = audit, coverage = exactCoverage
        )
        val record = SavedPlan(
            slot = GeneratedPlanPayloadCodec.slot(game.name, research),
            payload = GeneratedPlanPayloadCodec.encode(snapshot), savedAt = savedAt
        )
        withContext(Dispatchers.IO) { database.ticketDao().upsertPlan(record) }
        restoredPlanSavedAt = savedAt
        lockMessage = "已自动保存在本机（" + rows.size + "注）。离开选号页面或重新打开应用后仍可恢复。"
    }

    LaunchedEffect(game, preferenceState) {
''',
    "auto-save generated plan helper")
patch(selection,
    '''    fun clearResults() {
        tickets = emptyList()
        coverage = null
        competition = null
        supportByTicket = emptyMap()
        reasonByTicket = emptyMap()
        error = null
        lockMessage = null
    }
''',
    '''    fun clearResults(deleteSaved: Boolean = false) {
        tickets = emptyList()
        coverage = null
        competition = null
        supportByTicket = emptyMap()
        reasonByTicket = emptyMap()
        error = null
        lockMessage = null
        if (deleteSaved) {
            restoredPlanSavedAt = null
            scope.launch(Dispatchers.IO) {
                database.ticketDao().deletePlanBySlot(GeneratedPlanPayloadCodec.slot(game.name, research))
            }
        }
    }
''',
    "clear results and optional saved snapshot")
patch(selection,
    '''    fun openLockDialog() {
''',
    '''    LaunchedEffect(latestGeneratedPlan?.savedAt, aiAnalysisFingerprint, aiAnalysisGate?.fingerprint, aiAnalysisReady, calculating) {
        val record = latestGeneratedPlan ?: return@LaunchedEffect
        if (record.savedAt == restoredPlanSavedAt || calculating) return@LaunchedEffect
        if (!research && aiAnalysisGate == null) return@LaunchedEffect
        val snapshot = runCatching { GeneratedPlanPayloadCodec.decode(record.payload) }.getOrElse {
            restoredPlanSavedAt = record.savedAt
            lockMessage = "本机保存的号码记录无法读取：" + (it.message ?: "数据格式错误") + "。原始记录未删除。"
            return@LaunchedEffect
        }
        if (snapshot.ticketCount !in listOf(5, 10, 20, 30)) {
            restoredPlanSavedAt = record.savedAt
            return@LaunchedEffect
        }
        if (count != snapshot.ticketCount) {
            count = snapshot.ticketCount
            return@LaunchedEffect
        }
        val fingerprintStillMatches = snapshot.aiFingerprint.isNotBlank() &&
            snapshot.aiFingerprint == AiAnalysisGate.fingerprint(game, verifiedDraws, snapshot.ticketCount, constraints) &&
            (research || (aiAnalysisReady && aiAnalysisGate?.fingerprint == snapshot.aiFingerprint))
        if (!fingerprintStillMatches || snapshot.tickets.any { it.game != game }) {
            restoredPlanSavedAt = record.savedAt
            return@LaunchedEffect
        }
        restoredPlanSavedAt = record.savedAt
        tickets = snapshot.tickets
        supportByTicket = snapshot.supportByTicket
        reasonByTicket = snapshot.reasonByTicket
        coverage = snapshot.coverage
        auditInfo = snapshot.auditInfo
        lockMessage = "已从本机恢复上次生成的" + snapshot.ticketCount + "注号码。"
        if (snapshot.randomSeed != 0L) {
            restoringPlan = true
            try {
                competition = withContext(Dispatchers.Default) {
                    ModelCompetitionEngine.run(verifiedDraws, game, snapshot.ticketCount,
                        randomSeed = snapshot.randomSeed, constraints = constraints)
                }
            } catch (e: Exception) {
                competition = null
                lockMessage = "号码和覆盖结果已恢复；模型复核暂未恢复（" + (e.message ?: "请重新运行分析") + "），因此暂不能开奖前锁定。"
            } finally {
                restoringPlan = false
            }
        }
    }

    fun openLockDialog() {
''',
    "restore locally saved plan and deterministic model review")
patch(selection,
    '''                coverage = output.third.first
                supportByTicket = output.third.second
                reasonByTicket = output.third.third
''',
    '''                coverage = output.third.first
                supportByTicket = output.third.second
                reasonByTicket = output.third.third
                persistGeneratedPlan(output.second, output.third.second, output.third.third,
                    output.first, output.third.first, aiAnalysisFingerprint, auditInfo)
''',
    "persist research-generated plan")
patch(selection,
    '''                coverage = withContext(Dispatchers.Default) {
                    PortfolioCoverageEngine.calculate(formal.tickets, ssqFuYunActive = specialState) {
                        progress = it.toFloat()
                    }
                }
''',
    '''                val exactCoverage = withContext(Dispatchers.Default) {
                    PortfolioCoverageEngine.calculate(formal.tickets, ssqFuYunActive = specialState) {
                        progress = it.toFloat()
                    }
                }
                coverage = exactCoverage
                persistGeneratedPlan(formal.tickets, supportByTicket, reasonByTicket,
                    formal.modelCompetition, exactCoverage, currentFingerprint, auditInfo)
''',
    "persist formal generated plan")
patch(selection,
    'lockMessage?.let { SectionCard("预测锁定记录") { Text(it, style = MaterialTheme.typography.bodySmall) } }',
    'lockMessage?.let { SectionCard("本机方案保存状态") { Text(it, style = MaterialTheme.typography.bodySmall) } }',
    "show generated plan persistence status")
patch(selection,
    'OutlinedButton(enabled = !calculating, onClick = { clearResults() }) { Text("清空") }',
    'OutlinedButton(enabled = !calculating, onClick = { clearResults(deleteSaved = true) }) { Text("清空") }',
    "explicit clear also deletes persisted latest plan")
patch(selection,
    '''        if (tickets.isNotEmpty()) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
''',
    '''        if (restoringPlan) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                CircularProgressIndicator()
                Text("正在恢复本机保存的模型复核…", style = MaterialTheme.typography.bodySmall)
            }
        }
        if (tickets.isNotEmpty()) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
''',
    "show model review restore progress")

device_test = BASE / "app/src/androidTest/java/com/dualai/app/DeviceTest.kt"
patch(device_test,
    '''            awaitText("硬性前置：先完成AI分析")
''',
    '''            awaitText("硬性前置：先完成AI分析")
            ui.onNodeWithText("10注").performScrollTo().performClick()
''',
    "device test selects ten tickets before AI preflight")
patch(device_test,
    '''            ui.onAllNodes(hasText("一等奖方案概率", substring = true)).onFirst().assertExists()
            runBlocking { check(db.drawDao().insert(extra) > 0L) }
''',
    '''            ui.onAllNodes(hasText("一等奖方案概率", substring = true)).onFirst().assertExists()
            ui.onNodeWithText("数据").performClick()
            awaitText("冷热号")
            ui.onNodeWithText("选号").performClick()
            awaitText("正式选号")
            awaitText("已从本机恢复上次生成的10注号码。")
            awaitText("A–H模型交叉审查 · 影子层")
            ui.onAllNodes(hasText("本套方案精确覆盖结果", substring = true)).onFirst().assertExists()
            runBlocking { check(db.drawDao().insert(extra) > 0L) }
''',
    "device test selection tab navigation restores generated plan")
patch(device_test,
    '''                db.aiAnalysisGateDao().invalidate("SSQ")
''',
    '''                db.aiAnalysisGateDao().invalidate("SSQ")
                db.ticketDao().deletePlanBySlot(GeneratedPlanPayloadCodec.slot("SSQ", false))
''',
    "device test removes generated plan fixture")

app_gradle = BASE / "app/build.gradle.kts"
patch(app_gradle, '        versionCode = 12\n        versionName = "1.1.1"',
    '        versionCode = 13\n        versionName = "1.1.2"', "bump app version")
home = BASE / "app/src/main/java/com/dualai/app/ui/screens/HomeScreen.kt"
patch(home, 'Text("V1.1.0"', 'Text("V1.1.2"', "home version label")
settings = BASE / "app/src/main/java/com/dualai/app/ui/screens/SettingsScreen.kt"
patch(settings, 'Text("V1.1.0不强制注册', 'Text("V1.1.2不强制注册', "settings version label")
model = BASE / "app/src/main/java/com/dualai/app/domain/engine/ModelCompetitionEngine.kt"
patch(model, 'V1.1.0快速方案仅支持5、10、20、30注', 'V1.1.2快速方案仅支持5、10、20、30注', "quick ticket version label")
patch(selection, 'DUAL-PORTFOLIO-1.1.0', 'DUAL-PORTFOLIO-1.1.2', "formal portfolio model version")

print("GENERATED_PLAN_PERSISTENCE_PATCH_OK")
