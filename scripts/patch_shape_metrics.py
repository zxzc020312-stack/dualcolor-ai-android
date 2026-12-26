from pathlib import Path

project = Path("dual_source/DUAL_AI_V1.0_Android")
main = project / "app/src/main/java/com/dualai/app"
test = project / "app/src/test/java/com/dualai/app/domain/engine/CombinationShapeAnalyzerTest.kt"
shape_file = main / "domain/engine/CombinationShapeAnalyzer.kt"
shape_file.parent.mkdir(parents=True, exist_ok=True)
shape_file.write_text(r'''package com.dualai.app.domain.engine

data class CombinationShape(
    val sum: Int,
    val oddCount: Int,
    val evenCount: Int,
    val lowCount: Int,
    val highCount: Int,
    val span: Int,
    val consecutivePairs: Int,
    val primeCount: Int,
    val compositeCount: Int,
    val neitherPrimeNorCompositeCount: Int,
    val acValue: Int,
    val distinctTailCount: Int,
    val repeatedTailPairs: Int
)

/** Common number-shape statistics. These describe combinations; they do not predict draw odds. */
object CombinationShapeAnalyzer {
    fun analyze(numbers: List<Int>, poolSize: Int): CombinationShape {
        require(numbers.isNotEmpty()) { "形态统计至少需要一个号码" }
        require(numbers.distinct().size == numbers.size && numbers.all { it in 1..poolSize }) { "形态统计号码重复或超出范围" }
        val sorted = numbers.sorted()
        val differences = linkedSetOf<Int>()
        for (i in sorted.indices) {
            for (j in i + 1 until sorted.size) differences += sorted[j] - sorted[i]
        }
        val tails = sorted.groupingBy { it % 10 }.eachCount()
        val primes = sorted.count(::isPrime)
        val composites = sorted.count { it > 1 && !isPrime(it) }
        val low = sorted.count { it <= poolSize / 2 }
        return CombinationShape(
            sum = sorted.sum(),
            oddCount = sorted.count { it % 2 == 1 },
            evenCount = sorted.count { it % 2 == 0 },
            lowCount = low,
            highCount = sorted.size - low,
            span = sorted.last() - sorted.first(),
            consecutivePairs = sorted.zipWithNext().count { (a, b) -> b == a + 1 },
            primeCount = primes,
            compositeCount = composites,
            neitherPrimeNorCompositeCount = sorted.size - primes - composites,
            acValue = (differences.size - (sorted.size - 1)).coerceAtLeast(0),
            distinctTailCount = tails.size,
            repeatedTailPairs = tails.values.sumOf { it * (it - 1) / 2 }
        )
    }

    fun describe(label: String, shape: CombinationShape): String =
        label + "：和值" + shape.sum +
            "，奇偶" + shape.oddCount + ":" + shape.evenCount +
            "，大小" + shape.lowCount + ":" + shape.highCount +
            "，跨度" + shape.span +
            "，连号对" + shape.consecutivePairs +
            "，质数/合数" + shape.primeCount + "/" + shape.compositeCount +
            "（未分类" + shape.neitherPrimeNorCompositeCount + "，包含号码1）" +
            "，AC" + shape.acValue +
            "，尾数种类" + shape.distinctTailCount +
            "，重复尾数对" + shape.repeatedTailPairs + "。"

    private fun isPrime(number: Int): Boolean {
        if (number < 2) return false
        var divisor = 2
        while (divisor * divisor <= number) {
            if (number % divisor == 0) return false
            divisor++
        }
        return true
    }
}
''', encoding="utf-8")

def replace_required(path: Path, old: str, new: str, label: str):
    content = path.read_text(encoding="utf-8")
    if new in content:
        return
    if old not in content:
        raise SystemExit(label + ": expected source anchor not found in " + str(path))
    path.write_text(content.replace(old, new, 1), encoding="utf-8")

features = main / "domain/engine/HistoricalFeatureExtractor.kt"
replace_required(
    features,
    '''    val backMeanSum: Double,
    val backMeanOddCount: Double
)''',
    '''    val backMeanSum: Double,
    val backMeanOddCount: Double,
    val frontMeanSpan: Double = 0.0,
    val frontMeanPrimeCount: Double = 0.0,
    val frontMeanCompositeCount: Double = 0.0,
    val frontMeanAcValue: Double = 0.0,
    val frontMeanLowCount: Double = 0.0,
    val frontMeanTailKinds: Double = 0.0,
    val backMeanSpan: Double = 0.0,
    val backMeanPrimeCount: Double = 0.0,
    val backMeanCompositeCount: Double = 0.0,
    val backMeanAcValue: Double = 0.0,
    val backMeanLowCount: Double = 0.0,
    val backMeanTailKinds: Double = 0.0
)''',
    "historical shape snapshot fields"
)
replace_required(
    features,
    '''        val backSums = backDraws.map { it.sum() }
        val backOdds = backDraws.map { row -> row.count { it % 2 == 1 } }
        return HistoricalFeatureSnapshot(''',
    '''        val backSums = backDraws.map { it.sum() }
        val backOdds = backDraws.map { row -> row.count { it % 2 == 1 } }
        val frontShapes = frontDraws.takeLast(100).map { CombinationShapeAnalyzer.analyze(it, game.frontPoolSize) }
        val backShapes = backDraws.takeLast(100).map { CombinationShapeAnalyzer.analyze(it, game.backPoolSize) }
        return HistoricalFeatureSnapshot(''',
    "historical shape extraction"
)
replace_required(
    features,
    '''            frontMeanConsecutivePairs = frontConsecutive.average(),
            backMeanSum = backSums.average(), backMeanOddCount = backOdds.average()
''',
    '''            frontMeanConsecutivePairs = frontConsecutive.average(),
            backMeanSum = backSums.average(), backMeanOddCount = backOdds.average(),
            frontMeanSpan = frontShapes.map { it.span.toDouble() }.average(),
            frontMeanPrimeCount = frontShapes.map { it.primeCount.toDouble() }.average(),
            frontMeanCompositeCount = frontShapes.map { it.compositeCount.toDouble() }.average(),
            frontMeanAcValue = frontShapes.map { it.acValue.toDouble() }.average(),
            frontMeanLowCount = frontShapes.map { it.lowCount.toDouble() }.average(),
            frontMeanTailKinds = frontShapes.map { it.distinctTailCount.toDouble() }.average(),
            backMeanSpan = backShapes.map { it.span.toDouble() }.average(),
            backMeanPrimeCount = backShapes.map { it.primeCount.toDouble() }.average(),
            backMeanCompositeCount = backShapes.map { it.compositeCount.toDouble() }.average(),
            backMeanAcValue = backShapes.map { it.acValue.toDouble() }.average(),
            backMeanLowCount = backShapes.map { it.lowCount.toDouble() }.average(),
            backMeanTailKinds = backShapes.map { it.distinctTailCount.toDouble() }.average()
''',
    "historical shape means"
)

engine = main / "domain/engine/ModelCompetitionEngine.kt"
replace_required(
    engine,
    '''        val consecutive = front.sorted().zipWithNext().count { (a, b) -> b == a + 1 }.toDouble()
        val frontSumScale = maxOf(1.0, snapshot.frontMeanSum * 0.18)
        return -abs(frontSum - snapshot.frontMeanSum) / frontSumScale -
            abs(frontOdd - snapshot.frontMeanOddCount) * 0.25 -
            abs(consecutive - snapshot.frontMeanConsecutivePairs) * 0.20
''',
    '''        val consecutive = front.sorted().zipWithNext().count { (a, b) -> b == a + 1 }.toDouble()
        val shape = CombinationShapeAnalyzer.analyze(front, snapshot.game.frontPoolSize)
        val frontSumScale = maxOf(1.0, snapshot.frontMeanSum * 0.18)
        return -abs(frontSum - snapshot.frontMeanSum) / frontSumScale -
            abs(frontOdd - snapshot.frontMeanOddCount) * 0.25 -
            abs(consecutive - snapshot.frontMeanConsecutivePairs) * 0.20 -
            abs(shape.span - snapshot.frontMeanSpan) / maxOf(1.0, snapshot.frontMeanSpan * 0.25) * 0.10 -
            abs(shape.primeCount - snapshot.frontMeanPrimeCount) * 0.08 -
            abs(shape.compositeCount - snapshot.frontMeanCompositeCount) * 0.04 -
            abs(shape.acValue - snapshot.frontMeanAcValue) * 0.04 -
            abs(shape.lowCount - snapshot.frontMeanLowCount) * 0.08 -
            abs(shape.distinctTailCount - snapshot.frontMeanTailKinds) * 0.04
''',
    "shape-aware model E/F scoring"
)

engine_source = engine.read_text(encoding="utf-8")
if "val backShape = CombinationShapeAnalyzer.analyze(back, snapshot.game.backPoolSize)" not in engine_source:
    replace_required(
        engine,
        '''        val backDistance=DoubleArray(width){ abs(backCombinations[it].sum()-snapshot.backMeanSum)/maxOf(1.0,snapshot.backMeanSum*0.20) }
        val oddDistance=DoubleArray(width){ abs(backCombinations[it].count { n->n%2==1 }-snapshot.backMeanOddCount)*0.15 }
        for(i in frontCombinations.indices) {
            val front=frontCombinations[i]
            val fScore=front.sumOf { scores.front[it] ?: 0.0 }
            val fMask=mask(front) shl 16
            val fShape=if(weight!=0.0) frontShape(front,snapshot) else 0.0
            for(j in 0 until width) {
                val index=i*width+j
                val shape=if(weight==0.0) 0.0 else fShape-backDistance[j]-oddDistance[j]
''',
        '''        val backDistance=DoubleArray(width){ abs(backCombinations[it].sum()-snapshot.backMeanSum)/maxOf(1.0,snapshot.backMeanSum*0.20) }
        val oddDistance=DoubleArray(width){ abs(backCombinations[it].count { n->n%2==1 }-snapshot.backMeanOddCount)*0.15 }
        val backShapePenalty=DoubleArray(width) {
            val shape = CombinationShapeAnalyzer.analyze(backCombinations[it], snapshot.game.backPoolSize)
            abs(shape.span - snapshot.backMeanSpan) / maxOf(1.0, snapshot.backMeanSpan * 0.25) * 0.06 +
                abs(shape.primeCount - snapshot.backMeanPrimeCount) * 0.04 +
                abs(shape.compositeCount - snapshot.backMeanCompositeCount) * 0.02 +
                abs(shape.lowCount - snapshot.backMeanLowCount) * 0.04 +
                abs(shape.distinctTailCount - snapshot.backMeanTailKinds) * 0.02
        }
        for(i in frontCombinations.indices) {
            val front=frontCombinations[i]
            val fScore=front.sumOf { scores.front[it] ?: 0.0 }
            val fMask=mask(front) shl 16
            val fShape=if(weight!=0.0) frontShape(front,snapshot) else 0.0
            for(j in 0 until width) {
                val index=i*width+j
                val shape=if(weight==0.0) 0.0 else fShape-backDistance[j]-oddDistance[j]-backShapePenalty[j]
''',
        "back-zone shape-aware model E/F scoring"
    )
else:
    print("Back-zone shape score already integrated by bounded full-range search; skipping legacy Cartesian-product anchor.")

registry = main / "domain/engine/ResearchModelRegistry.kt"
replace_required(
    registry,
    '    E("E", "形态约束", "连号、上期重号与尾数频率研究"),\n',
    '    E("E", "组合形态统计", "和值、奇偶、大小、跨度、质合、AC、尾数与连号形态研究"),\n',
    "model E description"
)

cold_hot = main / "ui/screens/ColdHotScreen.kt"
replace_required(
    cold_hot,
    '''                Text("前区平均连号对数：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanConsecutivePairs))
                Text("后区平均和值：" + String.format(Locale.ROOT, "%.2f", snapshot.backMeanSum))
''',
    '''                Text("前区平均连号对数：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanConsecutivePairs))
                Text("前区平均跨度 / AC：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanSpan) + " / " + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanAcValue))
                Text("前区平均质数 / 合数：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanPrimeCount) + " / " + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanCompositeCount))
                Text("前区平均大小 / 尾数种类：" + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanLowCount) + " / " + String.format(Locale.ROOT, "%.2f", snapshot.frontMeanTailKinds))
                Text("后区平均和值：" + String.format(Locale.ROOT, "%.2f", snapshot.backMeanSum))
                Text("后区平均跨度 / 质数 / 合数：" + String.format(Locale.ROOT, "%.2f", snapshot.backMeanSpan) + " / " + String.format(Locale.ROOT, "%.2f", snapshot.backMeanPrimeCount) + " / " + String.format(Locale.ROOT, "%.2f", snapshot.backMeanCompositeCount))
''',
    "cold hot shape summary"
)
replace_required(
    cold_hot,
    '''        text={Text("历史统计 · 已核验样本累计出现 "+feature.totalCount+" 次。最近最多 100 期理论期望 "+String.format(Locale.ROOT,"%.2f",feature.expectedCount100)+" 次。遗漏表示距上次出现隔了多少期。Z 是实际次数相对理论期望偏离了几个标准差。分区只按号码位置划分。历史频率和遗漏不能证明下期更容易开出。")},
''',
    '''        text={
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("累计出现 " + feature.totalCount + " 次；最近20/50/100期分别出现 " + feature.count20 + "/" + feature.count50 + "/" + feature.count100 + " 次。")
                Text("当前最多100期理论期望 " + String.format(Locale.ROOT, "%.2f", feature.expectedCount100) + " 次；Z值 " + String.format(Locale.ROOT, "%.2f", feature.zScore100) + "；遗漏 " + feature.gap + " 期。")
                Text("20期趋势差 " + String.format(Locale.ROOT, "%.2f", feature.trendDelta20vs100) + "；指数加权率 " + String.format(Locale.ROOT, "%.3f", feature.exponentiallyWeightedRate) + "；近100期同尾率 " + String.format(Locale.ROOT, "%.1f%%", feature.tailRate * 100.0) + "。")
                Text("第" + (feature.zoneId + 1) + "区；分区偏差分 " + String.format(Locale.ROOT, "%.2f", feature.zoneDeficitScore) + "；逻辑回归学习分 " + String.format(Locale.ROOT, "%.3f", feature.learnedScore) + "；上一期出现：" + (if (feature.lastHit) "是" else "否") + "。")
                Text("这些是历史样本特征，不是号码下期概率；Z值按当前可用窗口（最多100期）计算。")
            }
        },
''',
    "number feature detail archive"
)

review = main / "domain/engine/DrawReview.kt"
replace_required(
    review,
    '''        val fronts = rows.map { row ->
            val numbers = row.frontNumbers.split(',', '，', '、', ' ').filter { it.isNotBlank() }.map { it.trim().toInt() }
            require(numbers.distinct().size == game.frontPickCount && numbers.size == game.frontPickCount && numbers.all { it in 1..game.frontPoolSize })
            numbers
        }
        return buildList {''',
    '''        val fronts = rows.map { row ->
            val numbers = row.frontNumbers.split(',', '，', '、', ' ').filter { it.isNotBlank() }.map { it.trim().toInt() }
            require(numbers.distinct().size == game.frontPickCount && numbers.size == game.frontPickCount && numbers.all { it in 1..game.frontPoolSize })
            numbers
        }
        val backs = rows.map { row ->
            val numbers = row.backNumbers.split(',', '，', '、', ' ').filter { it.isNotBlank() }.map { it.trim().toInt() }
            require(numbers.distinct().size == game.backPickCount && numbers.size == game.backPickCount && numbers.all { it in 1..game.backPoolSize })
            numbers
        }
        val frontShapes = fronts.map { CombinationShapeAnalyzer.analyze(it, game.frontPoolSize) }
        val backShapes = backs.map { CombinationShapeAnalyzer.analyze(it, game.backPoolSize) }
        return buildList {''',
    "draw review shape input"
)
replace_required(
    review,
    '''            add("有连号的记录  " + fronts.count { consecutive(it) } + " / " + fronts.size)
            if (fronts.size > 1) {''',
    '''            add("有连号的记录  " + fronts.count { consecutive(it) } + " / " + fronts.size)
            add("前区形态均值：和值" + fmt(frontShapes.map { it.sum.toDouble() }.average()) +
                "；奇数" + fmt(frontShapes.map { it.oddCount.toDouble() }.average()) +
                "；大小(小号)" + fmt(frontShapes.map { it.lowCount.toDouble() }.average()) +
                "；跨度" + fmt(frontShapes.map { it.span.toDouble() }.average()) +
                "；连号对" + fmt(frontShapes.map { it.consecutivePairs.toDouble() }.average()) +
                "；质数/合数" + fmt(frontShapes.map { it.primeCount.toDouble() }.average()) + "/" + fmt(frontShapes.map { it.compositeCount.toDouble() }.average()) +
                "；AC" + fmt(frontShapes.map { it.acValue.toDouble() }.average()) +
                "；尾数种类" + fmt(frontShapes.map { it.distinctTailCount.toDouble() }.average()))
            add("后区形态均值：和值" + fmt(backShapes.map { it.sum.toDouble() }.average()) +
                "；跨度" + fmt(backShapes.map { it.span.toDouble() }.average()) +
                "；质数/合数" + fmt(backShapes.map { it.primeCount.toDouble() }.average()) + "/" + fmt(backShapes.map { it.compositeCount.toDouble() }.average()) +
                "；尾数种类" + fmt(backShapes.map { it.distinctTailCount.toDouble() }.average()))
            if (fronts.size > 1) {''',
    "draw review shape summaries"
)
replace_required(
    review,
    '''    fun report(game: LotteryGame, draws: List<DrawEntity>): List<String> {''',
    '''    private fun fmt(value: Double): String = String.format(java.util.Locale.ROOT, "%.2f", value)

    fun report(game: LotteryGame, draws: List<DrawEntity>): List<String> {''',
    "draw review formatter"
)

builder = main / "ui/screens/BuilderScreen.kt"
replace_required(
    builder,
    '''fun TicketDetails(rows:List<Ticket>,t:Ticket,o:PlanOptions){
    var show by remember(rows,t,o){mutableStateOf(false)}
    TextButton(onClick={show=!show}){Text(if(show)"收起号码说明" else "为什么选这些号码？")}
    if(show) Text(remember(rows,t,o){PlanAudit.detail(rows,t,o)},style=MaterialTheme.typography.bodySmall)
}
''',
    '''fun TicketDetails(rows:List<Ticket>,t:Ticket,o:PlanOptions){
    var show by remember(rows,t,o){mutableStateOf(false)}
    TextButton(onClick={show=!show}){Text(if(show)"收起号码说明" else "为什么选这些号码？")}
    if(show) {
        val frontShape = remember(t) { CombinationShapeAnalyzer.analyze(t.front, t.game.frontPoolSize) }
        val backShape = remember(t) { CombinationShapeAnalyzer.analyze(t.back, t.game.backPoolSize) }
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(remember(rows,t,o){PlanAudit.detail(rows,t,o)},style=MaterialTheme.typography.bodySmall)
            Text(CombinationShapeAnalyzer.describe("前区", frontShape), style=MaterialTheme.typography.bodySmall)
            Text(CombinationShapeAnalyzer.describe("后区", backShape), style=MaterialTheme.typography.bodySmall)
            Text("AC值=两两号码正差值的不同数量−(号码个数−1)；号码1不算质数或合数。所有形态指标是描述统计，不改变理论中奖概率。", style=MaterialTheme.typography.bodySmall)
        }
    }
}
''',
    "ticket detail shape explanations"
)

test.write_text(r'''package com.dualai.app.domain.engine

import org.junit.Assert.*
import org.junit.Test

class CombinationShapeAnalyzerTest {
    @Test fun calculatesSumParitySpanPrimeAcAndConsecutivePairs() {
        val shape = CombinationShapeAnalyzer.analyze(listOf(1,2,3,4,5), 35)
        assertEquals(15, shape.sum)
        assertEquals(3, shape.oddCount)
        assertEquals(2, shape.evenCount)
        assertEquals(5, shape.lowCount)
        assertEquals(0, shape.highCount)
        assertEquals(4, shape.span)
        assertEquals(4, shape.consecutivePairs)
        assertEquals(3, shape.primeCount)
        assertEquals(1, shape.compositeCount)
        assertEquals(1, shape.neitherPrimeNorCompositeCount)
        assertEquals(0, shape.acValue)
    }

    @Test fun countsRepeatedTailPairsAndAcDifferences() {
        val shape = CombinationShapeAnalyzer.analyze(listOf(1,11,21,31,35), 35)
        assertEquals(2, shape.distinctTailCount)
        assertEquals(6, shape.repeatedTailPairs)
        assertEquals(3, shape.acValue)
        assertEquals(2, shape.primeCount)
        assertEquals(2, shape.compositeCount)
        assertEquals(1, shape.neitherPrimeNorCompositeCount)
    }

    @Test fun rejectsDuplicatesAndOutOfRangeNumbers() {
        assertThrows(IllegalArgumentException::class.java) { CombinationShapeAnalyzer.analyze(listOf(1,1), 35) }
        assertThrows(IllegalArgumentException::class.java) { CombinationShapeAnalyzer.analyze(listOf(36), 35) }
    }
}
''', encoding="utf-8")

print("Combination shape analytics integrated into E/F research scoring, per-ticket explanations, historical summaries, and tests.")
