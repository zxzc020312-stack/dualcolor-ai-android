from pathlib import Path

PROJECT = Path("dual_source/DUAL_AI_V1.0_Android")
MAIN = PROJECT / "app/src/main/java/com/dualai/app"
TEST = PROJECT / "app/src/test/java/com/dualai/app/domain/engine"

def replace_once(text: str, old: str, new: str, label: str) -> str:
    if new in text:
        return text
    if old not in text:
        raise SystemExit(label + ": expected source anchor missing")
    return text.replace(old, new, 1)

engine = MAIN / "domain/engine/ModelCompetitionEngine.kt"
source = engine.read_text(encoding="utf-8")

# Full candidate pools are for eligibility, while the preferred/opposed pools
# remain soft model opinions for transparent voting only.
source = replace_once(
    source,
    '''            // Keep all eligible numbers available to every model. Ranking changes order only.
            val preferredFrontPool = frontPool
            val preferredBackPool = backPool
''',
    '''            // Preferred/opposed lists are soft votes only; full candidate pools remain intact.
            val preferredFrontPool = scores.front.entries
                .sortedWith(compareByDescending<Map.Entry<Int, Double>> { it.value }.thenBy { it.key })
                .take(FRONT_POOL_LIMIT).map { it.key }
            val preferredBackPool = scores.back.entries
                .sortedWith(compareByDescending<Map.Entry<Int, Double>> { it.value }.thenBy { it.key })
                .take(BACK_POOL_LIMIT).map { it.key }
''',
    "soft model vote ranking"
)

source = replace_once(
    source,
    '''            val candidates = buildCandidates(game, frontPool, backPool, scores, snapshot, definition.id, constraints, ticketCount)
''',
    '''            val candidates = buildCandidates(
                game, frontPool, backPool, scores, snapshot, definition.id, constraints, ticketCount,
                randomSeed xor definition.id.id.hashCode().toLong()
            )
''',
    "bounded full-range search call"
)

source = replace_once(
    source,
    'data class ScoredTicket(val ticket: Ticket, val structureScore: Double, val explanation: String)\nprivate data class RankedTicket(val ticket: Ticket, val structureScore: Double)',
    'data class ScoredTicket(val ticket: Ticket, val structureScore: Double, val explanation: String, val exploratory: Boolean = false)\nprivate data class RankedTicket(val ticket: Ticket, val structureScore: Double, val exploratory: Boolean = false)',
    "exploration metadata"
)

source = replace_once(
    source,
    '''                ScoredTicket(ranked.ticket, ranked.structureScore, reason(ranked.ticket.front, ranked.ticket.back, scores, snapshot))
''',
    '''                ScoredTicket(
                    ranked.ticket, ranked.structureScore,
                    reason(ranked.ticket.front, ranked.ticket.back, scores, snapshot) +
                        if (ranked.exploratory) "；全范围探索注：此注不因模型低分而被排除。" else "",
                    ranked.exploratory
                )
''',
    "exploration explanation"
)

source = replace_once(
    source,
    '''                note = when {
                    game == LotteryGame.DLT && definition.id == ResearchModelId.D ->
                        SevenZoneStrategy.candidatePoolNote(draws, snapshot.front, frontPool, constraints.fixedFront)
                    definition.id.challenger -> "挑战者实验模型；尚未通过样本外验证。"
                    else -> "实验研究模型；结构评分不代表中奖概率。"
                }
''',
    '''                note = (when {
                    game == LotteryGame.DLT && definition.id == ResearchModelId.D ->
                        SevenZoneStrategy.candidatePoolNote(draws, snapshot.front, frontPool, constraints.fixedFront)
                    definition.id.challenger -> "挑战者实验模型；尚未通过样本外验证。"
                    else -> "实验研究模型；结构评分不代表中奖概率。"
                }) + " 本组含至少" + maxOf(1, ticketCount / 5) +
                    "注全范围探索；偏好分只改变排序，不改变号码资格。"
''',
    "model note exploration disclosure"
)

start = source.index("    private fun buildCandidates(")
end = source.index("    private fun buildVotes(", start)
new_method = r'''    private fun buildCandidates(
        game: LotteryGame, frontPool: List<Int>, backPool: List<Int>, scores: ModelNumberScores,
        snapshot: HistoricalFeatureSnapshot, modelId: ResearchModelId, constraints: NumberConstraints,
        count: Int, seed: Long
    ): List<RankedTicket> {
        val freeFront = frontPool.filterNot { it in constraints.fixedFront }
        val freeBack = backPool.filterNot { it in constraints.fixedBack }
        val frontCapacity = Combinatorics.choose(freeFront.size, game.frontPickCount - constraints.fixedFront.size)
        require(frontCapacity >= count.toLong()) {
            "当前固号/弃号条件下只有" + frontCapacity +
                "组不同红球/前区组合，不足以保护" + count + "注的一等奖、二等奖覆盖；请放宽条件或减少注数。"
        }

        val rng = Random(seed.toInt())
        val candidateBudget = maxOf(12_000, count * 800)
        val candidates = LinkedHashMap<String, RankedTicket>()

        fun sample(
            pool: List<Int>, pickCount: Int, fixed: Set<Int>, scoreMap: Map<Int, Double>, forced: Int?
        ): List<Int> {
            val chosen = (fixed + listOfNotNull(forced)).toMutableSet()
            if (chosen.size > pickCount || chosen.any { it !in pool }) return emptyList()
            val remaining = pool.filterNot { it in chosen }.toMutableList()
            while (chosen.size < pickCount) {
                if (remaining.isEmpty()) return emptyList()
                val uniformExploration = rng.nextDouble() < 0.55
                val selectedIndex = if (uniformExploration) {
                    rng.nextInt(remaining.size)
                } else {
                    val values = remaining.map { scoreMap[it] ?: 0.0 }
                    val minimum = values.minOrNull() ?: 0.0
                    val maximum = values.maxOrNull() ?: 0.0
                    val weights = values.map { value ->
                        0.25 + 0.75 * if (maximum > minimum) ((value - minimum) / (maximum - minimum)).coerceIn(0.0, 1.0) else 0.5
                    }
                    val target = rng.nextDouble() * weights.sum()
                    var accumulated = 0.0
                    var index = weights.lastIndex
                    for (i in weights.indices) {
                        accumulated += weights[i]
                        if (target <= accumulated) { index = i; break }
                    }
                    index
                }
                chosen += remaining.removeAt(selectedIndex)
            }
            return chosen.sorted()
        }

        val shapeWeight = when (modelId) {
            ResearchModelId.E -> 0.30
            ResearchModelId.F -> 0.45
            else -> 0.0
        }

        fun addCandidate(forcedFront: Int? = null, forcedBack: Int? = null) {
            val front = sample(frontPool, game.frontPickCount, constraints.fixedFront, scores.front, forcedFront)
            if (front.size != game.frontPickCount) return
            val back = sample(backPool, game.backPickCount, constraints.fixedBack, scores.back, forcedBack)
            if (back.size != game.backPickCount) return
            val ticket = Ticket.create(game, front, back)
            if (ticket.canonicalKey in candidates) return

            val frontScore = front.sumOf { scores.front[it] ?: 0.0 }
            val backScore = back.sumOf { scores.back[it] ?: 0.0 }
            val backDistance = abs(back.sum() - snapshot.backMeanSum) / maxOf(1.0, snapshot.backMeanSum * 0.20)
            val oddDistance = abs(back.count { it % 2 == 1 } - snapshot.backMeanOddCount) * 0.15
            val backShape = CombinationShapeAnalyzer.analyze(back, snapshot.game.backPoolSize)
            val backShapePenalty =
                abs(backShape.span - snapshot.backMeanSpan) / maxOf(1.0, snapshot.backMeanSpan * 0.25) * 0.06 +
                abs(backShape.primeCount - snapshot.backMeanPrimeCount) * 0.04 +
                abs(backShape.compositeCount - snapshot.backMeanCompositeCount) * 0.02 +
                abs(backShape.lowCount - snapshot.backMeanLowCount) * 0.04 +
                abs(backShape.distinctTailCount - snapshot.backMeanTailKinds) * 0.02
            val shape = if (shapeWeight == 0.0) 0.0 else frontShape(front, snapshot) -
                backDistance - oddDistance - backShapePenalty
            candidates[ticket.canonicalKey] = RankedTicket(ticket, frontScore + backScore + shapeWeight * shape)
        }

        // Guarantee every eligible number is represented in the search sample at least once.
        frontPool.forEach { addCandidate(forcedFront = it) }
        backPool.forEach { addCandidate(forcedBack = it) }

        var attempts = 0
        val maximumAttempts = candidateBudget * 20
        while (candidates.size < candidateBudget && attempts < maximumAttempts) {
            addCandidate()
            attempts++
        }
        require(candidates.size >= count) { "全号码搜索样本不足，未生成正式方案；请减少注数或放宽约束。" }

        val explorationCount = maxOf(1, count / 5)
        val rankedCount = count - explorationCount
        val selected = mutableListOf<RankedTicket>()
        val usedFrontMasks = mutableSetOf<Long>()
        val usedBackNumbers = mutableSetOf<Int>()
        val usedBackCombinations = mutableSetOf<String>()

        fun effectiveScore(candidate: RankedTicket): Double {
            val frontOverlap = selected.maxOfOrNull {
                java.lang.Long.bitCount(candidate.ticket.frontMask and it.ticket.frontMask)
            } ?: 0
            val backOverlap = selected.maxOfOrNull {
                java.lang.Long.bitCount(candidate.ticket.backMask and it.ticket.backMask)
            } ?: 0
            val newBackNumbers = candidate.ticket.back.count { it !in usedBackNumbers }
            val pairKey = candidate.ticket.back.joinToString(",")
            val newPairBonus = if (pairKey !in usedBackCombinations) 0.40 else 0.0
            return candidate.structureScore - OVERLAP_PENALTY * (frontOverlap + backOverlap) +
                newBackNumbers * 0.20 + newPairBonus
        }

        repeat(rankedCount) {
            val best = candidates.values.asSequence()
                .filter { it.ticket.frontMask !in usedFrontMasks }
                .maxByOrNull(::effectiveScore)
                ?: error("不同红球/前区组合不足，无法继续保护一等奖、二等奖覆盖。")
            selected += best
            usedFrontMasks += best.ticket.frontMask
            usedBackNumbers += best.ticket.back
            usedBackCombinations += best.ticket.back.joinToString(",")
        }

        // Reserve 20% (at least one line) for uniform exploration across the full legal pool.
        repeat(explorationCount) {
            val exploratory = candidates.values.asSequence()
                .filter { it.ticket.frontMask !in usedFrontMasks }
                .toList()
                .shuffled(rng)
                .firstOrNull()
                ?: error("全范围探索组合不足，不能用重复前区组合补位。")
            selected += exploratory.copy(exploratory = true)
            usedFrontMasks += exploratory.ticket.frontMask
            usedBackNumbers += exploratory.ticket.back
            usedBackCombinations += exploratory.ticket.back.joinToString(",")
        }
        return selected
    }

'''
source = source[:start] + new_method + source[end:]
engine.write_text(source, encoding="utf-8")

# Update model-competition regressions: full legal pools, soft votes, exploration,
# deterministic seeds and no duplicate front/red combinations.
test_file = TEST / "ModelCompetitionEngineTest.kt"
test_source = test_file.read_text(encoding="utf-8")
anchor = '''    @Test fun sameSeedAndHistoryProduceSameRandomBaseline() {
'''
new_test = '''    @Test fun everyModelKeepsFullLegalPoolsAndUsesExplorationWithoutDuplicateFronts() {
        listOf(LotteryGame.SSQ, LotteryGame.DLT).forEach { game ->
            val result = ModelCompetitionEngine.run(history(game), game, 10, randomSeed = 4242L)
            result.modelCandidates.forEach { model ->
                assertEquals((1..game.frontPoolSize).toSet(), model.candidateFrontPool.toSet())
                assertEquals((1..game.backPoolSize).toSet(), model.candidateBackPool.toSet())
                assertTrue(model.preferredFrontPool.size <= 15)
                assertTrue(model.preferredBackPool.size <= 6)
                assertEquals(10, model.tickets.map { it.ticket.front }.distinct().size)
                assertTrue(model.tickets.count { it.exploratory } >= 2)
            }
        }
    }

    @Test fun onlyExplicitUserExclusionsRemoveNumbersFromFullCandidatePool() {
        val constraints = NumberConstraints(excludedFront = setOf(33), excludedBack = setOf(16))
        val result = ModelCompetitionEngine.run(history(LotteryGame.SSQ), LotteryGame.SSQ, 5, 7L, constraints)
        assertTrue(result.modelCandidates.all { 33 !in it.candidateFrontPool && 16 !in it.candidateBackPool })
        assertTrue(result.modelCandidates.all { it.candidateFrontPool.size == 32 && it.candidateBackPool.size == 15 })
    }

'''
if new_test not in test_source:
    if anchor not in test_source:
        raise SystemExit("model competition test insertion anchor missing")
    test_source = test_source.replace(anchor, new_test + anchor, 1)
test_file.write_text(test_source, encoding="utf-8")

# The legacy shape patch expects the old exhaustive Cartesian loop. Our bounded
# full-range sampler already computes the same back-zone shape penalty; remove
# only that obsolete replacement block in this CI workspace so the remaining
# historical/UI shape analytics still run.
shape_script = Path("scripts/patch_shape_metrics.py")
if shape_script.exists():
    shape_text = shape_script.read_text(encoding="utf-8")
    label = '"back-zone shape-aware model E/F scoring"'
    if label in shape_text and "CombinationShapeAnalyzer.analyze(back" in engine.read_text(encoding="utf-8"):
        label_at = shape_text.index(label)
        block_start = shape_text.rfind("replace_required(", 0, label_at)
        block_end = shape_text.index(")\n\nregistry", label_at) + 2
        shape_text = shape_text[:block_start] + 'print("Back-zone shape penalty already integrated by bounded search.")\n\n' + shape_text[block_end:]
        shape_script.write_text(shape_text, encoding="utf-8")

print("FULL_RANGE_BOUNDED_SEARCH_AND_EXPLORATION_OK")
