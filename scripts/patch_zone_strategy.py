from pathlib import Path

# Keep DLT zone-pool sizing tied to requested ticket count; source archive includes a standalone build README.

project = Path("dual_source/DUAL_AI_V1.0_Android")
main = project / "app/src/main/java/com/dualai/app"
test = project / "app/src/test/java/com/dualai/app/domain/engine/SevenZoneStrategyTest.kt"
strategy = main / "domain/engine/SevenZoneStrategy.kt"
strategy.parent.mkdir(parents=True, exist_ok=True)
strategy.write_text(r'''package com.dualai.app.domain.engine

import com.dualai.app.data.local.DrawEntity
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.sqrt
import kotlin.math.roundToInt

data class ThirdRegionSignal(
    val label: String,
    val actualCount: Int,
    val expectedCount: Double,
    val active: Boolean
)

data class SevenZoneSignal(
    val zoneIndex: Int,
    val label: String,
    val recentCounts: List<Int>,
    val absenceStreak: Int,
    val overheat: Boolean,
    val overcold: Boolean,
    val justReturned: Boolean,
    val broadRegionProtected: Boolean,
    val score: Double
)

data class SevenZoneReport(
    val drawCount: Int,
    val recentIssues: String,
    val regions: List<ThirdRegionSignal>,
    val zones: List<SevenZoneSignal>,
    val selectedZones: List<Int>
)

/** Experimental DLT front-zone research. Transparent heuristic, never a probability model. */
object SevenZoneStrategy {
    private val regionRanges = listOf(1..12, 13..24, 25..35)
    private val zoneRegions = listOf(
        listOf(0), listOf(0), listOf(0, 1), listOf(1), listOf(1, 2), listOf(2), listOf(2)
    )

    fun analyze(input: List<DrawEntity>): SevenZoneReport? {
        val rows = input.filter { it.game == "DLT" && it.verified && it.confirmedBy.isNotBlank() }
            .distinctBy { it.issue }
            .sortedWith(compareBy<DrawEntity> { it.drawDate.take(10) }.thenBy { it.issue })
        if (rows.size < 5) return null
        val fronts = rows.map { parseNumbers(it.frontNumbers) }
        if (fronts.any { it.size != 5 || it.any { n -> n !in 1..35 } }) return null

        val counts = fronts.map { front ->
            IntArray(7).also { row -> front.forEach { number -> row[(number - 1) / 5]++ } }
        }
        val recentFronts = fronts.takeLast(5)
        val regionSignals = regionRanges.mapIndexed { index, range ->
            val actual = recentFronts.sumOf { front -> front.count { it in range } }
            val p = range.count().toDouble() / 35.0
            val expected = recentFronts.size * 5.0 * p
            val finitePopulationCorrection = (35.0 - 5.0) / (35.0 - 1.0)
            val standardDeviation = sqrt(recentFronts.size * 5.0 * p * (1.0 - p) * finitePopulationCorrection)
            ThirdRegionSignal(
                label = listOf("01–12", "13–24", "25–35")[index],
                actualCount = actual,
                expectedCount = expected,
                active = actual >= ceil(expected + standardDeviation).toInt()
            )
        }

        val zones = (0..6).map { zone ->
            val recent = counts.takeLast(5).map { it[zone] }
            val absence = counts.asReversed().takeWhile { it[zone] == 0 }.size
            val priorAbsence = if (counts.last()[zone] > 0) {
                counts.dropLast(1).asReversed().takeWhile { it[zone] == 0 }.size
            } else 0
            val returned = counts.last()[zone] > 0 && priorAbsence >= 4
            val hot = recent.takeLast(2).size == 2 && recent.takeLast(2).all { it >= 3 }
            val cold = recent.takeLast(3).size == 3 && recent.takeLast(3).all { it <= 1 }
            val protected = zoneRegions[zone].any { regionSignals[it].active }
            val score = recent.sum().toDouble() +
                (if (returned) 2.0 else 0.0) +
                (if (protected) 0.75 else 0.0) -
                (if (hot && !protected) 1.5 else 0.0) -
                (if (cold && !protected) 1.0 else 0.0) -
                (if (absence >= 4 && !returned && !protected) 2.0 else 0.0)
            SevenZoneSignal(
                zoneIndex = zone,
                label = (zone * 5 + 1).toString().padStart(2, '0') + "–" + (zone * 5 + 5).toString().padStart(2, '0'),
                recentCounts = recent,
                absenceStreak = absence,
                overheat = hot,
                overcold = cold,
                justReturned = returned,
                broadRegionProtected = protected,
                score = score
            )
        }
        val selected = zones.sortedWith(compareByDescending<SevenZoneSignal> { it.score }.thenBy { it.zoneIndex })
            .take(5).map { it.zoneIndex }
        return SevenZoneReport(
            drawCount = rows.size,
            recentIssues = rows.takeLast(5).joinToString("、") { it.issue },
            regions = regionSignals,
            zones = zones,
            selectedZones = selected
        )
    }

    fun candidatePool(
        draws: List<DrawEntity>,
        features: List<NumberFeature>,
        scores: Map<Int, Double>,
        fixed: Set<Int>,
        excluded: Set<Int>,
        limit: Int = 15,
        requiredTickets: Int = 5
    ): List<Int> {
        require(limit in 5..15) { "七区候选池上限必须为5至15" }
        val requiredPoolSize = minimumPoolSize(requiredTickets)
        val report = analyze(draws) ?: error("七区断区模型至少需要5期已核验大乐透数据")
        val fixedZones = fixed.map { zoneOf(it) }.distinct()
        val rankedZones = report.zones.sortedWith(compareByDescending<SevenZoneSignal> { it.score }.thenBy { it.zoneIndex })
            .map { it.zoneIndex }
        val zoneOrder = (fixedZones + report.selectedZones + rankedZones).distinct()

        fun capacity(zones: List<Int>): Int {
            val eligibleByZone = features.filter { it.number !in excluded && it.number !in fixed }
                .groupingBy { zoneOf(it.number) }.eachCount()
            return fixed.size + zones.sumOf { zone ->
                minOf(max(0, 2 - fixed.count { zoneOf(it) == zone }), eligibleByZone[zone] ?: 0)
            }
        }

        val chosenZones = mutableListOf<Int>()
        for (zone in zoneOrder) {
            chosenZones += zone
            if (chosenZones.size >= 5 && capacity(chosenZones) >= requiredPoolSize) break
        }
        if (chosenZones.size < 5) {
            rankedZones.forEach { if (it !in chosenZones && chosenZones.size < 5) chosenZones += it }
        }
        val targetSize = minOf(limit, 10, capacity(chosenZones))
        require(targetSize >= requiredPoolSize) {
            "固号、弃号与每区最多2个的七区约束下，候选池不足以生成" + requiredTickets + "注；请调整固号/弃号或减少注数"
        }

        val featureByNumber = features.associateBy { it.number }
        val zoneCounts = IntArray(7)
        fixed.forEach { zoneCounts[zoneOf(it)]++ }
        val eligible = features.filter { zoneOf(it.number) in chosenZones && it.number !in excluded && it.number !in fixed }
        val selected = linkedSetOf<Int>()

        fun heat(number: Int): String = when {
            (featureByNumber[number]?.zScore100 ?: 0.0) >= 1.0 -> "HOT"
            (featureByNumber[number]?.zScore100 ?: 0.0) <= -1.0 -> "COLD"
            else -> "WARM"
        }
        fun existingCount(category: String): Int =
            fixed.count { heat(it) == category } + selected.count { heat(it) == category }

        val hotTarget = (targetSize * 0.60).roundToInt()
        val warmTarget = (targetSize * 0.30).roundToInt()
        val coldTarget = targetSize - hotTarget - warmTarget

        fun fill(category: String, target: Int) {
            var needed = (target - existingCount(category)).coerceAtLeast(0)
            if (needed == 0) return
            val ranked = eligible.filter { heat(it.number) == category }
                .sortedWith(compareByDescending<NumberFeature> { scores[it.number] ?: 0.0 }.thenBy { it.number })
            for (feature in ranked) {
                if (needed == 0) break
                val zone = zoneOf(feature.number)
                if (zoneCounts[zone] >= 2) continue
                if (selected.add(feature.number)) {
                    zoneCounts[zone]++
                    needed--
                }
            }
        }

        fill("HOT", hotTarget)
        fill("WARM", warmTarget)
        fill("COLD", coldTarget)
        eligible.sortedWith(compareByDescending<NumberFeature> { scores[it.number] ?: 0.0 }.thenBy { it.number })
            .forEach { feature ->
                if (selected.size + fixed.size >= targetSize) return@forEach
                val zone = zoneOf(feature.number)
                if (zoneCounts[zone] < 2 && selected.add(feature.number)) zoneCounts[zone]++
            }

        val result = (fixed.sorted() + selected.toList()).distinct()
        require(result.size >= 5 && result.size <= limit) { "七区候选池不足或超过上限" }
        return result
    }

    fun candidatePoolNote(
        draws: List<DrawEntity>,
        features: List<NumberFeature>,
        pool: List<Int>,
        fixed: Set<Int>
    ): String {
        val report = analyze(draws) ?: return "七区断区数据不足，未生成分区候选池。"
        val byNumber = features.associateBy { it.number }
        val hot = pool.count { (byNumber[it]?.zScore100 ?: 0.0) >= 1.0 }
        val cold = pool.count { (byNumber[it]?.zScore100 ?: 0.0) <= -1.0 }
        val warm = pool.size - hot - cold
        val zoneIds = pool.map { zoneOf(it) }.distinct().sorted()
        val zones = zoneIds.joinToString("、") { report.zones.first { z -> z.zoneIndex == it }.label }
        val zoneExpansion = if (zoneIds.size > 5) "（因固号/弃号/注数约束扩展至" + zoneIds.size + "区）" else ""
        val fixedConflict = fixed.groupBy { zoneOf(it) }.any { it.value.size > 2 }
        return "D模型七区候选池：" + zones + zoneExpansion + "；共" + pool.size + "/15个（热" + hot + "、温" + warm + "、冷" + cold + "；目标60/30/10），每区最多2个。" +
            (if (fixedConflict) " 固号优先：存在单区固定号超过2个，已按用户固定设置保留。" else "") +
            " 此为实验过滤，不是中奖概率。"
    }

    fun reportLines(input: List<DrawEntity>): List<String> {
        val report = analyze(input) ?: return listOf("七区断区分析：至少需要5期已核验大乐透数据。")
        return buildList {
            add("七区断区研究 · 最近5期：" + report.recentIssues + "。每区5个号码。")
            report.regions.forEach { region ->
                add("三分区" + region.label + "：累计" + region.actualCount + "个，随机期望" +
                    String.format(java.util.Locale.ROOT, "%.1f", region.expectedCount) + "个" +
                    (if (region.active) " · 活跃区保护" else " · 普通"))
            }
            report.zones.forEach { zone ->
                val flags = buildList {
                    if (zone.overheat) add("近2期每期≥3，过热候选")
                    if (zone.overcold) add("近3期每期≤1，过冷候选")
                    if (zone.absenceStreak >= 4) add("连续断区" + zone.absenceStreak + "期")
                    if (zone.justReturned) add("断区后回补")
                    if (zone.broadRegionProtected) add("三分区活跃保护")
                }.joinToString("；").ifBlank { "无特殊标记" }
                add(zone.label + "：" + zone.recentCounts.joinToString(" / ") + " · " + flags)
            }
            val kept = report.selectedZones.map { index -> report.zones.first { it.zoneIndex == index }.label }
            val deferred = report.zones.map { it.zoneIndex }.filterNot { it in report.selectedZones }
                .map { index -> report.zones.first { it.zoneIndex == index }.label }
            add("D模型建议观察5区：" + kept.joinToString("、") + "；暂不纳入候选池：" + deferred.joinToString("、") + "。")
            add("D模型候选池规则：热/温/冷目标60/30/10（Z100≥1、-1<Z100<1、Z100≤-1），每区最多2个，候选池不超过15个。三分区活跃时不因子区过热/过冷或断区直接排除。")
            add("以上均为实验性结构筛选，不能证明提高中奖率或改变单注理论一等奖概率；是否保留由严格滚动回测和开奖前锁定对照决定。")
        }
    }

    fun minimumPoolSize(requiredTickets: Int): Int {
        require(requiredTickets in 1..30) { "模型实验注数必须为1至30" }
        return (5..10).firstOrNull { choose(it, 5) >= requiredTickets } ?: 10
    }

    private fun choose(n: Int, k: Int): Long {
        var result = 1L
        for (i in 1..k) result = result * (n - k + i) / i
        return result
    }

    private fun zoneOf(number: Int): Int = (number - 1) / 5
    private fun parseNumbers(value: String): List<Int> =
        value.split(Regex("[,，、\\s]+")).filter { it.isNotBlank() }.mapNotNull { it.toIntOrNull() }
}
''', encoding="utf-8")

def replace_required(path: Path, old: str, new: str, label: str):
    content = path.read_text(encoding="utf-8")
    if new in content:
        return
    if old not in content:
        raise SystemExit(label + ": expected source anchor not found in " + str(path))
    path.write_text(content.replace(old, new, 1), encoding="utf-8")

engine = main / "domain/engine/ModelCompetitionEngine.kt"
replace_required(
    engine,
    '''            val preferredFrontPool = scores.front.entries.sortedWith(compareByDescending<Map.Entry<Int, Double>> { it.value }.thenBy { it.key })
                .take(FRONT_POOL_LIMIT).map { it.key }
            val preferredBackPool = scores.back.entries.sortedWith(compareByDescending<Map.Entry<Int, Double>> { it.value }.thenBy { it.key })
                .take(BACK_POOL_LIMIT).map { it.key }
            val frontPool = candidatePool(scores.front, FRONT_POOL_LIMIT, constraints.fixedFront, constraints.excludedFront, game.frontPickCount)
''',
    '''            val frontPool = if (game == LotteryGame.DLT && definition.id == ResearchModelId.D) {
                SevenZoneStrategy.candidatePool(draws, snapshot.front, scores.front, constraints.fixedFront, constraints.excludedFront, FRONT_POOL_LIMIT, ticketCount)
            } else {
                candidatePool(scores.front, FRONT_POOL_LIMIT, constraints.fixedFront, constraints.excludedFront, game.frontPickCount)
            }
            val preferredFrontPool = if (game == LotteryGame.DLT && definition.id == ResearchModelId.D) frontPool else
                scores.front.entries.sortedWith(compareByDescending<Map.Entry<Int, Double>> { it.value }.thenBy { it.key })
                    .take(FRONT_POOL_LIMIT).map { it.key }
            val preferredBackPool = scores.back.entries.sortedWith(compareByDescending<Map.Entry<Int, Double>> { it.value }.thenBy { it.key })
                .take(BACK_POOL_LIMIT).map { it.key }
''',
    "D model seven-zone candidate pool"
)
replace_required(
    engine,
    '''                note = if (definition.id.challenger) "挑战者实验模型；尚未通过样本外验证。" else "实验研究模型；结构评分不代表中奖概率。"
''',
    '''                note = when {
                    game == LotteryGame.DLT && definition.id == ResearchModelId.D ->
                        SevenZoneStrategy.candidatePoolNote(draws, snapshot.front, frontPool, constraints.fixedFront)
                    definition.id.challenger -> "挑战者实验模型；尚未通过样本外验证。"
                    else -> "实验研究模型；结构评分不代表中奖概率。"
                }
''',
    "D model explanation"
)

registry = main / "domain/engine/ResearchModelRegistry.kt"
replace_required(
    registry,
    '    D("D", "分区结构", "检验分区偏差特征是否稳定"),\n',
    '    D("D", "七区断区/三分区校验", "检验近5期七区冷热、断区回补与三分区活跃保护是否有样本外增量"),\n',
    "D model registry label"
)

review = main / "domain/engine/DrawReview.kt"
replace_required(
    review,
    '                fronts.indices.toList().takeLast(5).forEach { i -> add(rows[i].issue + "    " + thirds(fronts[i]).joinToString("  /  ")) }\n',
    '                fronts.indices.toList().takeLast(5).forEach { i -> add(rows[i].issue + "    " + thirds(fronts[i]).joinToString("  /  ")) }\n                addAll(SevenZoneStrategy.reportLines(rows))\n',
    "seven-zone report integration"
)
replace_required(
    review,
    '.distinctBy { it.issue }.sortedBy { it.issue.toIntOrNull() ?: 0 }.takeLast(100)',
    '.distinctBy { it.issue }.sortedWith(compareBy<DrawEntity> { it.drawDate }.thenBy { it.issue }).takeLast(100)',
    "chronological draw review ordering"
)

selection = main / "ui/screens/SelectionScreen.kt"
replace_required(
    selection,
    '                Text("同注数随机基准：${result.randomBaseline.size}注（与模型方案分开保存）", style = MaterialTheme.typography.bodySmall)\n',
    '                Text("同注数随机基准：${result.randomBaseline.size}注（与模型方案分开保存）", style = MaterialTheme.typography.bodySmall)\n                if (game == LotteryGame.DLT) result.modelCandidates.firstOrNull { it.modelId == "D" }?.let { Text(it.note, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }\n',
    "D model strategy UI note"
)

test.write_text(r'''package com.dualai.app.domain.engine

import com.dualai.app.data.local.DrawEntity
import org.junit.Assert.*
import org.junit.Test

class SevenZoneStrategyTest {
    private fun draw(index: Int, numbers: List<Int>) = DrawEntity(
        game = "DLT",
        issue = "2026" + (index + 1).toString().padStart(3, '0'),
        drawDate = "2026-01-" + (index + 1).toString().padStart(2, '0'),
        frontNumbers = numbers.sorted().joinToString(","),
        backNumbers = "01,02",
        source = "500.com",
        sourceUrl = null,
        verified = true,
        rawPayloadHash = "a".repeat(64),
        confirmedBy = "500.com,17500.cn"
    )

    @Test fun identifiesOverheatOvercoldAndFourDrawReturn() {
        val draws = listOf(
            draw(0, listOf(16,17,21,26,31)),
            draw(1, listOf(16,18,21,26,31)),
            draw(2, listOf(1,2,3,16,21)),
            draw(3, listOf(1,4,5,16,21)),
            draw(4, listOf(1,2,3,11,21))
        )
        val report = SevenZoneStrategy.analyze(draws)!!
        assertTrue(report.zones[0].overheat)
        assertTrue(report.zones[1].overcold)
        assertEquals(5, report.zones[1].absenceStreak)
        assertTrue(report.zones[2].justReturned)
        assertEquals(5, report.selectedZones.size)
        assertEquals(3, report.regions.size)
    }

    @Test fun requiredPoolSizeScalesWithTicketCount() {
        assertEquals(5, SevenZoneStrategy.minimumPoolSize(1))
        assertEquals(6, SevenZoneStrategy.minimumPoolSize(5))
        assertEquals(7, SevenZoneStrategy.minimumPoolSize(10))
        assertEquals(7, SevenZoneStrategy.minimumPoolSize(20))
        assertEquals(8, SevenZoneStrategy.minimumPoolSize(30))
    }

    @Test fun candidatePoolHonorsFixedExcludedTwoPerZoneAndHeatTargets() {
        val draws = listOf(
            draw(0, listOf(1,8,15,22,29)),
            draw(1, listOf(2,9,16,23,30)),
            draw(2, listOf(3,10,17,24,31)),
            draw(3, listOf(4,11,18,25,32)),
            draw(4, listOf(5,12,19,26,33))
        )
        val features = (1..35).map { number ->
            val z = when (number) {
                1,8,9,11,12,13,21,22,25 -> -1.5
                3,6,7,11,12,16,17 -> 1.5
                else -> 0.0
            }
            NumberFeature(
                number=number, count20=0, count50=0, count100=0, totalCount=0, gap=0,
                expectedCount100=0.0, zScore100=z,
                trendDelta20vs100=0.0, exponentiallyWeightedRate=0.0,
                zoneId=(number-1)/5, zoneDeficitScore=0.0
            )
        }
        val scores = (1..35).associateWith { it.toDouble() }
        val pool = SevenZoneStrategy.candidatePool(draws, features, scores, setOf(1), setOf(2), requiredTickets = 30)
        assertTrue(pool.size >= SevenZoneStrategy.minimumPoolSize(30))
        assertTrue(pool.size <= 15)
        assertTrue(1 in pool)
        assertFalse(2 in pool)
        assertTrue(pool.groupingBy { (it-1)/5 }.eachCount().values.all { it <= 2 })
    }
}
''', encoding="utf-8")

print("Seven-zone strategy integrated into model D, data review, and regression tests.")


# Strictly enforce the agreed DLT seven-zone cap: no more than two fixed
# front numbers may come from any five-number zone. Never silently waive it.
strategy_source = strategy.read_text(encoding="utf-8")
strategy_anchor = '        val requiredPoolSize = minimumPoolSize(requiredTickets)'
strategy_insert = '''        require(fixed.all { it in 1..35 } && excluded.all { it in 1..35 }) { "大乐透前区固号或弃号必须在01至35之间" }
        require(fixed.intersect(excluded).isEmpty()) { "同一号码不能同时设为固定和弃号" }
        require(fixed.groupingBy { zoneOf(it) }.eachCount().values.all { it <= 2 }) {
            "七区规则要求每个五号码区最多固定2个；请调整固号后再生成。"
        }
        val requiredPoolSize = minimumPoolSize(requiredTickets)
'''
if "七区规则要求每个五号码区最多固定2个" not in strategy_source:
    if strategy_source.count(strategy_anchor) != 1:
        raise SystemExit("Seven-zone fixed-number validation anchor mismatch.")
    strategy_source = strategy_source.replace(strategy_anchor, strategy_insert.rstrip("\\n"), 1)
strategy_source = strategy_source.replace(
'''        val fixedConflict = fixed.groupBy { zoneOf(it) }.any { it.value.size > 2 }
        return "D模型七区候选池：" + zones + zoneExpansion + "；共" + pool.size + "/15个（热" + hot + "、温" + warm + "、冷" + cold + "；目标60/30/10），每区最多2个。" +
            (if (fixedConflict) " 固号优先：存在单区固定号超过2个，已按用户固定设置保留。" else "") +
            " 此为实验过滤，不是中奖概率。"
''',
'''        return "D模型七区候选池：" + zones + zoneExpansion + "；共" + pool.size + "/15个（热" + hot + "、温" + warm + "、冷" + cold + "；目标60/30/10），每区最多2个。此为实验过滤，不是中奖概率。"
''', 1)
strategy.write_text(strategy_source, encoding="utf-8")

competition = main / "domain/engine/ModelCompetitionEngine.kt"
competition_source = competition.read_text(encoding="utf-8")
competition_anchor = '''        require(game.frontPoolSize - constraints.excludedFront.size >= game.frontPickCount &&
            game.backPoolSize - constraints.excludedBack.size >= game.backPickCount) { "弃号过多，剩余号码不足以组成一注" }
'''
competition_insert = competition_anchor + '''        if (game == LotteryGame.DLT) {
            require(constraints.fixedFront.groupingBy { (it - 1) / 5 }.eachCount().values.all { it <= 2 }) {
                "大乐透七区规则要求每个五号码区最多固定2个；请调整固号后再生成。"
            }
        }
'''
if "大乐透七区规则要求每个五号码区最多固定2个" not in competition_source:
    if competition_source.count(competition_anchor) != 1:
        raise SystemExit("ModelCompetitionEngine fixed-zone validation anchor mismatch.")
    competition_source = competition_source.replace(competition_anchor, competition_insert, 1)
competition.write_text(competition_source, encoding="utf-8")

test_source = test.read_text(encoding="utf-8")
if "rejectsMoreThanTwoFixedNumbersInOneZone" not in test_source:
    new_test = '''
    @Test fun rejectsMoreThanTwoFixedNumbersInOneZone() {
        val draws = listOf(
            draw(0, listOf(1,8,15,22,29)),
            draw(1, listOf(2,9,16,23,30)),
            draw(2, listOf(3,10,17,24,31)),
            draw(3, listOf(4,11,18,25,32)),
            draw(4, listOf(5,12,19,26,33))
        )
        val features = (1..35).map { number ->
            NumberFeature(number,0,0,0,0,0,0.0,0.0,0.0,0.0,(number-1)/5,0.0)
        }
        try {
            SevenZoneStrategy.candidatePool(draws, features, (1..35).associateWith { it.toDouble() }, setOf(1,2,3), emptySet())
            fail("A third fixed number in one five-number zone must be rejected")
        } catch (_: IllegalArgumentException) { }
    }

'''
    close_index = test_source.rfind("}")
    if close_index < 0:
        raise SystemExit("SevenZoneStrategyTest class closing brace not found.")
    test_source = test_source[:close_index] + new_test + test_source[close_index:]
    test.write_text(test_source, encoding="utf-8")

print("Strict DLT per-zone fixed-number cap and regression test applied.")
