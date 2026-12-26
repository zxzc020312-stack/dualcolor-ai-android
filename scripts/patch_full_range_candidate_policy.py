from pathlib import Path

PROJECT = Path("dual_source/DUAL_AI_V1.0_Android")
MAIN = PROJECT / "app/src/main/java/com/dualai/app"
TEST = PROJECT / "app/src/test/java/com/dualai/app/domain/engine"

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if old not in source:
        raise SystemExit(label + ": expected source anchor missing in " + str(path))
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

# One shared policy: model scores rank the entire legal number pool; they never
# remove a number. Only a user-explicit exclusion is a hard exclusion.
policy = MAIN / "domain/engine/FullRangeCandidatePolicy.kt"
policy.write_text(r'''package com.dualai.app.domain.engine

/**
 * Full-range policy for both lotteries.
 *
 * Model scores affect search order only. No historical hot/cold, omission,
 * zone or consensus signal is allowed to remove a number. Only the user's
 * explicit excluded-number setting may do so.
 */
object FullRangeCandidatePolicy {
    fun rankedCandidates(
        poolSize: Int,
        fixed: Set<Int>,
        excluded: Set<Int>,
        scores: Map<Int, Double>
    ): List<Int> {
        require(poolSize > 0) { "号码池大小必须为正数" }
        require(fixed.all { it in 1..poolSize }) { "固号超出号码范围" }
        require(excluded.all { it in 1..poolSize }) { "弃号超出号码范围" }
        require(fixed.intersect(excluded).isEmpty()) { "同一号码不能同时设为固号和弃号" }

        val eligible = (1..poolSize).filterNot { it in excluded }
        require(fixed.all { it in eligible }) { "固号被排除，无法继续选号" }
        val fixedFirst = fixed.sorted()
        val rankedRemainder = eligible.filterNot { it in fixed }
            .sortedWith(compareByDescending<Int> { scores[it] ?: 0.0 }.thenBy { it })
        return fixedFirst + rankedRemainder
    }
}
''', encoding="utf-8")

engine = MAIN / "domain/engine/ModelCompetitionEngine.kt"
replace_once(
    engine,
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
    '''            val frontPool = FullRangeCandidatePolicy.rankedCandidates(
                game.frontPoolSize, constraints.fixedFront, constraints.excludedFront, scores.front
            )
            val backPool = FullRangeCandidatePolicy.rankedCandidates(
                game.backPoolSize, constraints.fixedBack, constraints.excludedBack, scores.back
            )
            // Keep all eligible numbers available to every model. Ranking changes order only.
            val preferredFrontPool = frontPool
            val preferredBackPool = backPool
''',
    "full-range model candidate integration"
)

# Keep the seven-zone analysis as an explanation/soft-ranking signal only.
zone = MAIN / "domain/engine/SevenZoneStrategy.kt"
z = zone.read_text(encoding="utf-8")
start = z.index("    fun candidatePool(")
end = z.index("    fun candidatePoolNote(", start)
new_method = '''    fun candidatePool(
        draws: List<DrawEntity>,
        features: List<NumberFeature>,
        scores: Map<Int, Double>,
        fixed: Set<Int>,
        excluded: Set<Int>,
        limit: Int = 35,
        requiredTickets: Int = 5
    ): List<Int> {
        require(limit in 5..35) { "候选上限必须为5至35；模型不得硬性杀号" }
        require(requiredTickets in 1..30) { "注数必须为1至30" }
        return FullRangeCandidatePolicy.rankedCandidates(35, fixed, excluded, scores)
    }

'''
z = z[:start] + new_method + z[end:]
old_note = '''        return "D模型七区候选池：" + zones + zoneExpansion + "；共" + pool.size + "/15个（热" + hot + "、温" + warm + "、冷" + cold + "；目标60/30/10），每区最多2个。" +
            (if (fixedConflict) " 固号优先：存在单区固定号超过2个，已按用户固定设置保留。" else "") +
            " 此为实验过滤，不是中奖概率。"
'''
new_note = '''        return "D模型七区分析仅用于软评分和解释；当前" + pool.size + "/35个合法前区号码全部保留参与组合搜索。热冷、断区、分区和模型反对均不硬性排除号码；只有用户明确设置的弃号才会排除。此为结构分析，不是中奖概率。"
'''
if new_note not in z:
    if old_note not in z:
        raise SystemExit("seven-zone candidate note anchor missing")
    z = z.replace(old_note, new_note, 1)
zone.write_text(z, encoding="utf-8")

# Replace the old hard-filter regression with a full-pool regression.
TEST.mkdir(parents=True, exist_ok=True)
zone_test = TEST / "SevenZoneStrategyTest.kt"
zone_test.write_text(r'''package com.dualai.app.domain.engine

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

    @Test fun identifiesOverheatOvercoldAndFourDrawReturnWithoutKillingNumbers() {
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
        val features = (1..35).map { n ->
            NumberFeature(n,0,0,0,0,0,0.0,if (n == 35) -9.0 else n.toDouble(),0.0,0.0,(n-1)/5,0.0)
        }
        val pool = SevenZoneStrategy.candidatePool(draws, features, features.associate { it.number to it.zScore100 },
            emptySet(), emptySet(), limit=35, requiredTickets=10)
        assertEquals((1..35).toSet(), pool.toSet())
        assertEquals(35, pool.size)
    }
}
''', encoding="utf-8")

full_test = TEST / "FullRangeCandidatePolicyTest.kt"
full_test.write_text(r'''package com.dualai.app.domain.engine

import com.dualai.app.domain.model.LotteryGame
import org.junit.Assert.*
import org.junit.Test

class FullRangeCandidatePolicyTest {
    @Test fun retainsEverySsqAndDltNumberByDefault() {
        val ssqFront = FullRangeCandidatePolicy.rankedCandidates(
            LotteryGame.SSQ.frontPoolSize, emptySet(), emptySet(), (1..33).associateWith { it.toDouble() }
        )
        val ssqBack = FullRangeCandidatePolicy.rankedCandidates(
            LotteryGame.SSQ.backPoolSize, emptySet(), emptySet(), (1..16).associateWith { it.toDouble() }
        )
        val dltFront = FullRangeCandidatePolicy.rankedCandidates(
            LotteryGame.DLT.frontPoolSize, emptySet(), emptySet(), (1..35).associateWith { it.toDouble() }
        )
        val dltBack = FullRangeCandidatePolicy.rankedCandidates(
            LotteryGame.DLT.backPoolSize, emptySet(), emptySet(), (1..12).associateWith { it.toDouble() }
        )
        assertEquals((1..33).toList(), ssqFront)
        assertEquals((1..16).toList(), ssqBack)
        assertEquals((1..35).toList(), dltFront)
        assertEquals((1..12).toList(), dltBack)
    }

    @Test fun modelScoresChangeOrderButNeverRemoveEligibleNumbers() {
        val scores = (1..33).associateWith { if (it == 33) -1000.0 else it.toDouble() }
        val candidates = FullRangeCandidatePolicy.rankedCandidates(33, emptySet(), emptySet(), scores)
        assertEquals(33, candidates.size)
        assertTrue(33 in candidates)
        assertEquals(33, candidates.first())
    }

    @Test fun onlyExplicitUserExclusionsAreRemovedAndFixedNumbersRemain() {
        val candidates = FullRangeCandidatePolicy.rankedCandidates(
            33, fixed = setOf(3, 31), excluded = setOf(2, 20), scores = emptyMap()
        )
        assertEquals(31, candidates.size)
        assertTrue(3 in candidates && 31 in candidates)
        assertFalse(2 in candidates || 20 in candidates)
        assertThrows(IllegalArgumentException::class.java) {
            FullRangeCandidatePolicy.rankedCandidates(33, setOf(3), setOf(3), emptyMap())
        }
    }
}
''', encoding="utf-8")

# Advance app version after the existing V1.1.4 transparency patch.
version = PROJECT / "app/build.gradle.kts"
v = version.read_text(encoding="utf-8")
if 'versionCode = 15\n        versionName = "1.1.4"' in v:
    v = v.replace('versionCode = 15\n        versionName = "1.1.4"',
                  'versionCode = 16\n        versionName = "1.1.5"', 1)
elif 'versionCode = 16\n        versionName = "1.1.5"' not in v:
    raise SystemExit("unexpected app version; expected 1.1.4")
version.write_text(v, encoding="utf-8")

# Temporary, bounded source diagnostics for the next build log: inspect exact sync
# coordinator and model search implementation before changing network concurrency.
for relative in [
    "app/src/main/java/com/dualai/app/data/DrawReconciliation.kt",
    "app/src/main/java/com/dualai/app/domain/engine/ModelCompetitionEngine.kt",
]:
    path = PROJECT / relative
    lines = path.read_text(encoding="utf-8").splitlines()
    print("===== DIAGNOSTIC " + relative + " =====")
    if relative.endswith("DrawReconciliation.kt"):
        for index, line in enumerate(lines, 1):
            if index >= 90:
                print(f"{index}: {line}")
    else:
        for index, line in enumerate(lines, 1):
            print(f"{index}: {line}")
    print("===== END DIAGNOSTIC " + relative + " =====")

print("FULL_RANGE_CANDIDATE_POLICY_PATCH_OK")
