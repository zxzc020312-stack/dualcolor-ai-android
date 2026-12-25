from pathlib import Path

BASE = Path("dual_source/DUAL_AI_V1.0_Android")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one anchor, found {count}")
    return source.replace(old, new, 1)


# 1) Add the inverse combinatorial rank operation used to sample front combinations
#    without accidentally resampling a front already occupied by a locked ticket.
random_path = BASE / "app/src/main/java/com/dualai/app/domain/engine/RandomBaselineGenerator.kt"
random_source = random_path.read_text(encoding="utf-8")
rank_marker = "    internal fun unrank(pool: List<Int>, size: Int, index: Long): List<Int> {"
if "internal fun rank(pool: List<Int>, size: Int, combination: List<Int>)" not in random_source:
    start = random_source.index(rank_marker)
    end = random_source.index("\n    }\n}", start) + len("\n    }")
    rank_function = r'''

    /** Returns the lexicographic rank used by unrank; fixed numbers are removed by the caller. */
    internal fun rank(pool: List<Int>, size: Int, combination: List<Int>): Long {
        require(size in 0..pool.size && combination.size == size)
        val indices = combination.map { value ->
            pool.indexOf(value).also { require(it >= 0) { "组合号码不在候选池中" } }
        }
        require(indices == indices.sorted() && indices.distinct().size == size) {
            "组合必须按候选池顺序排列且不能重复"
        }
        var result = 0L
        var start = 0
        for (position in indices.indices) {
            val selected = indices[position]
            for (candidate in start until selected) {
                result += Combinatorics.choose(pool.size - candidate - 1, size - position - 1)
            }
            start = selected + 1
        }
        require(result in 0 until Combinatorics.choose(pool.size, size))
        return result
    }
'''
    random_source = random_source[:end] + rank_function + random_source[end:]
    random_path.write_text(random_source, encoding="utf-8")


# 2) Correct the locked-front sampling defect in the exact simple-pool optimizer.
#    Locked tickets occupy both ticket slots and front groups; new front groups must
#    be sampled from the remaining ranks, not from the full pool.
plan_path = BASE / "app/src/main/java/com/dualai/app/domain/engine/PlanAudit.kt"
plan_source = plan_path.read_text(encoding="utf-8")
start = plan_source.index("    fun optimal(")
end = plan_source.index("    fun detail(", start)
new_optimal = r'''    fun optimal(g:LotteryGame,count:Int,c:NumberConstraints,locked:List<Ticket>,rng:Random):List<Ticket> {
        val f=(1..g.frontPoolSize).filter { it !in c.fixedFront && it !in c.excludedFront }
        val b=(1..g.backPoolSize).filter { it !in c.fixedBack && it !in c.excludedBack }
        val nf=g.frontPickCount-c.fixedFront.size
        val nb=g.backPickCount-c.fixedBack.size
        val total=Combinatorics.choose(f.size,nf)
        val lockedFronts=locked.map { it.front.sorted() }.distinct()
        val blockedRanks=lockedFronts.map { front ->
            RandomBaselineGenerator.rank(f,nf,front.filterNot { it in c.fixedFront }.sorted())
        }.distinct().sorted()

        fun sampleRanks(available:Long,size:Int):List<Long> {
            require(size>=0 && size.toLong()<=available)
            if(size==0) return emptyList()
            val selected=linkedSetOf<Long>()
            for(i in (available-size) until available) {
                val candidate=rng.nextLong(i+1)
                if(!selected.add(candidate)) selected.add(i)
            }
            return selected.toList().shuffled(rng)
        }
        fun expandAvailableRank(index:Long):Long {
            var actual=index
            for(blocked in blockedRanks) {
                if(blocked<=actual) actual++ else break
            }
            return actual
        }

        // Each unoccupied front group costs one additional ticket. If locked tickets
        // already share a front, preserve them and use the remaining slots on new fronts.
        val additionalFrontCount=minOf(
            count-locked.size,
            (total-blockedRanks.size.toLong()).coerceAtLeast(0L).toInt()
        )
        val sampledRanks=sampleRanks(total-blockedRanks.size,additionalFrontCount)
            .map(::expandAvailableRank)
        val newFronts=sampledRanks.map { (c.fixedFront+RandomBaselineGenerator.unrank(f,nf,it)).sorted() }
        val fronts=lockedFronts+newFronts

        val rows=locked.toMutableList()
        val backs=(0L until Combinatorics.choose(b.size,nb))
            .map { (c.fixedBack+RandomBaselineGenerator.unrank(b,nb,it)).sorted() }
            .shuffled(rng)

        for(front in newFronts) {
            if(rows.size>=count) break
            rows+=Ticket.create(g,front,backs.random(rng))
        }
        while(rows.size<count) {
            var best:Ticket?=null
            var bestGain=-1
            for(front in fronts) {
                val group=rows.filter { it.front==front }
                val used=group.flatMap { it.back }.toSet()
                val current=group.map { it.back }.toSet()
                for(back in backs) if(back !in current) {
                    val left=12-used.size
                    val after=left-back.count { it !in used }
                    val gain=if(g==LotteryGame.SSQ) 0 else (left*(left-1)-after*(after-1))/2
                    if(gain>bestGain) {
                        bestGain=gain
                        best=Ticket.create(g,front,back)
                    }
                }
            }
            rows+=requireNotNull(best) { "当前约束下没有足够的不同组合" }
        }
        return rows
    }
'''
plan_source = plan_source[:start] + new_optimal + plan_source[end:]
plan_path.write_text(plan_source, encoding="utf-8")


# 3) State the mathematical ceiling plainly in the visible first/second-prize audit.
prize_path = BASE / "app/src/main/java/com/dualai/app/ui/screens/PrizeDetails.kt"
prize_source = prize_path.read_text(encoding="utf-8")
prize_anchor = '''    if (!single) Text("共 " + a.submitted + " 注，重复 " + a.duplicates + " 注，有效 " + a.first + " 注。")
'''
prize_replacement = '''    if (!single) {
        Text("共 " + a.submitted + " 注，重复 " + a.duplicates + " 注，有效 " + a.first + " 注。")
        Text(
            "一等奖的精确机会只由不重复的完整注数决定：当前 " + a.first + " 注 / " +
                String.format(java.util.Locale.ROOT, "%,d", a.total) + " 种开奖。固定注数下，换一组号码不会提高一等奖概率。",
            style = MaterialTheme.typography.bodySmall
        )
    }
'''
prize_source = replace_once(prize_source, prize_anchor, prize_replacement, "first-prize mathematical disclosure")
prize_path.write_text(prize_source, encoding="utf-8")


# 4) Make the custom builder's optimization objective unambiguous.
builder_path = BASE / "app/src/main/java/com/dualai/app/ui/screens/BuilderScreen.kt"
builder_source = builder_path.read_text(encoding="utf-8")
builder_anchor = '''            Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                listOf(true,false).forEach { option ->
                    FilterChip(optimize==option,{optimize=option;changed()},label={Text(if(option) "联合覆盖优先" else "随机生成")},enabled=!busy)
                }
            }
'''
builder_replacement = builder_anchor + '''            Text(
                "一等奖优先规则：先确保每注完整号码不重复。固定预算下，一等奖概率由有效注数决定；“联合覆盖优先”主要减少二等奖及一、二等奖覆盖重叠，不代表号码预测优势。",
                style=MaterialTheme.typography.bodySmall,
                color=MaterialTheme.colorScheme.onSurfaceVariant
            )
'''
builder_source = replace_once(builder_source, builder_anchor, builder_replacement, "builder first-prize objective disclosure")
builder_path.write_text(builder_source, encoding="utf-8")


# 5) Add regression coverage for the locked-front sampling defect and rank/unrank parity.
test_path = BASE / "app/src/test/java/com/dualai/app/domain/engine/PlanAuditLockedFrontTest.kt"
test_source = r'''package com.dualai.app.domain.engine

import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.model.Ticket
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PlanAuditLockedFrontTest {
    @Test fun rankAndUnrankAreExactInverses() {
        val pool = (1..8).toList()
        val size = 5
        for (rank in 0 until Combinatorics.choose(pool.size, size)) {
            val combination = RandomBaselineGenerator.unrank(pool, size, rank)
            assertEquals(rank, RandomBaselineGenerator.rank(pool, size, combination))
        }
    }

    @Test fun lockedFrontDoesNotConsumeANewFrontSlot() {
        val game = LotteryGame.DLT
        val constraints = NumberConstraints(excludedFront = (7..35).toSet())
        val options = PlanOptions(
            c = constraints,
            pairMax = 7,
            consecutiveMax = game.frontPickCount - 1,
            repeatMax = game.frontPickCount
        )
        val locked = Ticket.create(game, listOf(1, 2, 3, 4, 5), listOf(1, 2))

        val rows = TopPlan.build(game, 5, options, listOf(locked), seed = 1L)
        val report = PrizeAudit.inspect(rows)

        assertEquals(5, rows.size)
        assertEquals(5, rows.distinctBy { it.canonicalKey }.size)
        assertEquals(5, rows.map { it.front }.distinct().size)
        assertEquals(5, report.first)
        assertEquals(105, report.union)
        assertTrue(report.agreesWith(TopPlan.report(rows)))
        assertEquals(locked, rows.first())
    }

    @Test fun firstPrizeProbabilityDependsOnlyOnUniqueCompleteTickets() {
        val game = LotteryGame.SSQ
        val rows = listOf(
            Ticket.create(game, listOf(1, 2, 3, 4, 5, 6), listOf(1)),
            Ticket.create(game, listOf(1, 2, 3, 4, 5, 6), listOf(2)),
            Ticket.create(game, listOf(1, 2, 3, 4, 5, 6), listOf(2))
        )
        val report = PrizeAudit.inspect(rows)
        assertEquals(2, report.first)
        assertEquals(1, report.duplicates)
        assertEquals(2, report.first)
        assertEquals(2L, report.first.toLong())
        assertEquals(17_721_088L, report.total)
    }
}
'''
test_path.write_text(test_source, encoding="utf-8")

# 6) Version the functional optimizer/UI correction as V1.1.4.
# This patch is intentionally run after the V1.1.3 draft/odds patch and before source manifest export.
version_path = BASE / "app/build.gradle.kts"
version_source = version_path.read_text(encoding="utf-8")
old_version = '        versionCode = 14\n        versionName = "1.1.3"\n'
new_version = '        versionCode = 15\n        versionName = "1.1.4"\n'
if old_version in version_source:
    version_source = replace_once(version_source, old_version, new_version, "app version bump")
elif new_version not in version_source:
    raise SystemExit("Unexpected app version; expected V1.1.3 or V1.1.4")
version_path.write_text(version_source, encoding="utf-8")

print("FIRST_PRIZE_TRANSPARENCY_AND_LOCKED_FRONT_OPTIMIZER_PATCH_OK")
