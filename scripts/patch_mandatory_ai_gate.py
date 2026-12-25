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

audit = Path("scripts/export_source_audit.py")
patch(audit,
    '    Path("scripts/patch_paired_first_prize_ci.py"),',
    '    Path("scripts/patch_paired_first_prize_ci.py"),\n    Path("scripts/patch_mandatory_ai_gate.py"),',
    "source audit includes mandatory AI gate patch")

def append_ci_update(path, marker, section):
    source = path.read_text(encoding="utf-8") if path.exists() else ""
    if marker not in source:
        path.write_text(source.rstrip() + "\n\n" + marker + "\n\n" + section.strip() + "\n", encoding="utf-8")

ci_marker = "LATEST_CI_VALIDATION_E327"
ci_section = """LATEST_CI_VALIDATION_E327

最新 GitHub Actions Android 验收（提交 e327a6c，2026-12-25 UTC）：
- Android Gradle 完整构建通过；生成通用 Debug APK 与可直接安装的测试签名 Release APK。
- 包信息：applicationId=com.dualai.app，versionCode=11，versionName=1.1.0，minSdk=23（Android 6.0），targetSdk=35。
- APK 使用 Android Debug 证书签名，仅用于测试安装；不是正式商店发布签名。
- 16 KB APK ZIP alignment 检查通过；Android 17（API 37，16 KB 页）启动与自动化测试通过。
- Android 17 模拟器：8 项 DeviceTest，0 失败、0 错误、1 项跳过（相机专项只在 API 35 执行）。
- Android 15（API 35）模拟器：CameraX 相机专项 1 项通过。
- 已通过用例包括：AI 前置门槛、号码生成与保存、严格滚动回测测试、离线 OCR、加密备份/恢复、网络来源信任流程。
- 仍未完成：Redmi K80 等实体手机验收；真实官方/备用开奖端点长期可用性与多源独立性核验；完整真实历史数据滚动回测；证明任一模型稳定优于同注数随机基准；正式生产签名与商店合规发布。
- 不得把模型分数、历史冷热或模型共识称为一等奖预测准确率；公平随机开奖的理论概率不因历史走势改变。
"""
append_ci_update(BASE / "BUILD_STATUS.txt", ci_marker, ci_section)
append_ci_update(BASE / "TEST_REPORT.md", ci_marker, ci_section)

print("MANDATORY_AI_PREFLIGHT_GATE_PATCH_OK")
