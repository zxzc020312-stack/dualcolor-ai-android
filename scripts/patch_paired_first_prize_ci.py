from pathlib import Path

base = Path("dual_source/DUAL_AI_V1.0_Android")
evaluation = base / "app/src/main/java/com/dualai/app/domain/engine/PairedModelEvaluation.kt"
source = evaluation.read_text(encoding="utf-8")
old = '''        val diff = (modelOnly - randomOnly).toDouble() / paired.size
        val discordant = modelOnly + randomOnly
        val variance = if (paired.size == 0) 0.0 else {
            (discordant - (modelOnly - randomOnly).toDouble().pow2() / paired.size) / (paired.size.toDouble() * paired.size)
        }
        val lower = diff - 1.959963984540054 * sqrt(variance.coerceAtLeast(0.0))'''
new = '''        val differenceCount = modelOnly - randomOnly
        val diff = differenceCount.toDouble() / paired.size
        val discordant = modelOnly + randomOnly
        // Unbiased sample variance of paired {-1,0,+1} differences.
        // A single paired issue cannot estimate uncertainty, so fail conservatively.
        val variance = if (paired.size <= 1) Double.POSITIVE_INFINITY else {
            (discordant - differenceCount.toDouble().pow2() / paired.size) /
                (paired.size.toDouble() * (paired.size - 1).toDouble())
        }
        val lower = if (variance.isFinite()) {
            diff - 1.959963984540054 * sqrt(variance.coerceAtLeast(0.0))
        } else -1.0'''
if old in source:
    source = source.replace(old, new, 1)
elif new not in source:
    raise SystemExit("paired CI variance anchor missing")
evaluation.write_text(source, encoding="utf-8")

test = base / "app/src/test/java/com/dualai/app/domain/engine/PairedModelEvaluationTest.kt"
ts = test.read_text(encoding="utf-8")
anchor = '''    @Test fun rejectsMismatchedIssueSets() {'''
addition = '''    @Test fun firstPrizeConfidenceLowerBoundUsesUnbiasedPairedVariance() {
        val model = (0 until 20).map { i ->
            val hit = i < 3
            ForecastPerformance("I" + i, 5, hit, hit, false)
        }
        val random = (0 until 20).map { i ->
            ForecastPerformance("I" + i, 5, false, false, false)
        }
        val result = PairedModelEvaluator.compareTop(model, random)
        val expectedVariance = (3.0 - 9.0 / 20.0) / (20.0 * 19.0)
        val expectedLower = 0.15 - 1.959963984540054 * kotlin.math.sqrt(expectedVariance)
        assertEquals(expectedLower, result.improvementLower95, 1e-12)
        assertEquals(3, result.modelFirstPrizeCount)
        assertEquals(0, result.randomFirstPrizeCount)
    }

    @Test fun singlePairedIssueCannotProducePositiveConfidenceBound() {
        val model = listOf(ForecastPerformance("I1", 5, true, true, false))
        val random = listOf(ForecastPerformance("I1", 5, false, false, false))
        val result = PairedModelEvaluator.compareTop(model, random)
        assertEquals(-1.0, result.improvementLower95, 0.0)
        assertEquals(1.0, result.pairedExactPValue, 1e-12)
    }

'''
if anchor in ts:
    ts = ts.replace(anchor, addition + anchor, 1)
elif "firstPrizeConfidenceLowerBoundUsesUnbiasedPairedVariance" not in ts:
    raise SystemExit("paired evaluation test insertion anchor missing")
test.write_text(ts, encoding="utf-8")
print("PAIRED_FIRST_PRIZE_CI_UNBIASED_VARIANCE_PATCH_OK")
